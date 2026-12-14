# Spotter Fuel Route Optimizer

A Django REST API that plans a US driving route, finds mapped fuel stations near the route, matches those stations to the fuel-price records supplied by Spotter, and recommends range-feasible, cost-aware refuelling stops.

## Features
- Django REST Framework endpoint: `POST /api/v1/route-plan/`.
- OSRM driving route returned as GeoJSON for the Leaflet map.
- One OSRM route request per uncached origin/destination pair; cached for 24 hours.
- One Overpass API request per uncached route corridor to discover OpenStreetMap fuel-station POIs; North America endpoint first, then two global fallbacks (Private.coffee and VK Maps) sequentially; results cached for 6 hours.
- Fuel prices remain in the local database; route planning does not geocode all 7,505 records or call a map provider for each station.
- Conservative name/city/state matching attaches CSV prices to mapped OSM fuel stations. Ambiguous matches are excluded.
- Route-corridor candidate filtering and range-constrained fuel-stop planning.
- Estimated gallons purchased, per-stop prices and total in-trip fuel spend in JSON.
- Postman collection, Leaflet demo, automated tests and GitHub Actions workflow.

## Assessment dataset

The repository includes the supplied file at `data/fuel-prices-for-be-assessment.csv`. It has 8,151 source rows and seven columns: OPIS Truckstop ID, Truckstop Name, Address, City, State, Rack ID, and Retail Price. The file has no latitude/longitude columns. It describes many locations as highway exits and road intersections (for example, an interstate exit and a US route), rather than street-number addresses. The Census Geocoder requires a structure number and street name, so bulk Census geocoding is not appropriate for most of these rows.

The import command removes 26 exact duplicate rows and excludes records whose state field is not a US state/DC code. In the provided file this leaves 7,505 price records. OPIS Truckstop ID is not unique. The source does not state currency or units for Retail Price; the application assumes USD per US gallon and explicitly discloses this assumption. Route inputs should be in `City, ST` format (for example, `New York, NY` and `Miami, FL`) so the geocoder can resolve city centroids rather than unrelated POIs.

## Setup (Windows PowerShell)

Python 3.12+ is recommended; this assessment was also installed locally with Python 3.14.

```powershell
py -3.14 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py import_fuel_prices --file data/fuel-prices-for-be-assessment.csv --clear
python manage.py check
```

If Python 3.14 is not installed, replace `py -3.14` with the installed Python version, e.g. `py -3.12`.

## Run

```powershell
python manage.py runserver
```

Open `http://127.0.0.1:8000/demo/` for the Leaflet map demonstration. Health check: `GET http://127.0.0.1:8000/health/`.

## API

`POST http://127.0.0.1:8000/api/v1/route-plan/`

```json
{
  "start": "New York, NY",
  "finish": "Miami, FL",
  "max_range_miles": 500,
  "mpg": 10,
  "corridor_miles": 15
}
```

The response includes route distance/duration/GeoJSON, selected fuel stops, gallons purchased, per-stop cost, total estimated fuel cost, and station-matching coverage diagnostics.

## Location matching design

1. Nominatim resolves the start and finish locations (cached and throttled).
2. OSRM returns one driving route (cached for 24 hours).
3. The app buffers the route into a corridor and makes one Overpass query for mapped `amenity=fuel` points/ways (cached for 6 hours).
4. The app compares OSM station name/brand/operator and any available city/state tags with the locally stored Spotter station names/cities/states.
5. A CSV price is attached only when the match is sufficiently strong. If either city or state tags are missing, the app rejects the match. National chain names alone are never enough to attach a price. Name matching must also pass a conservative score threshold and ambiguity margin.

The original CSV's address column is retained for display/audit, but it is not treated as a coordinate. No coordinates are fabricated. Coverage depends on OpenStreetMap's mapping completeness and the locality tags available on the mapped station features.

## Calculation assumptions and limitations

1. Vehicle starts with a full tank; maximum range defaults to 500 miles.
2. Fuel efficiency defaults to 10 miles per US gallon.
3. Retail Price is assumed to be USD per US gallon because the CSV does not specify currency or units.
4. The reported spend counts fuel purchased after departure. The fuel already in the starting tank is excluded because its purchase price is unknown.
5. Stop selection uses an explainable next-cheaper-station greedy strategy. It respects the range constraint but is a heuristic, not a proof of global mathematical optimality for every station layout.
6. Only fuel stations mapped in OSM with both city and state metadata, and confidently matched to a CSV price record, are considered. This intentionally trades some coverage for avoiding a price from the wrong town or state. If no feasible matched station exists within range, the API returns an explanatory error rather than inventing a stop.

## External services and request efficiency

- Photon structured city/state search, followed by a city-layer search fallback: primary start/destination lookup, restricted to US city-layer place features and exact city/state names; successful results are cached for 30 days in Django's configured local-memory cache. This intentionally rejects POIs such as shops, schools, and companies that happen to be located in the requested city. See [Photon API documentation](https://github.com/komoot/photon/blob/master/docs/api-v1.md).
- Nominatim: structured city/state fallback after both Photon search modes; results must identify the requested city and state rather than an arbitrary POI. Responses are cached and calls are throttled to respect the public service's 1 request/second limit. Follow the [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/).
- OSRM: one driving-route request per uncached route. The public demo server is for reasonable testing, not a production SLA.
- Overpass: one fuel-POI query per uncached route corridor, using the North America regional service first (`ovp.dresel.systems/api-na`), then the global Private.coffee and VK Maps instances if earlier services fail. Calls are sequential, not parallel, and successful results are cached for six hours in Django's configured local-memory cache. The public-instance list is maintained by the OpenStreetMap Wiki; all public endpoints remain best-effort and may impose changing limits. The North America endpoint uses regularly updated Geofabrik extracts and documents a limit of four parallel queries per IP and region; this app sends one query at a time. Neither public instance provides an availability guarantee, so use a managed/self-hosted service for production.
- OpenStreetMap data and map tiles require visible attribution: `© OpenStreetMap contributors`.

## Tests

```powershell
python manage.py test
```

Tests cover fuel-stop planning, route projection, route-corridor polygon construction, conservative CSV-to-OSM station matching, Photon US geocoding and Nominatim fallback. GitHub Actions runs the Django test suite on pushes and pull requests.

## Postman and Loom

Import `postman_collection.json` into Postman. The five-minute walkthrough is in [`docs/LOOM_SCRIPT.md`](docs/LOOM_SCRIPT.md).

## Production considerations

Set `DEBUG=False`, use a strong secret key, configure `ALLOWED_HOSTS`, PostgreSQL and shared caching, select production-grade geocoding/routing/Overpass providers, enable HTTPS, and review map-tile terms and capacity before deployment.


### Local caching

The project explicitly configures Django's `LocMemCache` for the single-process assessment demo. This makes the existing geocoding, OSRM route, and successful Overpass result cache entries effective during repeated requests. The local-memory cache is process-local and is cleared when the Django process restarts. For a multi-worker deployment, configure a shared cache such as Redis.

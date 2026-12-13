# Spotter Fuel Route Optimizer

A Django REST API assessment project that plans a US driving route, finds fuel stations near the route, and recommends range-feasible refuelling stops using the supplied fuel-price dataset.

## Features
- Django REST Framework endpoint: `POST /api/v1/route-plan/`.
- Route geometry returned as GeoJSON for Leaflet mapping.
- One OSRM route request per uncached origin/destination pair; route responses are cached.
- Local fuel-station dataset import; no fuel-station provider calls while planning a route.
- One-time US Census batch geocoding workflow for supplied US station addresses.
- Route-corridor candidate filtering and a range-constrained, price-aware refuelling heuristic.
- Estimated purchased gallons and fuel cost returned in JSON.
- Postman collection, Leaflet demo, tests, and setup instructions.

## Assessment input file

The original Spotter CSV is supplied separately with the assessment and is not duplicated in this repository. Download the supplied `fuel-prices-for-be-assessment.csv` and place it at `data/fuel-prices-for-be-assessment.csv` before running the import command. The import command and geocoding workflow are included below.

## Source dataset
The provided CSV contains 8,151 records and seven columns: OPIS Truckstop ID, Truckstop Name, Address, City, State, Rack ID, and Retail Price. It has 26 exact duplicate rows, includes Canadian province records, and does not contain coordinates. The import command removes exact duplicates and excludes Canadian provinces; the source row number is retained to join geocoding results. OPIS Truckstop ID is not unique. Retail Price currency/unit are not explicitly documented in the file; the project assumes USD per US gallon and discloses that assumption.

## Setup (Windows PowerShell)
Use Python 3.12 or newer.

```powershell
py -3.12 -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py import_fuel_prices --file data/fuel-prices-for-be-assessment.csv --clear
```

### Batch-geocode stations

```powershell
python manage.py geocode_stations_census --output data/station_coordinates_census.csv
```

Review the result, then import exact matches:

```powershell
python manage.py import_station_coordinates --file data/station_coordinates_census.csv
```

Non-exact matches should be manually reviewed before importing with `--include-non-exact`. Unmatched locations remain without coordinates; coordinates are never fabricated.

### Run

```powershell
python manage.py runserver
```

Open `http://127.0.0.1:8000/demo/` for the Leaflet demo.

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

Response includes route distance/duration/GeoJSON, selected fuel stops, fuel purchased, per-stop cost, total estimated fuel cost, and station-data coverage diagnostics. Import and geocode the station dataset before expecting route fuel-stop recommendations.

## Calculation assumptions
1. Vehicle begins with a full tank; default maximum range is 500 miles.
2. Default fuel economy is 10 miles per US gallon.
3. Retail Price is treated as USD per US gallon because the CSV does not specify units/currency.
4. Reported cash expenditure counts fuel purchased after departure; fuel already in the starting tank is excluded because its acquisition price is unknown.
5. Stop selection uses an explainable next-cheaper-station greedy heuristic. It is range-constrained but is not claimed to be a global mathematical optimum for every possible station layout.
6. Only geocoded stations within the route corridor are candidates.

## External service usage
- Nominatim geocodes start and finish with a cache and request throttle. Respect its public usage policy; use a contracted/self-hosted provider for production.
- OSRM provides one driving route per uncached request. The public demo service is not a production SLA.
- US Census Geocoder is used as a one-time batch enrichment step, not per route request.
- Leaflet and OpenStreetMap tiles render the demo map; display OSM attribution and follow tile-use policies.

## Tests

```powershell
python manage.py test
```

Tests cover optimizer route projection, no-stop trips, cheaper-station choices, unreachable station gaps, and Census parsing. Run these locally after installing dependencies; this source was syntax-checked, but a full Django test run has not been executed in the build environment.

## Loom demonstration outline
See [`docs/LOOM_SCRIPT.md`](docs/LOOM_SCRIPT.md). Postman collection: [`postman_collection.json`](postman_collection.json).

## Production considerations
Set `DEBUG=False`, use a strong secret key, configure `ALLOWED_HOSTS`, PostgreSQL and shared caching, select production-grade geocoding/routing providers, enable HTTPS, and review map tile licensing.

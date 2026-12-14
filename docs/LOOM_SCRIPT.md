# Five-minute Loom demonstration script

## 0:00–0:30 — Introduction

"Hi, I am demonstrating my Spotter Backend Django Engineer assessment. I built a Django REST API that accepts a US origin and destination, retrieves a driving route, finds mapped fuel stations around it, matches them to the supplied fuel-price file, and recommends refuelling stops subject to the vehicle's 500-mile range."

## 0:30–1:15 — Architecture

Show the project structure in VS Code. Explain:

- Django REST Framework validates requests and returns JSON.
- Photon structured city/state search resolves the origin and destination; Nominatim is a structured fallback. The application accepts exact city/state matches and rejects unrelated POIs.
- OSRM returns one route with GeoJSON geometry; route results are cached for 24 hours.
- The supplied CSV is imported once into the local database.
- The CSV has no coordinates and uses many highway-exit/intersection descriptions, so the application does not try to bulk-geocode every CSV address.
- One Overpass request discovers OpenStreetMap fuel stations within the route corridor; it uses a North America endpoint first, followed by two sequential global fallbacks if needed. Results are cached for six hours.

## 1:15–2:00 — Dataset and matching

Show the CSV columns and `import_fuel_prices` command. Explain that station coordinates are obtained from mapped OSM fuel-station features for each route corridor. The matcher compares names and both city/state tags with the supplied price records. Matches without both city and state tags, or with ambiguous station names, are excluded rather than assigned an unsupported price.

## 2:00–3:30 — Postman demonstration

1. Call GET /health/ and show the healthy response.
2. Call POST /api/v1/route-plan/ with the New York-to-Miami example.
3. Show route distance, duration, GeoJSON, fuel stops, gallons purchased, price per gallon, per-stop cost and total in-trip fuel spend.
4. Point out station_data_coverage: OSM fuel POIs found, confident price matches and matched candidates in the route corridor.
5. Explain any coverage limitation clearly; the API only recommends stations with a confident mapped-location/CSV-price match.

## 3:30–4:20 — Optimization and efficiency

Open `planner/services/optimizer.py`. Explain the next-cheaper-station strategy and 500-mile range constraint. Open `planner/services/geocoding.py`, `planner/services/overpass.py`, and `planner/services/routing.py`: city/state geocoding, one OSRM route request and one Overpass corridor query per uncached trip, with sequential provider fallback and caching. The demo uses Esri street-map tiles rather than the blocked OSM standard tile server. The app never makes one external request per fuel record.

## 4:20–5:00 — Tests and closing

Show the tests and Postman collection. State the assumptions: full tank at departure, 10 MPG, starting fuel cost excluded, Retail Price assumed to be USD per US gallon because the source file does not specify units/currency. State that the optimizer is a range-constrained heuristic, not a guaranteed global optimum.

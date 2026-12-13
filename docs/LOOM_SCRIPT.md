# Five-minute Loom demonstration script

## 0:00–0:30 — Introduction

"Hi, I am demonstrating my Spotter Backend Django Engineer assessment. I built a Django REST API that accepts a US origin and destination, retrieves a driving route, identifies fuel stations along the route, and recommends cost-aware refuelling stops while respecting a 500-mile vehicle range."

## 0:30–1:15 — Architecture

Show the project structure in VS Code. Explain:

- Django REST Framework handles request validation and JSON responses.
- Nominatim resolves the two user-entered US locations and caches them.
- OSRM returns one driving route with GeoJSON geometry; route results are cached for 24 hours.
- Fuel prices and station metadata are stored locally in the database.
- Station coordinates are enriched offline in a Census batch process, rather than geocoding thousands of stations for every API request.

## 1:15–2:00 — Data and geocoding

Show the CSV columns and the import/geocoding management commands. Explain that the source contains no coordinates, so the app does not fabricate them. The Census batch output is audited, and uncertain/non-exact matches require review.

## 2:00–3:30 — Postman demonstration

1. Call GET /health/ and show the healthy response.
2. Call POST /api/v1/route-plan/ with the example in the Postman collection.
3. Show route distance, duration, GeoJSON, fuel stops, gallons purchased, per-stop cost, and total in-trip fuel spend.
4. Point out station_data_coverage and explain that only stations with valid coordinates inside the route corridor are considered.

## 3:30–4:20 — Optimization and efficiency

Open planner/services/optimizer.py. Explain the next-cheaper-station strategy: if a cheaper station can be reached within a full tank, buy only enough to reach it; otherwise buy enough to reach the farthest reachable station or destination. Mention the 500-mile range constraint and 10 MPG default.

Show planner/services/routing.py and explain the one-call OSRM request and 24-hour route cache. The route endpoint does not make per-station API calls.

## 4:20–5:00 — Tests and closing

Show the optimizer tests and the Postman collection. Close by stating the assumptions clearly: full tank at departure, starting fuel cost excluded, and the source Retail Price is assumed to be USD per US gallon because the file does not specify units/currency.

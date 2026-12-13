"""Route-corridor filtering and range-constrained fuel-stop planning."""
from math import cos, radians
from shapely.geometry import LineString, Point

MILES_PER_DEG_LAT = 69.0

def station_positions(route_geometry: dict, stations: list[dict], corridor_miles: float, route_distance_miles: float | None = None) -> list[dict]:
    """Project geocoded stations onto the route and retain the requested corridor."""
    coords = route_geometry.get("coordinates", [])
    if len(coords) < 2:
        return []
    mean_lat = sum(lat for _, lat in coords) / len(coords)
    x_scale = MILES_PER_DEG_LAT * cos(radians(mean_lat))
    def xy(lon, lat):
        return lon * x_scale, lat * MILES_PER_DEG_LAT
    line = LineString([xy(lon, lat) for lon, lat in coords])
    if line.length <= 0:
        return []
    distance_scale = (route_distance_miles / line.length) if route_distance_miles else 1.0
    output = []
    for station in stations:
        lat, lon = station.get("latitude"), station.get("longitude")
        if lat is None or lon is None:
            continue
        point = Point(xy(lon, lat))
        off_route = line.distance(point)
        if off_route <= corridor_miles:
            output.append({**station, "route_mile": line.project(point) * distance_scale, "off_route_miles": off_route})
    output.sort(key=lambda item: (item["route_mile"], float(item["retail_price"])))
    clustered = []
    for station in output:
        if clustered and station["route_mile"] - clustered[-1]["route_mile"] <= 0.20:
            if float(station["retail_price"]) < float(clustered[-1]["retail_price"]):
                clustered[-1] = station
        else:
            clustered.append(station)
    return clustered

def optimize_fuel_stops(distance_miles: float, candidates: list[dict], max_range_miles: float = 500, mpg: float = 10) -> dict:
    """Use a range-constrained next-cheaper-station greedy strategy.

    Assumes a full tank on departure. At a station, if a cheaper station is
    reachable, buy only enough to reach the nearest cheaper station; otherwise
    buy enough to reach the farthest reachable station or destination.
    Starting-tank fuel cost is excluded.
    """
    if distance_miles < 0 or max_range_miles <= 0 or mpg <= 0:
        raise ValueError("Distance, maximum range and MPG must be positive values.")
    stations = [s for s in candidates if 0 < float(s["route_mile"]) < distance_miles and s.get("retail_price") is not None]
    stations.sort(key=lambda item: float(item["route_mile"]))
    if distance_miles <= max_range_miles:
        return _result([], 0.0, distance_miles, mpg)
    first_reachable = [s for s in stations if float(s["route_mile"]) <= max_range_miles]
    if not first_reachable:
        raise ValueError("No listed fuel station is reachable from the starting point with a full tank.")
    current = min(first_reachable, key=lambda s: float(s["retail_price"]))
    current_mile = float(current["route_mile"])
    remaining_range = max_range_miles - current_mile
    visited = {current.get("source_row", current.get("opis_id"))}
    stops, total_cost = [], 0.0
    while distance_miles - current_mile > remaining_range + 1e-7:
        reachable = [s for s in stations if float(s["route_mile"]) > current_mile + 0.01
                     and float(s["route_mile"]) - current_mile <= max_range_miles + 1e-7
                     and s.get("source_row", s.get("opis_id")) not in visited]
        current_price = float(current["retail_price"])
        cheaper = [s for s in reachable if float(s["retail_price"]) < current_price]
        if cheaper:
            target = min(cheaper, key=lambda s: float(s["route_mile"]))
            target_mile = float(target["route_mile"])
            desired_range = target_mile - current_mile
        elif distance_miles - current_mile <= max_range_miles:
            target, target_mile = None, distance_miles
            desired_range = target_mile - current_mile
        else:
            if not reachable:
                raise ValueError(f"No listed fuel station is reachable after route mile {current_mile:.1f}.")
            target = max(reachable, key=lambda s: float(s["route_mile"]))
            target_mile = float(target["route_mile"])
            desired_range = max_range_miles
        purchase_range = max(0.0, desired_range - remaining_range)
        gallons = purchase_range / mpg
        cost = gallons * current_price
        total_cost += cost
        if gallons > 1e-7:
            stops.append({"opis_id": current.get("opis_id"), "source_row": current.get("source_row"),
                "station_name": current.get("name", "Unknown station"), "address": current.get("address", ""),
                "city": current.get("city", ""), "state": current.get("state", ""),
                "latitude": current.get("latitude"), "longitude": current.get("longitude"),
                "route_mile": round(current_mile, 2), "off_route_miles": round(float(current.get("off_route_miles", 0)), 2),
                "price_per_gallon": round(current_price, 4), "gallons_purchased": round(gallons, 3),
                "fuel_cost": round(cost, 2)})
        travel_distance = target_mile - current_mile
        remaining_range = max(0.0, min(max_range_miles, remaining_range + purchase_range - travel_distance))
        if target is None:
            break
        current_mile, current = target_mile, target
        visited.add(current.get("source_row", current.get("opis_id")))
        if len(visited) > len(stations) + 1:
            raise ValueError("Fuel-stop optimization could not find a feasible plan.")
    return _result(stops, total_cost, distance_miles, mpg)

def _result(stops: list[dict], total_cost: float, distance_miles: float, mpg: float) -> dict:
    return {"fuel_stops": stops, "fuel_cost_usd": round(total_cost, 2),
        "total_fuel_required_gallons": round(distance_miles / mpg, 3),
        "fuel_cost_note": ("Estimated cash spent on fuel purchased after departure. Assumes a full tank "
            "at the origin; the value of fuel already in that starting tank is excluded. Retail Price "
            "is assumed to be USD per US gallon because the source file does not specify currency or units.")}

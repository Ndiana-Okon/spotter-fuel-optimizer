"""Fetch mapped fuel POIs within a buffered OSRM route using one Overpass request."""
import hashlib
import json
from math import cos, radians
import requests
from django.conf import settings
from django.core.cache import cache
from shapely.geometry import LineString

MILES_PER_DEGREE = 69.0

class OverpassError(Exception):
    """Raised when the public Overpass service cannot return station POIs."""

def _corridor_polygon(route_geometry: dict, corridor_miles: float, max_points: int = 100) -> str:
    coordinates = route_geometry.get("coordinates") or []
    if len(coordinates) < 2:
        raise OverpassError("The route geometry is missing or invalid.")
    mean_latitude = sum(float(point[1]) for point in coordinates) / len(coordinates)
    x_scale = MILES_PER_DEGREE * max(0.1, cos(radians(mean_latitude)))
    line = LineString([(float(lon) * x_scale, float(lat) * MILES_PER_DEGREE)
                       for lon, lat in coordinates])
    if line.is_empty or line.length <= 0:
        raise OverpassError("The route geometry cannot be used to find nearby fuel stations.")

    # Buffer in approximate miles, then simplify to keep the Overpass query compact.
    polygon = line.buffer(float(corridor_miles), cap_style="round", join_style="round")
    polygon = polygon.simplify(max(0.35, min(1.25, float(corridor_miles) / 12)),
                               preserve_topology=True)
    points = list(polygon.exterior.coords)
    if len(points) > max_points:
        indexes = [round(i * (len(points) - 1) / (max_points - 1)) for i in range(max_points)]
        points = [points[index] for index in indexes]

    # Overpass poly filter requires latitude then longitude.
    pairs = []
    for x, y in points:
        longitude = x / x_scale
        latitude = y / MILES_PER_DEGREE
        pairs.append(f"{latitude:.5f} {longitude:.5f}")
    return " ".join(pairs)

def get_route_fuel_pois(route_geometry: dict, corridor_miles: float = 15.0) -> list[dict]:
    """Return OSM fuel station objects; cache the route-corridor response for 6 hours."""
    polygon = _corridor_polygon(route_geometry, corridor_miles)
    cache_material = json.dumps({"poly": polygon, "corridor": corridor_miles}, sort_keys=True)
    cache_key = "overpass-fuel:" + hashlib.sha256(cache_material.encode("utf-8")).hexdigest()
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    query = (
        '[out:json][timeout:60];\n'
        f'nwr["amenity"="fuel"](poly:"{polygon}");\n'
        'out center tags;'
    )
    endpoint = settings.OVERPASS_URL
    headers = {
        "User-Agent": "SpotterFuelRouteOptimizer/1.0 (assessment project)",
        "Accept": "application/json",
    }
    try:
        response = requests.post(endpoint, data={"data": query}, headers=headers, timeout=90)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise OverpassError(
            "The OpenStreetMap fuel-station search is temporarily unavailable. Please retry later."
        ) from exc

    pois = []
    for element in payload.get("elements", []):
        tags = element.get("tags") or {}
        if element.get("type") == "node":
            latitude, longitude = element.get("lat"), element.get("lon")
        else:
            center = element.get("center") or {}
            latitude, longitude = center.get("lat"), center.get("lon")
        if latitude is None or longitude is None:
            continue
        pois.append({
            "osm_type": element.get("type"),
            "osm_id": element.get("id"),
            "latitude": float(latitude),
            "longitude": float(longitude),
            "tags": tags,
        })
    cache.set(cache_key, pois, 60 * 60 * 6)
    return pois

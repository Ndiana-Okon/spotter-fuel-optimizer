"""Fetch mapped fuel POIs near a route with cached, sequential Overpass failover."""
import hashlib
import json
import logging
from math import cos, radians

import requests
from django.conf import settings
from django.core.cache import cache
from shapely.geometry import LineString

logger = logging.getLogger(__name__)
MILES_PER_DEGREE = 69.0


class OverpassError(Exception):
    """Raised when no configured public Overpass service returns a valid result."""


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

    polygon = line.buffer(float(corridor_miles), cap_style="round", join_style="round")
    polygon = polygon.simplify(max(0.35, min(1.25, float(corridor_miles) / 12)),
                               preserve_topology=True)
    points = list(polygon.exterior.coords)
    if len(points) > max_points:
        indexes = [round(i * (len(points) - 1) / (max_points - 1)) for i in range(max_points)]
        points = [points[index] for index in indexes]

    pairs = []
    for x, y in points:
        longitude = x / x_scale
        latitude = y / MILES_PER_DEGREE
        pairs.append(f"{latitude:.5f} {longitude:.5f}")
    return " ".join(pairs)


def _provider_error(endpoint: str, exc: Exception, response=None) -> str:
    """Return concise diagnostics without dumping a potentially large HTML body."""
    status_code = getattr(response, "status_code", None)
    if status_code == 429:
        retry_after = getattr(response, "headers", {}).get("Retry-After")
        suffix = f", Retry-After={retry_after}" if retry_after else ""
        return f"{endpoint}: HTTP 429 Too Many Requests{suffix}"
    if status_code is not None:
        return f"{endpoint}: HTTP {status_code} ({type(exc).__name__})"
    return f"{endpoint}: {type(exc).__name__}"


def get_route_fuel_pois(route_geometry: dict, corridor_miles: float = 15.0) -> list[dict]:
    """Return OSM fuel POIs; cache six hours and fail over sequentially between providers."""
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
    endpoint_urls = getattr(settings, "OVERPASS_URLS", None)
    if not endpoint_urls:
        endpoint_urls = [settings.OVERPASS_URL]
    elif isinstance(endpoint_urls, str):
        endpoint_urls = [value.strip() for value in endpoint_urls.split(",") if value.strip()]

    headers = {
        "User-Agent": (
            "SpotterFuelRouteOptimizer/1.0 "
            "(https://github.com/Ndiana-Okon/spotter-fuel-optimizer)"
        ),
        "Accept": "application/json",
    }
    errors = []
    payload = None
    successful_empty_endpoints = []
    for endpoint in endpoint_urls:
        response = None
        try:
            response = requests.post(
                endpoint,
                data={"data": query},
                headers=headers,
                timeout=(10, 90),
            )
            response.raise_for_status()
            try:
                candidate = response.json()
            except (ValueError, requests.RequestException):
                content_type = response.headers.get("Content-Type", "unknown")
                errors.append(
                    f"{endpoint}: non-JSON response "
                    f"(HTTP {response.status_code}, content-type={content_type})"
                )
                logger.warning(
                    "Overpass returned non-JSON response from %s (HTTP %s, content-type=%s)",
                    endpoint, response.status_code, content_type,
                )
                continue

            if not isinstance(candidate, dict) or not isinstance(candidate.get("elements"), list):
                errors.append(f"{endpoint}: invalid Overpass JSON structure")
                logger.warning("Overpass returned invalid JSON structure from %s", endpoint)
                continue

            # A regional extract may answer HTTP 200 with no features. Try the
            # next global instance before treating the query as empty.
            elements = candidate.get("elements") or []
            if not elements:
                successful_empty_endpoints.append(endpoint)
                logger.warning("Overpass provider returned zero elements: %s", endpoint)
                continue

            payload = candidate
            logger.info("Overpass fuel query found %d elements using %s", len(elements), endpoint)
            break
        except requests.RequestException as exc:
            errors.append(_provider_error(endpoint, exc, response or getattr(exc, "response", None)))
            logger.warning("Overpass provider failed (%s): %s", endpoint, errors[-1])

    if payload is None:
        diagnostics = errors + [
            f"{endpoint}: HTTP 200 but zero elements" for endpoint in successful_empty_endpoints
        ]
        raise OverpassError(
            "No fuel-station features were returned by the configured OpenStreetMap "
            "search services. This can indicate rate limiting, an unavailable provider, "
            "or missing regional coverage. Please retry later. Provider diagnostics: "
            + "; ".join(diagnostics)
        )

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

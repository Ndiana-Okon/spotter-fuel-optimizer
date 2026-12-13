import hashlib
import requests
from django.conf import settings
from django.core.cache import cache

class RoutingError(Exception):
    pass

def get_route(start: dict, finish: dict) -> dict:
    """Exactly one OSRM route request; OSRM coordinate order is longitude,latitude."""
    cache_key_raw = f"{start['longitude']:.6f},{start['latitude']:.6f};{finish['longitude']:.6f},{finish['latitude']:.6f}"
    cache_key = "osrm-route:" + hashlib.sha256(cache_key_raw.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached:
        return cached
    coords = f"{start['longitude']},{start['latitude']};{finish['longitude']},{finish['latitude']}"
    url = f"{settings.OSRM_BASE_URL}/route/v1/driving/{coords}"
    try:
        response = requests.get(url, params={
            'overview': 'full', 'geometries': 'geojson', 'steps': 'false', 'alternatives': 'false'
        }, timeout=25)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise RoutingError('The routing service is temporarily unavailable.') from exc
    if payload.get('code') != 'Ok' or not payload.get('routes'):
        raise RoutingError('No drivable route was found between these locations.')
    route = payload['routes'][0]
    result = {
        'distance_miles': route['distance'] / 1609.344,
        'duration_seconds': route['duration'],
        'geometry': route['geometry'],
    }
    cache.set(cache_key, result, 60 * 60 * 24)
    return result

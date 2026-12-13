import time
import requests
from django.conf import settings
from django.core.cache import cache

_last_nominatim_call = 0.0

class GeocodingError(Exception):
    pass

def geocode_us_place(query: str) -> dict:
    """Resolve one user-supplied place with a small cache and public-service throttle."""
    global _last_nominatim_call
    cache_key = 'us-geocode:' + query.casefold().strip()
    cached = cache.get(cache_key)
    if cached:
        return cached
    wait = 1.05 - (time.monotonic() - _last_nominatim_call)
    if wait > 0:
        time.sleep(wait)
    headers = {'User-Agent': settings.GEOCODER_USER_AGENT}
    params = {'q': f'{query}, USA', 'format': 'jsonv2', 'limit': 1, 'countrycodes': 'us'}
    try:
        _last_nominatim_call = time.monotonic()
        response = requests.get(settings.GEOCODER_URL, params=params, headers=headers, timeout=12)
        response.raise_for_status()
        matches = response.json()
    except requests.RequestException as exc:
        raise GeocodingError('The location service is temporarily unavailable.') from exc
    if not matches:
        raise GeocodingError(f'Could not locate a US address for: {query}')
    item = matches[0]
    result = {'latitude': float(item['lat']), 'longitude': float(item['lon']), 'label': item.get('display_name', query)}
    cache.set(cache_key, result, 60 * 60 * 24 * 30)
    return result

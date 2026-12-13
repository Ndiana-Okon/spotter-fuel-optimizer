"""US place geocoding with Photon primary and Nominatim fallback."""
import time
import requests
from django.conf import settings
from django.core.cache import cache

_last_nominatim_call = 0.0


class GeocodingError(Exception):
    pass


def _valid_us_coordinates(latitude, longitude):
    # Broad geographic sanity check for the contiguous states, Alaska, Hawaii and DC.
    return (-180 <= longitude <= -60) and (17 <= latitude <= 72)


def _photon_lookup(query: str) -> dict | None:
    params = {
        "q": f"{query}, USA",
        "limit": 5,
        "lang": "en",
        "countrycode": "US",
    }
    headers = {"User-Agent": settings.GEOCODER_USER_AGENT}
    response = requests.get(
        settings.PHOTON_GEOCODER_URL,
        params=params,
        headers=headers,
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    for feature in payload.get("features", []):
        properties = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates") or []
        if len(coordinates) < 2:
            continue
        longitude, latitude = float(coordinates[0]), float(coordinates[1])
        country_code = str(properties.get("countrycode", "")).upper()
        if country_code != "US" or not _valid_us_coordinates(latitude, longitude):
            continue
        label_parts = [
            properties.get("name"),
            properties.get("city") or properties.get("county"),
            properties.get("state"),
            properties.get("country"),
        ]
        label = ", ".join(str(part) for part in label_parts if part)
        return {
            "latitude": latitude,
            "longitude": longitude,
            "label": label or query,
            "provider": "Photon",
        }
    return None


def _nominatim_lookup(query: str) -> dict | None:
    global _last_nominatim_call
    # Follow the public Nominatim service's maximum 1 request/second policy.
    wait = 1.1 - (time.monotonic() - _last_nominatim_call)
    if wait > 0:
        time.sleep(wait)
    headers = {"User-Agent": settings.GEOCODER_USER_AGENT}
    params = {
        "q": f"{query}, USA",
        "format": "jsonv2",
        "limit": 5,
        "countrycodes": "us",
        "addressdetails": 1,
    }
    _last_nominatim_call = time.monotonic()
    response = requests.get(
        settings.GEOCODER_URL,
        params=params,
        headers=headers,
        timeout=12,
    )
    response.raise_for_status()
    matches = response.json()
    if not matches:
        return None
    for item in matches:
        address = item.get("address") or {}
        country_code = str(address.get("country_code", "")).lower()
        if country_code and country_code != "us":
            continue
        latitude, longitude = float(item["lat"]), float(item["lon"])
        if not _valid_us_coordinates(latitude, longitude):
            continue
        return {
            "latitude": latitude,
            "longitude": longitude,
            "label": item.get("display_name", query),
            "provider": "Nominatim",
        }
    return None


def geocode_us_place(query: str) -> dict:
    """Resolve a US place, cache the answer, and use a second provider on failure."""
    normalized_query = query.casefold().strip()
    cache_key = "us-geocode:" + normalized_query
    cached = cache.get(cache_key)
    if cached:
        return cached

    provider_errors = []
    # Photon first: it supports a countrycode=US filter.
    try:
        result = _photon_lookup(query)
        if result:
            cache.set(cache_key, result, 60 * 60 * 24 * 30)
            return result
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        provider_errors.append(f"Photon: {type(exc).__name__}")

    # Nominatim remains as fallback, with its required request throttle.
    try:
        result = _nominatim_lookup(query)
        if result:
            cache.set(cache_key, result, 60 * 60 * 24 * 30)
            return result
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        provider_errors.append(f"Nominatim: {type(exc).__name__}")

    if provider_errors:
        raise GeocodingError(
            "Both US location lookup services are temporarily unavailable. "
            "Check your internet connection and retry. Provider diagnostics: "
            + ", ".join(provider_errors)
        )
    raise GeocodingError(f"Could not locate a US address for: {query}")

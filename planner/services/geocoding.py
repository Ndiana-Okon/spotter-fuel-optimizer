"""Conservative US city/state geocoding using Photon, then Nominatim."""
import re
import time

import requests
from django.conf import settings
from django.core.cache import cache

_last_nominatim_call = 0.0

STATE_NAMES = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming"
}

STATE_LOOKUP = {code.casefold(): name for code, name in STATE_NAMES.items()}
STATE_LOOKUP.update({name.casefold(): name for name in STATE_NAMES.values()})


class GeocodingError(Exception):
    pass


def _normalize(value: str) -> str:
    value = str(value or "").casefold().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _parse_city_state(query: str) -> tuple[str, str]:
    parts = [part.strip() for part in query.split(",") if part.strip()]
    if len(parts) < 2:
        raise GeocodingError(
            "Enter US locations as City, State (for example, 'New York, NY' or 'Miami, FL')."
        )
    state_name = STATE_LOOKUP.get(parts[-1].casefold())
    if not state_name:
        raise GeocodingError(
            "The state could not be identified. Use a US city and its two-letter state code."
        )
    city = parts[-2]
    if not city:
        raise GeocodingError("A city name is required.")
    return city, state_name


def _valid_us_coordinates(latitude: float, longitude: float) -> bool:
    return -180 <= longitude <= -60 and 17 <= latitude <= 72


def _photon_feature_to_city(feature: dict, city: str, state: str) -> dict | None:
    properties = feature.get("properties") or {}
    geometry = feature.get("geometry") or {}
    coordinates = geometry.get("coordinates") or []
    if len(coordinates) < 2:
        return None

    requested_city = _normalize(city)
    requested_state = _normalize(state)
    acceptable_names = {requested_city, _normalize(f"{city} city")}
    if _normalize(properties.get("name")) not in acceptable_names:
        return None
    if str(properties.get("countrycode", "")).upper() != "US":
        return None

    # Exclude businesses, shops, schools and other named POIs.
    osm_key = properties.get("osm_key")
    if osm_key and osm_key not in {"place", "boundary"}:
        return None

    result_state = _normalize(properties.get("state"))
    if result_state and result_state != requested_state:
        return None

    longitude, latitude = float(coordinates[0]), float(coordinates[1])
    if not _valid_us_coordinates(latitude, longitude):
        return None
    label = ", ".join(
        str(value) for value in (
            properties.get("name"), properties.get("state"), properties.get("country")
        ) if value
    )
    return {
        "latitude": latitude,
        "longitude": longitude,
        "label": label or f"{city}, {state}",
        "provider": "Photon city search",
    }


def _photon_lookup(city: str, state: str) -> dict | None:
    """Try structured Photon first, then its city-layer text search."""
    headers = {"User-Agent": settings.GEOCODER_USER_AGENT}
    searches = [
        (
            settings.PHOTON_GEOCODER_URL,
            {
                "city": city, "state": state, "countrycode": "US",
                "limit": 10, "lang": "en",
            },
        ),
        (
            settings.PHOTON_SEARCH_URL,
            {
                "q": f"{city}, {state}, USA",
                "countrycode": "US",
                "layer": "city",
                "limit": 10,
                "lang": "en",
            },
        ),
    ]

    provider_errors = []
    for endpoint, params in searches:
        try:
            response = requests.get(endpoint, params=params, headers=headers, timeout=12)
            response.raise_for_status()
            payload = response.json()
            for feature in payload.get("features", []):
                result = _photon_feature_to_city(feature, city, state)
                if result:
                    return result
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            provider_errors.append(_format_provider_error("Photon", exc))
    if provider_errors:
        # A later Photon search may still succeed; only report details if both calls failed.
        raise GeocodingError("; ".join(provider_errors))
    return None


def _format_provider_error(provider: str, exc: Exception) -> str:
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return f"{provider}: HTTP {exc.response.status_code}"
    return f"{provider}: {type(exc).__name__}"


def _nominatim_lookup(city: str, state: str) -> dict | None:
    """Structured fallback; accept only an exact US city/state result."""
    global _last_nominatim_call
    wait = 1.1 - (time.monotonic() - _last_nominatim_call)
    if wait > 0:
        time.sleep(wait)
    params = {
        "city": city,
        "state": state,
        "country": "United States",
        "format": "jsonv2",
        "limit": 10,
        "countrycodes": "us",
        "addressdetails": 1,
        "featureType": "city",
    }
    headers = {"User-Agent": settings.GEOCODER_USER_AGENT}
    _last_nominatim_call = time.monotonic()
    response = requests.get(
        settings.GEOCODER_URL, params=params, headers=headers, timeout=15
    )
    response.raise_for_status()
    matches = response.json()

    requested_city = _normalize(city)
    requested_state = _normalize(state)
    acceptable_names = {requested_city, _normalize(f"{city} city")}
    for item in matches:
        address = item.get("address") or {}
        if str(address.get("country_code", "")).lower() != "us":
            continue
        if _normalize(address.get("state")) != requested_state:
            continue
        found_city = (
            address.get("city") or address.get("town") or
            address.get("municipality") or item.get("name") or ""
        )
        if _normalize(found_city) not in acceptable_names:
            continue
        latitude, longitude = float(item["lat"]), float(item["lon"])
        if not _valid_us_coordinates(latitude, longitude):
            continue
        return {
            "latitude": latitude,
            "longitude": longitude,
            "label": item.get("display_name", f"{city}, {state}"),
            "provider": "Nominatim structured city search",
        }
    return None


def geocode_us_place(query: str) -> dict:
    """Resolve a US city/state and cache the accepted city-centre coordinates."""
    city, state = _parse_city_state(query)
    cache_key = "us-geocode-v3-city:" + _normalize(city) + ":" + _normalize(state)
    cached = cache.get(cache_key)
    if cached:
        return cached

    photon_errors = []
    try:
        result = _photon_lookup(city, state)
        if result:
            cache.set(cache_key, result, 60 * 60 * 24 * 30)
            return result
    except GeocodingError as exc:
        photon_errors.append(str(exc))

    try:
        result = _nominatim_lookup(city, state)
        if result:
            cache.set(cache_key, result, 60 * 60 * 24 * 30)
            return result
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        photon_errors.append(_format_provider_error("Nominatim", exc))

    if photon_errors:
        raise GeocodingError(
            "City lookup providers did not return a usable result. "
            "Diagnostics: " + "; ".join(photon_errors)
        )
    raise GeocodingError(
        f"No exact city-level result was found for {city}, {state}. "
        "No business or nearby town was substituted."
    )

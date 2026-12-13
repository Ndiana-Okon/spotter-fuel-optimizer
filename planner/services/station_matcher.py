"""Conservatively match mapped OSM fuel POIs to the assessment's price records."""
import re
from rapidfuzz import fuzz

STATE_CODES = {
    "alabama":"AL","alaska":"AK","arizona":"AZ","arkansas":"AR","california":"CA",
    "colorado":"CO","connecticut":"CT","delaware":"DE","district of columbia":"DC",
    "florida":"FL","georgia":"GA","hawaii":"HI","idaho":"ID","illinois":"IL",
    "indiana":"IN","iowa":"IA","kansas":"KS","kentucky":"KY","louisiana":"LA",
    "maine":"ME","maryland":"MD","massachusetts":"MA","michigan":"MI","minnesota":"MN",
    "mississippi":"MS","missouri":"MO","montana":"MT","nebraska":"NE","nevada":"NV",
    "new hampshire":"NH","new jersey":"NJ","new mexico":"NM","new york":"NY",
    "north carolina":"NC","north dakota":"ND","ohio":"OH","oklahoma":"OK","oregon":"OR",
    "pennsylvania":"PA","rhode island":"RI","south carolina":"SC","south dakota":"SD",
    "tennessee":"TN","texas":"TX","utah":"UT","vermont":"VT","virginia":"VA",
    "washington":"WA","west virginia":"WV","wisconsin":"WI","wyoming":"WY",
}

def _normalize(value):
    value = str(value or "").casefold()
    value = re.sub(r"\b(united states|usa)\b", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())

def _state_code(value):
    raw = str(value or "").strip().upper()
    if raw.startswith("US-") and len(raw) == 5:
        raw = raw[-2:]
    if len(raw) == 2 and raw.isalpha():
        return raw
    return STATE_CODES.get(_normalize(value))

def _poi_city(tags):
    for key in ("addr:city", "addr:town", "addr:village", "addr:hamlet", "is_in:city"):
        if tags.get(key):
            return tags[key]
    return ""

def _poi_state(tags):
    for key in ("addr:state", "is_in:state", "addr:state_code"):
        if tags.get(key):
            return _state_code(tags[key])
    return None

def match_osm_pois_to_price_records(pois: list[dict], price_records: list[dict]) -> tuple[list[dict], dict]:
    """Attach CSV prices only where a station-name/locality match is credible.

    Indexed locality lookups keep matching fast. With city + state metadata,
    a tolerant name/brand comparison is allowed. With only one locality field,
    matching is stricter. With no locality tags, only a unique near-exact name
    match is accepted. Uncertain POIs are excluded.
    """
    records = []
    by_state = {}
    by_city = {}
    by_city_state = {}
    by_exact_name = {}
    for raw_record in price_records:
        item = dict(raw_record)
        item["_city_key"] = _normalize(item.get("city"))
        item["_state_key"] = _state_code(item.get("state"))
        item["_name_key"] = _normalize(item.get("name"))
        records.append(item)
        by_state.setdefault(item["_state_key"], []).append(item)
        by_city.setdefault(item["_city_key"], []).append(item)
        by_city_state.setdefault((item["_city_key"], item["_state_key"]), []).append(item)
        by_exact_name.setdefault(item["_name_key"], []).append(item)

    matched = []
    used_source_rows = set()
    rejected = 0
    for poi in pois:
        tags = poi.get("tags") or {}
        osm_name = tags.get("name") or tags.get("brand") or tags.get("operator") or ""
        if not osm_name:
            rejected += 1
            continue
        city = _normalize(_poi_city(tags))
        state = _poi_state(tags)

        # Avoid scanning all 7,505 CSV rows when OSM has no locality tags.
        if city and state:
            candidates = by_city_state.get((city, state), [])
            threshold, margin_required = 72, 3
        elif city:
            candidates = by_city.get(city, [])
            threshold, margin_required = 88, 8
        elif state:
            candidates = by_state.get(state, [])
            threshold, margin_required = 88, 8
        else:
            exact_matches = by_exact_name.get(_normalize(osm_name), [])
            if len(exact_matches) != 1:
                rejected += 1
                continue
            candidates = exact_matches
            threshold, margin_required = 96, 12

        if not candidates:
            rejected += 1
            continue

        osm_name_key = _normalize(osm_name)
        brand_key = _normalize(tags.get("brand", ""))
        operator_key = _normalize(tags.get("operator", ""))
        scored = []
        for record in candidates:
            name_score = fuzz.token_set_ratio(osm_name_key, record["_name_key"], processor=None)
            brand_score = max(
                fuzz.partial_ratio(brand_key, record["_name_key"], processor=None) if brand_key else 0,
                fuzz.partial_ratio(operator_key, record["_name_key"], processor=None) if operator_key else 0,
            )
            scored.append((max(name_score, int(brand_score * 0.88)), record))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        best_score, best_record = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else 0
        if (best_score < threshold or
                (len(candidates) > 1 and best_score - second_score < margin_required)):
            rejected += 1
            continue

        source_row = best_record.get("source_row")
        if source_row in used_source_rows:
            rejected += 1
            continue
        used_source_rows.add(source_row)

        matched.append({
            "opis_id": best_record.get("opis_id"),
            "source_row": source_row,
            "name": best_record.get("name") or osm_name,
            "address": best_record.get("address") or "",
            "city": best_record.get("city") or _poi_city(tags),
            "state": best_record.get("state") or (state or ""),
            "retail_price": best_record.get("retail_price"),
            "latitude": poi["latitude"],
            "longitude": poi["longitude"],
            "osm_type": poi.get("osm_type"),
            "osm_id": poi.get("osm_id"),
            "match_score": best_score,
        })

    return matched, {
        "osm_fuel_pois_found": len(pois),
        "price_matched_stations": len(matched),
        "unmatched_or_ambiguous_pois": rejected,
    }

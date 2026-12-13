"""One-request batch geocoding for the supplied US station dataset."""
import csv
import io
import re
import requests

CENSUS_BATCH_URL = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"

class CensusGeocodingError(Exception):
    pass

def build_census_batch_csv(stations):
    """Build Census input: unique id, street, city, state, ZIP (blank ZIP allowed)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for station in stations:
        writer.writerow([station["source_row"], station["address"], station["city"], station["state"], ""])
    return buffer.getvalue()

def submit_census_batch(stations, benchmark="Public_AR_Current", timeout=300):
    """Submit up to 10,000 station addresses in one HTTP request."""
    if not stations:
        return []
    if len(stations) > 10000:
        raise CensusGeocodingError("Census batch geocoding accepts at most 10,000 rows per request.")
    content = build_census_batch_csv(stations).encode("utf-8")
    files = {"addressFile": ("fuel-stations.csv", content, "text/csv")}
    try:
        response = requests.post(CENSUS_BATCH_URL, files=files, data={"benchmark": benchmark}, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise CensusGeocodingError("The US Census batch geocoder request failed.") from exc
    results = []
    for row in csv.reader(io.StringIO(response.text)):
        if not row:
            continue
        row += [""] * max(0, 7 - len(row))
        source_id, input_address, match_status, match_type, matched_address = row[:5]
        coordinates = row[5]
        parsed = {"source_row": source_id.strip(), "input_address": input_address,
                  "match_status": match_status.strip(), "match_type": match_type.strip(),
                  "matched_address": matched_address, "latitude": None, "longitude": None}
        if parsed["match_status"].lower() == "match":
            numbers = re.findall(r"-?\d+(?:\.\d+)?", coordinates)
            if len(numbers) >= 2:
                lon, lat = float(numbers[0]), float(numbers[1])
                if -180 <= lon <= 180 and -90 <= lat <= 90:
                    parsed["longitude"], parsed["latitude"] = lon, lat
        results.append(parsed)
    return results

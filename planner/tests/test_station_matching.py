from django.test import SimpleTestCase
from planner.services.station_matcher import match_osm_pois_to_price_records

class StationMatchingTests(SimpleTestCase):
    def setUp(self):
        self.price_records = [
            {"opis_id": "101", "source_row": 2, "name": "PILOT TRAVEL CENTER #1243",
             "city": "Gila Bend", "state": "AZ", "address": "I-8 EXIT 119", "retail_price": 3.899},
            {"opis_id": "102", "source_row": 3, "name": "KWIK TRIP #796",
             "city": "Tomah", "state": "WI", "address": "I-94 EXIT 143", "retail_price": 3.2873},
            {"opis_id": "103", "source_row": 4, "name": "PILOT TRAVEL CENTER #999",
             "city": "Phoenix", "state": "AZ", "address": "I-10", "retail_price": 3.799},
        ]

    def test_matches_name_and_city_state_to_csv_price(self):
        pois = [{
            "osm_type": "node", "osm_id": 555, "latitude": 32.95, "longitude": -112.72,
            "tags": {"amenity": "fuel", "name": "Pilot Travel Center #1243",
                     "addr:city": "Gila Bend", "addr:state": "AZ"},
        }]
        matched, stats = match_osm_pois_to_price_records(pois, self.price_records)
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["source_row"], 2)
        self.assertEqual(float(matched[0]["retail_price"]), 3.899)
        self.assertEqual(stats["price_matched_stations"], 1)

    def test_rejects_ambiguous_generic_brand_without_locality(self):
        pois = [{
            "osm_type": "node", "osm_id": 556, "latitude": 32.0, "longitude": -112.0,
            "tags": {"amenity": "fuel", "name": "Pilot"},
        }]
        matched, stats = match_osm_pois_to_price_records(pois, self.price_records)
        self.assertEqual(matched, [])
        self.assertEqual(stats["unmatched_or_ambiguous_pois"], 1)

    def test_rejects_unknown_city_state_pair(self):
        pois = [{
            "osm_type": "node", "osm_id": 557, "latitude": 41.0, "longitude": -90.0,
            "tags": {"amenity": "fuel", "name": "Kwik Trip #796",
                     "addr:city": "Davenport", "addr:state": "IA"},
        }]
        matched, _ = match_osm_pois_to_price_records(pois, self.price_records)
        self.assertEqual(matched, [])

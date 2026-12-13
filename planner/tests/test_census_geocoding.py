import csv
import io
from unittest.mock import patch, Mock
from django.test import SimpleTestCase
from planner.services.census_geocoding import build_census_batch_csv, submit_census_batch

class CensusBatchTests(SimpleTestCase):
    def test_builds_expected_census_input_rows(self):
        payload = build_census_batch_csv([{"source_row": 12, "address": "100 Main St", "city": "Austin", "state": "TX"}])
        self.assertEqual(next(csv.reader(io.StringIO(payload))), ["12", "100 Main St", "Austin", "TX", ""])
    @patch("planner.services.census_geocoding.requests.post")
    def test_parses_census_match_and_no_match(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.text = ('12,"100 Main St, Austin, TX",Match,Exact,"100 MAIN ST, AUSTIN, TX","-97.7431,30.2672"\n'
            '13,"I-10 EXIT 1, Houston, TX",No_Match,,,,\n')
        post.return_value = response
        result = submit_census_batch([{"source_row": 12, "address": "100 Main St", "city": "Austin", "state": "TX"}])
        self.assertEqual(result[0]["latitude"], 30.2672)
        self.assertEqual(result[0]["longitude"], -97.7431)

from unittest.mock import Mock, patch
import requests
from django.core.cache import cache
from django.test import SimpleTestCase
from planner.services.geocoding import geocode_us_place, GeocodingError


def photon_response(features):
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"features": features}
    return response


def city_feature(name, state, lon, lat, osm_key="place"):
    return {
        "properties": {
            "name": name, "state": state, "country": "United States",
            "countrycode": "US", "osm_key": osm_key, "osm_value": "city",
        },
        "geometry": {"coordinates": [lon, lat]},
    }


class GeocodingFallbackTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @patch("planner.services.geocoding.requests.get")
    def test_photon_structured_city_search_returns_exact_city(self, get):
        get.return_value = photon_response([city_feature("New York", "New York", -74.0060, 40.7128)])
        result = geocode_us_place("New York, NY")
        self.assertEqual(result["provider"], "Photon city search")
        self.assertAlmostEqual(result["latitude"], 40.7128)
        self.assertAlmostEqual(result["longitude"], -74.0060)
        self.assertEqual(get.call_count, 1)

    @patch("planner.services.geocoding.requests.get")
    def test_photon_uses_city_layer_search_when_structured_result_is_not_a_city(self, get):
        get.side_effect = [
            photon_response([]),
            photon_response([city_feature("Miami", "Florida", -80.1918, 25.7617, "boundary")]),
        ]
        result = geocode_us_place("Miami, FL")
        self.assertEqual(result["provider"], "Photon city search")
        self.assertAlmostEqual(result["latitude"], 25.7617)
        self.assertAlmostEqual(result["longitude"], -80.1918)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[1].kwargs["params"]["layer"], "city")

    @patch("planner.services.geocoding.requests.get")
    def test_photon_rejects_wrong_state_even_when_city_name_matches(self, get):
        get.return_value = photon_response([city_feature("Miami", "Ohio", -84.0, 39.7)])
        with patch("planner.services.geocoding._nominatim_lookup", return_value=None):
            with self.assertRaises(GeocodingError):
                geocode_us_place("Miami, FL")

    @patch("planner.services.geocoding._nominatim_lookup")
    @patch("planner.services.geocoding.requests.get")
    def test_falls_back_to_nominatim_when_both_photon_searches_return_no_city(self, get, nominatim):
        get.side_effect = [photon_response([]), photon_response([])]
        nominatim.return_value = {
            "latitude": 25.7617, "longitude": -80.1918,
            "label": "Miami, Florida, USA",
            "provider": "Nominatim structured city search",
        }
        result = geocode_us_place("Miami, FL")
        self.assertEqual(result["provider"], "Nominatim structured city search")
        nominatim.assert_called_once_with("Miami", "Florida")

    @patch("planner.services.geocoding._nominatim_lookup")
    @patch("planner.services.geocoding.requests.get")
    def test_reports_nominatim_http_status_when_fallback_fails(self, get, nominatim):
        get.side_effect = [photon_response([]), photon_response([])]
        nominatim.side_effect = requests.HTTPError("rate limited", response=Mock(status_code=429))
        with self.assertRaises(GeocodingError) as caught:
            geocode_us_place("Miami, FL")
        self.assertIn("Nominatim: HTTP 429", str(caught.exception))

    def test_rejects_unstructured_query_without_a_state(self):
        with self.assertRaises(GeocodingError):
            geocode_us_place("New York")

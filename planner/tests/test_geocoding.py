from unittest.mock import Mock, patch
from django.core.cache import cache
from django.test import SimpleTestCase
from planner.services.geocoding import geocode_us_place, GeocodingError


class GeocodingFallbackTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @patch("planner.services.geocoding.requests.get")
    def test_photon_uses_exact_structured_city_not_an_address_poi(self, get):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "features": [
                {
                    "properties": {
                        "name": "CAF USA, Incorporated",
                        "city": "Horseheads",
                        "state": "New York",
                        "country": "United States",
                        "countrycode": "US",
                        "osm_key": "office",
                        "osm_value": "company",
                    },
                    "geometry": {"coordinates": [-76.823092, 42.133561]},
                },
                {
                    "properties": {
                        "name": "New York",
                        "state": "New York",
                        "country": "United States",
                        "countrycode": "US",
                        "osm_key": "place",
                        "osm_value": "city",
                    },
                    "geometry": {"coordinates": [-74.0060, 40.7128]},
                },
            ]
        }
        get.return_value = response
        result = geocode_us_place("New York, NY")
        self.assertEqual(result["provider"], "Photon structured city search")
        self.assertAlmostEqual(result["latitude"], 40.7128)
        self.assertAlmostEqual(result["longitude"], -74.0060)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.kwargs["params"]["city"], "New York")
        self.assertEqual(get.call_args.kwargs["params"]["state"], "New York")

    @patch("planner.services.geocoding._nominatim_lookup")
    @patch("planner.services.geocoding._photon_lookup")
    def test_falls_back_to_structured_nominatim_when_photon_is_unavailable(self, photon, nominatim):
        photon.side_effect = __import__("requests").RequestException("Photon offline")
        nominatim.return_value = {
            "latitude": 25.7617,
            "longitude": -80.1918,
            "label": "Miami, Florida, USA",
            "provider": "Nominatim structured city search",
        }
        result = geocode_us_place("Miami, FL")
        self.assertEqual(result["provider"], "Nominatim structured city search")
        self.assertAlmostEqual(result["latitude"], 25.7617)
        nominatim.assert_called_once_with("Miami", "Florida")

    def test_rejects_unstructured_query_without_a_state(self):
        with self.assertRaises(GeocodingError):
            geocode_us_place("New York")

    @patch("planner.services.geocoding._nominatim_lookup")
    @patch("planner.services.geocoding._photon_lookup")
    def test_rejects_when_no_exact_city_match_exists(self, photon, nominatim):
        photon.return_value = None
        nominatim.return_value = None
        with self.assertRaises(GeocodingError):
            geocode_us_place("New York, NY")

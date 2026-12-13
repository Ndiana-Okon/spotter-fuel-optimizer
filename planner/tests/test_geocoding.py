from unittest.mock import Mock, patch
from django.core.cache import cache
from django.test import SimpleTestCase
from planner.services.geocoding import geocode_us_place


class GeocodingFallbackTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @patch("planner.services.geocoding.requests.get")
    def test_photon_resolves_us_place(self, get):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "features": [{
                "properties": {
                    "name": "New York",
                    "state": "New York",
                    "country": "United States",
                    "countrycode": "US",
                },
                "geometry": {"coordinates": [-74.006, 40.7128]},
            }]
        }
        get.return_value = response
        result = geocode_us_place("New York, NY")
        self.assertEqual(result["provider"], "Photon")
        self.assertAlmostEqual(result["latitude"], 40.7128)
        self.assertAlmostEqual(result["longitude"], -74.006)
        self.assertEqual(get.call_count, 1)

    @patch("planner.services.geocoding._nominatim_lookup")
    @patch("planner.services.geocoding._photon_lookup")
    def test_falls_back_to_nominatim_when_photon_is_unavailable(self, photon, nominatim):
        photon.side_effect = __import__("requests").RequestException("Photon offline")
        nominatim.return_value = {
            "latitude": 25.7617,
            "longitude": -80.1918,
            "label": "Miami, Florida, USA",
            "provider": "Nominatim",
        }
        result = geocode_us_place("Miami, FL")
        self.assertEqual(result["provider"], "Nominatim")
        self.assertAlmostEqual(result["latitude"], 25.7617)
        nominatim.assert_called_once()

    @patch("planner.services.geocoding._nominatim_lookup")
    @patch("planner.services.geocoding._photon_lookup")
    def test_rejects_non_us_photon_features(self, photon, nominatim):
        photon.return_value = None
        nominatim.return_value = None
        from planner.services.geocoding import GeocodingError
        with self.assertRaises(GeocodingError):
            geocode_us_place("New York, NY")

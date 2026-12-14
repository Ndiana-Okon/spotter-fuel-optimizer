from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from planner.services.overpass import _corridor_polygon, get_route_fuel_pois, OverpassError


class OverpassPolygonTests(SimpleTestCase):
    def test_builds_lat_lon_polygon_for_route_corridor(self):
        geometry = {"type": "LineString", "coordinates": [[-97.0, 32.0], [-96.0, 32.5]]}
        polygon = _corridor_polygon(geometry, 15)
        numbers = polygon.split()
        self.assertGreaterEqual(len(numbers), 10)
        pairs = [(float(numbers[i]), float(numbers[i + 1])) for i in range(0, len(numbers), 2)]
        self.assertTrue(all(20 <= lat <= 55 for lat, _ in pairs))
        self.assertTrue(all(-130 <= lon <= -60 for _, lon in pairs))


class OverpassFailoverTests(SimpleTestCase):
    geometry = {"type": "LineString", "coordinates": [[-97.0, 32.0], [-96.0, 32.5]]}

    @patch("planner.services.overpass.cache.set")
    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_uses_north_america_instance_first(self, post, cache_get, cache_set):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"elements": [{
            "type": "node", "id": 10, "lat": 32.1, "lon": -96.9,
            "tags": {"amenity": "fuel", "name": "Example Fuel"},
        }]}
        post.return_value = response
        with patch("planner.services.overpass.settings.OVERPASS_URLS", [
            "https://ovp.dresel.systems/api-na/interpreter",
            "https://overpass.private.coffee/api/interpreter",
        ], create=True):
            pois = get_route_fuel_pois(self.geometry, 15)
        self.assertEqual(post.call_count, 1)
        self.assertEqual(post.call_args.args[0], "https://ovp.dresel.systems/api-na/interpreter")
        self.assertEqual(len(pois), 1)
        self.assertEqual(pois[0]["osm_id"], 10)
        cache_set.assert_called_once()

    @patch("planner.services.overpass.cache.set")
    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_tries_global_fallback_when_regional_endpoint_returns_empty(self, post, cache_get, cache_set):
        empty = Mock()
        empty.raise_for_status.return_value = None
        empty.json.return_value = {"elements": []}
        populated = Mock()
        populated.raise_for_status.return_value = None
        populated.json.return_value = {"elements": [{
            "type": "node", "id": 12, "lat": 32.1, "lon": -96.9,
            "tags": {"amenity": "fuel", "name": "Fallback Fuel"},
        }]}
        post.side_effect = [empty, populated]
        endpoints = [
            "https://ovp.dresel.systems/api-na/interpreter",
            "https://overpass.private.coffee/api/interpreter",
        ]
        with patch("planner.services.overpass.settings.OVERPASS_URLS", endpoints, create=True):
            pois = get_route_fuel_pois(self.geometry, 15)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args_list[1].args[0], endpoints[1])
        self.assertEqual(pois[0]["osm_id"], 12)
        cache_set.assert_called_once()

    @patch("planner.services.overpass.cache.set")
    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_falls_back_after_primary_http_error(self, post, cache_get, cache_set):
        import requests
        failing = Mock()
        failing.raise_for_status.side_effect = requests.HTTPError(
            "502 Bad Gateway", response=Mock(status_code=502)
        )
        succeeding = Mock()
        succeeding.raise_for_status.return_value = None
        succeeding.json.return_value = {"elements": [{
            "type": "node", "id": 11, "lat": 32.2, "lon": -96.8,
            "tags": {"amenity": "fuel", "name": "Fallback Fuel"},
        }]}
        post.side_effect = [failing, succeeding]
        endpoints = [
            "https://ovp.dresel.systems/api-na/interpreter",
            "https://overpass.private.coffee/api/interpreter",
        ]
        with patch("planner.services.overpass.settings.OVERPASS_URLS", endpoints, create=True):
            pois = get_route_fuel_pois(self.geometry, 15)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(pois[0]["osm_id"], 11)
        cache_set.assert_called_once()

    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_raises_clear_error_after_all_providers_return_empty(self, post, cache_get):
        import requests
        response_a = Mock()
        response_a.raise_for_status.return_value = None
        response_a.json.return_value = {"elements": []}
        response_b = Mock()
        response_b.raise_for_status.return_value = None
        response_b.json.return_value = {"elements": []}
        post.side_effect = [response_a, response_b]
        endpoints = ["https://first.example/interpreter", "https://second.example/interpreter"]
        with patch("planner.services.overpass.settings.OVERPASS_URLS", endpoints, create=True):
            with self.assertRaises(OverpassError) as caught:
                get_route_fuel_pois(self.geometry, 15)
        self.assertIn("zero elements", str(caught.exception))
        self.assertEqual(post.call_count, 2)

    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_raises_clear_error_after_all_endpoints_fail(self, post, cache_get):
        import requests
        post.side_effect = requests.Timeout("service timeout")
        endpoints = ["https://first.example/interpreter", "https://second.example/interpreter"]
        with patch("planner.services.overpass.settings.OVERPASS_URLS", endpoints, create=True):
            with self.assertRaises(OverpassError) as caught:
                get_route_fuel_pois(self.geometry, 15)
        self.assertIn("No fuel-station features", str(caught.exception))
        self.assertEqual(post.call_count, 2)


    @patch("planner.services.overpass.cache.set")
    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_uses_vk_global_instance_after_rate_limit_and_non_json_response(self, post, cache_get, cache_set):
        import requests
        rate_limited = Mock()
        rate_limited.status_code = 429
        rate_limited.headers = {"Retry-After": "30"}
        rate_limited.raise_for_status.side_effect = requests.HTTPError(
            "429 Too Many Requests", response=rate_limited
        )

        invalid_json = Mock()
        invalid_json.status_code = 200
        invalid_json.headers = {"Content-Type": "text/html"}
        invalid_json.raise_for_status.return_value = None
        invalid_json.json.side_effect = ValueError("not JSON")

        global_success = Mock()
        global_success.status_code = 200
        global_success.headers = {"Content-Type": "application/json"}
        global_success.raise_for_status.return_value = None
        global_success.json.return_value = {"elements": [{
            "type": "node", "id": 99, "lat": 40.7, "lon": -74.0,
            "tags": {"amenity": "fuel", "name": "Global Fallback Fuel"},
        }]}
        post.side_effect = [rate_limited, invalid_json, global_success]

        endpoints = [
            "https://ovp.dresel.systems/api-na/interpreter",
            "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        ]
        with patch("planner.services.overpass.settings.OVERPASS_URLS", endpoints, create=True):
            pois = get_route_fuel_pois(self.geometry, 15)

        self.assertEqual(post.call_count, 3)
        self.assertEqual(post.call_args_list[2].args[0], endpoints[2])
        self.assertEqual(pois[0]["osm_id"], 99)
        cache_set.assert_called_once()

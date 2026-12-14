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
        response.json.return_value = {
            "elements": [{
                "type": "node", "id": 10, "lat": 32.1, "lon": -96.9,
                "tags": {"amenity": "fuel", "name": "Example Fuel"},
            }]
        }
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
    def test_falls_back_sequentially_after_primary_http_error(self, post, cache_get, cache_set):
        failing = Mock()
        failing.raise_for_status.side_effect = __import__("requests").HTTPError(
            "502 Bad Gateway", response=Mock(status_code=502)
        )
        succeeding = Mock()
        succeeding.raise_for_status.return_value = None
        succeeding.json.return_value = {
            "elements": [{
                "type": "node", "id": 11, "lat": 32.2, "lon": -96.8,
                "tags": {"amenity": "fuel", "name": "Fallback Fuel"},
            }]
        }
        post.side_effect = [failing, succeeding]
        with patch("planner.services.overpass.settings.OVERPASS_URLS", [
            "https://ovp.dresel.systems/api-na/interpreter",
            "https://overpass.private.coffee/api/interpreter",
        ], create=True):
            pois = get_route_fuel_pois(self.geometry, 15)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args_list[1].args[0],
                         "https://overpass.private.coffee/api/interpreter")
        self.assertEqual(pois[0]["osm_id"], 11)
        cache_set.assert_called_once()

    @patch("planner.services.overpass.cache.get", return_value=None)
    @patch("planner.services.overpass.requests.post")
    def test_raises_clear_error_only_after_all_endpoints_fail(self, post, cache_get):
        post.side_effect = __import__("requests").Timeout("service timeout")
        with patch("planner.services.overpass.settings.OVERPASS_URLS", [
            "https://first.example/interpreter",
            "https://second.example/interpreter",
        ], create=True):
            with self.assertRaises(OverpassError) as caught:
                get_route_fuel_pois(self.geometry, 15)
        self.assertIn("All configured", str(caught.exception))
        self.assertEqual(post.call_count, 2)

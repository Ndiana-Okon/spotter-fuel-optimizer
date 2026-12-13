from django.test import SimpleTestCase
from planner.services.overpass import _corridor_polygon

class OverpassPolygonTests(SimpleTestCase):
    def test_builds_lat_lon_polygon_for_route_corridor(self):
        geometry = {"type": "LineString", "coordinates": [[-97.0, 32.0], [-96.0, 32.5]]}
        polygon = _corridor_polygon(geometry, 15)
        numbers = polygon.split()
        self.assertGreaterEqual(len(numbers), 10)
        # The first value of each pair must be a latitude in the USA range,
        # the second a longitude in the USA range.
        pairs = [(float(numbers[i]), float(numbers[i + 1])) for i in range(0, len(numbers), 2)]
        self.assertTrue(all(20 <= lat <= 55 for lat, _ in pairs))
        self.assertTrue(all(-130 <= lon <= -60 for _, lon in pairs))

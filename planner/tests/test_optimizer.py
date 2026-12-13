from django.test import SimpleTestCase
from planner.services.optimizer import optimize_fuel_stops, station_positions

class FuelOptimizerTests(SimpleTestCase):
    def station(self, mile, price, row):
        return {"opis_id": str(row), "source_row": row, "name": f"Station {row}",
            "city": "Test City", "state": "TX", "retail_price": price, "route_mile": mile,
            "latitude": 32.0, "longitude": -96.0}
    def test_trip_within_range_requires_no_purchase(self):
        result = optimize_fuel_stops(400, [], 500, 10)
        self.assertEqual(result["fuel_stops"], [])
        self.assertEqual(result["fuel_cost_usd"], 0.0)
        self.assertEqual(result["total_fuel_required_gallons"], 40.0)
    def test_selects_cheapest_reachable_first_station(self):
        stations = [self.station(100, 4.10, 1), self.station(300, 3.20, 2)]
        result = optimize_fuel_stops(700, stations, 500, 10)
        self.assertEqual(result["fuel_stops"][0]["source_row"], 2)
    def test_uses_next_cheaper_station_when_reachable(self):
        stations = [self.station(300, 4.00, 1), self.station(450, 3.00, 2), self.station(700, 2.00, 3), self.station(950, 3.00, 4)]
        result = optimize_fuel_stops(1200, stations, 500, 10)
        self.assertEqual([stop["source_row"] for stop in result["fuel_stops"]], [2, 3])
        self.assertEqual(result["fuel_cost_usd"], 160.0)
    def test_raises_when_no_station_is_reachable_from_origin(self):
        with self.assertRaisesMessage(ValueError, "No listed fuel station is reachable"):
            optimize_fuel_stops(900, [self.station(510, 3.0, 1)], 500, 10)
    def test_raises_when_route_has_unreachable_station_gap(self):
        with self.assertRaisesMessage(ValueError, "No listed fuel station is reachable after"):
            optimize_fuel_stops(1100, [self.station(200, 3.0, 1)], 500, 10)
    def test_route_projection_filters_station_corridor(self):
        geometry = {"coordinates": [[-96.0, 32.0], [-95.0, 32.0]]}
        stations = [{"opis_id": "1", "name": "On route", "latitude": 32.0, "longitude": -95.5, "retail_price": 3.0},
            {"opis_id": "2", "name": "Far away", "latitude": 34.0, "longitude": -95.5, "retail_price": 2.0}]
        result = station_positions(geometry, stations, 15, 70)
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0]["route_mile"], 35, delta=2)

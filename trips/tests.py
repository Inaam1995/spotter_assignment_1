"""Run with: docker compose run --rm web python manage.py test"""
from unittest.mock import patch

from django.test import SimpleTestCase

from .fuel import plan_stops
from .routing import TripError, get_json


def station(mile, price):
    return {"mile": mile, "price_per_gallon": price}


class PlanStopsTest(SimpleTestCase):
    def test_picks_the_cheaper_station(self):
        plan = plan_stops([station(400, 4.00), station(450, 3.00)], trip_miles=900)
        self.assertEqual([stop["mile"] for stop in plan], [0, 450])
        self.assertEqual([stop["gallons"] for stop in plan], [45, 45])
        self.assertEqual(plan[1]["cost"], 135)  # 45 gallons at $3

    def test_skips_a_stop_that_saves_less_than_5_dollars(self):
        plan = plan_stops([station(100, 3.40)], trip_miles=300)
        self.assertEqual([stop["mile"] for stop in plan], [0])

    def test_fails_when_stations_are_too_far_apart(self):
        with self.assertRaises(TripError):
            plan_stops([station(100, 3.00)], trip_miles=900)


class LimitTest(SimpleTestCase):
    @patch("trips.routing.http.get")
    @patch("trips.routing.sleep")
    def test_waits_a_second_between_two_requests(self, sleep, get):
        get_json("https://nominatim.openstreetmap.org/search", {})
        get_json("https://nominatim.openstreetmap.org/search", {})
        self.assertAlmostEqual(sleep.call_args.args[0], 1, places=1)


class ApiTest(SimpleTestCase):
    @patch("trips.routing.get_json")
    def test_plans_a_trip_with_one_outside_call(self, get_json):
        # Instead of a real route, we use a straight line from New York to Los Angeles.
        line = [[-74 - 44 * i / 1000, 40.7 - 6.6 * i / 1000] for i in range(1001)]
        get_json.return_value = {"code": "Ok", "routes": [{"geometry": {"coordinates": line}}]}

        params = {"start": "New York, NY", "finish": "Los Angeles, CA"}
        trip = self.client.get("/api/route/", params).json()
        self.client.get("/api/route/", params)  # the same trip again comes from memory
        self.assertEqual(get_json.call_count, 1)

        costs = [trip["starting_fuel"]["cost"]] + [stop["cost"] for stop in trip["fuel_stops"]]
        self.assertGreater(len(costs), 5)
        self.assertAlmostEqual(sum(costs), trip["total_fuel_cost"])

    def test_finish_is_missing(self):
        response = self.client.get("/api/route/", {"start": "New York, NY"})
        self.assertEqual(response.status_code, 400)

    @patch("trips.routing.get_json", return_value=[])
    def test_unknown_place(self, get_json):
        response = self.client.get("/api/route/", {"start": "Nowhere", "finish": "Dallas, TX"})
        self.assertEqual(response.status_code, 400)

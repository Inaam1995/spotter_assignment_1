"""Finds the stations on the way, and chooses the cheapest ones to stop at."""
from bisect import bisect
from math import inf

from .data import AVERAGE_PRICE, STATIONS
from .routing import TripError, miles_between

MAX_RANGE = 500  # miles on a full tank
MILES_PER_GALLON = 10
MAX_DISTANCE = 10  # miles between a station and the route. Stations further away are not on our way.
MIN_SAVING = 5  # dollars. We only make an extra stop if it saves at least this much.

LATITUDES = [station["lat"] for station in STATIONS]


def stations_on_route(route):
    """Returns the stations near the route in driving order. Each one has the mile where we pass it."""
    margin = MAX_DISTANCE / 69  # the same distance in degrees, because one degree north or south is about 69 miles
    closest = {}  # for each station: its shortest distance to the route so far
    found = {}
    for lat, lon, mile in route:
        # STATIONS is sorted from south to north, so we can skip all stations that are too far south or north.
        first = bisect(LATITUDES, lat - margin)
        last = bisect(LATITUDES, lat + margin)
        for station in STATIONS[first:last]:
            distance = miles_between(lat, lon, station["lat"], station["lon"])
            if distance < closest.get(station["id"], MAX_DISTANCE):
                closest[station["id"]] = distance
                found[station["id"]] = {**station, "mile": round(mile, 1)}
    return sorted(found.values(), key=lambda station: station["mile"])


def plan_stops(stations, trip_miles):
    """Returns the cheapest places to buy fuel, and how much to buy at each. The first place is the start.

    We begin at the finish and go back to the start, one stop at a time. From each stop, we try every next stop that
    we can reach with one tank. We already know the lowest cost from there to the finish, so we can pick the best one.
    """
    start = {"mile": 0, "price_per_gallon": AVERAGE_PRICE}  # we don't know the price here, so we use the average
    finish = {"mile": trip_miles}
    stops = [start, *stations, finish]

    best = [(inf, [])] * len(stops)  # for each stop: the lowest cost from there to the finish, and what to buy
    best[-1] = (0, [])  # at the finish, we don't need to buy anything
    for i in reversed(range(len(stops) - 1)):
        for j in range(i + 1, len(stops)):
            miles = stops[j]["mile"] - stops[i]["mile"]
            if miles > MAX_RANGE:
                break  # too far for one tank, and so are all the stops after it
            gallons = miles / MILES_PER_GALLON
            cost = gallons * stops[i]["price_per_gallon"]
            cost_from_there, purchases = best[j]
            # We count every stop as $5 more expensive than it is. So we never choose a stop that saves less than that.
            total = cost + MIN_SAVING + cost_from_there
            if total < best[i][0]:
                purchase = {**stops[i], "gallons": round(gallons, 2), "cost": round(cost, 2)}
                best[i] = (total, [purchase, *purchases])

    total, purchases = best[0]
    if total == inf:
        raise TripError(f"This route has more than {MAX_RANGE} miles without a station in the price file.", status=422)
    return purchases

"""Finds the start and the finish, and gets the driving route from OSRM, a free routing service."""
from math import cos, hypot, radians
from threading import Lock
from time import monotonic, sleep
from urllib.parse import urlsplit

import requests
from django.conf import settings

from .data import PLACES, place_key

MAX_POINTS = 2000  # a long route has 35,000 points, which is more than we need

http = requests.Session()  # keeps the connection open, so the next call is faster
http.headers["User-Agent"] = "fuel-route-api"  # Nominatim wants to know which app is calling

# These public servers allow one request a second. For each one, we keep the time of the next allowed request.
next_turn = {"router.project-osrm.org": 0, "nominatim.openstreetmap.org": 0}
next_turn_lock = Lock()


class TripError(Exception):
    """We raise this when we can't plan a trip. The API returns the message with this HTTP status."""

    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def wait_for_turn(url):
    """Waits until the server allows our next request. Servers that are not in next_turn have no limit."""
    server = urlsplit(url).hostname
    if server in next_turn:
        with next_turn_lock:  # so two requests never take the same turn
            now = monotonic()
            turn = max(now, next_turn[server])
            next_turn[server] = turn + 1
        sleep(turn - now)


def get_json(url, params):
    wait_for_turn(url)
    try:
        response = http.get(url, params=params, timeout=10)
        if response.status_code != 400:  # 400 means OSRM found no route. get_route handles that.
            response.raise_for_status()
        return response.json()
    except requests.RequestException:
        raise TripError("The map service is not answering. Please try again in a minute.", status=502)


def find_place(text):
    """Returns the (lat, lon) of a place. "City, ST" is in our own list. For anything else we ask Nominatim."""
    city, _, state = text.rpartition(",")
    place = place_key(city, state)
    if place in PLACES:
        return PLACES[place]

    url = f"{settings.NOMINATIM_URL}/search"
    found = get_json(url, {"q": text, "format": "jsonv2", "addressdetails": 1, "limit": 1})
    # Nominatim can search in the USA only, but then it finds "Toronto, Canada" in North Dakota.
    # So we search everywhere, and check the country here.
    if not found or found[0]["address"].get("country_code") != "us":
        raise TripError(f"'{text}' was not found in the USA. Try it as 'City, ST', like 'Dallas, TX'.", status=400)
    return float(found[0]["lat"]), float(found[0]["lon"])


def miles_between(lat1, lon1, lat2, lon2):
    """Returns the distance between two points that are close to each other.

    One degree of latitude is 69.1 miles. One degree of longitude gets shorter to the north, so we multiply it by cos().
    """
    return 69.1 * hypot(lat2 - lat1, (lon2 - lon1) * cos(radians(lat1)))


def get_route(start, finish):
    """Returns the driving route as a list of (lat, lon, miles from the start)."""
    lat1, lon1 = start
    lat2, lon2 = finish
    url = f"{settings.OSRM_URL}/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
    answer = get_json(url, {"overview": "full", "geometries": "geojson"})
    if answer["code"] != "Ok":
        raise TripError("There is no road between these two places.", status=422)

    route = []
    miles = 0
    for lon, lat in answer["routes"][0]["geometry"]["coordinates"]:
        if route:
            miles += miles_between(route[-1][0], route[-1][1], lat, lon)
        route.append((lat, lon, miles))

    step = len(route) // MAX_POINTS + 1
    return route[::step] + [route[-1]]  # the last point is the finish, so we always add it

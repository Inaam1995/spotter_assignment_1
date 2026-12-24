"""The JSON API and the map page."""
from functools import lru_cache
from urllib.parse import urlencode

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .fuel import MILES_PER_GALLON, plan_stops, stations_on_route
from .routing import TripError, find_place, get_route


@lru_cache(maxsize=200)  # remembers the last 200 trips, so the same trip again needs no outside call
def plan_trip(start, finish):
    route = get_route(find_place(start), find_place(finish))
    trip_miles = round(route[-1][2], 1)
    starting_fuel, *fuel_stops = plan_stops(stations_on_route(route), trip_miles)
    return {
        "start": start,
        "finish": finish,
        "distance_miles": trip_miles,
        "total_gallons": round(trip_miles / MILES_PER_GALLON, 2),
        "total_fuel_cost": round(starting_fuel["cost"] + sum(stop["cost"] for stop in fuel_stops), 2),
        "starting_fuel": starting_fuel,
        "fuel_stops": fuel_stops,
        "route": {"type": "LineString", "coordinates": [(lon, lat) for lat, lon, _ in route]},
    }


def requested_trip(request):
    start = request.GET.get("start", "").strip()
    finish = request.GET.get("finish", "").strip()
    if not start or not finish:
        raise TripError("Add a start and a finish, like ?start=New York, NY&finish=Los Angeles, CA", status=400)
    return plan_trip(start, finish)


def json_answer(data, status=200):
    # This header allows websites, such as hoppscotch.io, to call the API from the browser.
    return JsonResponse(data, status=status, headers={"Access-Control-Allow-Origin": "*"})


@require_GET
def route_api(request):
    try:
        trip = requested_trip(request)
    except TripError as error:
        return json_answer({"error": str(error)}, error.status)
    query = urlencode({"start": trip["start"], "finish": trip["finish"]})
    return json_answer({"map_url": request.build_absolute_uri(f"{reverse('map')}?{query}"), **trip})


@require_GET
def route_map(request):
    try:
        trip = requested_trip(request)
    except TripError as error:
        return HttpResponse(str(error), status=error.status, content_type="text/plain")
    return render(request, "map.html", {"trip": trip})

# Fuel route API

Give it a start and a finish in the USA. It returns the driving route, the cheapest places to buy fuel on the way, the total fuel cost, and a link to a map.

- **Built with:** Django 6.1
- **Outside calls:** 1 for a normal trip, never more than 3
- **Speed:** 0.2 to 1.6 seconds for a normal trip, about 0.01 seconds for a repeated one
- **Keys or sign-ups:** none

## Run it

You need Docker.

```
docker compose up --build
```

Then open this in a browser:

```
http://localhost:8000/api/route/?start=New York, NY&finish=Los Angeles, CA
```

| For | Use |
|---|---|
| Development (restarts when you save) | `docker compose up --build --watch` |
| Deployment (runs in the background) | `docker compose up --build -d` |
| Tests | `docker compose run --rm web python manage.py test` |
| Settings (all optional) | Copy `.env.example` to `.env` and edit it |
| Example requests | Import `postman_collection.json` into Postman or Hoppscotch |

In Hoppscotch, Chrome may ask to access your local network. Click **Allow**, because the API runs on your computer.

## Use it

`GET /api/route/?start=Chicago, IL&finish=Dallas, TX`

```json
{
  "map_url": "http://localhost:8000/map/?start=Chicago%2C+IL&finish=Dallas%2C+TX",
  "start": "Chicago, IL",
  "finish": "Dallas, TX",
  "distance_miles": 967.2,
  "total_gallons": 96.72,
  "total_fuel_cost": 286.85,
  "starting_fuel": {"mile": 0, "price_per_gallon": 3.413, "gallons": 1.88, "cost": 6.42},
  "fuel_stops": [
    {
      "id": "72577", "name": "QUIKTRIP #7205",
      "address": "I-80, EXIT 161", "city": "Lansing", "state": "IL",
      "lat": 41.566, "lon": -87.5446,
      "price_per_gallon": 3.079, "mile": 18.8, "gallons": 29.93, "cost": 92.15
    }
  ],
  "route": {"type": "LineString", "coordinates": [[-87.675896, 41.854212]]}
}
```

The real answer has three fuel stops and the whole route. Open `map_url` to see them on a map.

If the API can't plan a trip, it returns `{"error": "..."}` with one of these:

| Status | Reason |
|---|---|
| 400 | The start or the finish is missing, unknown, or not in the USA |
| 422 | There is no road, or there are more than 500 miles without a station |
| 502 | The map service is not answering |

## How it works

1. **Find both places** ([routing.py](trips/routing.py)). "City, ST" comes from a file in this repo. Anything else, such as a street address, is one call to Nominatim.
2. **Get the route** ([routing.py](trips/routing.py)). This is one call to OSRM.
3. **Find the stations** within 10 miles of the route ([fuel.py](trips/fuel.py)).
4. **Choose the stops** ([fuel.py](trips/fuel.py)). We go from the finish back to the start. For each station, we find the cheapest way to the finish.

OSRM and Nominatim each get at most 1 request a second, so a new trip may wait for its turn. The last 200 trips stay in memory, so the same trip again needs no outside call.

## Why these services

They are free and need no sign-up, so you can run this project straight away. Of the routing services below, only OSRM needs no key.

| Routing service | Key | Free requests | Good to know |
|---|---|---|---|
| **[OSRM](https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server) (ours)** | No | 1 a second | Non-commercial use only. No truck routes. Can be down. |
| [Mapbox](https://docs.mapbox.com/accounts/guides/signup/) | Yes | 10,000 a month | Easiest to switch to: same answer format. |
| [TomTom](https://developer.tomtom.com/pricing) | Yes | 20,000 a month | Has truck routes. |
| [openrouteservice](https://account.heigit.org/info/plans) | Yes | 2,000 a day | Has truck routes. |
| [Google Routes](https://developers.google.com/maps/documentation/routes/usage-and-billing) | Yes + billing | 10,000 a month | Its routes must be shown on a Google map. |

We checked these limits on 25 December 2026.

- **Addresses:** [Nominatim](https://operations.osmfoundation.org/policies/nominatim/) also allows 1 request a second. It finds landmarks too. The US Census geocoder needs no key either, but it didn't find the Empire State Building.
- **Map:** Leaflet with OpenStreetMap images. Google Maps and Mapbox need a key.

## Assumptions

| Fuel and cost | Assumption |
|---|---|
| Range | 500 miles on a full tank. We keep nothing in reserve. |
| Fuel use | 10 miles per gallon. |
| Best stops | The ones with the lowest fuel cost. We don't look at driving time. |
| Total cost | All the fuel for the trip, from the first mile to the last. |
| Fuel at the start | Just enough to reach the first stop. We don't know its price, so we use the file's average, $3.413. |
| Fuel per stop | Just enough to reach the next stop. On 11 test routes, this cost at most $16 more than the lowest possible cost. |
| Extra stops | Each one must save at least $5. Without this, New York to Los Angeles has 50 stops instead of 7, to save $3. |

| Stations | Assumption |
|---|---|
| Prices | In dollars per gallon. They don't change during the trip. |
| Opening hours | All stations are open and have the fuel we need. |
| Listed twice | We use the lowest price. |
| Position | The centre of its town, because the file has no coordinates. It can be a few miles off. |
| On the way | Within 10 miles of the route. We don't count the extra miles to drive there. |
| Canada | The file has stations there, but we don't use them. |
| California | The file has very few stations there. So some trips fail, such as San Francisco to Seattle. |

| Route | Assumption |
|---|---|
| Places | Both are in the USA, with a road between them. |
| "City, ST" | The centre of that city. |
| Zip codes | Often not enough alone, because other countries use the same numbers. |
| Road | The fastest route by car. We don't check truck limits, or if another route is cheaper. |

## Handoff

If you plan to use this code for real, first read the rules of [OSRM](https://www.fossgis.de/arbeitsgruppen/osm-server/nutzungsbedingungen/) (English is below the German text) and [Nominatim](https://operations.osmfoundation.org/policies/nominatim/). Then:

1. **Keep one process.** The app sends each public server at most 1 request a second, as their rules ask. Every extra process would have its own limit, and together they would break that rule.
2. **Run your own OSRM server** if you have many users or a commercial product, because the public server doesn't allow either. Set `OSRM_URL` to its address. The app doesn't limit requests to your own server.
3. **Use your own app name.** Both services want to know which app is calling. Change `fuel-route-api` in [routing.py](trips/routing.py).
4. **Keep the credits and the "Fix the map" link** on the map page. A public website must also show a contact email.
5. **Be ready to replace Nominatim.** It can ask you to stop at any time. Set `NOMINATIM_URL` to another Nominatim server. If that one has a limit too, add it to `next_turn` in [routing.py](trips/routing.py).
6. **Update the prices.** Replace the price file in `data/` with one that has the same name and columns, and build again.

## Credits

- **Place names:** [GeoNames](https://www.geonames.org), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `data/us-places.txt` is the file `US.txt` from [US.zip](https://download.geonames.org/export/zip/US.zip).
- **Routes:** [OSRM](https://project-osrm.org)
- **Addresses:** [Nominatim](https://nominatim.org)
- **Map:** [Leaflet](https://leafletjs.com), with map data from [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. OSRM and Nominatim use the same data.

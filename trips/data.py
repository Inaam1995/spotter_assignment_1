"""Reads the two data files once, when the app starts. The data never changes, so we don't need a database."""
import csv
from collections import defaultdict
from statistics import fmean

from django.conf import settings

PLACES_FILE = settings.BASE_DIR / "data/us-places.txt"
PRICES_FILE = settings.BASE_DIR / "data/fuel-prices-for-be-assessment.csv"


def place_key(city, state):
    """Makes different spellings of a town the same, like "St. Louis" and "Saint Louis"."""
    city = city.upper().replace("ST. ", "SAINT ")
    letters = [letter for letter in city if letter.isalpha()]
    return "".join(letters), state.strip().upper()


def load_places():
    """Returns the position of every US town, as {(city, state): (lat, lon)}."""
    positions = defaultdict(list)
    with open(PLACES_FILE, encoding="utf-8") as file:
        for line in file:
            columns = line.split("\t")
            city, state, state_code = columns[2:5]
            position = float(columns[9]), float(columns[10])
            positions[place_key(city, state_code)].append(position)  # "Dallas, TX"
            positions[place_key(city, state)].append(position)  # "Dallas, Texas"

    # A big city has many zip codes, each with its own position. We use the average of them.
    places = {}
    for place, found in positions.items():
        lats, lons = zip(*found)
        places[place] = round(fmean(lats), 5), round(fmean(lons), 5)
    return places


def load_stations():
    """Returns every US station once, sorted from south to north."""
    stations = {}
    with open(PRICES_FILE, encoding="utf-8") as file:
        for row in csv.DictReader(file):
            station_id = row["OPIS Truckstop ID"]
            place = place_key(row["City"], row["State"])
            price = round(float(row["Retail Price"]), 3)
            if place not in PLACES:
                continue  # a station in Canada
            if station_id in stations and stations[station_id]["price_per_gallon"] <= price:
                continue  # we already have this station at a lower price
            stations[station_id] = {
                "id": station_id,
                "name": row["Truckstop Name"].strip(),
                "address": row["Address"].strip(),
                "city": row["City"].strip(),
                "state": row["State"].strip(),
                "lat": PLACES[place][0],
                "lon": PLACES[place][1],
                "price_per_gallon": price,
            }
    return sorted(stations.values(), key=lambda station: station["lat"])


PLACES = load_places()
STATIONS = load_stations()
AVERAGE_PRICE = round(fmean(station["price_per_gallon"] for station in STATIONS), 3)

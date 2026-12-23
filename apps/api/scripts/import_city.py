"""Download one city's public places from OpenStreetMap and save them as a file for the app.

Run from apps/api:  uv run python -m scripts.import_city "Lucknow" 26.72 80.78 26.98 81.12
The numbers are the south, west, north and east edges of the area.

Run it by hand, once for each city. It uses a free community server that is not meant to be
called by a live app. The result is OpenStreetMap data under the ODbL licence, so keep the credit.
"""

import json
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx2

from app.places.geometry import distance_m

SERVER = "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "places"
SAME_PLACE_M = 150  # Large places are often drawn twice, such as a building and its grounds.

# OpenStreetMap tags, and the category each one becomes in Cognio AI.
CATEGORIES = {
    "amenity": {
        "hospital": "hospital",
        "clinic": "clinic",
        "pharmacy": "pharmacy",
        "school": "school",
        "college": "college",
        "university": "college",
        "police": "police",
        "fire_station": "fire_station",
        "bank": "bank",
        "restaurant": "restaurant",
        "cafe": "cafe",
        "fuel": "petrol_station",
        "bus_station": "bus_station",
        "post_office": "post_office",
        "library": "library",
        "marketplace": "market",
        "cinema": "cinema",
    },
    "tourism": {
        "hotel": "hotel",
        "attraction": "landmark",
        "museum": "museum",
        "zoo": "landmark",
    },
    "railway": {"station": "train_station", "halt": "train_station"},
    "aeroway": {"aerodrome": "airport"},
    "leisure": {"park": "park"},
    "shop": {"mall": "mall", "supermarket": "supermarket"},
    "place": dict.fromkeys(
        ("suburb", "neighbourhood", "quarter", "town", "village", "locality"), "area"
    ),
}


def query(south: float, west: float, north: float, east: float) -> str:
    parts = [
        f'nwr["{key}"~"^({"|".join(values)})$"]["name"];' for key, values in CATEGORIES.items()
    ]
    parts += ['nwr["historic"]["name"];', 'nwr["amenity"="place_of_worship"]["name"];']
    area = f"[bbox:{south},{west},{north},{east}]"
    return f"[out:json][timeout:90]{area};({''.join(parts)});out center tags;"


def category_of(tags: dict[str, str]) -> str | None:
    if tags.get("station") == "subway":
        return "metro_station"
    if "historic" in tags or tags.get("tourism") == "attraction":
        return "landmark"
    for key, values in CATEGORIES.items():
        if tags.get(key) in values:
            return values[tags[key]]
    return "place_of_worship" if tags.get("amenity") == "place_of_worship" else None


def convert(elements: list[dict]) -> Iterator[dict]:
    kept: dict[tuple[str, str], list[dict]] = {}
    for element in sorted(elements, key=lambda one: (one["type"], one["id"])):
        tags = element["tags"]
        category = category_of(tags)
        point = element.get("center", element)
        if category is None or "lat" not in point:
            continue
        # Prefer an English name, because the app is in English. Keep the others for searching.
        name = " ".join(tags.get("name:en", tags["name"]).split())
        others = {tags.get(key, "") for key in ("name", "alt_name", "short_name", "official_name")}
        place = {
            "id": f"{element['type']}/{element['id']}",
            "name": name[:150],
            "other_names": "; ".join(sorted(others - {"", name}))[:300],
            "category": category,
            "address": tags.get("addr:full", tags.get("addr:street", ""))[:200],
            "lat": round(point["lat"], 6),
            "lon": round(point["lon"], 6),
        }
        same = kept.setdefault((name.casefold(), category), [])
        if all(distance_m(place, one) > SAME_PLACE_M for one in same):
            same.append(place)
            yield place


def save(city: str, elements: list[dict], downloaded: str) -> Path:
    places = sorted(convert(elements), key=lambda one: (one["category"], one["name"]))
    lines = ",\n".join(json.dumps(place, ensure_ascii=False) for place in places)
    path = OUTPUT / f"{city.lower().replace(' ', '-')}.json"
    path.write_text(
        f'{{"city": {json.dumps(city)}, "downloaded": "{downloaded}",\n'
        '"credit": "© OpenStreetMap contributors, ODbL, openstreetmap.org/copyright",\n'
        f'"places": [\n{lines}\n]}}\n',
        encoding="utf-8",
    )
    print(f"Saved {len(places)} places in {path.name}")
    return path


def main() -> None:
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    city, *edges = sys.argv[1:]
    response = httpx2.post(
        SERVER,
        data={"data": query(*map(float, edges))},
        headers={"User-Agent": "CognioAI (one-off import; github.com/Ismail-Qadri/cognio-ai)"},
        timeout=120,
    )
    if response.is_error or not response.text.startswith("{"):
        raise SystemExit("The map server is busy. Wait a few minutes, then try again.")
    save(city, response.json()["elements"], f"{datetime.now(UTC):%Y-%m-%d}")


if __name__ == "__main__":
    main()

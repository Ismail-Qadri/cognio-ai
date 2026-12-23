from typing import Literal

from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError
from app.places.geometry import distance_m
from app.places.models import MapView, NearbyPlace, Place
from app.places.names import best_match
from app.places.roads import RoadRouter
from app.places.store import PlaceStore

MAX_SHOWN = 20
CREDIT = "Map data © OpenStreetMap contributors. It can be incomplete or out of date."
URGENT = {"hospital", "clinic", "pharmacy", "police", "fire_station"}

Category = Literal[
    "hospital",
    "clinic",
    "pharmacy",
    "police",
    "fire_station",
    "school",
    "college",
    "library",
    "bank",
    "post_office",
    "restaurant",
    "cafe",
    "hotel",
    "park",
    "landmark",
    "museum",
    "place_of_worship",
    "cinema",
    "mall",
    "supermarket",
    "market",
    "petrol_station",
    "bus_station",
    "train_station",
    "metro_station",
    "airport",
]


class FindPlacesInput(BaseModel):
    near: str = Field(
        min_length=2, max_length=120, description="An area or landmark, without the city name"
    )
    category: Category
    radius_km: float = Field(default=3, ge=0.1, le=15)


class DistanceInput(BaseModel):
    start: str = Field(min_length=2, max_length=120, description="A place, without the city name")
    end: str = Field(min_length=2, max_length=120, description="A place, without the city name")


def _name(category: str) -> str:
    return category.replace("_", " ")


def _plural(category: str) -> str:
    special = {"police": "police stations", "place_of_worship": "places of worship"}
    name = _name(category)
    return special.get(category) or (f"{name[:-1]}ies" if name.endswith("y") else f"{name}s")


def _length(metres: int) -> str:
    """Map data isn't exact to the metre, so don't pretend that it is."""
    return f"{round(metres, -1)} m" if metres < 995 else f"{metres / 1000:.1f} km"


async def _locate(store: PlaceStore, text: str) -> Place:
    place = best_match(text, await store.everything())
    if place is None:
        raise ToolError(
            f'"{text}" isn\'t on the map. The map only covers {", ".join(await store.cities())}. '
            "Try a well-known area or landmark there."
        )
    return place


def find_places(store: PlaceStore, maps: list[MapView]) -> Tool[FindPlacesInput]:
    async def run(request: FindPlacesInput) -> str:
        origin = await _locate(store, request.near)
        radius_m = round(request.radius_km * 1000)
        found, total = await store.nearby(origin, request.category, radius_m, MAX_SHOWN)
        kind = _name(request.category)
        maps.append(
            MapView(
                title=f"{_plural(request.category).capitalize()} within {request.radius_km:g} km of {origin.name}",
                origin=origin,
                radius_m=radius_m,
                places=found,
                total=total,
            )
        )
        lines = [
            f"Search centre: {origin.name} ({_name(origin.category)})",
            f"Found {total} with category {kind} within {request.radius_km:g} km.",
        ]
        if total > len(found):
            lines[-1] += f" These are the {len(found)} closest."
        lines += [f"{i}. {p.name}, {_length(p.distance_m)}" for i, p in enumerate(found, start=1)]
        lines.append(f"Distances are straight lines, not roads. {CREDIT}")
        if request.category in URGENT:
            lines.append("Tell the user to call before going, and to call 112 in an emergency.")
        return "\n".join(lines)

    return Tool(
        name="find_places",
        description=(
            "Find places of one category near an area or landmark, and show them on a map. "
            "Use it for questions like 'hospitals near X' or 'how many parks within 2 km of X'."
        ),
        input=FindPlacesInput,
        run=run,
        label=lambda r: f"Find {_plural(r.category)} within {r.radius_km:g} km of {r.near}",
    )


def measure_distance(
    store: PlaceStore, roads: RoadRouter, maps: list[MapView]
) -> Tool[DistanceInput]:
    async def run(request: DistanceInput) -> str:
        start, end = await _locate(store, request.start), await _locate(store, request.end)
        metres = round(distance_m(start.model_dump(), end.model_dump()))
        road = await roads.route(start, end)
        maps.append(
            MapView(
                title=f"{start.name} to {end.name}",
                origin=start,
                radius_m=None,
                places=[NearbyPlace(**end.model_dump(), distance_m=metres)],
                total=1,
                road=road,
            )
        )
        by_road = (
            f"By car: {_length(road.distance_m)}, about {road.minutes} minutes without traffic. "
            "Real trips usually take longer. The map card links to Google Maps for live traffic."
            if road
            else "The road distance isn't available right now. The road is longer than this."
        )
        return (
            f"{start.name} ({_name(start.category)}) to {end.name} ({_name(end.category)})\n"
            f"Straight line: {_length(metres)}\n{by_road}\n{CREDIT}"
        )

    return Tool(
        name="measure_distance",
        description=(
            "Measure the distance between two places, by car and in a straight line, "
            "and show the route on a map."
        ),
        input=DistanceInput,
        run=run,
        label=lambda r: f"Measure from {r.start} to {r.end}",
    )

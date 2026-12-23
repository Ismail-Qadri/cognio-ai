import asyncio
import json
from time import monotonic

import httpx2
import pytest

from app.places import store as place_store
from app.places.geometry import distance_m
from app.places.models import Place, Road
from app.places.names import best_match
from app.places.roads import RoadRouter
from scripts.import_city import convert
from tests.fakes import TESTVILLE
from tests.test_agent import ask, call, events_from
from tests.test_approval import client_for, decide  # noqa: F401

FIND = {"near": "Old Town", "category": "hospital"}


def test_distance_matches_a_known_one():
    delhi, mumbai = {"lat": 28.6139, "lon": 77.2090}, {"lat": 19.0760, "lon": 72.8777}

    assert distance_m(delhi, mumbai) == pytest.approx(1_148_000, rel=0.01)
    assert distance_m(delhi, delhi) == 0


# Names


def named(*names_and_categories) -> list[Place]:
    return [
        Place(id=str(i), name=name, category=category, lat=0, lon=0)
        for i, (name, category) in enumerate(names_and_categories)
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("hazratganj", "Hazratganj"),
        ("Bada Imambara", "Bara Imambara"),
        ("KGMU", "King George's Medical University"),
        ("Taj Mahal", None),
        ("?", None),
        ("the", None),
    ],
)
def test_finds_the_place_people_mean(text, expected):
    places = named(
        ("Hazratganj", "metro_station"),
        ("Hazratganj", "area"),
        ("Bara Imambara", "landmark"),
        ("King George's Medical University", "hospital"),
    )
    found = best_match(text, places)

    assert (found.name if found else None) == expected
    if expected == "Hazratganj":
        assert found.category == "area"


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("airport", "airport"),
        ("the city airport", "airport"),
        ("airport metro", "metro_station"),
        ("Charbagh railway station", "train_station"),
        ("Charbagh metro station", "metro_station"),
        ("Charbagh", "area"),
    ],
)
def test_the_kind_of_place_is_respected(text, category):
    places = named(
        ("City Airport", "metro_station"),
        ("City International Airport", "airport"),
        ("Charbagh Railway Station", "metro_station"),
        ("Lucknow Charbagh", "train_station"),
        ("Charbagh", "area"),
    )
    assert best_match(text, places).category == category


# The agent


def run_tool(client_for, name, **arguments):  # noqa: F811
    client = client_for([call(name, **arguments)], "Done.")
    events = events_from(ask(client))
    return client, dict(events), [data for kind, data in events if kind == "map"]


def test_finds_places_inside_the_circle_only(client_for):  # noqa: F811
    client, _, maps = run_tool(client_for, "find_places", **FIND, radius_km=3.4)

    # The corner one is inside the square around the circle, but outside the circle.
    assert [place["name"] for place in maps[0]["places"]] == ["Near Hospital", "Far Hospital"]
    assert maps[0]["places"][0]["distance_m"] == pytest.approx(1112, abs=2)
    assert maps[0]["origin"]["category"] == "area"
    assert maps[0]["title"] == "Hospitals within 3.4 km of Old Town"
    result = client.gateway.results[0]["result"]
    assert "Found 2" in result
    assert "112" in result
    assert "OpenStreetMap" in result


def test_shows_the_closest_places_but_counts_all(client_for, monkeypatch):  # noqa: F811
    monkeypatch.setattr("app.agents.map_tools.MAX_SHOWN", 1)
    client, _, maps = run_tool(client_for, "find_places", **FIND, radius_km=10)

    assert (len(maps[0]["places"]), maps[0]["total"]) == (1, 3)
    assert "Found 3" in client.gateway.results[0]["result"]


def test_measures_between_two_places(client_for):  # noqa: F811
    client, _, maps = run_tool(client_for, "measure_distance", start="Old Town", end="Green Park")

    assert maps[0]["radius_m"] is None
    assert maps[0]["road"] is None
    assert "road distance isn't available" in client.gateway.results[0]["result"]


def test_adds_the_way_by_car(client_for, monkeypatch):  # noqa: F811
    async def answer(*_):
        return Road(distance_m=12185, minutes=14, path=[(80.95, 26.85), (80.951, 26.85)])

    monkeypatch.setattr("app.places.roads.RoadRouter._ask", answer)
    client, _, maps = run_tool(client_for, "measure_distance", start="Old Town", end="Green Park")

    assert maps[0]["road"]["distance_m"] == 12185
    assert "12.2 km, about 14 minutes without traffic" in client.gateway.results[0]["result"]


def test_a_corrected_answer_is_sent_to_the_website(client_for):  # noqa: F811
    client = client_for([call("find_places", **FIND)], "I found 9.", "I found 2.")
    client.gateway.report = ["It says 9, but the results say 2."]

    assert ("replace", {"text": "I found 2."}) in events_from(ask(client))


def roads_with(handler, *trips) -> list[Road | None]:
    async def ask_all():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as client:
            router = RoadRouter(client)
            return await asyncio.gather(*(router.route(start, end) for start, end in trips))

    return asyncio.run(ask_all())


def test_road_server_is_asked_once_per_trip_and_not_too_fast(monkeypatch):
    monkeypatch.setattr("app.places.roads.SECONDS_BETWEEN", 0.1)
    times, addresses = [], []

    def handler(request):
        times.append(monotonic())
        addresses.append(str(request.url))
        assert "CognioAI" in request.headers["User-Agent"]
        route = {"distance": 900.4, "duration": 20, "geometry": {"coordinates": [[2, 1], [4, 3]]}}
        return httpx2.Response(200, json={"code": "Ok", "routes": [route]})

    a = Place(id="a", name="A", category="park", lat=1, lon=2)
    b = Place(id="b", name="B", category="park", lat=3, lon=4)
    there, again, _ = roads_with(handler, (a, b), (a, b), (b, a))

    assert (there.distance_m, there.minutes) == (900, 1)
    assert there == again
    assert len(times) == 2  # The way back can differ, because of one-way streets.
    assert times[1] - times[0] >= 0.09
    assert "/2.0,1.0;4.0,3.0" in addresses[0]


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(500),
        httpx2.Response(200, text="not json"),
        httpx2.Response(200, json={"code": "NoRoute", "routes": []}),
    ],
)
def test_a_failing_road_server_gives_no_road(response):
    a = Place(id="a", name="A", category="park", lat=1, lon=2)
    assert roads_with(lambda _: response, (a, a)) == [None]


def test_unknown_places_are_explained(client_for):  # noqa: F811
    client, _, maps = run_tool(client_for, "find_places", near="Atlantis", category="park")

    assert maps == []
    assert "only covers Testville" in client.gateway.results[0]["error"]


@pytest.mark.parametrize("change", [{"radius_km": 500}, {"category": "casino"}])
def test_expensive_or_unknown_searches_are_refused(client_for, change):  # noqa: F811
    client, _, maps = run_tool(client_for, "find_places", **(FIND | change))

    assert maps == []
    assert "Wrong input" in client.gateway.results[0]["error"]


def test_a_map_is_sent_once_even_after_a_pause(client_for):  # noqa: F811
    save = [call("save_note", "2", title="Hospitals", content="Near Hospital")]
    client = client_for([call("find_places", **FIND)], save, "Done.")
    before = events_from(ask(client))
    after = events_from(decide(client, before[-1][1]["run_id"]))

    assert [kind for kind, _ in before].count("map") == 1
    assert "map" not in [kind for kind, _ in after]


def test_a_new_city_file_replaces_the_old_places(client_for, tmp_path):  # noqa: F811
    client = client_for("Hello")
    path = tmp_path / "places" / "testville.json"
    newer = TESTVILLE | {"downloaded": "2027-01-01", "places": TESTVILLE["places"][:1]}
    path.write_text(json.dumps(newer))
    store = client.app.state.place_store
    client.portal.call(store.load_files)

    assert [place.name for place in client.portal.call(store.everything)] == ["Old Town"]


# The data


def test_import_chooses_categories_and_removes_copies():
    def element(number, lat=26.85, **tags):
        return {"type": "node", "id": number, "lat": lat, "lon": 80.95, "tags": tags}

    found = list(
        convert(
            [
                element(1, name="City Hospital", amenity="hospital"),
                element(2, name="City Hospital", amenity="hospital", lat=26.8505),
                element(3, name="City Hospital", amenity="hospital", lat=26.95),
                element(4, name="Charbagh", railway="station", station="subway"),
                {
                    "type": "way",
                    "id": 5,
                    "center": {"lat": 26.8, "lon": 80.9},
                    "tags": {"name": "रूमी दरवाज़ा", "name:en": "Rumi Gate", "historic": "city_gate"},
                },
                element(6, name="Something", amenity="bench"),
            ]
        )
    )

    assert [(p["id"], p["category"]) for p in found] == [
        ("node/1", "hospital"),
        ("node/3", "hospital"),
        ("node/4", "metro_station"),
        ("way/5", "landmark"),
    ]
    assert (found[-1]["name"], found[-1]["other_names"]) == ("Rumi Gate", "रूमी दरवाज़ा")


def test_the_shipped_city_files_are_valid():
    files = list(place_store.DATA.glob("*.json"))
    assert files
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        places = [Place.model_validate(place) for place in data["places"]]
        assert "OpenStreetMap" in data["credit"]
        assert len({place.id for place in places}) == len(places)

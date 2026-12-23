"""Car routes from the FOSSGIS routing server, which is free, needs no key and uses OpenStreetMap.

Its rules ask for at most one request per second, a name for the app, and a credit.
"""

import asyncio
from time import monotonic

import httpx2

from app.places.models import Place, Road

URL = "https://routing.openstreetmap.de/routed-car/route/v1/driving"
HEADERS = {"User-Agent": "CognioAI/1.0 (github.com/Ismail-Qadri/cognio-ai)"}
SECONDS_BETWEEN = 1.0
MAX_REMEMBERED = 500


class RoadRouter:
    """One object is shared by the whole app, so the limit counts everyone's requests together."""

    def __init__(self, client: httpx2.AsyncClient) -> None:
        self._client = client
        self._lock = asyncio.Lock()
        self._last_request = float("-inf")
        self._known: dict[tuple[str, str], Road] = {}

    async def route(self, start: Place, end: Place) -> Road | None:
        """Returns None when there is no route or the server doesn't answer."""
        key = (start.id, end.id)
        async with self._lock:
            if key not in self._known:
                await asyncio.sleep(self._last_request + SECONDS_BETWEEN - monotonic())
                road = await self._ask(start, end)
                self._last_request = monotonic()
                if road is None:
                    return None
                if len(self._known) >= MAX_REMEMBERED:
                    self._known.pop(next(iter(self._known)))
                self._known[key] = road
            return self._known[key]

    async def _ask(self, start: Place, end: Place) -> Road | None:
        points = f"{start.lon},{start.lat};{end.lon},{end.lat}"
        params = {"overview": "simplified", "geometries": "geojson"}
        try:
            response = await self._client.get(
                f"{URL}/{points}", params=params, headers=HEADERS, timeout=8
            )
            response.raise_for_status()
            best = response.json()["routes"][0]
            return Road(
                distance_m=round(best["distance"]),
                minutes=max(1, round(best["duration"] / 60)),
                path=best["geometry"]["coordinates"],
            )
        except (httpx2.HTTPError, ValueError, KeyError, IndexError):
            return None

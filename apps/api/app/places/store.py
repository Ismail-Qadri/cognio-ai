import json
from pathlib import Path

from sqlalchemy import (
    Column,
    Float,
    String,
    Table,
    delete,
    insert,
    select,
    text,
)
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.database import metadata
from app.places.geometry import box_around, distance_m
from app.places.models import NearbyPlace, Place

DATA = Path(__file__).resolve().parents[2] / "data" / "places"

places = Table(
    "places",
    metadata,
    Column("id", String, primary_key=True),
    Column("city", String, nullable=False, index=True),
    Column("name", String, nullable=False),
    Column("other_names", String, nullable=False),
    Column("category", String, nullable=False),
    Column("address", String, nullable=False),
    Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False),
)
place_datasets = Table(
    "place_datasets",
    metadata,
    Column("city", String, primary_key=True),
    Column("downloaded", String, nullable=False),
)

# The point on the globe for each place. 4326 means ordinary latitude and longitude, and
# "geography" makes PostGIS measure in metres on a curved Earth. Longitude comes first.
POINT = "(ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography)"
ORIGIN = "(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography)"

# GiST is an index for shapes. It must use exactly the same expression as the query below.
CREATE_INDEX = text(f"CREATE INDEX IF NOT EXISTS places_point_idx ON places USING GIST ({POINT})")

NEARBY = text(
    f"""
    SELECT id, name, other_names, category, address, lat, lon,
           round(ST_Distance({POINT}, {ORIGIN}))::int AS distance_m,
           count(*) OVER () AS total
    FROM places
    WHERE ST_DWithin({POINT}, {ORIGIN}, :radius_m)
      AND category = :category AND id <> :origin_id
    ORDER BY distance_m, name
    LIMIT :limit
    """
)


class PlaceStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._on_postgres = engine.dialect.name == "postgresql"

    async def load_files(self) -> None:
        """Copy new or changed city files into the database when the app starts."""
        async with self._engine.begin() as connection:
            if self._on_postgres:
                await connection.execute(CREATE_INDEX)
            loaded = await connection.execute(select(place_datasets))
            known = {city: downloaded for city, downloaded in loaded}
            for path in sorted(DATA.glob("*.json")):
                data = json.loads(path.read_text(encoding="utf-8"))
                if known.get(data["city"]) != data["downloaded"]:
                    await self._replace(connection, data)

    async def _replace(self, connection: AsyncConnection, data: dict) -> None:
        city = data["city"]
        await connection.execute(delete(places).where(places.c.city == city))
        await connection.execute(delete(place_datasets).where(place_datasets.c.city == city))
        rows = [{**row, "city": city} for row in data["places"]]
        await connection.execute(insert(places), rows)
        version = {"city": city, "downloaded": data["downloaded"]}
        await connection.execute(insert(place_datasets), version)

    async def cities(self) -> list[str]:
        async with self._engine.connect() as connection:
            query = select(place_datasets.c.city).order_by(place_datasets.c.city)
            return list((await connection.execute(query)).scalars())

    async def everything(self) -> list[Place]:
        async with self._engine.connect() as connection:
            rows = (await connection.execute(select(places))).mappings()
            return [Place.model_validate(dict(row)) for row in rows]

    async def nearby(
        self, origin: Place, category: str, radius_m: int, limit: int
    ) -> tuple[list[NearbyPlace], int]:
        """Find the closest places inside a circle, and count all of them."""
        if not self._on_postgres:
            return await self._nearby_without_postgis(origin, category, radius_m, limit)
        values = {
            "lat": origin.lat,
            "lon": origin.lon,
            "origin_id": origin.id,
            "category": category,
            "radius_m": radius_m,
            "limit": limit,
        }
        async with self._engine.connect() as connection:
            rows = (await connection.execute(NEARBY, values)).mappings().all()
        found = [NearbyPlace.model_validate(dict(row)) for row in rows]
        return found, rows[0]["total"] if rows else 0

    async def _nearby_without_postgis(
        self, origin: Place, category: str, radius_m: int, limit: int
    ) -> tuple[list[NearbyPlace], int]:
        """The same search for SQLite on a laptop: a box first, then exact distances."""
        south, west, north, east = box_around(origin.lat, origin.lon, radius_m)
        query = select(places).where(
            places.c.category == category,
            places.c.id != origin.id,
            places.c.lat.between(south, north),
            places.c.lon.between(west, east),
        )
        async with self._engine.connect() as connection:
            rows = (await connection.execute(query)).mappings().all()
        start = {"lat": origin.lat, "lon": origin.lon}
        measured = [
            NearbyPlace(**dict(row), distance_m=round(distance_m(start, dict(row)))) for row in rows
        ]
        inside = [place for place in measured if place.distance_m <= radius_m]
        inside.sort(key=lambda place: (place.distance_m, place.name))
        return inside[:limit], len(inside)

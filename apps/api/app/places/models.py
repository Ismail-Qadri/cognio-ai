from pydantic import BaseModel


class Place(BaseModel):
    id: str
    name: str
    other_names: str = ""
    category: str
    address: str = ""
    lat: float
    lon: float


class NearbyPlace(Place):
    distance_m: int


class MapView(BaseModel):
    """What the website needs to draw one map."""

    title: str
    origin: Place
    radius_m: int | None
    places: list[NearbyPlace]
    total: int

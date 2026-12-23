from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_000
METRES_PER_DEGREE = 111_320  # One degree of latitude. A degree of longitude shrinks near the poles.


def distance_m(a: dict, b: dict) -> float:
    """Haversine: the shortest distance over a round Earth. Roads are always longer."""
    lat_a, lat_b = radians(a["lat"]), radians(b["lat"])
    half_lat = (lat_b - lat_a) / 2
    half_lon = radians(b["lon"] - a["lon"]) / 2
    part = sin(half_lat) ** 2 + cos(lat_a) * cos(lat_b) * sin(half_lon) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(part))


def box_around(lat: float, lon: float, radius_m: float) -> tuple[float, float, float, float]:
    """A quick first filter: the south, west, north and east edges that hold the whole circle."""
    height = radius_m / METRES_PER_DEGREE
    width = height / cos(radians(lat))
    return lat - height, lon - width, lat + height, lon + width

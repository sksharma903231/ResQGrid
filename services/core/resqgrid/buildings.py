"""Map-only building attribution. Missing tags remain absent."""
from functools import lru_cache
import gzip
import json
from math import isfinite
from pathlib import Path

from .domain import DomainError

DATA = Path(__file__).resolve().parents[3] / "datasets/hyderabad/buildings.json.gz"
MODELS = {"apartments": "residential", "residential": "residential", "house": "residential",
          "industrial": "warehouse", "warehouse": "warehouse", "office": "it-park"}


@lru_cache(maxsize=1)
def footprint_index():
    with gzip.open(DATA, "rt", encoding="utf-8") as source:
        data = json.load(source)
    rows = []
    for ident, polygon, tags in data["buildings"]:
        lat, lon = zip(*polygon)
        bounds = min(lat), min(lon), max(lat), max(lon)
        area = abs(sum(a*d-b*c for (a,b), (c,d) in zip(polygon, polygon[1:])))
        rows.append((area, bounds, ident, polygon, tags))
    return sorted(rows)


def _contains(polygon, y, x):
    inside = False
    for (a, b), (c, d) in zip(polygon, polygon[1:]):
        if (a > y) != (c > y) and x < (d-b)*(y-a)/(c-a)+b:
            inside = not inside
    return inside


@lru_cache(maxsize=256)
def at(lat, lon):
    if not all(isfinite(v) for v in (lat, lon)) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise DomainError("INVALID", "Invalid building coordinates")
    for _, (south, west, north, east), ident, polygon, tags in footprint_index():
        if south <= lat <= north and west <= lon <= east and _contains(polygon, lat, lon):
            category = tags.get("building:use", tags.get("building"))
            if category == "yes":
                category = None
            return {"osm_id": ident, "category": category, "suggested_model": MODELS.get(category),
                    "outline": polygon, "tags": tags}
    return None

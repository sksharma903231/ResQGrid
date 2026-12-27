"""Offline bounded OSM road extract. All demand, speeds and resources are fictional."""
from collections import deque
from datetime import datetime
from hashlib import sha256
from math import asin, ceil, cos, radians, sin, sqrt
from pathlib import Path
import json

from .coverage import Geography, Profile, World
from .domain import DomainError, Edge, Unit
from .routing import shortest_path

DATA = Path(__file__).resolve().parents[3] / "datasets/hyderabad/roads.json"
BBOX = (17.397, 78.473, 17.402, 78.479)  # south, west, north, east
SOURCE = "https://overpass-api.de/api/interpreter"
LICENSE = "https://opendatacommons.org/licenses/odbl/1-0/"
SPEED_M_S = 8  # synthetic uniform travel assumption, not a measured or legal speed
CLASSES = {"primary", "secondary", "tertiary", "residential", "unclassified"}
ACCESS = ("access", "vehicle", "motor_vehicle", "motorcar")


def distance_m(a, b):
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 2*6371000*asin(sqrt(min(1, h)))


def inside(p):
    return len(p) == 2 and BBOX[0] <= p[0] <= BBOX[2] and BBOX[1] <= p[1] <= BBOX[3]


def access_ok(tags):
    return (all(tags.get(k) in (None, "yes", "permissive", "designated") for k in ACCESS)
            and not any(k.endswith(":conditional") for k in tags))


def directions(tags):
    if any(k.startswith("oneway:") for k in tags):
        return ()  # vehicle-specific/conditional directions not interpreted
    if tags.get("junction") == "circular" and "oneway" not in tags:
        return ()
    value = tags.get("oneway", "yes" if tags.get("junction") == "roundabout" else "no")
    return (1,) if value in {"yes", "1", "true"} else (-1,) if value == "-1" else (1, -1) if value in {"no", "0", "false"} else ()


def bounded_nodes(nodes, arcs):
    """Retain a deterministic connected subset, with no invented shortcut edges."""
    adjacency = {n: set() for n in nodes}
    for a, b in arcs:
        adjacency[a].add(b)
        adjacency[b].add(a)
    components = []
    remaining = set(nodes)
    center = ((BBOX[0]+BBOX[2])/2, (BBOX[1]+BBOX[3])/2)
    while remaining:
        root = min(remaining, key=lambda n: (distance_m(nodes[n], center), n))
        queue, visited, order = deque([root]), {root}, []
        while queue:
            n = queue.popleft()
            order.append(n)
            for other in sorted(adjacency[n]-visited):
                queue.append(other)
                visited.add(other)
        components.append(order)
        remaining -= visited
    return set(max(components, key=len, default=[])[:64])


def prepare(raw: bytes, retrieved_at: str) -> dict:
    """Sanitize Overpass JSON; retain only source node coordinates and directed road IDs."""
    if len(raw) > 5_000_000:
        raise DomainError("INVALID", "Road extract exceeds five MB")
    data = json.loads(raw)
    timestamp = data["osm3s"]["timestamp_osm_base"]
    dates = [datetime.fromisoformat(value.replace("Z", "+00:00")) for value in (timestamp, retrieved_at)]
    if any(d.tzinfo is None for d in dates) or dates[0] > dates[1]:
        raise DomainError("INVALID", "Source dates require timezone and chronological order")
    elements = data["elements"]
    if data.get("remark") or len(elements) > 10000:
        raise DomainError("INVALID", "Incomplete or oversized Overpass result")
    restricted = {m["ref"] for e in elements if e["type"] == "relation"
                  and e.get("tags", {}).get("type", "").startswith("restriction")
                  for m in e["members"] if m["type"] == "way"}
    nodes = {"n"+str(e["id"]): (e["lat"], e["lon"]) for e in elements if e["type"] == "node"
             and inside((e["lat"], e["lon"])) and access_ok(e.get("tags", {}))
             and e.get("tags", {}).get("barrier") in (None, "no")}
    arcs = {}
    for way in sorted((e for e in elements if e["type"] == "way"), key=lambda e: e["id"]):
        tags = way.get("tags", {})
        if (way["id"] in restricted or tags.get("highway") not in CLASSES or not access_ok(tags)
                or tags.get("area") == "yes" or tags.get("construction") or tags.get("proposed")):
            continue
        ids = ["n"+str(n) for n in way["nodes"]]
        for a, b in zip(ids, ids[1:]):
            if a == b or a not in nodes or b not in nodes or nodes[a] == nodes[b]:
                continue
            for direction in directions(tags):
                pair = (a, b) if direction == 1 else (b, a)
                arcs.setdefault(pair, way["id"])
    participating = {n for pair in arcs for n in pair}
    kept = bounded_nodes({n: nodes[n] for n in participating}, arcs)
    return {"schema_version": 1, "source": SOURCE, "license": LICENSE, "bbox": list(BBOX),
            "snapshot_at": timestamp, "retrieved_at": retrieved_at, "raw_sha256": sha256(raw).hexdigest(),
            "source_graph_nodes": len(participating), "source_graph_arcs": len(arcs),
            "excluded_restriction_ways": len(restricted),
            "nodes": {n: list(nodes[n]) for n in sorted(kept)},
            "arcs": [[a, b, way] for (a, b), way in sorted(arcs.items()) if a in kept and b in kept]}


def build(data: dict, threshold_s: int = 30):
    if (data["schema_version"] != 1 or data["source"] not in (SOURCE, "https://overpass.kumi.systems/api/interpreter") or data["license"] != LICENSE
            or data["bbox"] != list(BBOX) or not 4 <= len(data["nodes"]) <= 64
            or len(data["arcs"]) > 256 or any(not inside(p) for p in data["nodes"].values())):
        raise DomainError("INVALID", "Invalid bounded Hyderabad snapshot")
    nodes = tuple(sorted(data["nodes"]))
    coords = tuple((n, tuple(data["nodes"][n])) for n in nodes)
    geo = Geography(BBOX[:2], coords, data["snapshot_at"], data["retrieved_at"], data["raw_sha256"],
                    tuple(tuple(a) for a in data["arcs"]))
    xy = tuple((n, tuple(round(v) for v in geo.project(*p))) for n, p in coords)
    latlon = dict(coords)
    edges = tuple(Edge(a, b, max(1, ceil(distance_m(latlon[a], latlon[b])/SPEED_M_S)))
                  for a, b, _ in data["arcs"])
    # Pick two distinct incident nodes separated by >=100 m, with two staging nodes
    # that can reach and return from both within 80 fictional network seconds.
    times = {(a, b): route[0] for a in nodes for b in nodes
             if a != b and (route := shortest_path(nodes, edges, a, b)) is not None}
    for initial in nodes:
        for later in nodes:
            if distance_m(latlon[initial], latlon[later]) < 100:
                continue
            bases = [n for n in nodes if n not in {initial, later}
                     and all(times.get(pair, 181) <= 80 for target in (initial, later)
                             for pair in ((n, target), (target, n)))]
            if len(bases) >= 2:
                s1, s2 = sorted(bases, key=lambda n: (times[n, initial], n))[:2]
                profiles = (Profile("X", initial, "base", ("CAP_BASE",), 2, threshold_s),
                            Profile("R", later, "support", ("CAP_SUPPORT_A",), 3, threshold_s))
                world = World(xy, edges, (s1, s2), profiles, (("X", 2), ("R", 3)), geography=geo)
                units = (Unit("U1", s1, "AVAILABLE", True, ("CAP_BASE", "CAP_SUPPORT_A"), 2, 0),
                         Unit("U2", s2, "AVAILABLE", True, ("CAP_BASE",), 2, 0))
                return world, units, initial, later
    raise DomainError("INVALID", "No suitable bounded connected demonstration anchors")


def load(path=None, threshold_s=30):
    path = DATA if path is None else path
    if not path.is_file():
        raise DomainError("DEPENDENCY", "Hyderabad road snapshot not installed; use the synthetic dataset")
    try:
        return build(json.loads(path.read_text(encoding="utf-8-sig")), threshold_s)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise DomainError("INVALID", "Invalid Hyderabad road snapshot") from exc

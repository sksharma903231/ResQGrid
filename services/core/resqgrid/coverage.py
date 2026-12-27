"""Fictional road-reachable coverage; spatial indexing is not travel cost."""
from dataclasses import dataclass
from math import pi, cos, radians
from pathlib import Path
import json
from .domain import DomainError, Edge, Unit, Slot, identifier
from .dispatch import recommend

VERSION = "residual-coverage-v1"
FIXTURE = Path(__file__).resolve().parents[3] / "datasets" / "phase3b-v1.json"
DEGREES_PER_M = 180 / (pi * 6371000)


@dataclass(frozen=True)
class Geography:
    origin: tuple[float, float]  # latitude, longitude
    latlon: tuple[tuple[str, tuple[float, float]], ...]
    snapshot_at: str
    retrieved_at: str
    raw_sha256: str
    arc_ways: tuple[tuple[str, str, int], ...]

    def project(self, lat, lon):
        return ((lon-self.origin[1])*cos(radians(self.origin[0]))/DEGREES_PER_M,
                (lat-self.origin[0])/DEGREES_PER_M)


@dataclass(frozen=True)
class Profile:
    cell: str
    node: str
    profile_id: str
    tags: tuple[str, ...]
    weight: int
    threshold_s: int

    def __post_init__(self):
        if (not all(identifier(v) for v in (self.cell, self.node, self.profile_id, *self.tags))
                or not self.tags or len(set(self.tags)) != len(self.tags)
                or type(self.weight) is not int or not 0 <= self.weight <= 100
                or type(self.threshold_s) is not int or not 1 <= self.threshold_s <= 180):
            raise DomainError("INVALID", "Invalid synthetic demand profile")


@dataclass(frozen=True)
class World:
    coordinates: tuple[tuple[str, tuple[int, int]], ...]
    edges: tuple[Edge, ...]
    stations: tuple[str, ...]
    profiles: tuple[Profile, ...]
    cell_weights: tuple[tuple[str, int], ...]
    ttl_s: int = 120
    geography: Geography | None = None

    def __post_init__(self):
        xy = dict(self.coordinates)
        if (not 1 <= len(xy) <= 64 or len(xy) != len(self.coordinates)
                or any(not identifier(n) or len(p) != 2 or any(type(v) is not int or not 0 <= v <= 2000 for v in p) for n, p in self.coordinates)
                or len(self.edges) > 256 or len({(e.start, e.end) for e in self.edges}) != len(self.edges)
                or any(e.start not in xy or e.end not in xy or e.start == e.end or e.cost_s <= 0 for e in self.edges)
                or len(set(self.stations)) != len(self.stations) or not set(self.stations) <= set(xy)
                or type(self.ttl_s) is not int or not 0 <= self.ttl_s <= 180
                or len(self.profiles) > 48
                or len({(p.cell, p.profile_id) for p in self.profiles}) != len(self.profiles)
                or len({(p.cell, tuple(sorted(p.tags))) for p in self.profiles}) != len(self.profiles)):
            raise DomainError("INVALID", "Invalid bounded synthetic graph or duplicate demand alternative")
        nodes, sums = {}, {}
        for p in self.profiles:
            if p.node not in xy or nodes.setdefault(p.cell, p.node) != p.node:
                raise DomainError("INVALID", "Invalid or conflicting cell representative")
            sums[p.cell] = sums.get(p.cell, 0) + p.weight
        weights = dict(self.cell_weights)
        if (len(sums) > 24 or len(set(nodes.values())) != len(nodes)
                or len({xy[n] for n in nodes.values()}) != len(nodes)
                or len(weights) != len(self.cell_weights) or sums != weights
                or any(type(w) is not int or w < 0 for w in weights.values())):
            raise DomainError("INVALID", "Demand profile weights must partition unique cell weights")

    @property
    def xy(self):
        return dict(self.coordinates)

    @property
    def nodes(self):
        return tuple(self.xy)


def load_world(path: Path = FIXTURE, threshold_s=None, weights=None):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data["schema_version"] != 1 or data["provenance"] != "SYNTHETIC":
        raise DomainError("INVALID", "Unsupported synthetic fixture")
    profiles = tuple(Profile(p["cell"], p["node"], p["profile_id"], tuple(p["tags"]),
                             p["weight"] if weights is None else weights[i],
                             data["threshold_s"] if threshold_s is None else threshold_s)
                     for i, p in enumerate(data["profiles"]))
    sums = {}
    for p in profiles:
        sums[p.cell] = sums.get(p.cell, 0) + p.weight
    if weights is None and sums != data["cell_weights"]:
        raise DomainError("INVALID", "Manifest cell weights do not match profile partition")
    world = World(tuple((k, tuple(v)) for k, v in sorted(data["coordinates_m"].items())),
                  tuple(Edge(**e) for e in data["edges"]), tuple(data["stations"]), profiles,
                  tuple(sorted(sums.items())), data["ttl_s"])
    units = tuple(Unit(**{**u, "tags": tuple(u["tags"])}) for u in data["units"])
    return world, units


def h3_runtime():
    """Probe native import, not merely package metadata. Never suppress operation errors."""
    try:
        import h3
    except (ImportError, OSError) as exc:
        blocked = "application control" in str(exc).lower()
        return {"status": "ENVIRONMENT_BLOCKED" if blocked else "UNAVAILABLE",
                "version": None, "detail": str(exc)}
    if h3.__version__ != "4.4.2":
        return {"status": "VERSION_MISMATCH", "version": h3.__version__}
    return {"status": "AVAILABLE", "version": h3.__version__}


def spatial_cells(world: World, mode: str = "LOCAL_CELL") -> list[dict]:
    """No fake H3 IDs. H3 binding is required in H3 mode; local IDs are explicit."""
    if mode not in {"LOCAL_CELL", "H3"}:
        raise DomainError("INVALID", "Unknown spatial index mode")
    if mode == "H3":
        runtime = h3_runtime()
        if runtime["status"] != "AVAILABLE":
            raise DomainError("DEPENDENCY", "Actual H3 binding unavailable: " + runtime["status"])
        import h3
    scale = DEGREES_PER_M
    cells = []
    for cell, node in sorted({(p.cell, p.node) for p in world.profiles}):
        x, y = world.xy[node]
        row = {"cell": cell, "node": node, "mode": mode, "provenance": "SYNTHETIC_DEMAND_ON_OSM" if world.geography else "SYNTHETIC",
               "index": "local-" + cell, "boundary_m": None}
        if mode == "H3":
            lat, lon = dict(world.geography.latlon)[node] if world.geography else (y*scale, x*scale)
            index = h3.latlng_to_cell(lat, lon, 11)
            row.update(index=index, boundary_m=[world.geography.project(lat, lon) if world.geography
                       else (lon / scale, lat / scale) for lat, lon in h3.cell_to_boundary(index)])
        cells.append(row)
    if len({r["index"] for r in cells}) != len(cells):
        raise DomainError("INVALID", "Distinct synthetic cells collide at configured resolution")
    return cells


@dataclass(frozen=True)
class Coverage:
    profiles: tuple[Profile, ...]
    # One immutable row per profile: eligible IDs and path/ETA diagnostics from dispatch.
    reachable: tuple[frozenset[str], ...]
    diagnostics: tuple[tuple[dict, ...], ...]

    def gap(self, used) -> int:
        return sum(p.weight for p, ids in zip(self.profiles, self.reachable, strict=True) if not ids.difference(used))

    def metrics(self, used=frozenset()) -> dict:
        rows = []
        for p, ids, candidates in zip(self.profiles, self.reachable, self.diagnostics, strict=True):
            remaining = sorted(ids.difference(used))
            rows.append({"cell": p.cell, "node": p.node, "profile_id": p.profile_id,
                         "tags": list(sorted(p.tags)), "weight": p.weight, "threshold_s": p.threshold_s,
                         "reachable_ids": remaining, "n": len(remaining),
                         "candidates": [{**c, "allocated": c["unit_id"] in used,
                                         "residual_reachable": c["unit_id"] in remaining,
                                         "coverage_reason": "Allocated by proposal" if c["unit_id"] in used
                                         else c["coverage_reason"]} for c in candidates]})
        def aggregate(group):
            w = sum(r["weight"] for r in group)
            c = sum(r["weight"] for r in group if r["n"] >= 1)
            b = sum(r["weight"] for r in group if r["n"] >= 2)
            return {"weight": w, "covered_weight": c, "gap_weight": w-c, "backup_weight": b,
                    "covered_fraction": c/w if w else None, "gap_fraction": (w-c)/w if w else None,
                    "backup_fraction": b/w if w else None,
                    "profiles": len(group), "covered_profiles": sum(r["n"] >= 1 for r in group),
                    "backup_profiles": sum(r["n"] >= 2 for r in group)}
        cells = {r["cell"] for r in rows}
        tags = sorted({tuple(r["tags"]) for r in rows})
        return {**aggregate(rows), "simulation": True, "version": VERSION, "rows": rows,
                "geographic": {"cells": len(cells), "any_covered": sum(any(r["n"] for r in rows if r["cell"] == c) for c in cells),
                               "all_covered": sum(all(r["n"] for r in rows if r["cell"] == c) for c in cells)},
                "by_capability": [{"tags": list(t), **aggregate([r for r in rows if tuple(r["tags"]) == t])} for t in tags]}


def coverage_matrix(world: World, units: tuple[Unit, ...], now_s: int) -> Coverage:
    if (len(units) > 12 or len({u.unit_id for u in units}) != len(units)
            or any(u.node not in world.xy for u in units) or type(now_s) is not int or not 0 <= now_s <= max(180, world.ttl_s)):
        raise DomainError("INVALID", "Invalid bounded coverage snapshot")
    profiles = tuple(sorted(world.profiles, key=lambda p: (p.cell, p.profile_id)))
    ids, diagnostics = [], []
    for p in profiles:
        rows = recommend((Slot(p.profile_id, p.tags),), None, units, world.nodes, world.edges,
                         p.node, now_s, world.ttl_s)["candidates"]
        eligible = frozenset(r["unit_id"] for r in rows if r["eligible"] and r["eta_s"] <= p.threshold_s)
        diagnostics.append(tuple({**r, "within_threshold": r["unit_id"] in eligible,
                                  "coverage_reason": "Reachable" if r["unit_id"] in eligible else
                                  "Beyond threshold" if r["eligible"] else r["reason"]} for r in rows))
        ids.append(eligible)
    return Coverage(profiles, tuple(ids), tuple(diagnostics))

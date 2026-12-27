"""Hyderabad metro simulation. The browser carries a bounded, deterministic replay."""
from copy import deepcopy
from dataclasses import dataclass, replace
from functools import lru_cache
import gzip
import json
from math import ceil, isfinite
from pathlib import Path

from .allocation import candidate_matrix, solve
from .coverage import Geography, Profile, coverage_matrix
from .coverage_session import CoverageSession
from .domain import DomainError, Edge, Unit, digest
from .hyderabad import distance_m
from .progression import generate_run, load_scenarios, public_catalog
from .routing import RoadIndex
from .joint_session import JointSession
from .traffic import Arrival, compare
from .traffic_demo import DEMAND, PLAN

END = 2400
SNAP_M = 1000
SOURCE = Path(__file__).resolve().parents[3] / "datasets/hyderabad/metro.json.gz"
STAGING = ((17.445, 78.375), (17.438, 78.452), (17.505, 78.490),
           (17.382, 78.505), (17.344, 78.423), (17.414, 78.553))
BASE = ("CAP_BASE",)
SUPPORT = ("CAP_SUPPORT_A",)


@dataclass(frozen=True)
class MetroWorld:
    xy: dict
    nodes: tuple
    edges: RoadIndex
    stations: tuple
    profiles: tuple
    cell_weights: tuple
    ttl_s: int = END
    geography: None = None


@lru_cache(maxsize=1)
def catalog():
    return load_scenarios()


@lru_cache(maxsize=1)
def network():
    with gzip.open(SOURCE, "rt", encoding="utf-8") as source:
        raw = json.load(source)
    latlon = {f"n{i}": (lat, lon) for i, (_, lat, lon) in enumerate(raw["nodes"])}
    projection = Geography(tuple(raw["bbox"][:2]), (), "", "", "", ())
    xy = {n: tuple(round(v) for v in projection.project(*p)) for n, p in latlon.items()}
    nodes = tuple(xy)
    # Travel speeds are synthetic. Road topology, length and direction come from OSM.
    edges = tuple(Edge(nodes[a], nodes[b], max(1, ceil(distance_m(latlon[nodes[a]], latlon[nodes[b]]) / 20)))
                  for a, b, _ in raw["arcs"])
    graph = RoadIndex(nodes, edges)
    stations = tuple(min(latlon, key=lambda n: (latlon[n][0] - p[0])**2 + (latlon[n][1] - p[1])**2) for p in STAGING)
    profiles = tuple(Profile(f"zone-{i}", n, f"demand-{i}", SUPPORT if i % 3 == 0 else BASE, 1, 180)
                     for i, n in enumerate(stations))
    world = MetroWorld(xy, nodes, graph, stations, profiles, tuple((p.cell, 1) for p in profiles))
    units = tuple(Unit(f"U{i+1}", n, "AVAILABLE", True, (*BASE, *SUPPORT) if i % 3 == 0 else BASE, 5, 0)
                  for i, n in enumerate(stations))
    return world, units, latlon, raw


def setup():
    world, units, latlon, raw = network()
    return {"bbox": raw["bbox"], "nodes": len(world.nodes), "arcs": len(world.edges.edges),
            "snapshot_at": raw["snapshot_at"], "orr": raw["orr"], "end": END,
            "scenarios": public_catalog(catalog()),
            "stations": [{"id": unit.unit_id, "position": latlon[unit.node], "specialist": SUPPORT[0] in unit.tags}
                         for unit in units]}


@lru_cache(maxsize=128)
def _snap(lat, lon):
    _, _, latlon, raw = network()
    south, west, north, east = raw["bbox"]
    if not (south <= lat <= north and west <= lon <= east):
        raise DomainError("INVALID", "Place the incident within the Hyderabad routing boundary")
    nearby = [(n, p) for n, p in latlon.items() if abs(p[0] - lat) <= .011 and abs(p[1] - lon) <= .011]
    if not nearby:
        raise DomainError("INVALID", "No supported road within one kilometre of this location")
    node, point = min(nearby, key=lambda pair: (distance_m((lat, lon), pair[1]), pair[0]))
    if distance_m((lat, lon), point) > SNAP_M:
        raise DomainError("INVALID", "No supported road within one kilometre of this location")
    return node


def _incident(row, i, now):
    if not isinstance(row, dict) or set(row) != {"type", "severity", "sensors", "extent", "lat", "lon", "time"}:
        raise DomainError("INVALID", "Invalid incident configuration")
    t, lat, lon = row["time"], row["lat"], row["lon"]
    if (type(t) is not int or not 0 <= t <= now or type(row["sensors"]) is not bool
            or type(row["severity"]) is not int or row["severity"] not in (1, 2, 3)
            or row["extent"] not in ("one reported zone", "multiple reported zones")
            or not isinstance(row["type"], str)
            or any(type(v) not in (int, float) or not isfinite(v) for v in (lat, lon))):
        raise DomainError("INVALID", "Invalid incident settings")
    site = _snap(round(lat, 6), round(lon, 6))
    config = deepcopy(catalog())
    family = next((f for f in config["families"] if f["id"] == row["type"]), None)
    if family is None:
        raise DomainError("INVALID", "Unknown building type")
    family["initial_activity"] = row["severity"]
    run = generate_run(config, row["type"], 42 + i)
    reports = tuple(replace(event,
                            value=site if event.field == "location" else row["extent"] if event.field == "scale" else event.value,
                            received_s=t + event.received_s, occurred_s=t + event.occurred_s)
                    for event in run.deliveries if t + event.received_s <= END
                    and (row["sensors"] or event.source_kind not in ("DETECTOR", "PANEL")))
    return replace(run, deliveries=reports), site


_CIVILIANS = tuple(v for v in DEMAND if not v.emergency)


@lru_cache(maxsize=1)
def _civilian_schedule():
    return tuple(replace(v, vehicle_id=f"{v.vehicle_id}-{t}", enter_s=t + v.enter_s)
                 for t in range(0, END, 60) for v in _CIVILIANS)


@lru_cache(maxsize=32)
def _intersection(arrivals):
    return compare(PLAN, (*_civilian_schedule(), *arrivals), 3600)


def _junctions(routes):
    groups = {}
    for route in routes:
        if "signal_enter_s" in route:
            groups.setdefault(route["target"], []).append(Arrival(route["assignment_id"], "east", route["signal_enter_s"], True))
    return groups


class MetroSession(CoverageSession):
    max_horizon_s = END
    strategies = {"B", "Dcov"}

    def snapshot(self):
        return JointSession.snapshot(self)

    def recommend(self, expected_revision):
        if self.strategy == "Dcov":
            return super().recommend(expected_revision)
        self._check_revision(expected_revision)
        cases, pending = self._state()
        matrix = candidate_matrix(pending, tuple(self.units.values()), self.world.nodes, self.edges,
                                  self.xy, self.clock_s, self.ttl_s)
        return {"recommendation_id": digest([self.session_nonce, expected_revision]),
                "reviews": [case["incident_id"] for case in cases if case["review_reason"]],
                "plans": {"B": solve(pending, matrix, "B")}}

    def _time_reservations(self, additions):
        for route in additions:
            if len(route["path"]) > 1:
                edge = tuple(route["path"][-2:])
                entry = route['arrive_s'] - self.edges.costs[edge]
                if entry <= END:
                    route['signal_enter_s'] = entry
        groups = _junctions((*self.reservations.values(), *additions))
        for route in additions:
            if "signal_enter_s" not in route:
                continue
            prior = [r for r in self.reservations.values() if r["target"] == route["target"]
                     and "signal_pass_s" in r and r["signal_pass_s"] > self.clock_s]
            if prior:
                raise DomainError("CONFLICT", "Wait for the earlier reservation at this incident's approach to clear")
            result = _intersection(tuple(groups[route["target"]]))["priority"]
            observed = next(v for v in result["vehicles"] if v["vehicle_id"] == route["assignment_id"])
            if observed["passage_s"] is None:
                raise DomainError("CONFLICT", "Signal passage outside replay bounds")
            route["signal_pass_s"] = observed["passage_s"]
            route["arrive_s"] += observed["observed_wait_s"]
            route["service_possible_s"] += observed["observed_wait_s"]
        return additions


def _motion(session, route, now, latlon):
    elapsed = max(0, now - route["depart_s"])
    if "signal_enter_s" in route:
        elapsed -= max(0, min(now, route["signal_pass_s"]) - route["signal_enter_s"])
    for a, b in zip(route["path"], route["path"][1:]):
        duration = session.edges.costs[a, b]
        if elapsed < duration:
            return [x + (y-x)*elapsed/duration for x, y in zip(latlon[a], latlon[b])]
        elapsed -= duration
    return latlon[route["target"]]


def _run(strategy, runs, dispatches, now):
    world, fleet, _, _ = network()
    session = MetroSession(world, fleet, runs, horizon_s=END, budget_s=90)
    session.strategy = strategy
    for t in dispatches:
        if t > session.clock_s:
            session.advance_to(session.revision, t)
        rec = session.recommend(session.revision)
        if any(d["selected"] for d in rec["plans"][strategy]["decisions"]):
            try:
                session.confirm(session.revision, rec["recommendation_id"], strategy, f"dispatch-{t}",
                                "Simulated dispatcher approved comparison", True)
            except DomainError as error:
                if "earlier reservation" not in str(error):
                    raise
    if now > session.clock_s:
        session.advance_to(session.revision, now)
    return session


def _outcome_requirements(session, case, routes):
    """Keep the observed requirements for evaluation after evidence becomes stale."""
    iid = case["incident_id"]
    current = {row["slot_id"]: row["state"] for row in case["requirements"]}
    observed = set(current)
    for item in session.histories[iid]:
        base, support = item["resource_requirements"]
        if base["status"] == "CONFIRMED":
            observed.add("base")
            if support["status"] == "CONFIRMED":
                observed.add("support")
    reserved = {r["slot_id"] for r in routes if r["incident_id"] == iid}
    return [{"slot_id": slot, "state": "RESERVED" if slot in reserved else current.get(slot, "REVIEW")}
            for slot in sorted(observed | reserved)]


def _view(session, now, sites):
    _, _, latlon, _ = network()
    strategy = session.strategy
    cases, _ = session._state()
    rec = session.recommend(session.revision)["plans"][strategy]
    routes = list(session.reservations.values())
    by_unit = {r["unit_id"]: r for r in routes}
    groups = _junctions(routes)
    traffic = []
    waits = {"emergency": 0, "civilian": 0}
    for node in sites:
        replay = _intersection(tuple(groups.get(node, [])))["priority"]
        step = replay["trace"][now]
        queues = {"north": 0, "east": 0}
        for v in replay["vehicles"]:
            if v["enter_s"] <= now:
                passage = v["passage_s"] if v["passage_s"] is not None else 3600
                waits["emergency" if v["emergency"] else "civilian"] += min(now, passage) - v["enter_s"]
                if passage > now:
                    queues[v["movement"]] += 1
        active = next((r for r in routes if r["target"] == node and "signal_enter_s" in r), None)
        traffic.append({"position": latlon[active["path"][-2]] if active else latlon[node],
                        "phase": step["phase"], "green": step["green"], "queues": queues})
    coverage = coverage_matrix(session.world, tuple(session.units.values()), now).metrics()
    decisions = [{"incident": d["incident_id"], "slot": d["slot_id"], "reason": d.get("reason"),
                  "unit": d["selected"]["unit_id"] if d["selected"] else None,
                  "eta": d["selected"]["eta_s"] if d["selected"] else None,
                  "path": [latlon[n] for n in d["selected"]["path"]] if d["selected"] else []}
                 for d in rec["decisions"]]
    return {"units": [{"id": u.unit_id, "state": u.state, "specialist": SUPPORT[0] in u.tags,
                       "position": _motion(session, by_unit[u.unit_id], now, latlon) if u.unit_id in by_unit else latlon[u.node]}
                      for u in session.units.values()],
            "incidents": [{"id": case["incident_id"], "passport": case["passport"],
                           "requirements": _outcome_requirements(session, case, routes), "review": case["review_reason"],
                           "evidence": sorted(case["observations"], key=lambda e: e["received_s"])[-12:]}
                          for case in cases],
            "decisions": decisions,
            "routes": [{**{k: r[k] for k in ("unit_id", "incident_id", "slot_id", "depart_s", "arrive_s")},
                        "arrived": now >= r["arrive_s"], "path": [latlon[n] for n in r["path"]]} for r in routes],
            "coverage": {"covered": coverage["covered_weight"], "weight": coverage["weight"],
                         "backup": coverage["backup_weight"], "zones": [{"position": latlon[r["node"]], "count": r["n"]}
                                                                        for r in coverage["rows"]]},
            "waits": waits, "traffic": traffic, "plan_status": rec["status"],
            "timeline": [e for e in session.audit if e["kind"] in ("BUNDLE_RESERVED", "DEPARTED", "ARRIVED")]}


def frame(payload):
    if not isinstance(payload, dict) or set(payload) != {"time", "incidents", "dispatches"}:
        raise DomainError("INVALID", "Invalid metro replay request")
    now, incidents, dispatches = payload["time"], payload["incidents"], payload["dispatches"]
    if (type(now) is not int or not 0 <= now <= END or not isinstance(incidents, list) or not 1 <= len(incidents) <= 4
            or not isinstance(dispatches, list) or len(dispatches) > 8
            or any(type(t) is not int or not 1 <= t <= now or t == END for t in dispatches)
            or dispatches != sorted(set(dispatches))):
        raise DomainError("INVALID", "Replay limit exceeded")
    built = [_incident(row, i, now) for i, row in enumerate(incidents)]
    if len({site for _, site in built}) != len(built):
        raise DomainError("INVALID", "Choose a different road location for the new incident")
    world, _, latlon, _ = network()
    runs, sites = zip(*built)
    return {"simulation": True, "time": now,
            "placements": [{"id": run.incident_id, "position": latlon[site],
                            "selected": [row["lat"], row["lon"]], "time": row["time"]}
                           for (run, site), row in zip(built, incidents)],
            "baseline": _view(_run("B", runs, dispatches, now), now, sites),
            "resqgrid": _view(_run("Dcov", runs, dispatches, now), now, sites)}

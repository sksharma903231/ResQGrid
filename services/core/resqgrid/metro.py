"""Hyderabad metro simulation. The browser carries a bounded, deterministic replay."""
from copy import deepcopy
from dataclasses import dataclass, replace
from functools import lru_cache
import gzip
import json
from math import isfinite
from pathlib import Path

from .allocation import candidate_matrix, solve
from .buildings import at as building_at
from .coverage import Geography, Profile, coverage_matrix
from .coverage_session import CoverageSession
from .domain import DomainError, Edge, Unit, digest
from .hyderabad import distance_m
from .progression import generate_run, load_scenarios, public_catalog
from .routing import RoadIndex
from .joint_session import JointSession
from .traffic import Arrival
from .metro_traffic import DEFAULT, PROFILES, HORIZON, edge_seconds, junction, route_schedule

END = 2400
SNAP_M = 1000
ALARM_TRANSMISSION_S, ASSESSMENT_S, PREPARATION_S, SERVICE_S = 4, 12, 25, 150
SOURCE = Path(__file__).resolve().parents[3] / "datasets/hyderabad/metro.json.gz"
STATIONS = SOURCE.with_name("stations.json")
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
def road_data():
    with gzip.open(SOURCE, "rt", encoding="utf-8") as source:
        raw = json.load(source)
    station_source = json.loads(STATIONS.read_text(encoding="utf-8-sig"))
    latlon = {f"n{i}": (lat, lon) for i, (_, lat, lon) in enumerate(raw["nodes"])}
    projection = Geography(tuple(raw["bbox"][:2]), (), "", "", "", ())
    xy = {n: tuple(round(v) for v in projection.project(*p)) for n, p in latlon.items()}
    nodes = tuple(xy)
    stations = tuple(min(latlon, key=lambda n: (latlon[n][0]-s["position"][0])**2 +
                         (latlon[n][1]-s["position"][1])**2) for s in station_source["stations"])
    if len(stations) != len(set(stations)):
        raise DomainError("INVALID", "Duplicate station routing node")
    arcs = tuple((nodes[a], nodes[b], distance_m(latlon[nodes[a]], latlon[nodes[b]]), raw["ways"][str(way)], direction)
                 for (a, b, way), direction in zip(raw["arcs"], raw["arc_forward"], strict=True))
    mapped = {f"n{idx}": (osm_id, lat, lon) for osm_id, lat, lon, idx, _ in raw["signals"] if idx is not None}
    return raw, station_source, latlon, xy, nodes, stations, arcs, mapped


@lru_cache(maxsize=1)
def _coverage_points():
    """Synthetic samples at station access nodes and nearby neighborhoods."""
    _, _, latlon, _, _, stations, *_ = road_data()
    profiles = [(node, SUPPORT if i % 3 == 0 else BASE) for i, node in enumerate(stations)]
    taken = set(stations)
    for i, station in enumerate(stations):
        lat, lon = latlon[station]
        target = (lat + (.011 if i % 2 == 0 else -.011), lon + (.010 if i % 2 == 0 else -.010))
        node = min(latlon, key=lambda n: ((latlon[n][0]-target[0])**2 + (latlon[n][1]-target[1])**2, n))
        if node not in taken:
            profiles.append((node, BASE))
            taken.add(node)
    return tuple(profiles)


@lru_cache(maxsize=2)
def network(profile=DEFAULT):
    raw, source, latlon, xy, nodes, stations, arcs, _ = road_data()
    graph = RoadIndex(nodes, (Edge(a, b, edge_seconds(m, tags, forward, profile))
                              for a, b, m, tags, forward in arcs))
    profiles = tuple(Profile(f"zone-{i}", n, f"demand-{i}", tags, 1, 180)
                     for i, (n, tags) in enumerate(_coverage_points()))
    world = MetroWorld(xy, nodes, graph, stations, profiles, tuple((p.cell, 1) for p in profiles))
    units = tuple(Unit(f"U{i+1}", n, "AVAILABLE", True, (*BASE, *SUPPORT) if i % 3 == 0 else BASE, 5, 0)
                  for i, n in enumerate(stations))
    return world, units, latlon, raw


def setup():
    raw, source, latlon, _, nodes, stations, arcs, mapped = road_data()
    ways = raw["ways"].values()
    return {"bbox": raw["bbox"], "nodes": len(nodes), "arcs": len(arcs), "snapshot_at": raw["snapshot_at"],
            "orr": raw["orr"], "end": END, "neighborhood_tiles": [tile["bbox"] for tile in (raw.get("local_source") or {}).get("tiles", ())], "scenarios": public_catalog(catalog()), "demo": {"lat": 17.42487615, "lon": 78.45767705, "type": "residential", "severity": 1},
            "signals": [[oid, lat, lon] for oid, lat, lon, _, _ in raw["signals"]],
            "routable_signals": len(mapped), "signal_snapshot_at": raw["signal_source"]["snapshot_at"],
            "traffic_profiles": [{"id": key, "label": spec[0]} for key, spec in PROFILES.items()],
            "default_traffic_profile": DEFAULT,
            "road_metadata": {"ways": len(raw["ways"]),
                              "lanes": sum(any(k.startswith("lanes") for k in row) for row in ways),
                              "speed_limits": sum(any(k.startswith("maxspeed") for k in row) for row in ways)},
            "stations": [{**station, "id": f"U{i+1}", "staging": latlon[node], "specialist": i % 3 == 0}
                         for i, (station, node) in enumerate(zip(source["stations"], stations, strict=True))]}


LOCAL_ROADS = {"residential", "living_street", "unclassified", "service"}


@lru_cache(maxsize=1)
def _access_nodes():
    classes = {}
    for a, b, _, tags, _ in road_data()[6]:
        road = tags["highway"]
        if road.startswith("motorway"):
            continue  # building access does not stop on a motorway or its ramp
        for node in (a, b):
            if node not in classes or road in LOCAL_ROADS:
                classes[node] = road
    return classes


@lru_cache(maxsize=128)
def _snap(lat, lon):
    raw, _, latlon, *_ = road_data()
    south, west, north, east = raw["bbox"]
    if not (south <= lat <= north and west <= lon <= east):
        raise DomainError("INVALID", "Place the incident within the Hyderabad routing boundary")
    access = _access_nodes()
    nearby = [(n, distance_m((lat, lon), p)) for n, p in latlon.items()
              if abs(p[0] - lat) <= .011 and abs(p[1] - lon) <= .011 and n in access]
    if not nearby:
        raise DomainError("INVALID", "No supported road within one kilometre of this location")
    node, distance = min(nearby, key=lambda pair: (pair[1], pair[0]))
    best_local = min((pair for pair in nearby if access[pair[0]] in LOCAL_ROADS),
                     key=lambda pair: (pair[1], pair[0]), default=None)
    if best_local is not None and best_local[1] <= min(distance + 25, SNAP_M):
        node, distance = best_local
    if distance > SNAP_M:
        raise DomainError("INVALID", "No supported road within one kilometre of this location")
    return node


def _incident(row, i, now, automatic=False):
    if not isinstance(row, dict) or set(row) != {"type", "severity", "sensors", "extent", "lat", "lon", "time"}:
        raise DomainError("INVALID", "Invalid incident configuration")
    t, lat, lon = row["time"], row["lat"], row["lon"]
    if (type(t) is not int or not 0 <= t <= (END if automatic else now) or type(row["sensors"]) is not bool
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
    delay = ALARM_TRANSMISSION_S if automatic else 0
    reports = tuple(replace(event,
                            value=site if event.field == "location" else row["extent"] if event.field == "scale" else event.value,
                            received_s=t + delay + event.received_s, occurred_s=t + event.occurred_s)
                    for event in run.deliveries if t + delay + event.received_s <= END
                    and (row["sensors"] or event.source_kind not in ("DETECTOR", "PANEL")))
    return replace(run, deliveries=reports), site


@lru_cache(maxsize=24)
def _schedule(profile, routes):
    world, _, points, _ = network(profile)
    mapped = road_data()[-1]
    specs = {rid: (departure, path) for rid, departure, path in routes}
    return route_schedule(specs, world.edges.costs, points, mapped, profile, END)


def _junctions(routes):
    groups = {}
    for route in routes:
        for _, node, enter, _, movement in route["signals"]:
            groups.setdefault(node, []).append(Arrival(route["assignment_id"], movement, enter, True))
    return groups


class MetroSession(CoverageSession):
    max_horizon_s = END
    strategies = {"B", "Dcov"}

    def snapshot(self):
        return JointSession.snapshot(self)

    def _state(self):
        cases, pending = super()._state()
        if getattr(self, "assessments", None):
            for case in cases:
                if self.clock_s < self.assessments.get(case["incident_id"], 0):
                    case["review_reason"] = "Assessment in progress"
            pending = tuple(row for row in pending if self.clock_s >= self.assessments.get(row.incident_id, 0))
        return cases, pending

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
        if self.use_alternate:
            for route in additions:
                alternate = self.edges.alternate(route["origin"], route["target"])
                if alternate:
                    cost, path = alternate
                    turnout = route["depart_s"] - route["reserved_s"]
                    route.update(path=list(path), eta_s=turnout + cost, alternate=True)
        history = tuple(self.completed)
        routes = (*self.reservations.values(), *additions)
        specs = tuple(sorted((r["assignment_id"], r["depart_s"], tuple(r["path"])) for r in (*history, *routes)))
        schedules = _schedule(self.profile, specs)
        previous = {
            route["assignment_id"] for route in self.reservations.values()
        }
        self.events[:] = [event for event in self.events
                          if event[2] not in previous or event[3] not in {"ARRIVED", "SERVICE_DURATION_ELAPSED"}]
        for route in routes:
            rid = route["assignment_id"]
            route["signals"] = schedules[rid]
            route["arrive_s"] = route["reserved_s"] + route["eta_s"] + sum(p-e for _, _, e, p, _ in route["signals"])
            route["service_possible_s"] = route["arrive_s"] + self.service_s
            if rid in previous:
                for at, kind in ((route["arrive_s"], "ARRIVED"), (route["service_possible_s"], "SERVICE_DURATION_ELAPSED")):
                    if at > self.clock_s:
                        self._schedule(at, kind, route["unit_id"], rid)
        return additions


def _leg_schedule(session, route):
    holds = {i: passage for i, _, _, passage, _ in route["signals"]}
    t = route["depart_s"]
    legs = []
    for i, (a, b) in enumerate(zip(route["path"], route["path"][1:])):
        start = holds.get(i, t)
        t = start + session.edges.costs[a, b]
        legs.append((start, t))
    return legs


def _motion(route, now, latlon, legs):
    for i, (start, end) in enumerate(legs):
        if now < end:
            fraction = max(0, (now - start) / (end - start))
            a, b = route["path"][i:i+2]
            return [x + (y-x)*fraction for x, y in zip(latlon[a], latlon[b])]
    return latlon[route["target"]]


def _run(strategy, runs, dispatches, now, profile, alternate_at, automatic=False, use_alternates=False):
    world, fleet, _, _ = network(profile)
    if automatic:
        fleet = tuple(replace(unit, turnout_s=PREPARATION_S) for unit in fleet)
    session = MetroSession(world, fleet, runs, horizon_s=END, budget_s=90, service_s=SERVICE_S if automatic else 10)
    session.strategy, session.profile = strategy, profile
    session.use_alternate = use_alternates
    session.assessments = {}
    if automatic:
        session.assessments = {run.incident_id: min(e.received_s for e in run.deliveries if e.field == "alarm") + ASSESSMENT_S
                               for run in runs if run.deliveries}
        deliveries = {event.received_s for run in runs for event in run.deliveries}
        return _automatic(session, deliveries, now)
    for t in dispatches:
        if t > session.clock_s:
            session.advance_to(session.revision, t)
        session.use_alternate = t in alternate_at
        rec = session.recommend(session.revision)
        if any(d["selected"] for d in rec["plans"][strategy]["decisions"]):
            session.confirm(session.revision, rec["recommendation_id"], strategy, f"dispatch-{t}",
                            "Simulated dispatcher approved comparison", True)
    if now > session.clock_s:
        session.advance_to(session.revision, now)
    return session


def _automatic(session, deliveries, now):
    assessments = set(session.assessments.values())
    static = sorted(t for t in deliveries | assessments if 0 < t <= now)
    strategy = session.strategy
    while static or any(r["service_possible_s"] <= now for r in session.reservations.values()):
        releases = [r["service_possible_s"] for r in session.reservations.values()
                    if session.clock_s < r["service_possible_s"] <= now]
        t = min((static[0] if static else now + 1, min(releases, default=now + 1)))
        if t > now:
            break
        if static and t == static[0]:
            static.pop(0)
        session.advance_to(session.revision, t)
        for reservation in tuple(session.reservations.values()):
            if reservation["service_possible_s"] == t:
                session.complete(session.revision, reservation["assignment_id"], True,
                                 f"auto-release-{reservation['assignment_id']}", "Synthetic service interval completed")
        cases, pending = session._state()
        if t in assessments:
            for case in cases:
                if session.assessments.get(case["incident_id"]) == t:
                    session._record("ASSESSMENT_HELD" if case["review_reason"] else "ASSESSMENT_COMPLETE",
                                    incident_id=case["incident_id"])
        if pending and t < END and any(unit.state == "AVAILABLE" for unit in session.units.values()):
            result = session.recommend(session.revision)
            if any(d["selected"] for d in result["plans"][strategy]["decisions"]):
                session.confirm(session.revision, result["recommendation_id"], strategy, f"auto-dispatch-{t}",
                                "Automatic allocation after assessment", True)
    if session.clock_s < now:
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
    reserved = {r["slot_id"]: ("COMPLETED" if "completed_s" in r else "RESERVED")
                for r in routes if r["incident_id"] == iid}
    return [{"slot_id": slot, "state": reserved.get(slot, current.get(slot, "REVIEW"))}
            for slot in sorted(observed | reserved.keys())]


@lru_cache(maxsize=1)
def _road_metadata():
    return {(a, b): (distance, tags, forward) for a, b, distance, tags, forward in road_data()[6]}


def _traffic_band(ratio):
    return "severe" if ratio >= 2 else "heavy" if ratio >= 1.65 else "moderate" if ratio >= 1.23 else "light"


@lru_cache(maxsize=1)
def _mapped_overlay():
    """Index each physical segment once, preserving directional costs for display."""
    _, _, points, _, _, _, arcs, _ = road_data()
    grid = {}
    for a, b, metres, tags, forward in arcs:
        p, q = points[a], points[b]
        center = (p[0]+q[0])/2, (p[1]+q[1])/2
        bucket = int(center[0]*50), int(center[1]*50)
        grid.setdefault(bucket, []).append((a, b, center, metres, tags, forward))
    return grid


@lru_cache(maxsize=16)
def traffic_overlay(profile, south, west, north, east, zoom):
    box = road_data()[0]["bbox"]
    south, west = max(box[0], south), max(box[1], west)
    north, east = min(box[2], north), min(box[3], east)
    _, _, points, *_ = road_data()
    grid = _mapped_overlay()
    rows = {}
    for lat in range(int(south*50), int(north*50)+1):
        for lon in range(int(west*50), int(east*50)+1):
            for a, b, (y, x), metres, tags, forward in grid.get((lat, lon), ()):
                if not (south <= y <= north and west <= x <= east):
                    continue
                if zoom < 13 and tags["highway"].removesuffix("_link") not in {"motorway", "trunk", "primary"}:
                    continue
                if zoom < 15 and tags["highway"] in LOCAL_ROADS:
                    continue
                key = tuple(sorted((a, b)))
                ratio = edge_seconds(metres, tags, forward, profile) / edge_seconds(metres, tags, forward, "weekday-night")
                rows[key] = max(rows.get(key, 0), ratio)
    interval = max(1, (len(rows)+6999)//7000)
    bands = {}
    for i, ((a, b), ratio) in enumerate(rows.items()):
        if i % interval == 0:
            bands.setdefault(_traffic_band(ratio), []).append([points[a], points[b]])
    return {"bands": bands, "sampled": interval > 1}


def query(params):
    try:
        if "building" in params:
            return {"building": building_at(float(params["lat"]), float(params["lon"]))}
        if "traffic" in params:
            profile = params["traffic"]
            coordinates = tuple(float(params[k]) for k in ("south", "west", "north", "east"))
            south, west, north, east = coordinates
            if (profile not in PROFILES or not -90 <= south < north <= 90 or not -180 <= west < east <= 180):
                raise ValueError("Invalid traffic viewport")
            return traffic_overlay(profile, *coordinates, min(19, max(9, int(params["zoom"]))))
    except (ValueError, KeyError, TypeError) as error:
        raise DomainError("INVALID", "Invalid map request") from error
    return setup()


def _route_overlay(path, latlon, edges):
    segments = []
    metadata = _road_metadata()
    for a, b in zip(path, path[1:]):
        length, tags, forward = metadata[a, b]
        reference = edge_seconds(length, tags, forward, "weekday-night")
        ratio = edges.costs[a, b] / reference
        band = _traffic_band(ratio)
        if segments and segments[-1]["band"] == band:
            segments[-1]["path"].append(latlon[b])
        else:
            segments.append({"band": band, "path": [latlon[a], latlon[b]]})
    return segments


def _decision(row, session, latlon):
    pick = row["selected"]
    out = {"incident": row["incident_id"], "slot": row["slot_id"], "reason": row.get("reason"),
           "unit": pick["unit_id"] if pick else None, "eta": pick["eta_s"] if pick else None, "path": []}
    if pick:
        unit = session.units[pick["unit_id"]]
        alternate = session.edges.alternate(unit.node, pick["path"][-1])
        out["path"] = [latlon[n] for n in pick["path"]]
        out["traffic"] = _route_overlay(pick["path"], latlon, session.edges)
        if alternate:
            cost, path = alternate
            out["alternate"] = {"eta": cost + unit.turnout_s, "path": [latlon[n] for n in path]}
    return out


def _route_details(route, legs, now):
    metadata = _road_metadata()
    lengths = [metadata[a, b][0] for a, b in zip(route["path"], route["path"][1:])]
    speed = next((round(length * 3.6 / (end - start), 1)
                  for length, (start, end) in zip(lengths, legs) if start <= now < end), 0)
    reason = ("Nearest compatible available unit by modeled road ETA" if route["strategy"] == "B"
              else "Joint assignment protects required slots, specialist capability and remaining coverage within the ETA budget")
    if route.get("alternate"):
        reason += "; alternate route preference applied"
    return {"distance_m": round(sum(lengths)), "speed_kmh": speed,
            "signal_delay_s": sum(p-e for _, _, e, p, _ in route["signals"]), "reason": reason}


def _view(session, now):
    _, _, latlon, *_unused, mapped = road_data()
    strategy = session.strategy
    cases, _ = session._state()
    rec = session.recommend(session.revision)["plans"][strategy]
    active = list(session.reservations.values())
    routes = [*session.completed, *active]
    by_unit = {r["unit_id"]: r for r in active}
    groups = _junctions(routes)
    legs = {r["assignment_id"]: _leg_schedule(session, r) for r in routes}
    traffic = []
    waits = {"emergency": 0, "civilian": 0}
    for node, requests in groups.items():
        replay = junction(session.profile, tuple(sorted(requests, key=lambda v: (v.enter_s, v.vehicle_id))))
        step = replay["trace"][now]
        queues = {"north": 0, "east": 0}
        for v in replay["vehicles"]:
            if v["enter_s"] <= now:
                passage = v["passage_s"] if v["passage_s"] is not None else HORIZON
                waits["emergency" if v["emergency"] else "civilian"] += min(now, passage) - v["enter_s"]
                if passage > now:
                    queues[v["movement"]] += 1
        oid, lat, lon = mapped[node]
        traffic.append({"id": oid, "position": (lat, lon), "phase": step["phase"],
                        "green": step["green"], "queues": queues,
                        "requests": sum(v["emergency"] and v["enter_s"] <= now and
                                        (v["passage_s"] is None or v["passage_s"] > now) for v in replay["vehicles"])})
    coverage = coverage_matrix(session.world, tuple(session.units.values()), now).metrics()
    decisions = [_decision(row, session, latlon) for row in rec["decisions"]]
    return {"units": [{"id": u.unit_id, "state": u.state, "specialist": SUPPORT[0] in u.tags, "tags": u.tags,
                       "position": _motion(by_unit[u.unit_id], now, latlon, legs[by_unit[u.unit_id]["assignment_id"]]) if u.unit_id in by_unit else latlon[u.node]}
                      for u in session.units.values()],
            "incidents": [{"id": case["incident_id"], "passport": case["passport"],
                           "requirements": _outcome_requirements(session, case, routes), "review": case["review_reason"],
                           "alarm_s": min((event["received_s"] for event in case["observations"] if event["field"] == "alarm"), default=None),
                           "evidence": sorted(case["observations"], key=lambda e: e["received_s"])[-12:]}
                          for case in cases],
            "decisions": decisions,
            "routes": [{**{k: r[k] for k in ("unit_id", "incident_id", "slot_id", "depart_s", "arrive_s")},
                        **_route_details(r, legs[r["assignment_id"]], now),
                        "arrived": now >= r["arrive_s"], "released_s": r.get("completed_s"), "release_due_s": r["service_possible_s"], "path": [latlon[n] for n in r["path"]], "legs": legs[r["assignment_id"]], "alternate": r.get("alternate", False),
                        "traffic": _route_overlay(r["path"], latlon, session.edges),
                        "signals": [{"index": i, "id": mapped[n][0], "enter": e, "pass": p, "movement": m}
                                    for i, n, e, p, m in r["signals"]]} for r in routes],
            "coverage": {"covered": coverage["covered_weight"], "weight": coverage["weight"],
                         "backup": coverage["backup_weight"], "zones": [{"position": latlon[r["node"]], "count": r["n"]}
                                                                        for r in coverage["rows"]]},
            "waits": waits, "traffic": traffic, "plan_status": rec["status"],
            "next_milestone": min((t for t in [*session.assessments.values(), *(e[0] for e in session.events),
                                   *(event.received_s for run in session.runs.values() for event in run.deliveries if event.field == "alarm"),
                                   *(when for r in active for _, _, enter, passage, _ in r["signals"] for when in (enter, passage))]
                                    if now < t <= END), default=None),
            "next_event": min((t for t in [*(e[0] for e in session.events),
                                         *session.assessments.values(),
                                         *(when for r in active for _, _, enter, passage, _ in r["signals"] for when in (enter, passage)),
                                         *(event.received_s for run in session.runs.values() for event in run.deliveries)]
                               if now < t <= END), default=None),
            "timeline": [e for e in session.audit if e["kind"] in ("BUNDLE_RESERVED", "DEPARTED", "ARRIVED",
                           "ASSESSMENT_HELD", "ASSESSMENT_COMPLETE", "SERVICE_COMPLETED", "RELEASED")]}


def frame(payload):
    if (not isinstance(payload, dict) or set(payload) - {"time", "incidents", "dispatches", "traffic_profile", "alternate_at", "automatic", "auto_alternate"}
            or not {"time", "incidents", "dispatches"} <= payload.keys()):
        raise DomainError("INVALID", "Invalid metro replay request")
    profile = payload.get("traffic_profile", DEFAULT)
    if not isinstance(profile, str) or profile not in PROFILES:
        raise DomainError("INVALID", "Unknown traffic profile")
    now, incidents, dispatches = payload["time"], payload["incidents"], payload["dispatches"]
    if (type(now) is not int or not 0 <= now <= END or not isinstance(incidents, list) or not 1 <= len(incidents) <= 4
            or not isinstance(dispatches, list) or len(dispatches) > 8
            or any(type(t) is not int or not 1 <= t <= now or t == END for t in dispatches)
            or dispatches != sorted(set(dispatches))):
        raise DomainError("INVALID", "Replay limit exceeded")
    alternate_at = payload.get("alternate_at", [])
    if (not isinstance(alternate_at, list) or len(alternate_at) > 8 or any(type(t) is not int or t not in dispatches for t in alternate_at)):
        raise DomainError("INVALID", "Alternate route choice has no dispatch")
    automatic, auto_alternate = payload.get("automatic", False), payload.get("auto_alternate", False)
    if type(automatic) is not bool or type(auto_alternate) is not bool:
        raise DomainError("INVALID", "Invalid automation setting")
    built = [_incident(row, i, now, automatic) for i, row in enumerate(incidents)]
    if len({site for _, site in built}) != len(built):
        raise DomainError("INVALID", "Choose a different road location for the new incident")
    _, _, latlon, *_ = road_data()
    runs, sites = zip(*built)
    return {"simulation": True, "time": now,
            "placements": [{"id": run.incident_id, "position": latlon[site],
                            "selected": [row["lat"], row["lon"]], "time": row["time"],
                            "access_m": round(distance_m((row["lat"], row["lon"]), latlon[site])), "access_road": _access_nodes()[site], "building": building_at(row["lat"], row["lon"])}
                           for (run, site), row in zip(built, incidents) if row["time"] <= now],
            "traffic_profile": profile,
            "baseline": _view(_run("B", runs, dispatches, now, profile, alternate_at, automatic, auto_alternate), now),
            "resqgrid": _view(_run("Dcov", runs, dispatches, now, profile, alternate_at, automatic, auto_alternate), now)}

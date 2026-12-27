"""Bounded command-centre replay. Each request reconstructs one fictional run."""
from dataclasses import replace
from functools import lru_cache

from . import hyderabad
from .coverage_session import CoverageSession
from .domain import DomainError, digest
from .progression import generate_run, load_scenarios, public_catalog
from .routing import shortest_path
from .traffic import Arrival, compare, reservation_arrival
from .traffic_demo import DEMAND, PLAN

HORIZON = 180
STRATEGY = "Dcov"


@lru_cache(maxsize=1)
def _world():
    return hyderabad.load()


@lru_cache(maxsize=1)
def _scenarios():
    return load_scenarios()


@lru_cache(maxsize=2)
def _controlled_edge(site):
    world, fleet, _, _ = _world()
    paths = [shortest_path(tuple(world.xy), world.edges, unit.node, site)[1] for unit in fleet]
    edge = tuple(paths[0][-2:])
    if any(tuple(path[-2:]) != edge for path in paths):
        raise DomainError("INVALID", "Scenario routes do not share one controlled approach")
    return edge


def _active_arrivals(routes):
    return tuple(Arrival(r["assignment_id"], "east", r["signal_enter_s"], True)
                 for r in routes if "signal_enter_s" in r)


def setup():
    world, units, initial, later = _world()
    scenarios = public_catalog(_scenarios())
    return {
        "simulation": True, "horizon_s": HORIZON, "scenarios": scenarios,
        "sites": {case["id"]: (initial if i % 2 == 0 else later) for i, case in enumerate(scenarios)},
        "nodes": world.xy, "latlon": dict(world.geography.latlon),
        "roads": [(edge.start, edge.end) for edge in world.edges],
        "stations": [{"node": node, "label": f"Fire station {i + 1}"} for i, node in enumerate(world.stations)],
        "fleet": [{"id": u.unit_id, "node": u.node, "tags": u.tags} for u in units],
        "coverage_sites": [{"node": p.node, "weight": p.weight} for p in world.profiles],
        "snapshot_at": world.geography.snapshot_at,
    }


# Repeat only the civilian portion of the established traffic fixture.
_CIVILIANS = tuple(replace(v, vehicle_id=f"{v.vehicle_id}-{offset}", enter_s=v.enter_s + offset)
                   for offset in range(0, HORIZON, 24) for v in DEMAND if not v.emergency and v.enter_s + offset < HORIZON)


def _traffic(arrivals):
    # Extra tail lets confirmed vehicles already on a route clear near the run boundary.
    return compare(PLAN, (*_CIVILIANS, *arrivals), HORIZON + 90)


class CommandSession(CoverageSession):
    def _time_reservations(self, reservations):
        arrivals = []
        for route in reservations:
            if len(route["path"]) > 1:
                edge = _controlled_edge(route["target"])
                arrivals.append(reservation_arrival(route, self.edges, edge, "east"))
        replay = _traffic((*_active_arrivals(self.reservations.values()), *arrivals))
        passages = {v["vehicle_id"]: v for v in replay["priority"]["vehicles"] if v["emergency"]}
        for route in reservations:
            crossing = passages.get(route["assignment_id"])
            if crossing is None:
                continue
            wait = crossing["observed_wait_s"]
            if crossing["passage_s"] is None:
                raise DomainError("CONFLICT", "Controlled passage exceeds the simulation limit")
            route["signal_enter_s"] = crossing["enter_s"]
            route["signal_pass_s"] = crossing["passage_s"]
            route["arrive_s"] += wait
            route["service_possible_s"] += wait
        return reservations


def _new_session(scenario):
    world, fleet, _, _ = _world()
    sites = setup()["sites"]
    if scenario not in sites:
        raise DomainError("INVALID", "Unknown scenario")
    site = sites[scenario]
    run = generate_run(_scenarios(), scenario, 42)
    reports = tuple(replace(e, value=site, event_id="event-" + digest([e.event_id, site])[:20])
                    if e.field == "location" else e for e in run.deliveries)
    return CommandSession(replace(world, ttl_s=HORIZON), fleet, (replace(run, deliveries=reports),),
                          horizon_s=HORIZON)


def _position(session, route, now):
    free_flow_clock = now
    if "signal_enter_s" in route:
        enter, passage = route["signal_enter_s"], route["signal_pass_s"]
        free_flow_clock -= max(0, min(now, passage) - enter)
    remaining = max(0, free_flow_clock - route["depart_s"])
    costs = {(e.start, e.end): e.cost_s for e in session.edges}
    for a, b in zip(route["path"], route["path"][1:]):
        cost = costs[a, b]
        if remaining < cost:
            start, end = session.xy[a], session.xy[b]
            return [round(x + (y - x) * remaining / cost, 2) for x, y in zip(start, end)]
        remaining -= cost
    return session.xy[route["path"][-1]]


def _traffic_frame(routes, now, site):
    replay = _traffic(_active_arrivals(routes))
    views = {}
    for policy in ("normal", "priority"):
        arm = replay[policy]
        step = arm["trace"][now]
        waiting = [v for v in arm["vehicles"] if v["enter_s"] <= now
                   and (v["passage_s"] is None or v["passage_s"] > now)]
        metrics = {}
        for emergency, label in ((True, "emergency"), (False, "civilian")):
            eligible = [v for v in arm["vehicles"] if v["emergency"] == emergency and v["enter_s"] <= now]
            metrics[label] = sum(min(now, v["passage_s"] if v["passage_s"] is not None else now)
                                 - v["enter_s"] for v in eligible)
        views[policy] = {"phase": step["phase"], "green": step["green"], "passed": step["passed"],
                         "queues": {m: sum(v["movement"] == m for v in waiting) for m in ("north", "east")},
                         "wait_s": metrics}
    return {"node": _controlled_edge(site)[0], **views}


def frame(payload):
    if not isinstance(payload, dict) or set(payload) - {"scenario", "time_s", "confirmations"}:
        raise DomainError("INVALID", "Invalid replay fields")
    scenario, now = payload.get("scenario"), payload.get("time_s")
    confirmations = payload.get("confirmations", [])
    if (not isinstance(scenario, str) or type(now) is not int or not 0 <= now <= HORIZON
            or type(confirmations) is not list or len(confirmations) > 2
            or any(type(t) is not int or not 1 <= t <= now for t in confirmations)
            or confirmations != sorted(set(confirmations))):
        raise DomainError("INVALID", "Invalid replay clock or scenario")
    session = _new_session(scenario)
    for i, confirm_at in enumerate(confirmations):
        session.advance_to(session.revision, confirm_at)
        if any(r.get("signal_pass_s", 0) > confirm_at for r in session.reservations.values()):
            raise DomainError("CONFLICT", "Wait for the active vehicle to clear the signal before confirming another bundle")
        proposal = session.recommend(session.revision)
        session.confirm(session.revision, proposal["recommendation_id"], STRATEGY,
                        f"command-confirm-{i}", "Simulated dispatcher confirmed the recommended bundle", False)
    if now > session.clock_s:
        session.advance_to(session.revision, now)
    state = session.snapshot()
    case = state["incidents"][0]
    routes = case["reservations"]
    site = case["passport"]["assertions"]["location"]["value"] or setup()["sites"][scenario]
    plan = None
    if len(confirmations) < 2 and now < HORIZON:
        rec = session.recommend(session.revision)
        selected = rec["plans"][STRATEGY]
        picks = [{"slot": d["slot_id"], "unit": d["selected"]["unit_id"], "eta_s": d["selected"]["eta_s"],
                  "path": d["selected"]["path"]} for d in selected["decisions"] if d["selected"]]
        plan = {"assignments": picks, "can_confirm": bool(picks) and not rec["reviews"] and not selected["objective"]["total_unmet"] and all(r.get("signal_pass_s", 0) <= now for r in routes)}
    by_unit = {r["unit_id"]: r for r in routes}
    fleet = [{"id": u.unit_id, "tags": u.tags, "state": u.state,
              "position_m": _position(session, by_unit[u.unit_id], now)
              if u.unit_id in by_unit else session.xy[u.node]} for u in session.units.values()]
    timeline = [{"time_s": e["received_s"], "kind": e["source_kind"], "text": e["field"], "value": e["value"]}
                for e in case["observations"]]
    timeline.extend({"time_s": e["sim_s"], "kind": "DISPATCH", "text": e["kind"], "value": e.get("unit_id")}
                    for e in state["audit"] if e["kind"] in {"BUNDLE_RESERVED", "DEPARTED", "ARRIVED", "SERVICE_DURATION_ELAPSED"})
    for route in routes:
        if "signal_pass_s" in route and route["signal_pass_s"] <= now:
            timeline.append({"time_s": route["signal_pass_s"], "kind": "TRAFFIC",
                             "text": "Priority passage", "value": route["unit_id"]})
    return {"simulation": True, "time_s": now, "incident": {"node": site, "passport": case["passport"],
            "requirements": case["requirements"], "review_reason": case["review_reason"]},
            "fleet": fleet, "routes": routes, "recommendation": plan, "coverage": state["coverage"],
            "timeline": sorted(timeline, key=lambda e: e["time_s"]),
            "traffic": _traffic_frame(routes, now, site)}

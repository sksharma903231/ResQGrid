"""Loopback coverage adapter. All values come from admitted state or fixture geometry."""
from dataclasses import asdict, replace
from pathlib import Path
from threading import RLock
from typing import Literal
from uuid import uuid4
import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .coverage import h3_runtime, spatial_cells
from .coverage_session import CoverageSession, create_coverage_session, observed_case
from . import hyderabad
from .domain import DomainError
from .traffic import compare as compare_traffic, reservation_arrival
from .traffic_demo import DEMAND, PLAN

router = APIRouter(prefix="/api/coverage-sessions")
registry = {}
registry_lock = RLock()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Config(Strict):
    dataset: Literal["SYNTHETIC", "HYDERABAD_OSM"] = "SYNTHETIC"
    index_mode: Literal["AUTO", "H3", "LOCAL_CELL"] = "AUTO"
    threshold_s: int = Field(default=30, ge=1, le=180)
    budget_s: int = Field(default=10, ge=0, le=180)
    service_s: int = Field(default=10, ge=1, le=180)


class Revision(Strict):
    expected_revision: int = Field(ge=0)


class Advance(Revision):
    target_s: int = Field(ge=1, le=180)


class Command(Revision):
    key: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=200)


class Confirm(Command):
    recommendation_id: str = Field(min_length=1, max_length=80)
    strategy: Literal["D", "Dcov"]
    allow_partial: bool = False


class Complete(Command):
    assignment_id: str = Field(min_length=1, max_length=80)
    ready: bool | None


class Move(Command):
    unit_id: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=80)


def new_world(config):
    if config.dataset == "HYDERABAD_OSM":
        world, units, initial, later = hyderabad.load(threshold_s=config.threshold_s)
        runs = (observed_case("initial", initial, 0), observed_case("later", later, 30, "HIGH"))
        return CoverageSession(world, units, runs, service_s=config.service_s, budget_s=config.budget_s)
    return create_coverage_session(threshold_s=config.threshold_s, budget_s=config.budget_s,
                                   service_s=config.service_s)


def build(config):
    session = new_world(config)
    runtime = h3_runtime()
    mode = config.index_mode
    if mode == "AUTO":
        mode = "H3" if runtime["status"] == "AVAILABLE" else "LOCAL_CELL"
    cells = spatial_cells(session.world, mode)
    return session, config, cells, runtime


def position(world, route, now):
    """Display-only linear interpolation by each directed edge's travel duration."""
    remaining = max(0, now-route["depart_s"])
    path = route["path"]
    costs = {(e.start, e.end): e.cost_s for e in world.edges}
    for start, end in zip(path, path[1:]):
        cost = costs[start, end]
        if remaining < cost:
            a, b = world.xy[start], world.xy[end]
            return [a[i]+(b[i]-a[i])*remaining/cost for i in range(2)]
        remaining -= cost
    return list(world.xy[path[-1]])


def scoped(session, data):
    """Bind opaque HTTP assignment references without changing replay IDs or event order."""
    if isinstance(data, list):
        return [scoped(session, item) for item in data]
    if isinstance(data, dict):
        return {key: session.session_nonce + "-" + value
                if key in {"assignment_id", "lifecycle_id"} and value.startswith("assignment-")
                else scoped(session, value) for key, value in data.items()}
    return data


def view(entry, snapshot=None):
    session, config, cells, runtime = entry
    snapshot = session.snapshot() if snapshot is None else snapshot
    snapshot = scoped(session, snapshot)
    world = session.world
    routes = [r for c in snapshot["incidents"] for r in c["reservations"]] + snapshot["moves"]
    units = []
    for unit in snapshot["units"]:
        route = next((r for r in routes if r["unit_id"] == unit["unit_id"]), None)
        xy = position(world, route, snapshot["sim_s"]) if route else list(world.xy[unit["node"]])
        fresh = 0 <= snapshot["sim_s"] - unit["observed_s"] <= world.ttl_s
        units.append({**unit, "position_m": xy, "fresh": fresh,
                      "dispatchable": fresh and unit["ready"] is True and unit["state"] == "AVAILABLE"})
    geo = world.geography
    ways = {(a,b): way for a,b,way in geo.arc_ways} if geo else {}
    return {**snapshot, "map": {"provenance": "OSM_ROADS_SYNTHETIC_SCENARIO" if geo else "SYNTHETIC",
             "geography": {"node_latlon": dict(geo.latlon), "bbox": hyderabad.BBOX,
                           "snapshot_at": geo.snapshot_at, "retrieved_at": geo.retrieved_at,
                           "raw_sha256": geo.raw_sha256, "license": hyderabad.LICENSE,
                           "speed_m_s": hyderabad.SPEED_M_S, "station_provenance": "FICTIONAL_STAGING"}
                          if geo else None,
             "index_mode": cells[0]["mode"],
             "h3_runtime": runtime, "nodes": world.xy, "edges": [
                 {**asdict(e), "osm_way_id": ways[e.start,e.end]} if geo else asdict(e) for e in world.edges],
             "stations": world.stations, "cells": cells, "vehicles": units, "routes": routes},
            "config": config.model_dump()}


def lookup(sid):
    if sid not in registry:
        raise HTTPException(404, "Unknown coverage session")
    return registry[sid]


@router.post("", status_code=201)
def create(config: Config):
    entry = build(config)
    with registry_lock:
        if len(registry) >= 16:
            raise HTTPException(429, "Local coverage session limit")
        sid = uuid4().hex
        registry[sid] = entry
        return {"session_id": sid, "snapshot": view(entry)}


@router.get("/datasets/available")
def datasets():
    try:
        hyderabad.load()
    except DomainError as exc:
        return {"hyderabad_available": False, "detail": str(exc)}
    return {"hyderabad_available": True, "detail": "Offline OSM snapshot installed"}


@router.get("/{sid}")
def inspect(sid: str):
    with registry_lock:
        return view(lookup(sid))


@router.post("/{sid}/reset", status_code=201)
def reset(sid: str, request: Revision):
    with registry_lock:
        entry = lookup(sid)
        entry[0]._check_revision(request.expected_revision)
        old = entry[0]
        replacement = (CoverageSession(old.world, old.initial_units, tuple(old.runs.values()),
                                       old.service_s, old.budget_s, old.horizon_s), *entry[1:])
        new_id = uuid4().hex
        del registry[sid]
        registry[new_id] = replacement
        return {"session_id": new_id, "snapshot": view(replacement)}


@router.post("/{sid}/compare")
def compare(sid: str, request: Revision):
    with registry_lock:
        session = lookup(sid)[0]
        return scoped(session, session.recommend(request.expected_revision))


@router.post("/{sid}/advance")
def advance(sid: str, request: Advance):
    with registry_lock:
        entry = lookup(sid)
        return view(entry, entry[0].advance_to(request.expected_revision, request.target_s))


@router.post("/{sid}/confirm")
def confirm(sid: str, request: Confirm):
    with registry_lock:
        entry = lookup(sid)
        return view(entry, entry[0].confirm(request.expected_revision, request.recommendation_id,
                    request.strategy, request.key, request.reason, request.allow_partial))


@router.post("/{sid}/complete")
def complete(sid: str, request: Complete):
    with registry_lock:
        entry = lookup(sid)
        prefix = entry[0].session_nonce + "-"
        if not request.assignment_id.startswith(prefix):
            raise DomainError("CONFLICT", "Assignment belongs to another simulation")
        return view(entry, entry[0].complete(request.expected_revision, request.assignment_id[len(prefix):],
                    request.ready, request.key, request.reason))


@router.post("/{sid}/move")
def move(sid: str, request: Move):
    with registry_lock:
        entry = lookup(sid)
        return view(entry, entry[0].reposition(request.expected_revision, request.unit_id,
                    request.target, request.key, request.reason))


@router.get("/experiments/recorded")
def experiments():
    # Separate recorded experiment view, never consumed by a live decision.
    artifact = Path(__file__).resolve().parents[3] / "evidence/tests/phase3b-core-experiments.json"
    data = json.loads(artifact.read_text(encoding="utf-8-sig"))
    return {"simulation": True, "artifact": artifact.name, "recorded_at_utc": data["recorded_at_utc"],
            "trajectories": [{"case": t["case"], "pair": [
                {k: p[k] for k in ("strategy", "config", "input_sha256", "comparisons", "final_coverage_weight")}
                for p in t["pair"]]} for t in data["trajectories"]]}

@router.get("/{sid}/traffic")
def replay_traffic(sid: str):
    with registry_lock:
        session = lookup(sid)[0]
        candidates = sorted(
            (r for r in session.reservations.values() if len(r["path"]) > 1),
            key=lambda r: (r["depart_s"], r["assignment_id"]),
        )
        if not candidates:
            raise HTTPException(409, "Confirm an assignment with a route first")
        route = candidates[0]
        edge = tuple(route["path"][-2:])
        arrival = reservation_arrival(route, session.edges, edge, "east")
        assigned = replace(arrival, vehicle_id="E3")
    replay = compare_traffic(PLAN, (*DEMAND, assigned), max(36, assigned.enter_s + 36))
    return {**replay, "confirmed_approach": {"edge": edge, "enter_s": assigned.enter_s, "vehicle_id": "E3"}}

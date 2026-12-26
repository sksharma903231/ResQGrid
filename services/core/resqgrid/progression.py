"""Bounded fictional incident generator. Only observations cross the engine boundary (ADR-024)."""
from dataclasses import dataclass
from pathlib import Path
import json
from .domain import DomainError, Observation, STATIC_FIELDS, digest, identifier

DEFAULT = Path(__file__).resolve().parents[3] / "datasets" / "phase2b.json"
LEVELS = ("QUIET_PROXY", "LOW", "ELEVATED", "HIGH")


@dataclass(frozen=True)
class Building:
    building_name: str
    building_use: str
    floor_count: int
    incident_floor: int
    compartment: str
    length_m: int
    width_m: int
    height_m: int
    access: str
    installed_detection: str
    installed_suppression: str

    def __post_init__(self):
        if (type(self.floor_count) is not int or type(self.incident_floor) is not int
                or not 1 <= self.incident_floor <= self.floor_count <= 200):
            raise DomainError("INVALID", "Invalid fictional floor count or incident floor")
        if any(type(n) is not int or not 1 <= n <= 500 for n in (self.length_m, self.width_m, self.height_m)):
            raise DomainError("INVALID", "Invalid fictional compartment geometry")
        if any(not isinstance(v, str) or not 1 <= len(v) <= 160 for v in
               (self.building_name, self.building_use, self.compartment, self.access,
                self.installed_detection, self.installed_suppression)):
            raise DomainError("INVALID", "Invalid fictional building metadata")


@dataclass(frozen=True)
class CompartmentState:
    sim_s: int
    activity: int
    suppression: str


@dataclass(frozen=True)
class ObservableRun:
    scenario_id: str
    incident_id: str
    step_s: int
    horizon_s: int
    live_ttl_s: int
    static_ttl_s: int
    deliveries: tuple[Observation, ...]


def load_scenarios(path: Path = DEFAULT) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["schema_version"] != 1 or data["provenance"] != "SYNTHETIC":
        raise DomainError("INVALID", "Unsupported scenario manifest")
    return data


def public_catalog(data: dict) -> list[dict]:
    return [{"id": f["id"], "label": f["label"], "provenance": "SYNTHETIC"} for f in data["families"]]


def evolve(family: dict, step_s: int, horizon_s: int) -> tuple[CompartmentState, ...]:
    """Integer finite-state transition; no physical rates or spread prediction."""
    if type(step_s) is not int or type(horizon_s) is not int or not 1 <= step_s <= horizon_s <= 120 or horizon_s % step_s:
        raise DomainError("INVALID", "Invalid progression clock")
    activity = family["initial_activity"]
    if type(activity) is not int or not 1 <= activity <= 3:
        raise DomainError("INVALID", "Invalid initial activity")
    if type(family["suppression_unavailable"]) is not bool:
        raise DomainError("INVALID", "Invalid fictional suppression state")
    ticks = set(range(step_s, horizon_s + 1, step_s))
    for name in ("growth_s", "fault_s", "drop_s", "responder_s"):
        if any(type(t) is not int or t not in ticks for t in family[name]):
            raise DomainError("INVALID", "Invalid scenario schedule")
    onset = family["suppression_s"]
    if onset is not None and (type(onset) is not int or onset not in ticks or family["suppression_unavailable"]):
        raise DomainError("INVALID", "Invalid fictional suppression transition")
    states = []
    for t in range(0, horizon_s + 1, step_s):
        suppression = ("UNAVAILABLE" if family["suppression_unavailable"] else
                       "ACTIVE" if onset is not None and t >= onset else "STANDBY")
        if t:
            activity = max(0, min(3, activity + (-1 if suppression == "ACTIVE" else int(t in family["growth_s"]))))
        states.append(CompartmentState(t, activity, suppression))
    return tuple(states)


def generate_run(data: dict, scenario_id: str, seed: int) -> ObservableRun:
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1 or not identifier(scenario_id):
        raise DomainError("INVALID", "Invalid scenario or seed")
    family = next((f for f in data["families"] if f["id"] == scenario_id), None)
    if family is None:
        raise DomainError("INVALID", "Unknown fictional scenario")
    building = Building(**family["building"])
    step, horizon = data["step_s"], data["horizon_s"]
    live_ttl, static_ttl = data["live_ttl_s"], data["static_ttl_s"]
    lo, hi = data["sensor_delay_s"]
    if (any(type(n) is not int for n in (live_ttl, static_ttl, lo, hi)) or
            not 0 <= lo <= hi < step or not step <= live_ttl <= horizon <= static_ttl <= 86400):
        raise DomainError("INVALID", "Invalid synthetic timing parameters")
    states = evolve(family, step, horizon)
    incident = "case-" + digest(["phase2b-v1", scenario_id, seed])[:16]
    events = []

    def emit(t, kind, source, field, value, delay=0):
        if t + delay > horizon:
            return  # outside bounded run; do not introduce future evidence
        row = [scenario_id, seed, t, kind, source, field, value, delay]
        events.append(Observation("event-" + digest(row)[:20], incident, source, kind, field, value, t, t+delay))

    # Immediate manual alarm preserves case creation independent of sensor coverage.
    emit(0, "MANUAL", "initial-report", "alarm", True)
    emit(1, "PREPLAN", "building-preplan", "location", "building")
    for field in sorted(STATIC_FIELDS):
        emit(1, "PREPLAN", "building-preplan", field, getattr(building, field))
    emit(step, "MANUAL", "initial-report", "scale", "one reported zone")
    alarm_sent = False
    for state in states:
        t = state.sim_s
        # Per-source/per-tick hash stream: deterministic bounded synthetic delivery jitter.
        delay = lo + int(digest(["delay-v1", scenario_id, seed, "detector-a", t])[:8], 16) % (hi-lo+1)
        if t not in family["drop_s"]:
            faulty = t in family["fault_s"]
            emit(t, "DETECTOR", "detector-a", "detector_integrity", "FAULT" if faulty else "NORMAL", delay)
            if not faulty:
                # QUIET_PROXY is not a declaration that the incident is safe or resolved.
                emit(t, "DETECTOR", "detector-a", "activity_proxy", LEVELS[state.activity], delay)
                if state.activity > 0 and not alarm_sent:
                    emit(t, "DETECTOR", "detector-a", "alarm", True, delay)
                    alarm_sent = True
        emit(t, "PANEL", "protection-panel", "suppression_status", state.suppression)
        if t in family["responder_s"]:
            emit(t, "SIM_RESPONDER", "activity-review", "activity_proxy", LEVELS[state.activity])
    for t, kind, source, field, value in family["reports"]:
        if type(t) is not int or not 0 < t <= horizon:
            raise DomainError("INVALID", "Invalid report schedule")
        emit(t, kind, source, field, value)
    ordered = tuple(sorted(events, key=lambda e: (e.received_s, e.field != "alarm", e.event_id)))
    if len(ordered) > 256 or len({e.event_id for e in ordered}) != len(ordered):
        raise DomainError("INVALID", "Scenario event limit or duplicate identifier")
    return ObservableRun(scenario_id, incident, step, horizon, live_ttl, static_ttl, ordered)

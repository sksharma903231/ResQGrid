"""Fixture-only event generation; no truth passes the observable boundary."""
from pathlib import Path
import json
from .domain import Observation, Unit, Edge, digest, DomainError

DEFAULT = Path(__file__).resolve().parents[3] / "datasets" / "phase2a.json"


def load_fixture(path: Path = DEFAULT) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def observations(fixture: dict, seed: int) -> tuple[Observation, ...]:
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise DomainError("INVALID", "Seed must be a bounded integer")
    # Stable hash-based ID stream independent of hidden truth and iteration order.
    incident_id = "case-" + digest([fixture["scenario_id"], seed])[:16]
    events = []
    for row in fixture["observations"]:
        event_id = "event-" + digest([fixture["scenario_id"], seed, row])[:20]
        events.append(Observation(event_id=event_id, incident_id=incident_id, **row))
    return tuple(sorted(events, key=lambda e: (e.received_s, e.field != "alarm", e.event_id)))


def public_config(fixture: dict) -> dict:
    # Allowlisted, no hidden truth object references.
    return {
        "clock_s": fixture["clock_s"], "ttl_s": fixture["ttl_s"],
        "nodes": tuple(fixture["nodes"]),
        "edges": tuple(Edge(**edge) for edge in fixture["edges"]),
        "units": tuple(Unit(**{**unit, "tags": tuple(unit["tags"])}) for unit in fixture["units"]),
        "base_tags": tuple(fixture["policy"]["base_tags"]),
        "support_tags": tuple(fixture["policy"]["support_tags"]),
    }

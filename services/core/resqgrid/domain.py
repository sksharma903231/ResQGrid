"""Pure domain contracts (RQ-01–06, ADR-003/004)."""
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Literal

FIELDS = {"alarm", "location", "cause", "scale", "hazard", "support_required", "assistance_count"}
SOURCES = {"DETECTOR", "MANUAL", "PREPLAN", "SIM_RESPONDER"}


class DomainError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def identifier(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 80 and all(c.isascii() and (c.isalnum() or c in "-_") for c in value)


@dataclass(frozen=True)
class Observation:
    event_id: str
    incident_id: str
    source_id: str
    source_kind: str
    field: str
    value: str | int | bool
    occurred_s: int
    received_s: int

    def __post_init__(self):
        if not all(identifier(v) for v in (self.event_id, self.incident_id, self.source_id)):
            raise DomainError("INVALID", "Invalid fictional identifier")
        if self.source_kind not in SOURCES or self.field not in FIELDS:
            raise DomainError("INVALID", "Unrecognized field or source")
        if type(self.occurred_s) is not int or type(self.received_s) is not int or not 0 <= self.occurred_s <= self.received_s <= 86400:
            raise DomainError("INVALID", "Invalid simulated timestamp")
        if self.field in {"alarm", "support_required"}:
            valid = type(self.value) is bool
        elif self.field == "assistance_count":
            valid = type(self.value) is int and 0 <= self.value <= 10000
        else:
            valid = isinstance(self.value, str) and 0 < len(self.value) <= 160
        if not valid:
            raise DomainError("INVALID", "Field value has invalid type or size")
        if self.source_kind == "DETECTOR" and self.field != "alarm":
            raise DomainError("INVALID", "Detector can report only an alarm in this fixture")
        if self.field == "alarm" and self.value is not True:
            raise DomainError("INVALID", "Initial alarm must be true")
        if self.field == "support_required" and self.source_kind != "PREPLAN":
            raise DomainError("INVALID", "Fictional requirement flags require a preplan report")


@dataclass(frozen=True)
class Unit:
    unit_id: str
    node: str
    state: Literal["AVAILABLE", "RESERVED", "ASSIGNED", "BUSY", "OUT_OF_SERVICE"]
    ready: bool | None
    tags: tuple[str, ...]
    turnout_s: int
    observed_s: int

    def __post_init__(self):
        if not identifier(self.unit_id) or not identifier(self.node) or self.state not in {"AVAILABLE", "RESERVED", "ASSIGNED", "BUSY", "OUT_OF_SERVICE"}:
            raise DomainError("INVALID", "Invalid unit")
        if self.ready is not None and type(self.ready) is not bool:
            raise DomainError("INVALID", "Invalid readiness")
        if any(not identifier(t) for t in self.tags) or any(type(n) is not int or n < 0 for n in (self.turnout_s, self.observed_s)):
            raise DomainError("INVALID", "Invalid capability or timing")


@dataclass(frozen=True)
class Slot:
    slot_id: str
    required_tags: tuple[str, ...]


@dataclass(frozen=True)
class Edge:
    start: str
    end: str
    cost_s: int
    closed: bool = False

    def __post_init__(self):
        if not identifier(self.start) or not identifier(self.end) or type(self.cost_s) is not int or self.cost_s < 0 or type(self.closed) is not bool:
            raise DomainError("INVALID", "Invalid edge")

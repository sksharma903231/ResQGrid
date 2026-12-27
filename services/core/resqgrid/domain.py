"""Pure domain contracts (RQ-01–06, ADR-003/004)."""
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Literal

LEGACY_FIELDS = {"alarm", "location", "cause", "scale", "hazard", "support_required", "assistance_count"}
STATIC_FIELDS = {"building_name", "building_use", "floor_count", "incident_floor", "compartment",
                 "length_m", "width_m", "height_m", "access", "installed_detection", "installed_suppression"}
ENUM_FIELDS = {
    "activity_proxy": {"QUIET_PROXY", "LOW", "ELEVATED", "HIGH"},
    "detector_integrity": {"NORMAL", "FAULT"},
    "suppression_status": {"STANDBY", "ACTIVE", "UNAVAILABLE"},
    "water_status": {"REPORTED_AVAILABLE", "REPORTED_UNAVAILABLE"},
    "power_state": {"REPORTED_ENERGIZED", "REPORTED_ISOLATED"},
    "evacuation_status": {"REPORTED_IN_PROGRESS", "REPORTED_COMPLETE"},
}
FIELDS = LEGACY_FIELDS | STATIC_FIELDS | set(ENUM_FIELDS) | {"material_report", "occupancy_report"}
SOURCES = {"DETECTOR", "MANUAL", "PREPLAN", "SIM_RESPONDER", "PANEL"}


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
        elif self.field in {"assistance_count", "floor_count", "incident_floor", "length_m", "width_m", "height_m"}:
            valid = type(self.value) is int and 0 <= self.value <= 10000
            if self.field != "assistance_count":
                valid = valid and 1 <= self.value <= (200 if self.field in {"floor_count", "incident_floor"} else 500)
        elif self.field in ENUM_FIELDS:
            valid = isinstance(self.value, str) and self.value in ENUM_FIELDS[self.field]
        else:
            valid = isinstance(self.value, str) and 0 < len(self.value) <= 160
        if not valid:
            raise DomainError("INVALID", "Field value has invalid type or size")
        if self.source_kind == "DETECTOR" and self.field not in {"alarm", "activity_proxy", "detector_integrity"}:
            raise DomainError("INVALID", "Detector cannot report this field")
        if self.source_kind == "PANEL" and self.field not in {"suppression_status", "water_status", "power_state"}:
            raise DomainError("INVALID", "Panel cannot report this field")
        if self.field in STATIC_FIELDS and self.source_kind != "PREPLAN":
            raise DomainError("INVALID", "Building metadata requires fictional preplan provenance")
        if self.field == "detector_integrity" and self.source_kind != "DETECTOR":
            raise DomainError("INVALID", "Detector integrity is a detector observation")
        if self.field == "alarm" and self.value is not True:
            raise DomainError("INVALID", "Initial alarm must be true")
        if self.field == "support_required" and self.source_kind != "PREPLAN":
            raise DomainError("INVALID", "Fictional requirement flags require a preplan report")


@dataclass(frozen=True)
class Unit:
    unit_id: str
    node: str
    state: Literal["AVAILABLE", "RESERVED", "ASSIGNED", "BUSY", "OUT_OF_SERVICE", "TRAVELING", "AT_INCIDENT", "RELEASED_PENDING", "RETURNING", "REPOSITIONING"]
    ready: bool | None
    tags: tuple[str, ...]
    turnout_s: int
    observed_s: int

    def __post_init__(self):
        if not identifier(self.unit_id) or not identifier(self.node) or self.state not in {"AVAILABLE", "RESERVED", "ASSIGNED", "BUSY", "OUT_OF_SERVICE", "TRAVELING", "AT_INCIDENT", "RELEASED_PENDING", "RETURNING", "REPOSITIONING"}:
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

"""Session-local state, idempotency and atomic reservation (RQ-01/10)."""
from dataclasses import asdict, replace
from threading import RLock
from copy import deepcopy
from .domain import Observation, DomainError, digest, identifier, LEGACY_FIELDS
from .intelligence import passport, requirements
from .dispatch import recommend
from .progression import ObservableRun


class Session:
    def __init__(self, *, clock_s, ttl_s, nodes, edges, units, base_tags, support_tags, run: ObservableRun | None = None):
        self.clock_s, self.ttl_s = clock_s, ttl_s
        self.nodes, self.edges = nodes, edges
        self.units = {u.unit_id: u for u in units}
        self.base_tags, self.support_tags = base_tags, support_tags
        self.revision = 0
        self.events = {}
        self.incidents = {}
        self.assignments = {}
        self.confirmations = {}
        self.audit = []
        self.lock = RLock()
        self.run = run  # observable delivery schedule only; no compartment states or hidden origin
        self.history = []
        if run is not None:
            self.clock_s = 0
            self._admit_due()
            self._record_history()

    def _record(self, kind, **details):
        self.revision += 1
        self.audit.append({"revision": self.revision, "sim_s": self.clock_s, "kind": kind, **details})

    def ingest(self, event: Observation) -> dict:
        with self.lock:
            if self.run is not None and event.event_id not in self.events:
                raise DomainError("INVALID", "Progression runs accept only scheduled evidence and admitted duplicates")
            if self.run is None and event.field not in LEGACY_FIELDS:
                raise DomainError("INVALID", "Field is outside the legacy fixture contract")
            return self._ingest(event)

    def _ingest(self, event: Observation) -> dict:
        with self.lock:
            previous = self.events.get(event.event_id)
            if previous is not None:
                if previous != event:
                    raise DomainError("CONFLICT", "Event identifier has different payload")
                return self.snapshot(event.incident_id)
            if len(self.events) >= 256:
                raise DomainError("LIMIT", "Session event limit reached")
            if event.received_s > self.clock_s:
                raise DomainError("INVALID", "Future observation not admitted")
            if event.incident_id not in self.incidents and event.field != "alarm":
                raise DomainError("INVALID", "Alarm must create incident first")
            if event.field == "location" and event.value not in self.nodes:
                raise DomainError("INVALID", "Location outside fictional graph")
            self.events[event.event_id] = event
            self.incidents.setdefault(event.incident_id, []).append(event)
            self._record("OBSERVATION_ACCEPTED", event_id=event.event_id, incident_id=event.incident_id)
            return self.snapshot(event.incident_id)

    def _admit_due(self):
        for event in self.run.deliveries:
            if event.received_s <= self.clock_s and event.event_id not in self.events:
                self._ingest(event)

    def _record_history(self):
        snap = self.snapshot(self.run.incident_id)
        view = snap["passport"]
        compact = {field: {"value": a["value"], "status": a["status"]} for field, a in view["assertions"].items()}
        prior = self.history[-1]["assertions"] if self.history else {}
        requirements_now = view["resource_requirements"]
        previous = self.history[-1]["resource_requirements"] if self.history else []
        req_status = lambda reqs: [(r["tag"], r["status"]) for r in reqs]
        self.history.append({"revision": self.revision, "sim_s": self.clock_s,
                             "assertions": compact, "changed_fields": [k for k in compact if compact[k] != prior.get(k)],
                             "severity_estimate": view["severity_estimate"], "resource_requirements": requirements_now,
                             "requirements_changed": req_status(requirements_now) != req_status(previous)})

    def advance(self, expected_revision: int) -> dict:
        with self.lock:
            if self.run is None:
                raise DomainError("INVALID", "Legacy fixture has no advancing clock")
            if expected_revision != self.revision or self.clock_s >= self.run.horizon_s:
                raise DomainError("CONFLICT", "Revision changed or scenario horizon reached")
            self.clock_s = min(self.run.horizon_s, self.clock_s + self.run.step_s)
            self._record("SIMULATION_STEP", incident_id=self.run.incident_id)
            self._admit_due()
            self._record_history()
            return self.snapshot(self.run.incident_id)

    def snapshot(self, incident_id):
        with self.lock:
            if incident_id not in self.incidents:
                raise DomainError("NOT_FOUND", "Unknown fictional incident")
            events = tuple(self.incidents[incident_id])
            view = passport(events, self.clock_s, self.run.live_ttl_s if self.run else self.ttl_s,
                            self.run.static_ttl_s if self.run else None)
            slots, review = requirements(view, self.base_tags, self.support_tags)
            assignment = self.assignments.get(incident_id)
            result = {"simulation": True, "revision": self.revision, "sim_s": self.clock_s, "passport": view,
                "observations": [asdict(e) for e in events], "slots": [asdict(slot) for slot in slots], "review_reason": review,
                "assignment": assignment, "re_review_needed": bool(assignment and (review or len(events) > assignment["observation_count"])),
                "units": [asdict(u) for u in sorted(self.units.values(), key=lambda u: u.unit_id)], "audit": self.audit}
            if self.run:
                result.update({"progression": {"scenario_id": self.run.scenario_id, "step_s": self.run.step_s,
                                               "horizon_s": self.run.horizon_s, "mode": "MANUAL_STEP"},
                               "revision_history": self.history})
            return deepcopy(result)

    def recommendation(self, incident_id, expected_revision):
        with self.lock:
            if expected_revision != self.revision:
                raise DomainError("CONFLICT", "State changed; refresh recommendation")
            snap = self.snapshot(incident_id)
            if snap["assignment"]:
                raise DomainError("CONFLICT", "Incident already assigned")
            slots, review = requirements(snap["passport"], self.base_tags, self.support_tags)
            result = recommend(slots, review, tuple(self.units.values()), self.nodes, self.edges,
                snap["passport"]["assertions"]["location"]["value"], self.clock_s, self.ttl_s)
            result.update({"incident_id": incident_id, "revision": self.revision, "simulation": True, "strategy": "single-slot-eligible-eta-v1"})
            result["recommendation_id"] = "rec-" + digest(result)[:24]
            return result

    def confirm(self, incident_id, recommendation_id, expected_revision, confirmation_key, reason):
        if not identifier(confirmation_key) or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 200:
            raise DomainError("INVALID", "Confirmation needs key and simulated review reason")
        request = (incident_id, recommendation_id, expected_revision, reason)
        with self.lock:
            if confirmation_key in self.confirmations:
                original, response = self.confirmations[confirmation_key]
                if original != request:
                    raise DomainError("CONFLICT", "Confirmation key reused with new payload")
                return deepcopy(response)
            rec = self.recommendation(incident_id, expected_revision)
            if rec["recommendation_id"] != recommendation_id or rec["status"] != "ELIGIBLE":
                raise DomainError("CONFLICT", "No valid current recommendation")
            selected = rec["selected"]
            uid = selected["unit_id"]
            self.units[uid] = replace(self.units[uid], state="RESERVED")
            self.assignments[incident_id] = {"incident_id": incident_id, "unit_id": uid, "slot_id": "slot-1",
                "route": selected["path"], "eta_s": selected["eta_s"], "revision": self.revision + 1, "state": "RESERVED", "reason": reason, "observation_count": len(self.incidents[incident_id])}
            self._record("SIMULATED_RESERVATION", incident_id=incident_id, unit_id=uid, recommendation_id=recommendation_id, reason=reason)
            response = self.snapshot(incident_id)
            self.confirmations[confirmation_key] = (request, deepcopy(response))
            return response

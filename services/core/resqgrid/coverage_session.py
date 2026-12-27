"""Exact-time simulation session; reuse admitted evidence and existing eligibility.
No dispatch integration, UI clock dependence, actual fire completion or GPS.
"""
from copy import deepcopy
from dataclasses import asdict, replace
from functools import wraps
from uuid import uuid4
from .coverage import World, coverage_matrix, load_world
from .coverage_optimizer import compare_coverage
from .domain import STATIC_FIELDS, DomainError, Unit, Observation, digest, identifier
from .joint_session import JointSession
from .progression import ObservableRun
from .routing import shortest_path

VERSION = "coverage-lifecycle-v1"
_ORDER = {"DEPARTED": 0, "ARRIVED": 1, "SERVICE_DURATION_ELAPSED": 2, "MOVE_ARRIVED": 3}
_MUTABLE = ("units", "reservations", "journals", "histories", "audit", "revision", "clock_s",
            "events", "completed", "completed_current", "generations", "moves", "commands")


def atomic(method):
    @wraps(method)
    def operation(self, *args, **kwargs):
        with self.lock:
            state = {name: deepcopy(getattr(self, name)) for name in _MUTABLE}
            try:
                return method(self, *args, **kwargs)
            except Exception:
                for name, value in state.items():
                    setattr(self, name, value)
                raise
    return operation


def observed_case(iid, node, onset, activity="LOW"):
    """Small explicit synthetic delivered schedule, no hidden state in the session."""
    fields = ((0, "MANUAL", "alarm", True), (1, "PREPLAN", "location", node),
              (1, "SIM_RESPONDER", "activity_proxy", activity))
    rows = tuple(Observation(f"{iid}-{i}", iid, f"source-{kind}", kind, field, value,
                             onset+offset, onset+offset) for i, (offset, kind, field, value) in enumerate(fields))
    return ObservableRun("coverage-fixture", iid, 10, 60, 20, 120, rows)


class CoverageSession(JointSession):
    """Authoritative lifecycle for the local coverage adapter."""
    max_horizon_s = 180
    strategies = {'D', 'Dcov'}

    def __init__(self, world: World, units: tuple[Unit, ...], runs: tuple[ObservableRun, ...],
                 service_s=10, budget_s=10, horizon_s=180):
        if (type(service_s) is not int or not 1 <= service_s <= 180 or
                type(budget_s) is not int or not 0 <= budget_s <= 180 or
                type(horizon_s) is not int or not 1 <= horizon_s <= self.max_horizon_s or
                len(units) > 12 or any(u.node not in world.xy for u in units)):
            raise DomainError("INVALID", "Invalid lifecycle configuration")
        if any(e.incident_id != r.incident_id or e.received_s > horizon_s for r in runs for e in r.deliveries):
            raise DomainError("INVALID", "Invalid observable schedule")
        if len({e.event_id for r in runs for e in r.deliveries}) != sum(len(r.deliveries) for r in runs):
            raise DomainError("INVALID", "Duplicate event ID")
        self.world, self.service_s, self.budget_s = world, service_s, budget_s
        self.initial_units = units
        self.session_nonce = uuid4().hex  # token scope only; no optimizer input
        self.events, self.completed, self.completed_current = [], [], set()
        self.generations, self.moves, self.commands = {}, {}, {}
        super().__init__(runs, units, world.edges, world.xy, world.ttl_s)
        self.horizon_s = horizon_s

    def _record_projection(self, iid: str) -> None:
        """A delivery to another case must not advance this case's evidence history."""
        history = self.histories[iid]
        super()._record_projection(iid)
        if len(history) > 1 and not any(e.received_s == self.clock_s for e in self.journals[iid].values()):
            if all(history[-1][key] == history[-2][key]
                   for key in ("assertions", "resource_requirements", "review_reason")):
                history.pop()

    def _next_expiry(self, target_s: int) -> int:
        times = []
        for iid, journal in self.journals.items():
            run = self.runs[iid]
            for event in journal.values():
                static = event.field in STATIC_FIELDS or event.field in {"alarm", "location"}
                expires = event.occurred_s + (run.static_ttl_s if static else run.live_ttl_s) + 1
                if self.clock_s < expires <= target_s:
                    times.append(expires)
        return min(times, default=self.horizon_s + 1)

    def _state(self):
        cases, pending = super()._state()
        for case in cases:
            for req in case["requirements"]:
                key = (case["incident_id"], req["slot_id"])
                if key in self.completed_current:
                    old = req["state"].lower()
                    req["state"] = "COMPLETED"
                    for tag in req["required_tags"]:
                        counts = case["capability_counts"][tag]
                        counts[old] -= 1
                        counts["completed"] = counts.get("completed", 0)+1
        return cases, tuple(d for d in pending if d.key not in self.completed_current)

    def snapshot(self):
        with self.lock:
            result = super().snapshot()
            result.update(lifecycle_version=VERSION, completed=deepcopy(self.completed),
                          moves=deepcopy(list(self.moves.values())),
                          coverage=coverage_matrix(self.world, tuple(self.units.values()), self.clock_s).metrics())
            return result

    def recommend(self, expected_revision):
        with self.lock:
            self._check_revision(expected_revision)
            cases, pending = self._state()
            result = compare_coverage(pending, tuple(self.units.values()), self.world, self.clock_s, self.budget_s)
            rec = {"simulation": True, "revision": self.revision, "plans": {"D": result["reference"], "Dcov": result},
                   "held_slots": [{"incident_id": c["incident_id"], "slot_id": r["slot_id"]}
                                  for c in cases for r in c["requirements"] if r["state"] == "REVIEW"],
                   "reviews": [c["incident_id"] for c in cases if c["review_reason"]],
                   "reservations": list(self.reservations.values()), "config": VERSION}
            rec["recommendation_id"] = "cov-"+digest([self.session_nonce, rec])[:24]
            return deepcopy(rec)

    def _check_revision(self, expected):
        if type(expected) is not int or expected != self.revision:
            raise DomainError("CONFLICT", "Stale simulation revision")

    def _command(self, key, request, expected, reason):
        if not identifier(key) or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 200:
            raise DomainError("INVALID", "Invalid command key or reason")
        if key in self.commands:
            old, response = self.commands[key]
            if request != old:
                raise DomainError("CONFLICT", "Command key reused with different payload")
            return deepcopy(response)
        if len(self.commands) >= 512:
            raise DomainError("LIMIT", "Simulation command limit")
        self._check_revision(expected)
        return None

    def _finish(self, key, request):
        response = self.snapshot()
        self.commands[key] = (request, deepcopy(response))
        return response

    def _schedule(self, t, kind, uid, identity):
        self.events.append((t, _ORDER[kind], identity, kind, uid))

    def _drain(self):
        while True:
            due = min(self.events, default=None)
            if due is None or due[0] > self.clock_s:
                return
            if due[0] != self.clock_s:
                raise DomainError("CONFLICT", "Missed exact simulation event")
            self.events.remove(due)
            _, _, identity, kind, uid = due
            u = self.units[uid]
            if kind == "MOVE_ARRIVED":
                m = self.moves[uid]
                if m["move_id"] != identity or u.state not in {"RETURNING", "REPOSITIONING"}:
                    raise DomainError("CONFLICT", "Movement event mismatch")
                self.units[uid] = replace(u, node=m["target"], state="AVAILABLE", observed_s=self.clock_s)
                del self.moves[uid]
            else:
                r = next((r for r in self.reservations.values() if r["assignment_id"] == identity and r["unit_id"] == uid), None)
                if r is None:
                    raise DomainError("CONFLICT", "Assignment event mismatch")
                expected = {"DEPARTED": "RESERVED", "ARRIVED": "TRAVELING", "SERVICE_DURATION_ELAPSED": "AT_INCIDENT"}[kind]
                if u.state != expected:
                    raise DomainError("CONFLICT", "Unexpected lifecycle state")
                if kind == "DEPARTED":
                    self.units[uid] = replace(u, state="TRAVELING")
                elif kind == "ARRIVED":
                    self.units[uid] = replace(u, state="AT_INCIDENT", node=r["target"])
                else:
                    r["service_elapsed"] = True
            self._record(kind, unit_id=uid, lifecycle_id=identity, effective_s=self.clock_s)

    @atomic
    def advance_to(self, expected_revision, target_s):
        self._check_revision(expected_revision)
        if type(target_s) is not int or not self.clock_s < target_s <= self.horizon_s:
            raise DomainError("INVALID", "Invalid simulation advance")
        while self.clock_s < target_s:
            next_event = min((e[0] for e in self.events if e[0] > self.clock_s), default=target_s)
            next_delivery = min((e.received_s for run in self.runs.values() for e in run.deliveries
                                 if self.clock_s < e.received_s <= target_s), default=target_s)
            expiry = self._next_expiry(target_s)
            self.clock_s = min(next_event, next_delivery, expiry, target_s)
            self._drain()  # movement/service before observation admission at equal time
            if expiry == self.clock_s or any(e.received_s == self.clock_s for run in self.runs.values() for e in run.deliveries):
                self._admit()
        self._record("CLOCK_ADVANCED", effective_s=self.clock_s)
        return self.snapshot()

    def advance(self, expected_revision):
        return self.advance_to(expected_revision, min(self.clock_s+self.step_s, self.horizon_s))

    def _time_reservations(self, reservations):
        return reservations

    @atomic
    def confirm(self, expected_revision, recommendation_id, strategy, confirmation_key, reason, allow_partial):
        request = ("confirm", expected_revision, recommendation_id, strategy, reason, allow_partial)
        replay = self._command(confirmation_key, request, expected_revision, reason)
        if replay is not None:
            return replay
        if self.clock_s >= self.horizon_s or strategy not in self.strategies or type(allow_partial) is not bool:
            raise DomainError("INVALID", "Invalid confirmation")
        rec = self.recommend(expected_revision)
        if rec["recommendation_id"] != recommendation_id:
            raise DomainError("CONFLICT", "Recommendation is not current or session-local")
        plan = rec["plans"][strategy]
        if (rec["reviews"] or plan["objective"]["total_unmet"]) and not allow_partial:
            raise DomainError("CONFLICT", "Review or unmet slots require explicit partial acknowledgement")
        additions = []
        for d in plan["decisions"]:
            c = d["selected"]
            if c is None:
                continue
            key = (d["incident_id"], d["slot_id"])
            uid = c["unit_id"]
            unit = self.units[uid]
            route = shortest_path(self.world.nodes, self.edges, unit.node, d["target"])
            if (key in self.reservations or key in self.completed_current or unit.state != "AVAILABLE" or
                    unit.ready is not True or not 0 <= self.clock_s-unit.observed_s <= self.ttl_s or
                    not set(d["required_tags"]) <= set(unit.tags) or not c["eligible"] or route is None or
                    list(route[1]) != c["path"] or route[0]+unit.turnout_s != c["eta_s"]):
                raise DomainError("CONFLICT", "Bundle failed current eligibility")
            gen = self.generations.get(key, 0)
            identity = "assignment-"+digest([*key, gen])[:24]
            depart, arrive = self.clock_s+unit.turnout_s, self.clock_s+c["eta_s"]
            r = {"incident_id": key[0], "slot_id": key[1], "unit_id": uid, "assignment_id": identity,
                 "generation": gen, "target": d["target"], "origin": unit.node, "path": c["path"],
                 "eta_s": c["eta_s"], "reserved_s": self.clock_s, "depart_s": depart, "arrive_s": arrive,
                 "service_possible_s": arrive+self.service_s, "service_elapsed": False,
                 "evidence_revision": len(self.histories[key[0]]), "strategy": strategy, "reason": reason}
            additions.append(r)
        if not additions:
            raise DomainError("CONFLICT", "No new eligible reservation")
        if len({r['unit_id'] for r in additions}) != len(additions):
            raise DomainError('CONFLICT', 'Bundle reserves a unit more than once')
        additions = self._time_reservations(additions)
        for r in additions:
            uid, identity = r["unit_id"], r["assignment_id"]
            self.units[uid] = replace(self.units[uid], state="RESERVED")
            self.reservations[r["incident_id"], r["slot_id"]] = r
            self._schedule(r["depart_s"], "DEPARTED", uid, identity)
            self._schedule(r["arrive_s"], "ARRIVED", uid, identity)
            self._schedule(r["service_possible_s"], "SERVICE_DURATION_ELAPSED", uid, identity)
        self._record("BUNDLE_RESERVED", reservations=deepcopy(additions), strategy=strategy, reason=reason)
        self._drain()  # zero-turnout and same-node arrival at the exact reservation time
        return self._finish(confirmation_key, request)

    @atomic
    def complete(self, expected_revision, assignment_id, ready, key, reason):
        request = ("complete", expected_revision, assignment_id, ready, reason)
        replay = self._command(key, request, expected_revision, reason)
        if replay is not None:
            return replay
        if ready is not None and type(ready) is not bool:
            raise DomainError("INVALID", "Invalid readiness")
        found = next(((slot, r) for slot, r in self.reservations.items() if r["assignment_id"] == assignment_id), None)
        if found is None:
            raise DomainError("CONFLICT", "No owned active assignment")
        slot, r = found
        u = self.units[r["unit_id"]]
        if u.state != "AT_INCIDENT" or not r["service_elapsed"] or self.clock_s < r["service_possible_s"]:
            raise DomainError("CONFLICT", "Service duration not elapsed")
        self.completed.append({**r, "completed_s": self.clock_s, "release_reason": reason})
        self.completed_current.add(slot)
        del self.reservations[slot]
        self.units[u.unit_id] = replace(u, ready=ready, observed_s=self.clock_s,
                                       state="AVAILABLE" if ready is True else "RELEASED_PENDING" if ready is None else "OUT_OF_SERVICE")
        self._record("SERVICE_COMPLETED", assignment_id=assignment_id, reason=reason)
        self._record("RELEASED", unit_id=u.unit_id, node=u.node, readiness=ready, reason=reason)
        return self._finish(key, request)

    @atomic
    def reposition(self, expected_revision, uid, target, key, reason):
        request = ("move", expected_revision, uid, target, reason)
        replay = self._command(key, request, expected_revision, reason)
        if replay is not None:
            return replay
        u = self.units.get(uid)
        if (self.clock_s >= self.horizon_s or u is None or u.state != "AVAILABLE" or u.ready is not True or
                not 0 <= self.clock_s-u.observed_s <= self.ttl_s or target not in self.xy or target == u.node):
            raise DomainError("CONFLICT", "Cannot reposition current unit")
        route = shortest_path(self.world.nodes, self.edges, u.node, target)
        if route is None or route[0] <= 0:
            raise DomainError("INVALID", "No directed reposition route")
        identity = "move-"+digest([uid, key, self.clock_s])[:24]
        self.moves[uid] = {"move_id": identity, "unit_id": uid, "origin": u.node, "target": target,
                           "path": list(route[1]), "depart_s": self.clock_s, "arrive_s": self.clock_s+route[0]}
        self.units[uid] = replace(u, state="RETURNING" if target in self.world.stations else "REPOSITIONING")
        self._schedule(self.clock_s+route[0], "MOVE_ARRIVED", uid, identity)
        self._record("MOVE_STARTED", **self.moves[uid], reason=reason)
        return self._finish(key, request)

    @atomic
    def status(self, expected_revision, uid, ready, key, reason):
        request = ("status", expected_revision, uid, ready, reason)
        replay = self._command(key, request, expected_revision, reason)
        if replay is not None:
            return replay
        u = self.units.get(uid)
        if ((ready is not None and type(ready) is not bool) or u is None or
                u.state not in {"AVAILABLE", "OUT_OF_SERVICE", "RELEASED_PENDING"}):
            raise DomainError("CONFLICT", "Invalid idle status report")
        self.units[uid] = replace(u, ready=ready, observed_s=self.clock_s,
                                 state="AVAILABLE" if ready is True else "RELEASED_PENDING" if ready is None else "OUT_OF_SERVICE")
        self._record("STATUS_REPORTED", unit_id=uid, readiness=ready, reason=reason)
        return self._finish(key, request)

    @atomic
    def reopen(self, expected_revision, incident_id, slot_id, key, reason):
        request = ("reopen", expected_revision, incident_id, slot_id, reason)
        replay = self._command(key, request, expected_revision, reason)
        if replay is not None:
            return replay
        slot = (incident_id, slot_id)
        if slot not in self.completed_current or slot in self.reservations or incident_id not in self.journals:
            raise DomainError("CONFLICT", "No completed slot generation")
        _, demands, review = self._project(incident_id)
        if review or slot not in {d.key for d in demands}:
            raise DomainError("CONFLICT", "Current evidence does not permit reopening")
        self.completed_current.remove(slot)
        self.generations[slot] = self.generations.get(slot, 0)+1
        self._record("SLOT_REOPENED", incident_id=incident_id, slot_id=slot_id, generation=self.generations[slot], reason=reason)
        return self._finish(key, request)


def create_coverage_session(threshold_s=30, weights=None, budget_s=10, service_s=10, future_activity="HIGH", future_onset=30, future_target="R"):
    world, units = load_world(threshold_s=threshold_s, weights=weights)
    runs = (observed_case("initial", "X", 0), observed_case("later", future_target, future_onset, future_activity))
    return CoverageSession(world, units, runs, service_s=service_s, budget_s=budget_s)

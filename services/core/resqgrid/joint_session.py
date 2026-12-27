"""Session-local multi-incident state. Only admitted observables enter allocation."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
from threading import RLock
from .allocation import Demand, compare, STRATEGIES
from .domain import DomainError, Unit, Edge, digest, identifier
from .intelligence import passport
from .progression import ObservableRun, generate_run, load_scenarios

POLICY = "fictional-multi-slot-v1"
FIXTURE = Path(__file__).resolve().parents[3] / "datasets" / "phase3a.json"


def create_joint(seed: int):
    data = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
    if data["schema_version"] != 1 or data["provenance"] != "SYNTHETIC":
        raise DomainError("INVALID", "Invalid joint fixture")
    runs = []
    for family, site in zip(data["families"], data["sites"], strict=True):
        run = generate_run(load_scenarios(), family, seed)
        # Explicit admission projection relocates only the fictional preplan report.
        deliveries = tuple(replace(e, value=site, event_id="event-"+digest([e.event_id, site])[:20])
                           if e.field == "location" else e for e in run.deliveries)
        runs.append(replace(run, deliveries=deliveries))
    return JointSession(tuple(runs), tuple(Unit(**{**u, "tags": tuple(u["tags"])}) for u in data["units"]),
                        tuple(Edge(**e) for e in data["edges"]),
                        {k: tuple(v) for k, v in data["coordinates_m"].items()}, data["ttl_s"])


class JointSession:
    def __init__(self, runs: tuple[ObservableRun, ...], units: tuple[Unit, ...],
                 edges: tuple[Edge, ...], xy: dict[str, tuple[int, int]], ttl_s: int):
        if (not 1 <= len(runs) <= 4 or len({r.incident_id for r in runs}) != len(runs)
                or len({(r.step_s, r.horizon_s) for r in runs}) != 1
                or len({u.unit_id for u in units}) != len(units)):
            raise DomainError("INVALID", "Invalid bounded joint world")
        self.runs = {r.incident_id: r for r in runs}  # sealed observation schedules, not hidden truth
        self.units = {u.unit_id: u for u in units}
        self.edges, self.xy, self.ttl_s = edges, xy, ttl_s
        self.step_s, self.horizon_s = runs[0].step_s, runs[0].horizon_s
        self.clock_s = self.revision = 0
        self.journals = {r.incident_id: {} for r in runs}
        self.histories = {r.incident_id: [] for r in runs}
        self.reservations = {}
        self.confirmations = {}
        self.audit = []
        self.lock = RLock()
        self._admit()

    def _record(self, kind, **details):
        self.revision += 1
        self.audit.append({"revision": self.revision, "sim_s": self.clock_s, "kind": kind, **details})

    def _admit(self):
        due = sorted((e for r in self.runs.values() for e in r.deliveries if e.received_s <= self.clock_s),
                     key=lambda e: (e.received_s, e.field != "alarm", e.incident_id, e.event_id))
        for e in due:
            journal = self.journals[e.incident_id]
            if e.event_id not in journal:
                if not journal and e.field != "alarm":
                    raise DomainError("INVALID", "Alarm must precede observations")
                journal[e.event_id] = e
                self._record("OBSERVATION_ACCEPTED", incident_id=e.incident_id, event_id=e.event_id)
        for iid in sorted(self.runs):
            if self.journals[iid]:
                self._record_projection(iid)

    def _record_projection(self, iid):
        view, _, review = self._project(iid)
        self.histories[iid].append({"evidence_revision": len(self.histories[iid])+1, "sim_s": self.clock_s,
            "resource_requirements": view["resource_requirements"], "review_reason": review,
            "assertions": {k: {"value": a["value"], "status": a["status"]} for k, a in view["assertions"].items()}})

    def _project(self, iid):
        run = self.runs[iid]
        view = passport(tuple(self.journals[iid].values()), self.clock_s, run.live_ttl_s, run.static_ttl_s)
        base, support = view["resource_requirements"]
        location = view["assertions"]["location"]["value"]
        high = support["status"] == "CONFIRMED"
        # Separate vehicles, never let a multi-tag unit satisfy both slots.
        slots = []
        if base["status"] == "CONFIRMED" and location in self.xy:
            slots.append(Demand(iid, "base", ("CAP_BASE",), location, high, tuple(base["evidence_ids"] + support["evidence_ids"])))
        if high and location in self.xy:
            slots.append(Demand(iid, "support", ("CAP_SUPPORT_A",), location, True, tuple(support["evidence_ids"])))
        review = None
        if not slots or support["status"] in {"POTENTIAL", "NEEDS_REVIEW"}:
            review = "Unresolved location or capability evidence; new allocation withheld pending review"
        return view, tuple(slots), review

    def _state(self):
        cases, pending = [], []
        for iid in sorted(self.runs):
            if not self.journals[iid]:
                continue
            view, slots, review = self._project(iid)
            existing = [r for (case, _), r in self.reservations.items() if case == iid]
            active = {s.key for s in slots}
            retained = []
            for r in existing:
                key = (iid, r["slot_id"])
                retained.append({**r, "current_requirement": key in active})
            requirements = []
            for s in slots:
                confirmed = s.key in self.reservations
                requirements.append({**asdict(s), "state": "RESERVED" if confirmed else "REVIEW" if review else "PENDING"})
                if not confirmed and not review:
                    pending.append(s)
            counts = {}
            for requirement in requirements:
                for tag in requirement["required_tags"]:
                    counts.setdefault(tag, {"required": 0, "reserved": 0, "pending": 0, "review": 0})
                    counts[tag]["required"] += 1
                    counts[tag][requirement["state"].lower()] += 1
            cases.append({"incident_id": iid, "scenario_id": self.runs[iid].scenario_id,
                          "evidence_revision": len(self.histories[iid]), "passport": view,
                          "observations": [asdict(e) for e in self.journals[iid].values()],
                          "requirements": requirements, "capability_counts": counts, "review_reason": review,
                          "reservations": retained, "history": self.histories[iid],
                          "re_review_needed": bool(existing and (review or any(r["evidence_revision"] != len(self.histories[iid]) for r in existing)))})
        return cases, tuple(pending)

    def snapshot(self):
        with self.lock:
            cases, _ = self._state()
            return deepcopy({"simulation": True, "revision": self.revision, "sim_s": self.clock_s,
                             "step_s": self.step_s, "horizon_s": self.horizon_s, "policy_version": POLICY,
                             "incidents": cases, "units": [asdict(u) for u in sorted(self.units.values(), key=lambda u: u.unit_id)],
                             "audit": self.audit})

    def advance(self, expected_revision):
        with self.lock:
            if expected_revision != self.revision or self.clock_s >= self.horizon_s:
                raise DomainError("CONFLICT", "State changed or horizon reached")
            self.clock_s += self.step_s
            self._record("SIMULATION_STEP")
            self._admit()
            return self.snapshot()

    def recommend(self, expected_revision):
        with self.lock:
            if expected_revision != self.revision:
                raise DomainError("CONFLICT", "State changed; refresh comparison")
            cases, pending = self._state()
            plans = compare(pending, tuple(self.units.values()), tuple(self.xy), self.edges,
                            self.xy, self.clock_s, self.ttl_s)
            reviews = [{"incident_id": c["incident_id"], "reason": c["review_reason"],
                        "requirements": c["passport"]["resource_requirements"],
                        "withheld_confirmed_slots": [s["slot_id"] for s in c["requirements"] if s["state"] == "REVIEW"]}
                       for c in cases if c["review_reason"]]
            result = {"simulation": True, "revision": self.revision, "policy_version": POLICY,
                      "plans": plans, "reviews": reviews, "existing_reservations": list(self.reservations.values())}
            result["recommendation_id"] = "joint-"+digest(result)[:24]
            return deepcopy(result)

    def confirm(self, expected_revision, recommendation_id, strategy, confirmation_key, reason, allow_partial):
        if (strategy not in STRATEGIES or not identifier(confirmation_key) or
                not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 200 or type(allow_partial) is not bool):
            raise DomainError("INVALID", "Invalid simulated confirmation")
        request = (expected_revision, recommendation_id, strategy, reason, allow_partial)
        with self.lock:
            if confirmation_key in self.confirmations:
                old, response = self.confirmations[confirmation_key]
                if request != old:
                    raise DomainError("CONFLICT", "Confirmation key reused with different request")
                return deepcopy(response)
            rec = self.recommend(expected_revision)
            if rec["recommendation_id"] != recommendation_id:
                raise DomainError("CONFLICT", "Recommendation is not current")
            plan = rec["plans"][strategy]
            if (rec["reviews"] or plan["objective"]["total_unmet"]) and not allow_partial:
                raise DomainError("CONFLICT", "Unmet or review demand requires explicit partial confirmation")
            # Stage all mutations; never write any unit or slot until the bundle is validated.
            units, reservations = dict(self.units), dict(self.reservations)
            additions = []
            for d in plan["decisions"]:
                if not d["selected"]:
                    continue
                c = d["selected"]
                uid, key = c["unit_id"], (d["incident_id"], d["slot_id"])
                unit = units[uid]
                if (not c["eligible"] or key in reservations or unit.state != "AVAILABLE" or
                        not set(d["required_tags"]).issubset(unit.tags) or unit.ready is not True or
                        not 0 <= self.clock_s-unit.observed_s <= self.ttl_s):
                    raise DomainError("CONFLICT", "Bundle failed eligibility or uniqueness check")
                units[uid] = replace(unit, state="RESERVED")
                record = {"incident_id": key[0], "slot_id": key[1], "unit_id": uid,
                          "eta_s": c["eta_s"], "path": c["path"], "reason": reason,
                          "strategy": strategy, "revision": self.revision+1,
                          "evidence_revision": len(self.histories[key[0]])}
                reservations[key] = record
                additions.append(record)
            if not additions:
                raise DomainError("CONFLICT", "No new eligible reservation")
            self.units, self.reservations = units, reservations
            self._record("BUNDLE_RESERVED", strategy=strategy, recommendation_id=recommendation_id,
                         partial=bool(rec["reviews"] or plan["objective"]["total_unmet"]),
                         unmet=plan["objective"]["total_unmet"], review_incidents=[r["incident_id"] for r in rec["reviews"]],
                         reservations=additions, reason=reason)
            response = self.snapshot()
            self.confirmations[confirmation_key] = (request, deepcopy(response))
            return response

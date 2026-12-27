import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from fastapi.testclient import TestClient
from resqgrid.allocation import Demand, candidate_matrix, solve, compare, OBJECTIVE
from resqgrid.allocation_oracle import oracle, random_instance, instance
from resqgrid.domain import Unit, Edge, DomainError
from resqgrid.joint_session import create_joint, JointSession
from resqgrid.api import app


class AllocationTests(unittest.TestCase):
    def test_independent_oracle_64_seeds(self):
        for seed in range(20261227, 20261291):
            with self.subTest(seed=seed):
                args = random_instance(seed)
                ds = args[0]
                matrix = candidate_matrix(*args)
                result = solve(ds, matrix, "D")
                self.assertEqual(result["status"], "OPTIMAL")
                self.assertEqual((tuple(result["objective"][n] for n in OBJECTIVE), tuple(result["tie_key"])), oracle(ds, matrix))
                self.assertEqual(result, solve(tuple(reversed(ds)), matrix, "D"))

    def test_cases(self):
        for case in ("equal", "suboptimal", "scarce", "insufficient"):
            plans = compare(*instance(case))
            for p in plans.values():
                ids = [d["selected"]["unit_id"] for d in p["decisions"] if d["selected"]]
                self.assertEqual(len(ids), len(set(ids)))
                for d in p["decisions"]:
                    if d["selected"]:
                        self.assertTrue(d["selected"]["eligible"])
            if case == "equal":
                self.assertEqual(len({tuple(p["objective"].values()) for p in plans.values()}), 1)
            if case == "suboptimal":
                self.assertEqual(plans["B"]["objective"]["total_eta_s"], 52)
                self.assertEqual(plans["D"]["objective"]["total_eta_s"], 7)
            if case == "scarce":
                self.assertEqual(plans["A"]["objective"]["total_unmet"], 1)
                self.assertEqual(plans["D"]["objective"]["total_unmet"], 0)
            if case == "insufficient":
                self.assertEqual(plans["D"]["objective"]["total_unmet"], 2)
                self.assertEqual(plans["D"]["objective"]["high_priority_unmet"], 1)

    def test_limit_and_tie(self):
        ds, us, nodes, edges, xy, now, ttl = instance("suboptimal")
        matrix = candidate_matrix(ds, us, nodes, edges, xy, now, ttl)
        limited = solve(ds, matrix, "D", 1)
        self.assertEqual(limited["status"], "FEASIBLE_LIMIT")
        self.assertEqual(limited["objective"], solve(ds, matrix, "C")["objective"])
        tied = tuple(replace(e, cost_s=5) for e in edges)
        p = compare(ds, us, nodes, tied, xy, now, ttl)
        self.assertEqual(p["D"]["tie_key"], ["u0", "u1"])

    def test_shared_eligibility(self):
        ds, us, nodes, edges, xy, now, ttl = instance("suboptimal")
        for unit in (replace(us[0], state="RESERVED"), replace(us[0], ready=None), replace(us[0], tags=()), replace(us[0], observed_s=1)):
            for plan in compare(ds, (unit, us[1]), nodes, edges, xy, now, ttl).values():
                self.assertTrue(all(not d["candidates"][0]["eligible"] for d in plan["decisions"]))
        for p in compare(ds, us, nodes, tuple(replace(e, closed=True) for e in edges), xy, now, ttl).values():
            self.assertEqual(p["objective"]["total_unmet"], 2)

    def test_repeated_capability_count_requires_distinct_units(self):
        ds, us, nodes, edges, xy, now, ttl = instance("equal")
        repeated = (ds[0], replace(ds[0], slot_id="base-2"))
        plans = compare(repeated, us, nodes, edges, xy, now, ttl)
        self.assertEqual(plans["D"]["objective"]["total_unmet"], 0)
        self.assertEqual(set(plans["D"]["tie_key"]), {"u0", "u1"})
        limited = compare(repeated, us[:1], nodes, edges, xy, now, ttl)
        self.assertEqual(limited["D"]["objective"]["total_unmet"], 1)

    def test_multi_tag_not_double_counted(self):
        ds, us, nodes, edges, xy, now, ttl = instance("insufficient")
        p = compare(ds, (replace(us[0], tags=("CAP_BASE", "CAP_SUPPORT_A")),), nodes, edges, xy, now, ttl)
        self.assertTrue(all(sum(d["selected"] is not None for d in plan["decisions"]) == 1 for plan in p.values()))


class JointTests(unittest.TestCase):
    def setUp(self):
        self.s = create_joint(42)

    def step_to(self, t):
        while self.s.clock_s < t:
            self.s.advance(self.s.revision)

    def test_evidence_and_preservation(self):
        self.assertEqual(len(self.s.snapshot()["incidents"]), 2)
        self.assertEqual(len(self.s.recommend(self.s.revision)["reviews"]), 2)
        self.step_to(10)
        r = self.s.recommend(self.s.revision)
        snap = self.s.confirm(self.s.revision, r["recommendation_id"], "D", "key", "review", False)
        original = dict(self.s.reservations)
        self.assertEqual(len(original), 2)
        self.step_to(40)
        rec = self.s.recommend(self.s.revision)
        self.assertEqual(self.s.reservations, original)
        self.assertTrue(any(c["re_review_needed"] for c in self.s.snapshot()["incidents"]))
        self.assertEqual(sum(r["slot_id"]=="base" for r in original.values()), 2)
        self.assertTrue(any(d["slot_id"]=="support" for d in rec["plans"]["D"]["decisions"]))
        self.assertTrue(all(c["evidence_revision"]==5 for c in self.s.snapshot()["incidents"]))
        self.assertEqual(len(snap["incidents"]), 2)

    def test_atomic_stale_concurrent_idempotency(self):
        self.step_to(10)
        r = self.s.recommend(self.s.revision)
        rev = self.s.revision
        def attempt(key, strategy):
            try:
                return self.s.confirm(rev, r["recommendation_id"], strategy, key, "review", False)
            except DomainError as e:
                return e.code
        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = list(pool.map(lambda x: attempt(*x), (("k1", "D"), ("k2", "A"))))
        self.assertEqual(sum(isinstance(v, dict) for v in (a,b)), 1)
        sid, strategy = ("k1","D") if isinstance(a,dict) else ("k2","A")
        self.assertEqual(attempt(sid,strategy), a if isinstance(a,dict) else b)
        self.assertEqual(len(self.s.reservations), 2)
        self.assertEqual(sum(u.state=="RESERVED" for u in self.s.units.values()), 2)

    def test_partial_rollback_and_stale(self):
        self.step_to(50)
        r = self.s.recommend(self.s.revision)
        before = self.s.snapshot()
        with self.assertRaises(DomainError):
            self.s.confirm(self.s.revision, r["recommendation_id"], "D", "key", "review", False)
        self.assertEqual(before, self.s.snapshot())
        self.s.advance(self.s.revision)
        with self.assertRaises(DomainError):
            self.s.confirm(before["revision"], r["recommendation_id"], "D", "key", "review", True)
        self.assertEqual(len(self.s.reservations), 0)
        r = self.s.recommend(self.s.revision)
        # At t60 warehouse has high; t50 both may be in review, no new plan.
        self.step_to(60)
        r = self.s.recommend(self.s.revision)
        self.s.confirm(self.s.revision, r["recommendation_id"], "D", "partial", "explicit partial", True)
        self.assertGreater(len(self.s.reservations), 0)

    def test_bundle_rollback_on_second_invalid_assignment(self):
        from unittest.mock import patch
        self.step_to(10)
        rec = self.s.recommend(self.s.revision)
        decisions = rec["plans"]["D"]["decisions"]
        # Inject a corrupted internal plan only in this invariant test:
        # the first staged unit is valid; the second repeats it.
        decisions[1]["selected"] = dict(decisions[0]["selected"])
        before = self.s.snapshot()
        with patch.object(self.s, "recommend", return_value=rec):
            with self.assertRaises(DomainError):
                self.s.confirm(self.s.revision, rec["recommendation_id"], "D", "rollback", "review", False)
        self.assertEqual(self.s.snapshot(), before)
        self.assertFalse(self.s.reservations)

    def test_future_isolation_and_replay(self):
        other = create_joint(42)
        self.assertEqual(other.snapshot(), self.s.snapshot())
        # Change only not-yet-admitted evidence; plans before delivery must be identical.
        iid = next(iter(other.runs))
        run = other.runs[iid]
        events = tuple(replace(e, value="alternate fictional cause") if e.field=="cause" and e.received_s>0 else e for e in run.deliveries)
        other.runs[iid] = replace(run, deliveries=events)
        self.assertEqual(other.recommend(0+other.revision), self.s.recommend(self.s.revision))
        fresh = create_joint(42)
        for _ in range(6):
            self.s.advance(self.s.revision)
            fresh.advance(fresh.revision)
            self.assertEqual(self.s.snapshot(), fresh.snapshot())
            self.assertEqual(self.s.recommend(self.s.revision), fresh.recommend(fresh.revision))
        self.assertNotIn("deliveries", str(self.s.snapshot()))
        self.assertNotIn("initial_activity", str(self.s.snapshot()))

    def test_api_contract_session_scoping(self):
        client = TestClient(app)
        a = client.post("/api/joint-sessions", json={"seed":42}).json()
        self.assertEqual(client.post("/api/joint-sessions", json={"seed":-1}).status_code, 422)
        url = "/api/joint-sessions/"+a["session_id"]
        snap = client.post(url+"/step", json={"expected_revision":a["snapshot"]["revision"]}).json()
        r = client.post(url+"/compare", json={"expected_revision":snap["revision"]}).json()
        payload = {"expected_revision":snap["revision"], "recommendation_id":r["recommendation_id"],
                   "strategy":"D","confirmation_key":"browser","reason":"review","allow_partial":False}
        response = client.post(url+"/confirm", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(sum(len(c["reservations"]) for c in response.json()["incidents"]), 2)
        repeat = client.post(url+"/confirm", json=payload)
        self.assertEqual(repeat.json(), response.json())
        self.assertEqual(client.post(url+"/compare", json={"expected_revision":snap["revision"]}).status_code, 409)
        new = client.post("/api/joint-sessions", json={"seed":42, "replace_session_id":a["session_id"]}).json()
        self.assertEqual(client.post(url+"/confirm", json=payload).status_code,404)
        self.assertEqual(client.post("/api/joint-sessions/"+new["session_id"]+"/confirm",json=payload).status_code,409)


if __name__ == "__main__":
    unittest.main()

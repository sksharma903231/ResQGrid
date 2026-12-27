import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fastapi.testclient import TestClient
from resqgrid.api import app
from resqgrid.coverage_api import registry


class CoverageAPI(unittest.TestCase):
    def setUp(self):
        registry.clear()
        self.client = TestClient(app)

    def post(self, path, data, status=200):
        response = self.client.post("/api/coverage-sessions" + path, json=data)
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def start(self, mode="LOCAL_CELL"):
        return self.post("", {"index_mode": mode}, 201)

    def advance(self, sid, state, time):
        return self.post(f"/{sid}/advance", {"expected_revision": state["revision"], "target_s": time})

    def compare(self, sid, state):
        return self.post(f"/{sid}/compare", {"expected_revision": state["revision"]})

    def confirm_body(self, state, proposal):
        return {"expected_revision": state["revision"], "recommendation_id": proposal["recommendation_id"],
                "key": "test-confirm", "reason": "Fictional review", "strategy": "Dcov", "allow_partial": True}

    def test_lifecycle_map_replay(self):
        r = self.start()
        sid, state = r["session_id"], r["snapshot"]
        self.assertEqual(state["map"]["index_mode"], "LOCAL_CELL")
        self.assertEqual([c["incident_id"] for c in state["incidents"]], ["initial"])
        self.assertTrue(all(c["boundary_m"] is None for c in state["map"]["cells"]))
        state = self.advance(sid, state, 1)
        p = self.compare(sid, state)
        self.assertEqual(p["plans"]["D"]["objective"]["total_eta_s"], 12)
        cov = p["plans"]["Dcov"]
        self.assertEqual(cov["aggregate_delta_eta_s"], 3)
        self.assertEqual(cov["baseline_coverage_after"]["covered_weight"], 2)
        self.assertEqual(cov["coverage_after"]["covered_weight"], 5)
        start = state
        state = self.post(f"/{sid}/confirm", self.confirm_body(state, p))
        self.assertEqual(state["coverage"]["covered_weight"], 5)
        r = state["incidents"][0]["reservations"][0]
        self.assertEqual(r["unit_id"], "U2")
        state = self.advance(sid, state, 9)
        u = next(u for u in state["map"]["vehicles"] if u["unit_id"] == "U2")
        self.assertEqual(u["state"], "TRAVELING")
        self.assertAlmostEqual(u["position_m"][0], 200-100*6/13)
        self.assertAlmostEqual(u["position_m"][1], 100*6/13)
        body = {"expected_revision": state["revision"], "assignment_id": r["assignment_id"],
                "ready": True, "key": "release", "reason": "Fictional service review"}
        self.post(f"/{sid}/complete", body, 409)
        state = self.advance(sid, state, 26)
        state = self.post(f"/{sid}/complete", {**body, "expected_revision": state["revision"]})
        self.assertEqual(state["completed"][0]["completed_s"], 26)
        state = self.post(f"/{sid}/move", {"expected_revision": state["revision"], "unit_id": "U2",
                                            "target": "S2", "key": "return", "reason": "Fictional return"})
        state = self.advance(sid, state, 31)
        self.assertEqual([c["incident_id"] for c in state["incidents"]], ["initial", "later"])
        state = self.advance(sid, state, 42)
        u = next(u for u in state["map"]["vehicles"] if u["unit_id"] == "U2")
        self.assertEqual((u["state"], u["position_m"], u["observed_s"]), ("AVAILABLE", [200,0], 42))
        reset = self.post(f"/{sid}/reset", {"expected_revision": state["revision"]}, 201)
        self.assertEqual(self.client.get(f"/api/coverage-sessions/{sid}").status_code, 404)
        self.assertEqual(self.advance(reset["session_id"], reset["snapshot"], 1), start)

    def test_concurrent_stale_and_isolated(self):
        r = self.start()
        sid = r["session_id"]
        state = self.advance(sid, r["snapshot"], 1)
        p = self.compare(sid, state)
        body = self.confirm_body(state,p)
        def attempt(key):
            return self.client.post(f"/api/coverage-sessions/{sid}/confirm", json={**body,"key":key})
        with ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(attempt, ["a","b"]))
        self.assertEqual(sorted(r.status_code for r in responses), [200,409])
        good = "a" if responses[0].status_code == 200 else "b"
        self.assertEqual(attempt(good).json(), next(r.json() for r in responses if r.status_code == 200))
        other = self.start()
        s = self.advance(other["session_id"], other["snapshot"], 1)
        self.post(f"/{other['session_id']}/confirm", {**body,"expected_revision":s["revision"]},409)
        self.post(f"/{sid}/reset", {"expected_revision":state["revision"]},409)

    def test_completion_is_session_bound_even_at_identical_revision(self):
        def reserved(strategy):
            world = self.start()
            sid = world["session_id"]
            state = self.advance(sid, world["snapshot"], 1)
            body = self.confirm_body(state, self.compare(sid, state))
            state = self.post(f"/{sid}/confirm", {**body, "strategy": strategy})
            return sid, self.advance(sid, state, 26)

        _, first = reserved("D")
        sid, other = reserved("Dcov")
        self.assertEqual(first["revision"], other["revision"])
        wrong = first["map"]["routes"][0]
        right = other["map"]["routes"][0]
        self.assertNotEqual(wrong["unit_id"], right["unit_id"])
        body = {"expected_revision": other["revision"], "assignment_id": wrong["assignment_id"],
                "ready": True, "key": "review", "reason": "Mixed-up tab"}
        self.post(f"/{sid}/complete", body, 409)
        self.assertEqual(self.client.get(f"/api/coverage-sessions/{sid}").json(), other)
        self.assertEqual(self.compare(sid, other)["reservations"][0]["assignment_id"], right["assignment_id"])
        good = {**body, "assignment_id": right["assignment_id"]}
        released = self.post(f"/{sid}/complete", good)
        self.assertEqual(released, self.post(f"/{sid}/complete", good))
        self.assertEqual(released["completed"][0]["assignment_id"], right["assignment_id"])

    def test_held_demand_and_stale_fleet_are_explicit(self):
        r = self.start()
        sid = r["session_id"]
        state = self.advance(sid, r["snapshot"], 22)
        rec = self.compare(sid, state)
        self.assertEqual(rec["plans"]["D"]["objective"]["total_unmet"], 0)
        self.assertEqual(rec["held_slots"], [{"incident_id": "initial", "slot_id": "base"}])
        state = self.advance(sid, state, 121)
        self.assertTrue(all(not u["dispatchable"] for u in state["map"]["vehicles"]))
        self.assertEqual(state["coverage"]["covered_weight"], 0)

    def test_explicit_blocked_runtime_fallback(self):
        blocked = {"status": "ENVIRONMENT_BLOCKED", "version": None, "detail": "Injected test condition"}
        with patch("resqgrid.coverage_api.h3_runtime", return_value=blocked):
            r = self.start("AUTO")
        self.assertEqual(r["snapshot"]["map"]["index_mode"], "LOCAL_CELL")
        self.assertEqual(r["snapshot"]["map"]["h3_runtime"], blocked)
        self.assertTrue(all(c["index"].startswith("local-") and c["boundary_m"] is None
                            for c in r["snapshot"]["map"]["cells"]))
        reset = self.post(f"/{r['session_id']}/reset", {"expected_revision": r["snapshot"]["revision"]}, 201)
        self.assertEqual(reset["snapshot"], r["snapshot"])

    def test_validation_and_runtime(self):
        self.post("", {"threshold_s":0},422)
        self.post("", {"index_mode":"fake"},422)
        self.post("", {"budget_s":True},422)
        r=self.start("AUTO")
        m=r["snapshot"]["map"]
        if os.environ.get("RESQGRID_REQUIRE_H3")=="1":
            self.assertEqual(m["index_mode"],"H3")
        if m["index_mode"]=="H3":
            self.assertTrue(all(c["boundary_m"] for c in m["cells"]))
        else:
            self.assertNotEqual(m["h3_runtime"]["status"],"AVAILABLE")
            self.post("",{"index_mode":"H3"},400)
        self.post(f"/{r['session_id']}/advance",{"expected_revision":r["snapshot"]["revision"],"target_s":0},422)
        data=self.client.get("/api/coverage-sessions/experiments/recorded").json()
        self.assertEqual(len(data["trajectories"]),5)
        for t in data["trajectories"]:
            self.assertEqual(t["pair"][0]["input_sha256"],t["pair"][1]["input_sha256"])

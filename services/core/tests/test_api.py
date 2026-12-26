"""Phase 2A HTTP contracts; tests do not contact external services."""
import unittest
from concurrent.futures import ThreadPoolExecutor
try:
    from fastapi.testclient import TestClient
except ModuleNotFoundError:
    TestClient = None
else:
    from resqgrid.api import app, sessions, sessions_lock


@unittest.skipIf(TestClient is None, "FastAPI/httpx unavailable")
class ApiContract(unittest.TestCase):
    def setUp(self):
        with sessions_lock:
            sessions.clear()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def new_session(self):
        result = self.client.post("/api/sessions")
        self.assertEqual(result.status_code, 201, result.text)
        return "/api/sessions/" + result.json()["session_id"]

    def generate(self, path, seed=42):
        result = self.client.post(path + "/generate", json={"seed": seed})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertNotIn("hidden_truth", result.text)
        return result.json()["events"]

    def ingest(self, path, events):
        for event in events:
            response = self.client.post(path + "/incidents", json=event)
            self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def incident(self, path, state):
        return path + "/incidents/" + state["passport"]["incident_id"]

    def recommend(self, path, state):
        response = self.client.post(self.incident(path, state) + "/recommend", json={"expected_revision": state["revision"]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("hidden_truth", response.text)
        return response.json()

    def confirmation(self, rec, key):
        return {"expected_revision": rec["revision"], "recommendation_id": rec["recommendation_id"],
                "confirmation_key": key, "reason": "Simulated review"}

    def test_incident_to_confirm(self):
        path = self.new_session()
        state = self.ingest(path, self.generate(path))
        self.assertEqual(state["passport"]["assertions"]["cause"]["status"], "SUSPECTED")
        self.assertEqual(state["passport"]["assertions"]["assistance_count"]["status"], "UNKNOWN")
        self.assertEqual(state["passport"]["severity_estimate"]["status"], "INFERRED")
        self.assertNotIn("hidden_truth", str(state))
        rec = self.recommend(path, state)
        self.assertEqual(rec["selected"]["eta_s"], 37)
        rejected = {c["unit_id"]: c["reason"] for c in rec["candidates"] if not c["eligible"]}
        self.assertEqual(rejected, {"SIM-03": "Unit unavailable", "SIM-04": "Missing required fictional capability"})
        payload = self.confirmation(rec, "test-confirm")
        response = self.client.post(self.incident(path, state) + "/confirm", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["assignment"]["unit_id"], "SIM-02")
        self.assertEqual(data["audit"][-1]["kind"], "SIMULATED_RESERVATION")
        self.assertEqual(self.client.post(self.incident(path, state) + "/confirm", json=payload).json(), data)

    def test_invalid_inputs_and_duplicates(self):
        path = self.new_session()
        for invalid_seed in (-1, True, "42", 2147483648):
            self.assertEqual(self.client.post(path + "/generate", json={"seed":invalid_seed}).status_code, 422)
        alarm = self.generate(path)[0]
        first = self.ingest(path, [alarm])
        self.assertEqual(self.ingest(path, [alarm]*10), first)
        for invalid in ({**alarm, "extra":"test"}, {**alarm,"received_s":-1}, {**alarm,"value":"true"}):
            self.assertEqual(self.client.post(path + "/incidents", json=invalid).status_code, 422)
        self.assertEqual(self.client.post(path + "/incidents", json={**alarm,"source_id":"different"}).status_code, 409)
        self.assertEqual(self.client.get(self.incident(path, first)).json(), first)
        self.assertEqual(self.recommend(path, first)["status"], "REVIEW_REQUIRED")
        self.assertEqual(self.client.get(path + "/incidents/missing").status_code, 404)

    def test_reset_replay_isolated(self):
        path = self.new_session()
        events = self.generate(path)
        first = self.ingest(path, events)
        rec = self.recommend(path, first)
        self.assertEqual(self.client.post(self.incident(path, first)+"/confirm", json=self.confirmation(rec,"before-reset")).status_code, 200)
        response = self.client.post(path + "/reset")
        self.assertEqual(response.status_code, 201)
        replacement = "/api/sessions/" + response.json()["session_id"]
        self.assertNotEqual(path, replacement)
        self.assertEqual(self.client.get(self.incident(path, first)).status_code, 404)
        self.assertEqual(self.generate(replacement), events)
        again = self.ingest(replacement, events)
        self.assertEqual(again, first)
        repeated = self.recommend(replacement, again)
        self.assertNotEqual(repeated.pop("recommendation_id"), rec["recommendation_id"])
        self.assertEqual(repeated, {k:v for k,v in rec.items() if k!="recommendation_id"})
        self.assertEqual(self.client.post(self.incident(replacement,again)+"/confirm", json=self.confirmation(rec,"old-rec")).status_code,409)

    def test_racing_confirmations_and_no_eligible(self):
        path = self.new_session()
        state_a = self.ingest(path, self.generate(path, 42))
        state_b = self.ingest(path, self.generate(path, 43))
        state_a = self.client.get(self.incident(path,state_a)).json()
        rec_a, rec_b = self.recommend(path,state_a), self.recommend(path,state_b)
        self.assertEqual(rec_a["selected"]["unit_id"],rec_b["selected"]["unit_id"])
        def confirm(args):
            state, rec, key = args
            with TestClient(app) as client:
                return client.post(self.incident(path,state)+"/confirm", json=self.confirmation(rec,key)).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(confirm, [(state_a,rec_a,"race-a"),(state_b,rec_b,"race-b")])),[200,409])
        snapshots = [self.client.get(self.incident(path,s)).json() for s in (state_a,state_b)]
        waiting = next(s for s in snapshots if s["assignment"] is None)
        remaining = self.recommend(path, waiting)
        self.assertEqual(remaining["selected"]["unit_id"], "SIM-01")
        self.assertEqual(confirm((waiting,remaining,"second")),200)
        third = self.ingest(path,self.generate(path,44))
        rec_c = self.recommend(path,third)
        self.assertEqual(rec_c["status"],"NO_ELIGIBLE")
        self.assertIsNone(rec_c["selected"])
        self.assertEqual(confirm((third,rec_c,"invalid")),409)

    def test_cross_session_recommendation_rejected(self):
        one, two = self.new_session(), self.new_session()
        state = self.ingest(one,self.generate(one))
        other = self.ingest(two,self.generate(two))
        self.assertEqual(state,other)
        rec = self.recommend(one,state)
        response = self.client.post(self.incident(two,state)+"/confirm", json=self.confirmation(rec,"cross-session"))
        self.assertEqual(response.status_code,409)
        self.assertIsNone(self.client.get(self.incident(two,other)).json()["assignment"])

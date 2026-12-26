"""HTTP contract test; execute only when declared dependencies are installed."""
import unittest
try:
    from fastapi.testclient import TestClient
except ModuleNotFoundError:
    TestClient = None
else:
    from resqgrid.api import app


@unittest.skipIf(TestClient is None, "FastAPI/httpx unavailable")
class ApiContract(unittest.TestCase):
    def test_incident_to_confirm(self):
        with TestClient(app) as client:
            sid = client.post("/api/sessions").json()["session_id"]
            path = f"/api/sessions/{sid}"
            events = client.post(path + "/generate", json={"seed": 42}).json()["events"]
            for event in events:
                response = client.post(path + "/incidents", json=event)
                self.assertEqual(response.status_code, 200)
            snapshot = response.json()
            incident = path + "/incidents/" + snapshot["passport"]["incident_id"]
            rec = client.post(incident + "/recommend", json={"expected_revision": snapshot["revision"]}).json()
            response = client.post(incident + "/confirm", json={"expected_revision": rec["revision"], "recommendation_id": rec["recommendation_id"], "confirmation_key": "test-confirm", "reason": "Simulated review"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["assignment"]["unit_id"], "SIM-02")

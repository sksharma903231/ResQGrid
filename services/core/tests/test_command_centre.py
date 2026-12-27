import unittest

from fastapi.testclient import TestClient

from resqgrid.api import app
from resqgrid.command_centre import frame, setup


class CommandCentreTests(unittest.TestCase):
    def test_admitted_evidence_and_dispatch_replay(self):
        payload = {"scenario": "residential", "time_s": 0}
        start = frame(payload)
        self.assertIsNone(start["incident"]["passport"]["assertions"]["cause"]["value"])
        self.assertFalse(start["recommendation"]["can_confirm"])
        eligible = frame({**payload, "time_s": 10})
        self.assertTrue(eligible["recommendation"]["can_confirm"])
        self.assertEqual(eligible["incident"]["passport"]["assertions"]["cause"]["status"], "SUSPECTED")
        confirmed = {**payload, "confirmations": [10], "time_s": 10}
        assigned = frame(confirmed)
        self.assertEqual(assigned, frame(confirmed))
        self.assertLess(assigned["coverage"]["backup_weight"], eligible["coverage"]["backup_weight"])
        route = assigned["routes"][0]
        unit_id = route["unit_id"]
        def unit(snapshot):
            return next(v for v in snapshot["fleet"] if v["id"] == unit_id)
        traveling = frame({**confirmed, "time_s": route["depart_s"] + 1})
        self.assertEqual(unit(traveling)["state"], "TRAVELING")
        self.assertNotEqual(unit(traveling)["position_m"], unit(assigned)["position_m"])
        arrived = frame({**confirmed, "time_s": route["arrive_s"]})
        self.assertEqual(unit(arrived)["state"], "AT_INCIDENT")
        self.assertEqual(unit(arrived)["position_m"], setup()["nodes"][route["target"]])
        self.assertTrue(any(e["text"] == "Priority passage" for e in arrived["timeline"]))

    def test_follow_up_confirmation_reuses_completed_signal_passage(self):
        payload = {"scenario": "residential", "time_s": 34, "confirmations": [10]}
        before = frame(payload)
        self.assertTrue(before["recommendation"]["can_confirm"])
        after = frame({**payload, "confirmations": [10, 34]})
        self.assertEqual(before["routes"][0]["signal_pass_s"], after["routes"][0]["signal_pass_s"])
        self.assertEqual(len({route["unit_id"] for route in after["routes"]}), 2)
        self.assertEqual(after["coverage"]["covered_weight"], 0)

    def test_signal_delay_holds_vehicle_until_clearance(self):
        payload = {"scenario": "residential", "confirmations": [11]}
        reservation = frame({**payload, "time_s": 11})["routes"][0]
        enter, passage = reservation["signal_enter_s"], reservation["signal_pass_s"]
        self.assertGreater(passage, enter)
        self.assertEqual(reservation["arrive_s"], 11 + reservation["eta_s"] + passage - enter)
        hold = frame({**payload, "time_s": enter})
        released = frame({**payload, "time_s": passage})
        def unit(snapshot):
            return next(v for v in snapshot["fleet"] if v["id"] == reservation["unit_id"])
        self.assertEqual(unit(hold)["position_m"], unit(released)["position_m"])
        self.assertGreaterEqual(hold["traffic"]["priority"]["queues"]["east"], 1)

    def test_bounded_read_only_endpoint(self):
        client = TestClient(app)
        self.assertEqual(client.get("/api/simulator").status_code, 200)
        for request in ({"scenario": "residential", "time_s": 181},
                        {"scenario": "residential", "time_s": 1, "confirmations": [2]},
                        {"scenario": "other", "time_s": 0},
                        {"scenario": "residential", "time_s": True},
                        {"scenario": "residential", "time_s": 10, "routes": []}):
            self.assertEqual(client.post("/api/simulator", json=request).status_code, 422)
        self.assertEqual(client.post("/api/simulator", json={
            "scenario": "residential", "time_s": 1, "confirmations": [1],
        }).status_code, 409)
        for scenario in setup()["scenarios"]:
            report = client.post("/api/simulator", json={"scenario": scenario["id"], "time_s": 12})
            self.assertEqual(report.status_code, 200)
            self.assertTrue(report.json()["recommendation"]["can_confirm"])

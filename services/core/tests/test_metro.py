import unittest

from resqgrid.domain import DomainError
from resqgrid.metro import frame, setup


def fire(kind, latitude, longitude, severity=1, time=0, sensors=True):
    return {"type": kind, "lat": latitude, "lon": longitude, "severity": severity,
            "time": time, "sensors": sensors, "extent": "one reported zone"}


class MetroTests(unittest.TestCase):
    def test_orr_and_network(self):
        data = setup()
        self.assertGreater(data["nodes"], 100000)
        self.assertGreater(data["arcs"], 150000)
        self.assertGreater(len(data["orr"]), 100)

    def test_custom_alarms_and_unknown_sensor_evidence(self):
        incident = fire("residential", 17.44, 78.45, sensors=False)
        data = frame({"time": 10, "incidents": [incident], "dispatches": []})
        for policy in ("baseline", "resqgrid"):
            case = data[policy]["incidents"][0]
            self.assertTrue(case["passport"]["assertions"]["alarm"]["value"])
            self.assertEqual(case["passport"]["assertions"]["detector_integrity"]["status"], "UNKNOWN")
        self.assertNotEqual(data["placements"][0]["selected"], data["placements"][0]["position"])
        with self.assertRaises(DomainError):
            frame({"time": 10, "incidents": [{**incident, "lat": 12}], "dispatches": []})

    def test_comparable_tradeoff_and_later_incident(self):
        incidents = [fire("warehouse", 17.326635, 78.476638),
                     fire("residential", 17.481179, 78.247424, 3),
                     fire("kitchen", 17.333413, 78.409689, 2, 45)]
        payload = {"time": 650, "incidents": incidents, "dispatches": [15, 60]}
        data = frame(payload)
        low, high = data["baseline"], data["resqgrid"]
        self.assertEqual([r["arrive_s"] for r in low["routes"]], [1527, 2298, 571, 1047])
        self.assertEqual([r["arrive_s"] for r in high["routes"]], [1884, 1527, 595, 1047])
        self.assertEqual((low["waits"]["emergency"], high["waits"]["emergency"]), (0, 4))
        self.assertEqual(low["waits"]["civilian"], high["waits"]["civilian"])
        for arm in (low, high):
            self.assertEqual(sum(r["arrived"] for r in arm["routes"]), 1)
            self.assertGreater(sum(len(c["requirements"]) for c in arm["incidents"]), len(arm["routes"]))
            self.assertEqual(len({r["unit_id"] for r in arm["routes"]}), len(arm["routes"]))
            self.assertTrue(any(r["incident_id"] == data["placements"][2]["id"] for r in arm["routes"]))
        self.assertEqual(frame(payload), data)

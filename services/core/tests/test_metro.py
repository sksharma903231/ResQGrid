import unittest

from resqgrid.domain import DomainError
from resqgrid.metro import frame, setup
from resqgrid.metro_traffic import edge_seconds, numeric_tag, route_schedule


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

    def test_profile_affects_route_selection_and_arrival(self):
        incidents = [fire("residential", 17.373078, 78.40872)]
        common = {"time": 20, "incidents": incidents, "dispatches": [15]}
        night = frame({**common, "traffic_profile": "weekday-night"})
        peak = frame({**common, "traffic_profile": "weekday-evening"})
        a, b = night["resqgrid"]["routes"][0], peak["resqgrid"]["routes"][0]
        self.assertNotEqual(a["unit_id"], b["unit_id"])
        self.assertNotEqual(a["path"], b["path"])
        self.assertGreater(b["arrive_s"], a["arrive_s"])
        self.assertGreater(night["resqgrid"]["coverage"]["covered"], peak["resqgrid"]["coverage"]["covered"])
        self.assertEqual(frame({**common, "traffic_profile": "weekday-evening"}), peak)
        with self.assertRaises(DomainError):
            frame({**common, "traffic_profile": "live"})

    def test_mapped_signal_holds_vehicle_at_same_coordinate(self):
        incident = fire("residential", 17.423, 78.465, 3)
        payload = {"time": 20, "incidents": [incident], "dispatches": [15], "traffic_profile": "weekday-night"}
        initial = frame(payload)["resqgrid"]
        route = next(r for r in initial["routes"] if r["signals"])
        first = route["signals"][0]
        self.assertGreater(first["pass"], first["enter"])
        self.assertTrue(any(row[0] == first["id"] for row in setup()["signals"]))
        held = frame({**payload, "time": first["enter"]})["resqgrid"]
        released = frame({**payload, "time": first["pass"]})["resqgrid"]
        moved = frame({**payload, "time": first["pass"]+1})["resqgrid"]
        def position(arm):
            return next(u["position"] for u in arm["units"] if u["id"] == route["unit_id"])
        self.assertEqual(position(held), position(released))
        self.assertNotEqual(position(held), position(moved))
        self.assertEqual(next(s for s in released["traffic"] if s["id"] == first["id"])["phase"], "PRIORITY")

    def test_competing_approaches_and_directional_metadata(self):
        routes = {"A": (0, ("a", "j", "x")), "B": (0, ("b", "j", "y"))}
        costs = {("a", "j"): 4, ("b", "j"): 4, ("j", "x"): 3, ("j", "y"): 3}
        positions = {"a": (1, 0), "b": (0, 1), "j": (0, 0)}
        timing = route_schedule(routes, costs, positions, {"j"}, "weekday-night", 30)
        first, second = timing["A"][0], timing["B"][0]
        self.assertEqual(first[2], second[2])
        self.assertLess(first[3], second[3])
        self.assertNotEqual(first[4], second[4])
        tags = {"highway": "primary", "maxspeed:forward": "30", "maxspeed": "50", "lanes": "2"}
        self.assertEqual(numeric_tag(tags, "maxspeed", "forward"), 30)
        self.assertGreaterEqual(edge_seconds(500, tags, True, "weekday-night"), 60)
        self.assertGreater(edge_seconds(500, tags, True, "weekday-evening"),
                           edge_seconds(500, tags, False, "weekend-day"))

    def test_later_incident_does_not_change_completed_junction_passages(self):
        first = fire("residential", 17.423, 78.465, 3)
        later = fire("kitchen", 17.389, 78.488, 2, 65)
        common = {"time": 80, "incidents": [first, later], "traffic_profile": "weekday-night"}
        prior = frame({**common, "dispatches": [15]})["resqgrid"]["routes"]
        followup = frame({**common, "dispatches": [15, 80]})
        self.assertEqual(len(followup["placements"]), 2)
        after = followup["resqgrid"]["routes"]
        self.assertTrue(any(r["incident_id"] == followup["placements"][1]["id"] for r in after))
        for route in prior:
            next_route = next(r for r in after if r["unit_id"] == route["unit_id"])
            self.assertEqual([s for s in route["signals"] if s["pass"] <= 80],
                             [s for s in next_route["signals"] if s["pass"] <= 80])

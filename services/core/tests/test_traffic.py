import json
import unittest

from resqgrid.coverage_session import create_coverage_session
from resqgrid.domain import DomainError
from resqgrid.traffic import Arrival, SignalPlan, compare, reservation_arrival


PLAN = SignalPlan((("north",), ("east",)), (("north", "east"),), 4, 2)
DEMAND = (
    Arrival("E1", "east", 4, True),
    Arrival("E2", "north", 4, True),
    *(Arrival(f"C{i}", "east", 0) for i in range(8)),
    Arrival("CN", "north", 4),
)


class TrafficTests(unittest.TestCase):
    def test_rejects_conflicting_phase_and_invalid_demand(self):
        with self.assertRaises(DomainError):
            SignalPlan((("east", "north"),), (("north", "east"),), 4, 2)
        with self.assertRaises(DomainError):
            SignalPlan(PLAN.phases, PLAN.conflicts, 4, 0)
        with self.assertRaises(DomainError):
            compare(PLAN, (DEMAND[0], DEMAND[0]), 30)
        with self.assertRaises(DomainError):
            compare(PLAN, (Arrival("unknown", "south", 0),), 30)

    def test_competing_requests_clearance_and_restoration(self):
        trace = compare(PLAN, DEMAND, 36)["priority"]["trace"]
        grants = [(step["time_s"], step["passed"]) for step in trace if step["phase"] == "PRIORITY"]
        self.assertEqual(grants, [(6, ("E1",)), (15, ("E2",))])
        for tick in (4, 5, 7, 8, 13, 14, 16, 17):
            self.assertEqual((trace[tick]["green"], trace[tick]["passed"]), ((), ()))
        self.assertEqual(trace[9]["green"], ("east",))
        self.assertEqual(trace[18]["green"], ("north",))
        for step in trace:
            self.assertFalse({"north", "east"} <= set(step["green"]))
            for vehicle_id in step["passed"]:
                vehicle = next(vehicle for vehicle in DEMAND if vehicle.vehicle_id == vehicle_id)
                self.assertIn(vehicle.movement, step["green"])
                self.assertGreaterEqual(step["time_s"], vehicle.enter_s)

    def test_paired_metrics_replay_and_censoring(self):
        comparison = compare(PLAN, DEMAND, 36)
        self.assertEqual(json.dumps(comparison), json.dumps(compare(PLAN, DEMAND[::-1], 36)))
        for arm, expected in (("normal", (35, 116)), ("priority", (13, 158))):
            result = comparison[arm]
            self.assertEqual(result["metrics"]["emergency"]["total_observed_wait_s"], expected[0])
            self.assertEqual(result["metrics"]["civilian"]["total_observed_wait_s"], expected[1])
            passed = [vehicle for step in result["trace"] for vehicle in step["passed"]]
            self.assertEqual(sorted(passed), sorted(vehicle.vehicle_id for vehicle in DEMAND))
        cutoff = compare(PLAN, DEMAND, 5)["priority"]["metrics"]
        self.assertEqual(cutoff["emergency"], {"vehicles": 2, "unserved": 2, "total_observed_wait_s": 2})

    def test_civilian_only_replay_and_compatible_movements(self):
        plan = SignalPlan((("north", "south"), ("east",)),
                          (("east", "north"), ("east", "south")), 4, 2)
        arrivals = (Arrival("C1", "north", 0), Arrival("C2", "south", 0))
        result = compare(plan, arrivals, 12)
        self.assertEqual(result["normal"], result["priority"])
        self.assertEqual(result["normal"]["trace"][0]["passed"], ("C1", "C2"))

    def test_confirmed_lifecycle_route_departure_and_passage(self):
        session = create_coverage_session()
        session.advance_to(session.revision, 1)
        plan = session.recommend(session.revision)
        session.confirm(session.revision, plan["recommendation_id"], "Dcov", "traffic-test", "simulation", True)
        reservation = next(iter(session.reservations.values()))
        path = reservation["path"]
        movement = reservation_arrival(reservation, session.edges, tuple(path[-2:]), "east")
        self.assertGreaterEqual(movement.enter_s, reservation["depart_s"])
        self.assertLess(movement.enter_s, reservation["arrive_s"])
        result = compare(PLAN, (movement,), reservation["arrive_s"] + 30)
        for arm in ("normal", "priority"):
            vehicle = result[arm]["vehicles"][0]
            self.assertEqual(vehicle["vehicle_id"], reservation["assignment_id"])
            self.assertGreaterEqual(vehicle["passage_s"], movement.enter_s)
        with self.assertRaises(DomainError):
            reservation_arrival(reservation, session.edges, ("unknown", "edge"), "east")

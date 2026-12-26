import unittest
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from resqgrid.simulation import load_fixture, observations, public_config
from resqgrid.application import Session
from resqgrid.domain import Observation, DomainError, Edge
from resqgrid.routing import shortest_path


class VerticalSlice(unittest.TestCase):
    def setUp(self):
        self.fixture = load_fixture()
        self.events = observations(self.fixture, 42)
        self.incident = self.events[0].incident_id
        self.session = Session(**public_config(self.fixture))

    def ingest_all(self, session=None, events=None):
        session = session or self.session
        for event in events or self.events:
            session.ingest(event)
        return session.snapshot(self.incident)

    def rec(self):
        return self.session.recommendation(self.incident, self.session.revision)

    def test_at01_minimal_and_duplicate_alarm(self):
        result = self.session.ingest(self.events[0])
        self.assertEqual(result["passport"]["assertions"]["location"]["status"], "UNKNOWN")
        for _ in range(9):
            self.assertEqual(self.session.ingest(self.events[0]), result)
        self.assertEqual(len(self.session.events), 1)
        with self.assertRaises(DomainError):
            self.session.ingest(replace(self.events[0], source_id="different"))
        self.assertEqual(self.session.revision, 1)

    def test_at01_validation(self):
        with self.assertRaises(DomainError):
            replace(self.events[0], received_s=-1)
        with self.assertRaises(DomainError):
            replace(self.events[0], value="true")
        with self.assertRaises(DomainError):
            self.session.ingest(replace(self.events[0], received_s=11))

    def test_at03_missing_and_contradictory(self):
        self.ingest_all()
        original = next(e for e in self.events if e.field == "cause")
        self.session.ingest(replace(original, event_id="conflict", source_id="other", value="another hypothesis"))
        assertions = self.session.snapshot(self.incident)["passport"]["assertions"]
        self.assertEqual(assertions["cause"]["status"], "CONTRADICTED")
        self.assertIsNone(assertions["cause"]["value"])
        self.assertIsNone(assertions["assistance_count"]["value"])
        with self.assertRaises(DomainError):
            replace(original, source_kind="DETECTOR")

    def test_at03_extent_proxy_from_evidence_only(self):
        alarm = self.session.ingest(self.events[0])
        self.assertEqual(alarm["passport"]["severity_estimate"]["status"], "UNKNOWN")
        full = self.ingest_all()
        estimate = full["passport"]["severity_estimate"]
        self.assertEqual(estimate["status"], "INFERRED")
        scale = next(e for e in self.events if e.field == "scale")
        self.assertEqual(estimate["evidence_ids"], [scale.event_id])
        self.session.ingest(replace(scale, event_id="other-scale", source_id="other", value="different reported extent"))
        self.assertEqual(self.session.snapshot(self.incident)["passport"]["severity_estimate"]["status"], "UNKNOWN")

    def test_at02_deterministic(self):
        self.assertEqual(observations(self.fixture, 42), self.events)
        self.assertNotEqual(observations(self.fixture, 43), self.events)
        second = Session(**public_config(self.fixture))
        self.assertEqual(self.ingest_all(), self.ingest_all(second))

    def test_at04_truth_isolation(self):
        altered = {**self.fixture, "hidden_truth": {"fictional_origin": "different", "proxy": 1}}
        second = Session(**public_config(altered))
        self.assertEqual(self.ingest_all(), self.ingest_all(second, observations(altered, 42)))
        self.assertEqual(self.rec(), second.recommendation(self.incident, second.revision))
        self.assertNotIn("hidden_truth", str(self.session.snapshot(self.incident)))

    def test_at05_06_eligible(self):
        self.ingest_all()
        rec = self.rec()
        self.assertEqual(rec["selected"]["unit_id"], "SIM-02")
        self.assertEqual(rec["selected"]["eta_s"], 37)
        rejected = {c["unit_id"] for c in rec["candidates"] if not c["eligible"]}
        self.assertEqual(rejected, {"SIM-03", "SIM-04"})

    def test_at05_no_suitable_unit_and_stale(self):
        self.ingest_all()
        for key, unit in self.session.units.items():
            self.session.units[key] = replace(unit, ready=None)
        self.assertEqual(self.rec()["status"], "NO_ELIGIBLE")

    def test_at07_shortest_path(self):
        nodes = ("a", "b", "c")
        edges = (Edge("a", "b", 12), Edge("b", "c", 20), Edge("a", "c", 40))
        self.assertEqual(shortest_path(nodes, edges, "a", "c"), (32, ("a", "b", "c")))
        self.assertEqual(shortest_path(nodes, (replace(edges[0], closed=True), *edges[1:]), "a", "c"), (40, ("a", "c")))
        self.assertIsNone(shortest_path(nodes, edges, "c", "a"))

    def test_at10_workflow_and_retry(self):
        self.ingest_all()
        rec = self.rec()
        args = (self.incident, rec["recommendation_id"], rec["revision"], "confirm-one", "Reviewed fictional evidence")
        result = self.session.confirm(*args)
        self.assertEqual(result["assignment"]["unit_id"], "SIM-02")
        self.assertEqual(result["audit"][-1]["kind"], "SIMULATED_RESERVATION")
        self.assertEqual(self.session.confirm(*args), result)
        self.assertEqual(self.session.units["SIM-02"].state, "RESERVED")
        with self.assertRaises(DomainError):
            self.session.confirm(*args[:3], "new-key", args[4])

    def test_at10_concurrent_double_booking(self):
        self.ingest_all()
        rec = self.rec()
        def attempt(i):
            try:
                self.session.confirm(self.incident, rec["recommendation_id"], rec["revision"], f"key-{i}", "Simulation review")
                return "accepted"
            except DomainError as exc:
                return exc.code
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(attempt, [1, 2])), ["accepted", "CONFLICT"])
        self.assertEqual(sum(u.state == "RESERVED" for u in self.session.units.values()), 1)

    def test_at10_stale_revision_and_missing_requirements(self):
        self.session.ingest(self.events[0])
        self.assertEqual(self.rec()["status"], "REVIEW_REQUIRED")
        revision = self.session.revision
        self.ingest_all()
        with self.assertRaises(DomainError):
            self.session.recommendation(self.incident, revision)

    def test_at10_two_incidents_compete_for_same_unit(self):
        self.ingest_all()
        second_events = observations(self.fixture, 43)
        self.ingest_all(events=second_events)
        second = second_events[0].incident_id
        revision = self.session.revision
        proposals = [self.session.recommendation(case, revision) for case in (self.incident, second)]
        self.assertEqual([p["selected"]["unit_id"] for p in proposals], ["SIM-02", "SIM-02"])
        def attempt(p):
            try:
                self.session.confirm(p["incident_id"], p["recommendation_id"], revision, "key-" + p["incident_id"], "Simulated review")
                return "accepted"
            except DomainError as exc:
                return exc.code
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(attempt, proposals)), ["accepted", "CONFLICT"])
        self.assertEqual(sum(u.state == "RESERVED" for u in self.session.units.values()), 1)

    def test_at03_late_report_does_not_overwrite_newer(self):
        self.ingest_all()
        original = next(e for e in self.events if e.field == "cause")
        self.session.ingest(replace(original, event_id="late-report", occurred_s=1, received_s=9, value="older suggestion"))
        self.assertEqual(self.session.snapshot(self.incident)["passport"]["assertions"]["cause"]["value"], original.value)


if __name__ == "__main__":
    unittest.main()

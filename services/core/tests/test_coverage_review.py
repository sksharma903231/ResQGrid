"""Phase 3B review. Synthetic development cases only, disjoint from holdout seeds."""
from dataclasses import replace
from pathlib import Path
import json
import unittest

from resqgrid.allocation import Demand
from resqgrid.coverage import load_world, coverage_matrix
from resqgrid.coverage_optimizer import compare_coverage
from resqgrid.coverage_oracle import independent, random_case
from resqgrid.coverage_session import create_coverage_session
from resqgrid.domain import digest

ROOT = Path(__file__).resolve().parents[3]


class IndependentReview(unittest.TestCase):
    def test_event_expiry_and_incident_local_history(self):
        a, b = create_coverage_session(), create_coverage_session()
        for t in (1, 21, 22, 30, 31, 52, 122):
            a.advance_to(a.revision, t)
        b.advance_to(b.revision, 122)
        self.assertEqual(a.histories, b.histories)
        self.assertEqual([r["sim_s"] for r in a.histories["initial"]], [0, 1, 22, 121, 122])
        self.assertEqual([r["sim_s"] for r in a.histories["later"]], [30, 31, 52])
        self.assertEqual(a.histories["initial"][2]["assertions"]["activity_proxy"]["status"], "STALE")

    def test_limit_incumbent_and_profile_inspection(self):
        w, us = load_world()
        ds = (Demand("case", "base", ("CAP_BASE",), "X", False),)
        p = compare_coverage(ds, us, w, 0, reference_limit=1)
        self.assertEqual(p["status"], "REFERENCE_LIMIT")
        self.assertEqual(p["search_nodes"], 0)
        self.assertIn("baseline incumbent", p["decisions"][0]["selected"]["decision"])
        for row in p["coverage_after"]["rows"]:
            self.assertEqual(row["n"], sum(c["residual_reachable"] for c in row["candidates"]))
            for c in row["candidates"]:
                if c["allocated"]:
                    self.assertFalse(c["residual_reachable"])
                    self.assertNotEqual(c["coverage_reason"], "Reachable")

    def test_closed_edge_and_threshold_equality(self):
        w, us = load_world(threshold_s=12)
        self.assertEqual(coverage_matrix(w, us, 120).metrics()["covered_weight"], 5)
        self.assertEqual(coverage_matrix(w, us, 121).metrics()["covered_weight"], 0)
        w = replace(w, edges=tuple(replace(e, closed=True) if e.end == "X" else e for e in w.edges))
        self.assertEqual(coverage_matrix(w, us, 0).metrics()["covered_weight"], 3)

    def test_permuted_oracle_and_cutoff_256_development_cases(self):
        fields = ("high_priority_unmet", "total_unmet", "incidents_with_unmet",
                  "total_eta_s", "specialist_on_base")
        for seed in range(41001, 41257):
            with self.subTest(seed=seed):
                w, us, ds, now, budget = random_case(seed)
                expected = independent(w, us, ds, now, budget)
                w = replace(w, edges=w.edges[::-1], profiles=w.profiles[::-1])
                result = compare_coverage(ds[::-1], us[::-1], w, now, budget)
                self.assertEqual(result["status"], "OPTIMAL")
                self.assertEqual((result["coverage_after"]["gap_weight"],
                                  *(result["objective"][k] for k in fields), tuple(result["tie_key"])),
                                 expected["coverage"])
                base = result["reference"]
                self.assertEqual((*(base["objective"][k] for k in fields), tuple(base["tie_key"])),
                                 expected["baseline"])
                capped = compare_coverage(ds, us, w, now, budget, work_limit=1)
                self.assertEqual(capped["tie_key"], base["tie_key"])
                self.assertEqual(capped["status"], "FEASIBLE_LIMIT")
                self.assertEqual(capped["objective"], base["objective"])

    def test_recorded_pair_integrity_and_adverse_result(self):
        record = json.loads((ROOT/"evidence/tests/phase3b-core-experiments.json").read_text(encoding="utf-8"))
        observed = {}
        for t in record["trajectories"]:
            d, cov = t["pair"]
            self.assertEqual(d["initial_inputs"], cov["initial_inputs"])
            self.assertEqual(d["exogenous_observations"], cov["exogenous_observations"])
            for run in (d, cov):
                self.assertEqual(digest(run["initial_inputs"]), run["input_sha256"])
                self.assertEqual(run["initial_inputs"]["observations"], run["exogenous_observations"])
                self.assertFalse(run["actions"])
                for step in run["comparisons"]:
                    served = [r for r in step["slots"] if r["unit_id"] is not None]
                    self.assertEqual(sum(r["eta_s"] for r in served), step["objective"]["total_eta_s"])
                    self.assertEqual(len(step["slots"])-len(served), step["objective"]["total_unmet"])
                    for row in served:
                        completed = [r for r in run["completed"] if r["unit_id"] == row["unit_id"]
                                     and r["reserved_s"] == step["sim_s"]]
                        self.assertEqual(len(completed), 1)
                        self.assertEqual(completed[0]["actual_arrive_s"], step["sim_s"]+row["eta_s"])
            observed[t["case"]] = [r["comparisons"][1]["objective"]["total_eta_s"] for r in (d, cov)]
        self.assertEqual(observed["unfavorable-late-base"], [2, 28])
        self.assertEqual(observed["equal-budget-zero"], [27, 27])
        self.assertEqual(observed["later-arrival-improvement"], [51, 34])

    def test_utf8_browser_sources(self):
        for name in ("apps/web/app/coverage/page.tsx", "scripts/verify-phase3b-browser.cjs"):
            source = (ROOT/name).read_text(encoding="utf-8")
            self.assertNotIn("\u00c2\u00b7", source)
            self.assertNotIn("\ufffd", source)

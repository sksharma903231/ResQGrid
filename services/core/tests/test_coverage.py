import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from resqgrid.allocation import Demand, OBJECTIVE, candidate_matrix
from resqgrid.coverage import World, Profile, load_world, coverage_matrix, spatial_cells, h3_runtime
from resqgrid.coverage_optimizer import compare_coverage, coverage_solve
from resqgrid.coverage_oracle import independent, random_case
from resqgrid.coverage_session import create_coverage_session, CoverageSession, observed_case
from resqgrid.domain import DomainError, Unit, Edge


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.world, self.units = load_world()
        self.demands = (Demand("first", "base", ("CAP_BASE",), "X", False),)

    def test_hand_coverage(self):
        c = coverage_matrix(self.world, self.units, 0)
        before = c.metrics()
        self.assertEqual((before["covered_weight"], before["backup_weight"]), (5, 2))
        self.assertEqual(c.metrics({"U1"})["covered_weight"], 2)
        self.assertEqual(c.metrics({"U2"})["covered_weight"], 5)
        self.assertEqual(c.metrics({"U2"})["backup_weight"], 0)
        self.assertEqual(before["geographic"], {"cells": 2, "any_covered": 2, "all_covered": 2})
        full = compare_coverage(self.demands, self.units, self.world, 0)
        self.assertEqual(full["reference"]["tie_key"], ["U1"])
        self.assertEqual(full["tie_key"], ["U2"])
        self.assertEqual(full["aggregate_delta_eta_s"], 3)

    def test_unreachable_threshold_and_status(self):
        w = replace(self.world, profiles=self.world.profiles+(Profile("Z","Z","b",("CAP_BASE",),1,30),),
                    cell_weights=self.world.cell_weights+(("Z",1),))
        m = coverage_matrix(w,self.units,0).metrics()
        self.assertEqual((m["covered_weight"], m["weight"]), (5,6))
        self.assertEqual(m["rows"][-1]["n"], 0)
        self.assertEqual(m["rows"][-1]["candidates"][0]["coverage_reason"], "No feasible route")
        for threshold, count in ((11,0),(12,1),(15,2)):
            w2, us = load_world(threshold_s=threshold)
            row = next(r for r in coverage_matrix(w2,us,0).metrics()["rows"] if r["cell"]=="X")
            self.assertEqual(row["n"], count)
        for u in (replace(self.units[0], ready=None),replace(self.units[0], state="TRAVELING"),
                  replace(self.units[0], observed_s=1)):
            self.assertEqual(coverage_matrix(self.world,(u,self.units[1]),0).gap(set()),3)
        self.assertEqual(coverage_matrix(self.world,self.units,121).gap(set()),5)

    def test_weight_partition_zero_and_overlap(self):
        w, us = load_world(weights=(0,0))
        m = coverage_matrix(w,us,0).metrics()
        self.assertIsNone(m["covered_fraction"])
        self.assertEqual(m["geographic"]["any_covered"],2)
        self.assertEqual(compare_coverage(self.demands, us, w, 0)["tie_key"], ["U1"])
        p = Profile("X","X","special",("CAP_SUPPORT_A",),1,30)
        w2 = replace(self.world, profiles=self.world.profiles+(p,), cell_weights=(("X",3),("R",3)))
        m2 = coverage_matrix(w2,self.units,0).metrics()
        self.assertEqual(m2["geographic"]["cells"],2)
        self.assertEqual(m2["weight"],6)
        with self.assertRaises(DomainError):
            replace(w2, cell_weights=self.world.cell_weights)
        with self.assertRaises(DomainError):
            replace(self.world, profiles=self.world.profiles+self.world.profiles)

    def test_guard_limits_and_infeasible(self):
        for b in (0,2):
            self.assertEqual(compare_coverage(self.demands,self.units,self.world,0,b)["tie_key"],["U1"])
        high = (replace(self.demands[0],high=True),)
        self.assertEqual(compare_coverage(high,self.units,self.world,0,20)["tie_key"],["U1"])
        limit = compare_coverage(self.demands,self.units,self.world,0,work_limit=1)
        self.assertEqual((limit["status"],limit["tie_key"]),("FEASIBLE_LIMIT",["U1"]))
        ref = compare_coverage(self.demands,self.units,self.world,0,reference_limit=1)
        self.assertEqual((ref["status"],ref["tie_key"]),("REFERENCE_LIMIT",["U1"]))
        ds = self.demands+(Demand("second","base",("CAP_BASE",),"R",False),)
        p = compare_coverage(ds,self.units[:1],self.world,0,require_full=True)
        self.assertEqual(p["status"],"INFEASIBLE")
        self.assertIsNone(p["assignment"])
        p = compare_coverage(ds,self.units[:1],self.world,0,reference_limit=1,require_full=True)
        self.assertEqual(p["status"],"UNKNOWN_LIMIT")
        self.assertIsNone(p["assignment"])

    def test_nonhigh_individual_cap_even_when_aggregate_budget_allows(self):
        # Change S2->X from 13 to 21: alternative delay 11s; 20s aggregate allows,
        # individual 10s cap forbids. Other network paths cannot shorten it.
        w = replace(self.world, edges=tuple(replace(e,cost_s=21) if (e.start,e.end)==("S2","X") else e
                                            for e in self.world.edges))
        p = compare_coverage(self.demands,self.units,w,0,20)
        self.assertEqual(p["tie_key"],["U1"])
        self.assertEqual(p["individual_nonhigh_cap_s"],10)
        self.assertEqual(independent(w,self.units,self.demands,0,20)["coverage"][-1],("U1",))

    def test_positive_incident_delay_cap_not_offset_by_faster_slot(self):
        nodes=("U1","U2","U3","U4","A","B","C","R")
        edges=tuple(Edge(a,b,t) for a,b,t in (("U1","A",10),("U1","B",16),("U2","B",10),
                     ("U2","C",1),("U3","C",10),("U3","R",1),("U4","A",16)))
        us=tuple(Unit(u,u,"AVAILABLE",True,("CAP_BASE","CAP_SUPPORT_A") if u=="U3" else ("CAP_BASE",),0,0)
                 for u in nodes[:4])
        w=World(tuple((n,(i*100,0)) for i,n in enumerate(nodes)),edges,(),
                (Profile("R","R","special",("CAP_SUPPORT_A",),1,30),),(("R",1),))
        ds=tuple(Demand("same-incident",n,("CAP_BASE",),n,False) for n in ("A","B","C"))
        # Baseline (10,10,10) vs freeing U3 (16,16,1): total +3,
        # each positive +6 but incident positive sum 12. B=10 forbids, B=12 allows.
        for budget, expected in ((10,["U1","U2","U3"]),(12,["U4","U1","U2"])):
            p=compare_coverage(ds,us,w,0,budget)
            self.assertEqual(p["tie_key"],expected)
            self.assertEqual(independent(w,us,ds,0,budget)["coverage"][-1],tuple(expected))

    def test_independent_64_seeded_cases(self):
        for seed in range(31001,31065):
            with self.subTest(seed=seed):
                w, us, ds, now, b = random_case(seed)
                expected = independent(w,us,ds,now,b)
                actual = compare_coverage(ds,us,w,now,b)
                self.assertEqual(actual["status"],"OPTIMAL")
                self.assertEqual((*tuple(actual["reference"]["objective"][k] for k in OBJECTIVE),
                                  tuple(actual["reference"]["tie_key"])),expected["baseline"])
                self.assertEqual((actual["coverage_after"]["gap_weight"], *tuple(actual["objective"][k] for k in OBJECTIVE),
                                  tuple(actual["tie_key"])),expected["coverage"])
                self.assertEqual([sorted(r) for r in coverage_matrix(w,us,now).reachable],expected["profile_ids"])

    def test_explicit_local_index(self):
        self.assertTrue(all(c["mode"]=="LOCAL_CELL" and c["boundary_m"] is None for c in spatial_cells(self.world)))
        if h3_runtime()["status"] != "AVAILABLE":
            with self.assertRaises(DomainError):
                spatial_cells(self.world,"H3")

    def test_actual_h3_index_boundary_roundtrip(self):
        runtime = h3_runtime()
        if runtime["status"] != "AVAILABLE":
            if os.environ.get("RESQGRID_REQUIRE_H3") == "1":
                self.fail(str(runtime))
            self.skipTest(str(runtime))
        import h3
        cells=spatial_cells(self.world,"H3")
        for cell in cells:
            index=cell["index"]
            self.assertTrue(h3.is_valid_cell(index))
            self.assertEqual(h3.get_resolution(index),11)
            self.assertEqual(h3.latlng_to_cell(*h3.cell_to_latlng(index),11),index)
            self.assertGreaterEqual(len(cell["boundary_m"]),5)


class LifecycleTests(unittest.TestCase):
    def confirm(self,s,strategy="Dcov"):
        r=s.recommend(s.revision)
        return s.confirm(s.revision,r["recommendation_id"],strategy,"confirm","fictional review",True)

    def test_exact_times_release_return_reopen(self):
        s=create_coverage_session()
        s.advance_to(s.revision,1)
        self.confirm(s)
        r=s.reservations[("initial","base")]
        self.assertEqual((r["depart_s"],r["arrive_s"],r["service_possible_s"]),(3,16,26))
        s.advance_to(s.revision,25)
        self.assertEqual(s.units["U2"].node,"X")
        self.assertEqual(s.units["U2"].state,"AT_INCIDENT")
        with self.assertRaises(DomainError):
            s.complete(s.revision,r["assignment_id"],True,"early","early")
        s.advance_to(s.revision,26)
        s.complete(s.revision,r["assignment_id"],True,"release","fictional completion")
        self.assertEqual(s.units["U2"].state,"AVAILABLE")
        self.assertEqual(s.units["U2"].node,"X")
        with self.assertRaises(DomainError):
            s.reposition(s.revision,"U2","Z","bad-move","unreachable")
        s.reposition(s.revision,"U2","S2","return","fictional return")
        s.advance_to(s.revision,41)
        self.assertEqual(s.units["U2"].state,"RETURNING")
        s.advance_to(s.revision,50)
        self.assertEqual((s.units["U2"].state,s.units["U2"].node,s.units["U2"].observed_s),("AVAILABLE","S2",42))
        self.assertEqual([(a["kind"],a["sim_s"]) for a in s.audit if a["kind"] in
                          ("DEPARTED","ARRIVED","SERVICE_DURATION_ELAPSED","MOVE_ARRIVED")],
                         [("DEPARTED",3),("ARRIVED",16),("SERVICE_DURATION_ELAPSED",26),("MOVE_ARRIVED",42)])

    def test_concurrency_retry_and_session_scope(self):
        s=create_coverage_session(); s.advance_to(s.revision,1)
        r=s.recommend(s.revision); rev=s.revision
        def attempt(k):
            try: return s.confirm(rev,r["recommendation_id"],"Dcov",k,"review",True)
            except DomainError: return None
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(attempt,("a","b")))
        self.assertEqual(sum(x is not None for x in results),1)
        good="a" if results[0] is not None else "b"
        self.assertEqual(attempt(good),next(x for x in results if x is not None))
        other=create_coverage_session(); other.advance_to(other.revision,1)
        with self.assertRaises(DomainError):
            other.confirm(other.revision,r["recommendation_id"],"Dcov","key","review",True)

    def test_future_evidence_isolation_and_stride_invariance(self):
        a=create_coverage_session(future_activity="HIGH"); b=create_coverage_session(future_activity="LOW")
        for s in (a,b): s.advance_to(s.revision,1)
        self.assertEqual(a.recommend(a.revision)["plans"],b.recommend(b.revision)["plans"])
        self.assertEqual([c["incident_id"] for c in a.snapshot()["incidents"]],["initial"])
        for s in (a,b): self.confirm(s)
        a.advance_to(a.revision,29)
        for t in (2,7,17,28,29): b.advance_to(b.revision,t)
        self.assertEqual(a.units,b.units)
        self.assertEqual([(r["kind"],r["sim_s"]) for r in a.audit if r["kind"]!="CLOCK_ADVANCED"],
                         [(r["kind"],r["sim_s"]) for r in b.audit if r["kind"]!="CLOCK_ADVANCED"])

    def test_completion_reopen_and_unknown_readiness(self):
        s=create_coverage_session(service_s=1); s.advance_to(s.revision,1); self.confirm(s)
        r=s.reservations[("initial","base")]
        s.advance_to(s.revision,17)
        s.complete(s.revision,r["assignment_id"],None,"complete","simulated")
        self.assertEqual(s.units["U2"].state,"RELEASED_PENDING")
        self.assertEqual(s.recommend(s.revision)["plans"]["D"]["decisions"],[])
        s.reopen(s.revision,"initial","base","reopen","confirmed fictional evidence")
        self.assertEqual(len(s.recommend(s.revision)["plans"]["D"]["decisions"]),1)
        s.status(s.revision,"U2",True,"report","simulated readiness")
        self.assertEqual(s.units["U2"].node,"X")
        self.assertEqual(s.units["U2"].state,"AVAILABLE")
        self.assertEqual(s.generations[("initial","base")],1)

    def test_zero_time_and_horizon_censor(self):
        w,us=load_world()
        u=replace(us[0],node="X",turnout_s=0)
        s=CoverageSession(w,(u,),(observed_case("initial","X",0),),service_s=10,horizon_s=5)
        s.advance_to(s.revision,1)
        self.confirm(s)
        self.assertEqual(s.units["U1"].state,"AT_INCIDENT")
        self.assertEqual([(a["kind"],a["sim_s"]) for a in s.audit if a["kind"] in ("DEPARTED","ARRIVED")],
                         [("DEPARTED",1),("ARRIVED",1)])
        s.advance_to(s.revision,5)
        self.assertEqual(s.units["U1"].state,"AT_INCIDENT")
        self.assertFalse(next(iter(s.reservations.values()))["service_elapsed"])
        with self.assertRaises(DomainError):
            s.advance_to(s.revision,6)

    def test_atomic_bundle_failure(self):
        s=create_coverage_session(future_onset=0); s.advance_to(s.revision,1)
        r=s.recommend(s.revision)
        # Corrupt second selected route under a test injection after first staging.
        original=s.recommend
        plan=r["plans"]["Dcov"]
        selected=[d for d in plan["decisions"] if d["selected"]]
        self.assertEqual(len(selected),2)
        selected[1]["selected"]["path"]=["bogus"]
        s.recommend=lambda rev:r
        before=s.snapshot()
        with self.assertRaises(DomainError):
            s.confirm(s.revision,r["recommendation_id"],"Dcov","invalid","test injection",True)
        self.assertEqual(s.snapshot(),before)
        self.assertEqual(s.events,[])
        s.recommend=original


if __name__=="__main__":
    unittest.main()

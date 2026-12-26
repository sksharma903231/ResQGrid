"""Phase 2B consistency gates; no real-world calibration claim."""
import unittest
from copy import deepcopy
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from resqgrid.domain import DomainError, Observation
from resqgrid.progression import Building, evolve, generate_run, load_scenarios, public_catalog
from resqgrid.simulation import load_fixture, public_config
from resqgrid.application import Session
from resqgrid.intelligence import passport, requirements


class ProgressionTests(unittest.TestCase):
    def setUp(self):
        self.data = load_scenarios()

    def session(self, name="residential", seed=42, data=None):
        run = generate_run(data or self.data, name, seed)
        return Session(**public_config(load_fixture()), run=run)

    def state(self, s):
        return s.snapshot(s.run.incident_id)

    def rec(self, s):
        return s.recommendation(s.run.incident_id, s.revision)

    def until(self, s, t):
        while s.clock_s < t:
            s.advance(s.revision)
        return self.state(s)

    def test_four_families_bounds_and_oracle(self):
        expected = {"residential": [1,1,2,3,3,2,1], "it-park": [1,1,2,3,3,3,3],
                    "kitchen": [1,2,3,2,1,0,0], "warehouse": [1,1,2,3,3,3,3]}
        self.assertEqual({f["id"] for f in public_catalog(self.data)}, set(expected))
        for f in self.data["families"]:
            b = Building(**f["building"])
            self.assertLessEqual(b.incident_floor, b.floor_count)
            states = evolve(f, 10, 60)
            self.assertEqual([s.activity for s in states], expected[f["id"]])
            self.assertTrue(all(0 <= s.activity <= 3 for s in states))
            for p, n in zip(states, states[1:]):
                self.assertLessEqual(abs(n.activity-p.activity), 1)
            if f["suppression_s"] is not None:
                self.assertTrue(all(s.suppression == "ACTIVE" for s in states if s.sim_s >= f["suppression_s"]))

    def test_seeded_delivery_order_and_full_replay(self):
        for family in self.data["families"]:
            name = family["id"]
            a,b = self.session(name),self.session(name)
            self.assertEqual(a.run, b.run)
            self.assertEqual(self.state(a), self.state(b))
            self.assertIsNone(self.state(a)["passport"]["assertions"]["location"]["value"])
            for t in range(10, 61, 10):
                x,y = a.advance(a.revision), b.advance(b.revision)
                self.assertEqual(x,y)
                self.assertEqual(x["sim_s"],t)
                self.assertTrue(all(e["occurred_s"] <= e["received_s"] <= t for e in x["observations"]))
                self.assertEqual(len({e["event_id"] for e in x["observations"]}),len(x["observations"]))
            self.assertEqual(len(self.state(a)["revision_history"]),7)
            with self.assertRaises(DomainError): a.advance(a.revision)
        a,b = self.session(seed=42),self.session(seed=43)
        times = lambda s: [(e.occurred_s,e.received_s) for e in s.run.deliveries if e.field=="activity_proxy" and e.source_kind=="DETECTOR"]
        self.assertNotEqual(times(a),times(b))

    def test_evidence_changes_resource_selection_and_stale_proposal(self):
        s=self.session()
        self.assertEqual(self.rec(s)["status"],"REVIEW_REQUIRED")
        self.until(s,10)
        rec=self.rec(s)
        self.assertEqual(rec["selected"]["unit_id"],"SIM-04")
        self.until(s,30)
        self.assertEqual(self.state(s)["passport"]["assertions"]["activity_proxy"]["status"],"CONTRADICTED")
        self.assertEqual(self.rec(s)["status"],"REVIEW_REQUIRED")
        with self.assertRaises(DomainError): s.confirm(s.run.incident_id,rec["recommendation_id"],rec["revision"],"stale","Review")
        x=self.until(s,40)
        self.assertEqual(x["passport"]["resource_requirements"][1]["status"],"CONFIRMED")
        self.assertTrue(x["revision_history"][-1]["requirements_changed"])
        self.assertEqual(self.rec(s)["selected"]["unit_id"],"SIM-02")

    def test_reservation_retained_when_requirements_change(self):
        s=self.session(); self.until(s,10); rec=self.rec(s)
        s.confirm(s.run.incident_id,rec["recommendation_id"],rec["revision"],"phase2b-confirm","Fictional review")
        x=self.until(s,40)
        self.assertTrue(x["re_review_needed"])
        self.assertEqual(x["assignment"]["unit_id"],"SIM-04")
        self.assertEqual(sum(u["state"]=="RESERVED" for u in x["units"]),1)
        self.assertIn("CAP_SUPPORT_A",x["slots"][0]["required_tags"])

    def test_fault_contradiction_missing_stale_and_independent_fields(self):
        s=self.session("it-park"); x=self.until(s,30); a=x["passport"]["assertions"]
        self.assertEqual(a["detector_integrity"]["value"],"FAULT")
        self.assertEqual(a["cause"]["status"],"CONTRADICTED")
        self.assertEqual(len(a["cause"]["alternatives"]),2)
        self.assertEqual(a["power_state"]["status"],"CONTRADICTED")
        self.assertEqual(a["assistance_count"]["status"],"UNKNOWN")
        self.assertIsNone(a["material_report"]["value"])
        self.assertEqual(self.until(s,40)["passport"]["assertions"]["power_state"]["value"],"REPORTED_ISOLATED")
        w=self.session("warehouse"); x=self.until(w,50)
        self.assertEqual(x["passport"]["assertions"]["activity_proxy"]["status"],"STALE")
        self.assertEqual(self.rec(w)["status"],"REVIEW_REQUIRED")
        self.assertEqual(x["passport"]["assertions"]["building_name"]["status"],"REPORTED")
        k=self.session("kitchen"); quiet=self.until(k,60)
        self.assertEqual(quiet["passport"]["assertions"]["activity_proxy"]["value"],"QUIET_PROXY")
        self.assertEqual(quiet["passport"]["resource_requirements"][0]["status"],"CONFIRMED")

    def test_potential_and_fault_only_reduce_without_truth(self):
        e=lambda id,kind,field,value,t:Observation(id,"case-x","detector-x" if kind=="DETECTOR" else "report-x",kind,field,value,t,t)
        events=(e("alarm","MANUAL","alarm",True,0),e("location","PREPLAN","location","building",0),
                e("ok","DETECTOR","detector_integrity","NORMAL",0),e("high","DETECTOR","activity_proxy","HIGH",1))
        p=passport(events,1,20,120)
        self.assertEqual(p["resource_requirements"][1]["status"],"POTENTIAL")
        self.assertTrue(requirements(p,("CAP_BASE",),("CAP_SUPPORT_A",))[1])
        p=passport(events+(e("fault","DETECTOR","detector_integrity","FAULT",2),),2,20,120)
        self.assertEqual(p["assertions"]["activity_proxy"]["status"],"FAULT_OR_UNVERIFIED")
        self.assertIsNone(p["severity_estimate"]["value"])

    def test_hidden_progression_isolation_and_pause(self):
        different=deepcopy(self.data); different["families"][0]["initial_activity"]=3
        a,b=self.session(),self.session(data=different)
        self.assertNotEqual(a.run.deliveries,b.run.deliveries)
        self.assertEqual(self.state(a),self.state(b))  # no detector reports admitted yet
        self.assertEqual(self.rec(a),self.rec(b))
        first=self.state(a)
        for _ in range(3): self.assertEqual(self.state(a),first)
        self.assertNotIn("deliveries",str(first))
        self.assertNotIn("initial_activity",str(first))

    def test_invalid_inputs_duplicate_and_step_race(self):
        for seed in (-1,True,2**31):
            with self.assertRaises(DomainError): self.session(seed=seed)
        bad=deepcopy(self.data); bad["families"][0]["building"]["incident_floor"]=99
        with self.assertRaises(DomainError): self.session(data=bad)
        bad=deepcopy(self.data); bad["families"][0]["growth_s"]=[11]
        with self.assertRaises(DomainError): self.session(data=bad)
        s=self.session(); alarm=s.run.deliveries[0]; before=self.state(s)
        self.assertEqual(s.ingest(alarm),before)
        with self.assertRaises(DomainError): s.ingest(replace(alarm,source_id="other"))
        with self.assertRaises(DomainError): s.ingest(next(e for e in s.run.deliveries if e.received_s>0))
        rev=s.revision
        def step(_):
            try: s.advance(rev); return "accepted"
            except DomainError as exc: return exc.code
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(step,range(2)),["accepted","CONFLICT"])
        self.assertEqual(s.clock_s,10)


class ProgressionAPI(unittest.TestCase):
    def test_api_catalog_step_reset_and_invalid(self):
        from fastapi.testclient import TestClient
        from resqgrid.api import app, sessions, sessions_lock
        with sessions_lock: sessions.clear()
        with TestClient(app) as c:
            self.assertEqual(len(c.get("/api/scenarios").json()["scenarios"]),4)
            self.assertEqual(c.post("/api/scenario-sessions",json={"scenario_id":"missing","seed":42}).status_code,422)
            payload={"scenario_id":"residential","seed":42}
            first=c.post("/api/scenario-sessions",json=payload)
            self.assertEqual(first.status_code,201,first.text)
            data=first.json(); path="/api/sessions/"+data["session_id"]; state=data["snapshot"]
            self.assertNotIn("deliveries",first.text)
            self.assertEqual(c.post(path+"/step",json={"expected_revision":-1}).status_code,422)
            self.assertEqual(c.post(path+"/step",json={"expected_revision":state["revision"]+1}).status_code,409)
            x=c.post(path+"/step",json={"expected_revision":state["revision"]})
            self.assertEqual(x.status_code,200,x.text)
            self.assertEqual(x.json()["sim_s"],10)
            self.assertEqual(c.post(path+"/generate",json={"seed":42}).status_code,422)
            new=c.post("/api/scenario-sessions",json={**payload,"replace_session_id":data["session_id"]})
            self.assertEqual(new.status_code,201,new.text)
            self.assertEqual(new.json()["snapshot"],state)
            self.assertEqual(c.post(path+"/step",json={"expected_revision":state["revision"]}).status_code,404)

"""Phase 3B development-only paired experiments; no real response data."""
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from datetime import datetime, timezone
import json
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"services"/"core"))
from resqgrid.allocation import Demand, candidate_matrix, solve, OBJECTIVE
from resqgrid.coverage import load_world, coverage_matrix, Profile, World
from resqgrid.coverage_optimizer import coverage_solve, compare_coverage
from resqgrid.coverage_oracle import independent, random_case
from resqgrid.coverage_session import create_coverage_session
from resqgrid.domain import Unit, Edge, digest, DomainError


def timed(fn, repetitions=5):
    times = []
    for _ in range(repetitions):
        t = perf_counter_ns()
        result = fn()
        times.append(perf_counter_ns()-t)
    return result, {"samples_ns": times,"median_ns":median(times),"min_ns":min(times),"max_ns":max(times)}


def brief(plan, cov):
    selected = {d["selected"]["unit_id"] for d in plan["decisions"] if d["selected"]}
    m = cov.metrics(selected)
    return {"status":plan["status"],"objective":plan["objective"],"tie_key":plan["tie_key"],
            "covered_weight":m["covered_weight"],"gap_weight":m["gap_weight"],"backup_weight":m["backup_weight"],
            "weight":m["weight"],"geographic":m["geographic"],"search_nodes":plan["search_nodes"]}


def snapshot(label,w,us,ds,now,b,limit=100000,reference_limit=100000,reps=5):
    inputs={"world":asdict(w),"units":[asdict(u) for u in us],"demands":[asdict(d) for d in ds],
            "now_s":now,"budget_s":b,"limit":limit,"reference_limit":reference_limit}
    (matrix,cov), prep_time=timed(lambda:(candidate_matrix(ds,us,w.nodes,w.edges,w.xy,now,w.ttl_s),
                                             coverage_matrix(w,us,now)),reps)
    plans={}
    for strategy in "ABCD":
        p,t=timed(lambda:solve(ds,matrix,strategy,reference_limit),reps)
        plans[strategy]={**brief(p,cov),"timing":t}
    p,t=timed(lambda:coverage_solve(ds,matrix,cov,b,limit,reference_limit),reps)
    plans["Dcov"]={**brief(p,cov),"timing":t,"baseline_status":p["baseline_status"],"pruned":p["pruned"],
                    "per_slot_delta_s":[d["delta_eta_s"] for d in p["decisions"]],
                    "aggregate_delta_eta_s":p["aggregate_delta_eta_s"]}
    return {"case":label,"inputs":inputs,"input_sha256":digest(inputs),"prep_timing":prep_time,"plans":plans}


def trajectory(strategy, threshold, weights, budget, service, activity, target, return_to_station):
    cfg={"threshold_s":threshold,"weights":weights,"budget_s":budget,"service_s":service,
         "future_activity":activity,"future_onset":30,"future_target":target,"return_to_station":return_to_station}
    s=create_coverage_session(threshold,weights,budget,service,activity,30,target)
    initial_inputs={"config":cfg,"world":asdict(s.world),"units":[asdict(u) for u in s.units.values()],
                    "observations":[asdict(e) for r in s.runs.values() for e in r.deliveries]}
    actions=[]
    # Exogenous policy: decision barriers 1 and 31; release on exact service-duration event,
    # optional return to initial station at release; no assignment-dependent arrivals.
    def advance_until(t):
        while s.clock_s<t:
            due=min((r["service_possible_s"] for r in s.reservations.values()
                     if not r["service_elapsed"] and s.clock_s<r["service_possible_s"]<=t),default=t)
            s.advance_to(s.revision,due)
            ready=[r for r in s.reservations.values() if r["service_elapsed"]]
            for r in sorted(ready,key=lambda r:r["assignment_id"]):
                uid=r["unit_id"]
                s.complete(s.revision,r["assignment_id"],True,"complete-"+r["assignment_id"],"synthetic service policy")
                if return_to_station and s.units[uid].node!=("S1" if uid=="U1" else "S2"):
                    try:
                        s.reposition(s.revision,uid,"S1" if uid=="U1" else "S2",
                                     "return-"+r["assignment_id"],"synthetic fixed return policy")
                    except DomainError as exc:
                        actions.append({"action":"return","uid":uid,"error":str(exc),"sim_s":s.clock_s})
    comparisons=[]
    for t in (1,31):
        advance_until(t)
        rec=s.recommend(s.revision)
        plan=rec["plans"][strategy]
        cov=rec["plans"]["Dcov"]
        selected=[d for d in plan["decisions"] if d["selected"]]
        now_coverage=s.snapshot()["coverage"]
        comparisons.append({"sim_s":t,"objective":plan["objective"],"slots":[
            {"incident_id":d["incident_id"],"slot_id":d["slot_id"],"unit_id":d["selected"]["unit_id"] if d["selected"] else None,
             "eta_s":d["selected"]["eta_s"] if d["selected"] else None} for d in plan["decisions"]],
            "covered_weight":now_coverage["covered_weight"],"weight":now_coverage["weight"],
            "after_coverage_weight":cov["coverage_after"]["covered_weight"] if strategy=="Dcov" else cov["baseline_coverage_after"]["covered_weight"],
            "status":plan["status"],"reviews":rec["reviews"]})
        if selected:
            s.confirm(s.revision,rec["recommendation_id"],strategy,f"confirm-{t}","synthetic paired review",True)
    advance_until(90)
    actual=[{"assignment_id":r["assignment_id"],"incident_id":r["incident_id"],"slot_id":r["slot_id"],
             "unit_id":r["unit_id"],"arrive_s":r["arrive_s"],"reserved_s":r["reserved_s"],
             "completed_s":r["completed_s"]} for r in s.completed]
    arrive_ids={a["lifecycle_id"]:a["sim_s"] for a in s.audit if a["kind"]=="ARRIVED"}
    for r in actual:
        r["actual_arrive_s"]=arrive_ids.get(r["assignment_id"])
        assert r["actual_arrive_s"]==r["arrive_s"]
    stream=[asdict(e) for r in s.runs.values() for e in r.deliveries]
    return {"config":cfg,"input_sha256":digest(initial_inputs),"initial_inputs":initial_inputs,"exogenous_observations":stream,
            "strategy":strategy,"comparisons":comparisons,"completed":actual,"actions":actions,
            "final_coverage_weight":s.snapshot()["coverage"]["covered_weight"],
            "audit":[a for a in s.audit if a["kind"]!="CLOCK_ADVANCED"]}


def main():
    w,us=load_world()
    ds=(Demand("first","base",("CAP_BASE",),"X",False),)
    cases=[]
    for threshold in (20,30,60):
        for b in (0,5,10,20):
            for weights in ((2,3),(1,1)):
                v,u=load_world(threshold_s=threshold,weights=weights)
                cases.append(snapshot(f"sensitivity-{threshold}-{b}-{weights}",v,u,ds,0,b))
    for threshold in (20,30,60):
        v,u=load_world(threshold_s=threshold)
        v=replace(v,edges=tuple(replace(e,cost_s=23) if (e.start,e.end)==("S1","R") else e for e in v.edges))
        cases.append(snapshot(f"threshold-contrast-{threshold}",v,u,ds,0,10))
    cases.extend([snapshot("high-guard",w,us,(replace(ds[0],high=True),),0,20),
                  snapshot("only-eligible",w,us[:1],ds,0,10),
                  snapshot("capacity",w,us,ds+(Demand("late","base",("CAP_BASE",),"R",True),
                                              Demand("late","support",("CAP_SUPPORT_A",),"R",True)),0,10),
                  snapshot("zero-weight",*load_world(weights=(0,0)),ds,0,10),
                  snapshot("coverage-cap",w,us,ds,0,10,limit=1),
                  snapshot("reference-cap",w,us,ds,0,10,reference_limit=1)])
    # Full-service query distinguishes exact proof from lack of proof.
    shortage=ds+(Demand("late","base",("CAP_BASE",),"R",True),)
    feasibility=[compare_coverage(shortage,us[:1],w,0,require_full=True,reference_limit=n)
                 for n in (100000,1)]
    # Dense ceiling and maximum spatial bounds (deterministic graph independent of H3).
    nodes=[f"n{i:02}" for i in range(64)]
    xy=tuple((n,(i*25,0)) for i,n in enumerate(nodes))
    profiles=tuple(Profile(n,n,p,t,1,30) for n in nodes[40:] for p,t in
                   (("base",("CAP_BASE",)),("specialist",("CAP_SUPPORT_A",))))
    edges=tuple(Edge(a,b,10) for a in nodes[:12] for b in nodes[12:20])
    edges+=tuple(Edge(a,b,10) for a in nodes[12:20] for b in nodes[40:60])
    big=World(xy,edges,(),profiles,tuple((n,2) for n in nodes[40:]))
    fleet=tuple(Unit(n,n,"AVAILABLE",True,("CAP_BASE","CAP_SUPPORT_A"),0,0) for n in nodes[:12])
    slots=tuple(Demand(f"i{i//2}",f"s{i}",("CAP_BASE",),nodes[12+i],False) for i in range(8))
    cases.append(snapshot("dense-max-spatial",big,fleet,slots,0,10,reps=1))
    checks=[]
    for seed in range(31001,31065):
        v,u,d,now,b=random_case(seed)
        expected,ot=timed(lambda:independent(v,u,d,now,b),5)
        result,pt=timed(lambda:compare_coverage(d,u,v,now,b),5)
        actual=(result["coverage_after"]["gap_weight"],*tuple(result["objective"][k] for k in OBJECTIVE),tuple(result["tie_key"]))
        baseline=(*tuple(result["reference"]["objective"][k] for k in OBJECTIVE),tuple(result["reference"]["tie_key"]))
        match=actual==expected["coverage"] and baseline==expected["baseline"] and result["status"]=="OPTIMAL"
        checks.append({"seed":seed,"match":match,"actual":actual,"expected":expected,"baseline":baseline,
                       "production_timing":pt,"oracle_timing":ot})
    trajectories=[]
    for label,service,activity,target,ret,b in (
            ("beneficial-late-specialist",20,"HIGH","R",False,10),
            ("later-arrival-improvement",10,"HIGH","R",False,10),
            ("unfavorable-late-base",20,"LOW","S2",False,10),
            ("equal-budget-zero",20,"HIGH","R",False,0),
            ("release-and-return",10,"HIGH","R",True,10)):
        pair=[trajectory(s,30,(2,3),b,service,activity,target,ret) for s in ("D","Dcov")]
        assert pair[0]["input_sha256"]==pair[1]["input_sha256"]
        trajectories.append({"case":label,"pair":pair})
    files=["datasets/phase3b-v1.json","services/core/resqgrid/coverage.py","services/core/resqgrid/coverage_optimizer.py",
           "services/core/resqgrid/coverage_session.py","services/core/resqgrid/coverage_oracle.py",
           "services/core/resqgrid/allocation.py","services/core/resqgrid/domain.py","services/core/resqgrid/routing.py",
           "services/core/resqgrid/dispatch.py","services/core/resqgrid/joint_session.py","services/core/resqgrid/intelligence.py",
           "services/core/resqgrid/progression.py","scripts/run-phase3b-core-experiments.py"]
    result={"simulation":True,"purpose":"preliminary synthetic development verification; not Hyderabad or final benchmark",
            "recorded_at_utc":datetime.now(timezone.utc).isoformat(),"python":platform.python_version(),"platform":platform.platform(),
            "parent_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "source_sha256_normalized_lf":{f:sha256((ROOT/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for f in files},
            "cases":cases,"oracle":checks,"feasibility_status":[p["status"] for p in feasibility],"trajectories":trajectories}
    target=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"evidence"/"tests"/"phase3b-core-experiments.json"
    target.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("Oracle",sum(c["match"] for c in checks),"/",len(checks))
    print("Snapshot cases",len(cases),"Full feasibility",result["feasibility_status"])
    for c in cases[-7:]:
        print(c["case"],[(s,c["plans"][s]["status"],c["plans"][s]["objective"]["total_eta_s"],
                         c["plans"][s]["gap_weight"],c["plans"][s]["search_nodes"]) for s in ("D","Dcov")])
    for p in trajectories:
        print(p["case"],[(x["strategy"],x["comparisons"][1]["objective"]["total_unmet"],
                         x["comparisons"][1]["objective"]["total_eta_s"],x["comparisons"][0]["after_coverage_weight"]) for x in p["pair"]])
    if not all(c["match"] for c in checks):
        raise SystemExit(1)


if __name__=="__main__":
    main()

"""Preliminary paired synthetic experiments; no final benchmark or physical performance."""
import json
import platform
import subprocess
from datetime import datetime, timezone
from hashlib import sha256
import sys
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "core"))
from resqgrid.allocation import candidate_matrix, solve, OBJECTIVE, STRATEGIES, Demand, NODE_LIMIT
from resqgrid.allocation_oracle import oracle, random_instance, instance
from resqgrid.joint_session import create_joint
from resqgrid.domain import Unit, Edge, digest


def paired(label, args):
    ds, units, nodes, edges, xy, now, ttl = args
    inputs = {"demands":[asdict(d) for d in ds], "units":[asdict(u) for u in units],
              "nodes":nodes,"edges":[asdict(e) for e in edges],"xy_m":xy,"sim_s":now,"ttl_s":ttl}
    t = perf_counter_ns()
    matrix = candidate_matrix(*args)
    matrix_ns = perf_counter_ns()-t
    plans = {}
    for strategy in STRATEGIES:
        t = perf_counter_ns()
        plan = solve(ds, matrix, strategy)
        elapsed = perf_counter_ns()-t
        plans[strategy] = {"input_sha256":digest(inputs),"objective":plan["objective"],"assignment":plan["tie_key"],
                           "status":plan["status"],"search_nodes":plan["search_nodes"],"elapsed_ns":elapsed,
                           "decisions":plan["decisions"]}
    return {"case":label,"inputs":inputs,"input_sha256":digest(inputs),"matrix_elapsed_ns":matrix_ns,"plans":plans}


def dynamic():
    s = create_joint(42)
    while s.clock_s < 10:
        s.advance(s.revision)
    first = paired("pre-confirm-t10", (s._state()[1], tuple(s.units.values()), tuple(s.xy), s.edges, s.xy, s.clock_s, s.ttl_s))
    rec = s.recommend(s.revision)
    s.confirm(s.revision, rec["recommendation_id"], "D", "experiment", "Fictional paired snapshot", False)
    before = list(s.reservations.values())
    while s.clock_s < 40:
        s.advance(s.revision)
    later = paired("post-confirm-t40", (s._state()[1], tuple(s.units.values()), tuple(s.xy), s.edges, s.xy, s.clock_s, s.ttl_s))
    later["retained_reservations"] = list(s.reservations.values())
    later["retention_verified"] = before == later["retained_reservations"]
    later["evidence_revisions"] = [{"incident_id":c["incident_id"],"revision":c["evidence_revision"],
                                    "requirements":c["passport"]["resource_requirements"],"review":c["review_reason"]} for c in s.snapshot()["incidents"]]
    return [first, later]


def stress():
    ds = tuple(Demand(f"i{i//2}",f"slot{i%2}",("CAP_BASE",),f"i{i//2}",False) for i in range(8))
    units = tuple(Unit(f"u{i:02}",f"u{i:02}","AVAILABLE",True,("CAP_BASE",),0,0) for i in range(12))
    xy = {u.node:(i,0) for i,u in enumerate(units)}
    xy.update({f"i{i}":(i,100) for i in range(4)})
    edges = tuple(Edge(u.node,f"i{i}",10) for u in units for i in range(4))
    return paired("dense-ceiling-8-slots-12-units", (ds,units,tuple(xy),edges,xy,0,120))


def main():
    cases = [paired(label, instance(label)) for label in ("equal","suboptimal","insufficient","scarce")]
    cases.extend(dynamic())
    cases.append(stress())
    checks = []
    for seed in range(20261227,20261291):
        args = random_instance(seed)
        matrix = candidate_matrix(*args)
        t = perf_counter_ns()
        p = solve(args[0],matrix,"D")
        elapsed = perf_counter_ns()-t
        t = perf_counter_ns()
        expected = oracle(args[0],matrix)
        oracle_ns = perf_counter_ns()-t
        actual = (tuple(p["objective"][n] for n in OBJECTIVE),tuple(p["tie_key"]))
        checks.append({"seed":seed,"slots":len(args[0]),"units":len(args[1]),"match":actual==expected,
                       "actual":actual,"oracle":expected,"status":p["status"],"solve_ns":elapsed,"oracle_ns":oracle_ns})
    timings = [c["solve_ns"] for c in checks]
    paths = ["datasets/phase3a.json", "datasets/phase2b.json", "services/core/resqgrid/allocation.py",
             "services/core/resqgrid/allocation_oracle.py", "services/core/resqgrid/joint_session.py",
             "services/core/resqgrid/dispatch.py", "services/core/resqgrid/routing.py",
             "services/core/resqgrid/progression.py", "services/core/resqgrid/intelligence.py",
             "scripts/run-phase3a-experiments.py"]
    provenance = {"recorded_at_utc":datetime.now(timezone.utc).isoformat(),
                  "parent_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                  "working_tree_dirty":bool(subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip()),
                  "source_sha256_normalized_lf":{p:sha256((ROOT/p).read_bytes().replace(b"\r\n",b"\n")).hexdigest() for p in paths}}
    result={"simulation":True,"provenance":provenance,"purpose":"preliminary correctness experiments, not final benchmark",
            "environment":{"python":platform.python_version(),"platform":platform.platform()},
            "node_limit":NODE_LIMIT,"objective_order":OBJECTIVE,"cases":cases,"oracle_checks":checks,
            "oracle_summary":{"matches":sum(c["match"] for c in checks),"total":len(checks),
                              "solve_ns_min":min(timings),"solve_ns_median":median(timings),"solve_ns_max":max(timings)},
            "timing_notes":"One perf_counter_ns measurement per solve, including explainability output; candidate matrix measured separately; timing nondeterministic."}
    target = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"evidence"/"tests"/"phase3a-experiments.json"
    target.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    for c in cases:
        print(c["case"],[(s,list(p["objective"].values()),p["status"],p["elapsed_ns"]) for s,p in c["plans"].items()])
    print(result["oracle_summary"])
    if not all(c["match"] and c["status"]=="OPTIMAL" for c in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

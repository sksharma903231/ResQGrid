"""Guarded lexicographic joint search, ADR-028 (synthetic only)."""
from .allocation import solve, score, OBJECTIVE, NODE_LIMIT, candidate_matrix
from .coverage import coverage_matrix, World
from .domain import DomainError

VERSION = "coverage-epsilon-v1"


def assignment(plan):
    return {(d["incident_id"], d["slot_id"]): d["selected"]["unit_id"] if d["selected"] else None
            for d in plan["decisions"]}


def coverage_solve(demands, matrix, coverage, budget_s=10, work_limit=NODE_LIMIT,
                   reference_limit=NODE_LIMIT, require_full=False):
    if (type(budget_s) is not int or not 0 <= budget_s <= 180 or
            type(work_limit) is not int or not 1 <= work_limit <= NODE_LIMIT or type(require_full) is not bool):
        raise DomainError("INVALID", "Invalid search policy")
    base = solve(demands, matrix, "D", reference_limit)
    reference = assignment(base)
    q0 = tuple(base["objective"][k] for k in OBJECTIVE[:3])
    t0 = base["objective"]["total_eta_s"]
    choices = {d.key: {r["unit_id"]: r for r in matrix[d.key] if r["eligible"]} for d in demands}
    ref_eta = {key: choices[key][uid]["eta_s"] for key, uid in reference.items() if uid is not None}
    best = dict(reference)
    visited, limited, pruned = 0, False, 0

    def value(chosen):
        objective, tie = score(demands, matrix, chosen)
        return (coverage.gap({u for u in chosen.values() if u is not None}), objective[3], objective[4], tie)

    best_value = value(best)
    ds = sorted(demands, key=lambda d: (not d.high, len(choices[d.key]), d.key))
    if require_full and q0[1]:
        # Under slack, partial baseline is feasible; this query explicitly disallows it.
        return {"simulation": True, "algorithm": VERSION, "reference": base,
                "status": "INFEASIBLE" if base["status"] == "OPTIMAL" else "UNKNOWN_LIMIT",
                "assignment": None, "decisions": [], "search_nodes": 0, "pruned": 0,
                "budget_s": budget_s, "reason": "All confirmed slots required; no full incumbent"}

    if base["status"] == "OPTIMAL":
        def visit(i, chosen, used, h, n, incidents, eta, delays):
            nonlocal best, best_value, visited, limited, pruned
            if visited >= work_limit:
                limited = True
                return
            visited += 1
            if (h > q0[0] or n > q0[1] or len(incidents) > q0[2] or eta > t0+budget_s
                    or coverage.gap(used) > best_value[0]):
                pruned += 1
                return
            if i == len(ds):
                if (h, n, len(incidents)) == q0:
                    v = value(chosen)
                    if v < best_value:
                        best, best_value = dict(chosen), v
                return
            d = ds[i]
            for uid, row in sorted(choices[d.key].items(), key=lambda p: (p[1]["eta_s"], p[0])):
                if uid in used:
                    continue
                delay = row["eta_s"]-ref_eta[d.key] if d.key in ref_eta else 0
                if delay > (0 if d.high else min(budget_s, 10)):
                    continue
                positive = delays.get(d.incident_id, 0)+max(delay, 0)
                if positive > budget_s:
                    continue
                chosen[d.key] = uid
                visit(i+1, chosen, used | {uid}, h, n, incidents, eta+row["eta_s"],
                      {**delays, d.incident_id: positive})
                if limited:
                    return
            if d.key not in ref_eta:  # every reference-served slot stays served
                chosen[d.key] = None
                visit(i+1, chosen, used, h+int(d.high), n+1, incidents | {d.incident_id}, eta, delays)
            chosen.pop(d.key, None)
        visit(0, {}, set(), 0, 0, set(), 0, {})
    status = "REFERENCE_LIMIT" if base["status"] != "OPTIMAL" else "FEASIBLE_LIMIT" if limited else "OPTIMAL"
    obj, tie = score(demands, matrix, best)
    selected_ids = {u for u in best.values() if u is not None}
    baseline_ids = {u for u in reference.values() if u is not None}
    decisions = []
    for old in base["decisions"]:
        key = (old["incident_id"], old["slot_id"])
        uid = best[key]
        rows = [{**r, "decision": ("Retained baseline incumbent at reference limit"
                 if base["status"] != "OPTIMAL" else "Selected by coverage-aware search")
                 if r["unit_id"] == uid else
                 r["reason"] if not r["eligible"] else "Eligible alternative not selected"} for r in old["candidates"]]
        selected = next((r for r in rows if r["unit_id"] == uid), None)
        decisions.append({**old, "selected": selected, "candidates": rows, "unmet": uid is None,
                          "delta_eta_s": selected["eta_s"]-ref_eta[key] if selected and key in ref_eta else None})
    before = coverage.metrics()
    after = coverage.metrics(selected_ids)
    ref_after = coverage.metrics(baseline_ids)
    return {"simulation": True, "strategy": "Dcov", "algorithm": VERSION, "status": status,
            "baseline_status": base["status"], "reference": base, "objective": dict(zip(OBJECTIVE, obj)),
            "assignment": list(tie), "tie_key": list(tie), "decisions": decisions,
            "coverage_before": before, "coverage_after": after, "baseline_coverage_after": ref_after,
            "coverage_loss_weight": before["covered_weight"]-after["covered_weight"],
            "budget_s": budget_s, "individual_nonhigh_cap_s": min(budget_s, 10),
            "aggregate_delta_eta_s": obj[3]-t0, "search_nodes": visited, "pruned": pruned, "work_limit": work_limit}


def compare_coverage(demands, units, world: World, now_s, budget_s=10, work_limit=NODE_LIMIT,
                     reference_limit=NODE_LIMIT, require_full=False):
    matrix = candidate_matrix(demands, units, world.nodes, world.edges, world.xy, now_s, world.ttl_s)
    cov = coverage_matrix(world, units, now_s)
    return coverage_solve(demands, matrix, cov, budget_s, work_limit, reference_limit, require_full)

"""Bounded joint allocation, RQ-05/06/08/10. No hidden state or external dependencies."""
from dataclasses import dataclass, asdict
from .domain import Slot, Unit, Edge, DomainError, identifier
from .dispatch import recommend

VERSION = "joint-bnb-v1"
OBJECTIVE = ("high_priority_unmet", "total_unmet", "incidents_with_unmet",
             "total_eta_s", "specialist_on_base")
MAX_SLOTS, MAX_UNITS, NODE_LIMIT = 8, 12, 100_000
STRATEGIES = {"A": "Sequential straight-line", "B": "Sequential road ETA",
              "C": "Priority and constrained-slot greedy ETA", "D": "Joint lexicographic search"}


@dataclass(frozen=True)
class Demand:
    incident_id: str
    slot_id: str
    required_tags: tuple[str, ...]
    target: str
    high: bool
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if (not all(identifier(v) for v in (self.incident_id, self.slot_id, self.target, *self.required_tags))
                or not self.required_tags or len(set(self.required_tags)) != len(self.required_tags)
                or type(self.high) is not bool):
            raise DomainError("INVALID", "Invalid fictional resource slot")

    @property
    def key(self):
        return (self.incident_id, self.slot_id)


def candidate_matrix(demands: tuple[Demand, ...], units: tuple[Unit, ...],
                     nodes: tuple[str, ...], edges: tuple[Edge, ...],
                     xy: dict[str, tuple[int, int]], now_s: int, ttl_s: int) -> dict:
    if (len(demands) > MAX_SLOTS or len(units) > MAX_UNITS or
            len({d.key for d in demands}) != len(demands) or
            len({u.unit_id for u in units}) != len(units) or
            set(xy) != set(nodes) or any(len(p) != 2 or any(type(v) is not int for v in p) for p in xy.values())):
        raise DomainError("INVALID", "Allocation limit, duplicate identity or invalid geometry")
    if any(d.target not in xy for d in demands) or any(u.node not in xy for u in units):
        raise DomainError("INVALID", "Location outside synthetic graph")
    matrix = {}
    by_id = {u.unit_id: u for u in units}
    for d in sorted(demands, key=lambda d: d.key):
        rows = recommend((Slot(d.slot_id, d.required_tags),), None, units, nodes, edges,
                         d.target, now_s, ttl_s)["candidates"]
        for row in rows:
            u = by_id[row["unit_id"]]
            a, b = xy[u.node], xy[d.target]
            row["distance_sq_m2"] = sum((x-y)**2 for x, y in zip(a, b))
            row["specialist_on_base"] = int("CAP_SUPPORT_A" in u.tags and "CAP_SUPPORT_A" not in d.required_tags)
        matrix[d.key] = rows
    return matrix


def score(demands, matrix, assignment):
    unmet = [d for d in demands if assignment.get(d.key) is None]
    rows = [next(c for c in matrix[d.key] if c["unit_id"] == assignment[d.key])
            for d in demands if assignment.get(d.key) is not None]
    values = (sum(d.high for d in unmet), len(unmet), len({d.incident_id for d in unmet}),
              sum(r["eta_s"] for r in rows), sum(r["specialist_on_base"] for r in rows))
    # ASCII unit IDs, '~' sorts after all valid IDs. Slot order canonical.
    tie = tuple(assignment.get(d.key) or "~" for d in sorted(demands, key=lambda d: d.key))
    return values, tie


def solve(demands: tuple[Demand, ...], matrix: dict, strategy: str, work_limit: int = NODE_LIMIT) -> dict:
    """Search over eligible unit IDs + unserved. Limit counts recursion nodes, not time."""
    if strategy not in STRATEGIES or type(work_limit) is not int or not 1 <= work_limit <= NODE_LIMIT:
        raise DomainError("INVALID", "Unknown strategy or invalid work limit")
    ds = sorted(demands, key=lambda d: d.key)
    if len(ds) > MAX_SLOTS or len({d.key for d in ds}) != len(ds):
        raise DomainError("INVALID", "Invalid slot count or identity")
    eligible = {d.key: [c for c in matrix[d.key] if c["eligible"]] for d in ds}
    constrained = sorted(ds, key=lambda d: (not d.high, len(eligible[d.key]), d.key))

    def greedy(order, metric, scarcity_tie=False):
        taken, result = set(), {}
        for d in order:
            choices = [c for c in eligible[d.key] if c["unit_id"] not in taken]
            choice = min(choices, key=lambda c: (c[metric], c["specialist_on_base"] if scarcity_tie else 0, c["unit_id"]), default=None)
            result[d.key] = choice["unit_id"] if choice else None
            if choice:
                taken.add(choice["unit_id"])
        return result

    visited, exhausted = 0, False
    if strategy == "A":
        best = greedy(ds, "distance_sq_m2")
    elif strategy == "B":
        best = greedy(ds, "eta_s")
    else:
        best = greedy(constrained, "eta_s", True)
    best_score = score(ds, matrix, best)
    if strategy == "D":
        def visit(i, chosen, used, high_unmet, total_unmet):
            nonlocal best, best_score, visited, exhausted
            if visited >= work_limit:
                exhausted = True
                return
            visited += 1
            # Every extension can only increase the two shortage counts.
            if (high_unmet, total_unmet) > best_score[0][:2]:
                return
            if i == len(constrained):
                value = score(ds, matrix, chosen)
                if value < best_score:
                    best, best_score = dict(chosen), value
                return
            d = constrained[i]
            for c in sorted(eligible[d.key], key=lambda c: (c["eta_s"], c["specialist_on_base"], c["unit_id"])):
                uid = c["unit_id"]
                if uid not in used:
                    chosen[d.key] = uid
                    visit(i+1, chosen, used | {uid}, high_unmet, total_unmet)
                    if exhausted:
                        return
            chosen[d.key] = None
            visit(i+1, chosen, used, high_unmet + int(d.high), total_unmet+1)
            chosen.pop(d.key, None)
        visit(0, {}, set(), 0, 0)
    assigned_to = {uid: key for key, uid in best.items() if uid is not None}
    decisions = []
    for d in ds:
        uid = best[d.key]
        rows = []
        for c in matrix[d.key]:
            other = assigned_to.get(c["unit_id"])
            explanation = ("Selected by " + STRATEGIES[strategy] if c["unit_id"] == uid else
                           c["reason"] if not c["eligible"] else
                           "Allocated to " + "/".join(other) if other else
                           "Eligible alternative not selected by " + STRATEGIES[strategy])
            rows.append({**c, "decision": explanation})
        decisions.append({**asdict(d), "selected": next((c for c in rows if c["unit_id"] == uid), None),
                          "candidates": rows, "unmet": uid is None})
    return {"strategy": strategy, "algorithm": VERSION, "label": STRATEGIES[strategy],
            "status": ("FEASIBLE_LIMIT" if exhausted else "OPTIMAL") if strategy == "D" else "HEURISTIC",
            "objective": dict(zip(OBJECTIVE, best_score[0])), "tie_key": list(best_score[1]),
            "search_nodes": visited, "work_limit": work_limit, "decisions": decisions}


def compare(demands, units, nodes, edges, xy, now_s, ttl_s):
    matrix = candidate_matrix(demands, units, nodes, edges, xy, now_s, ttl_s)
    return {s: solve(demands, matrix, s) for s in STRATEGIES}

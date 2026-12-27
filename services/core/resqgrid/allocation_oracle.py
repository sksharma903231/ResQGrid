"""Independent Cartesian-product oracle for tiny synthetic assignment instances."""
from itertools import product
from random import Random
from .allocation import Demand
from .domain import Unit, Edge


def oracle(demands, matrix):
    ordered = sorted(demands, key=lambda d: (d.incident_id, d.slot_id))
    choices = [[None] + [r for r in matrix[d.key] if r["eligible"]] for d in ordered]
    best = None
    for combo in product(*choices):
        ids = [r["unit_id"] for r in combo if r is not None]
        if len(set(ids)) != len(ids):
            continue
        missing = [(d.incident_id, d.high) for d, row in zip(ordered, combo) if row is None]
        cost = (sum(1 for _, high in missing if high), len(missing), len(set(i for i, _ in missing)),
                sum(row["eta_s"] for row in combo if row is not None),
                sum(row["specialist_on_base"] for row in combo if row is not None))
        key = tuple(row["unit_id"] if row is not None else "~" for row in combo)
        if best is None or (cost, key) < best:
            best = cost, key
    return best


def random_instance(seed):
    rng = Random(seed)
    n, m = rng.randint(1, 4), rng.randint(1, 5)
    targets, stations = [f"i{i}" for i in range(n)], [f"u{i}" for i in range(m)]
    demands = tuple(Demand(t, "base", ("CAP_BASE",) if rng.randrange(2) else ("CAP_SUPPORT_A",), t, bool(rng.randrange(2))) for t in targets)
    units = tuple(Unit(s, s, "AVAILABLE" if rng.randrange(5) else "BUSY", True,
                       ("CAP_BASE", "CAP_SUPPORT_A") if rng.randrange(2) else ("CAP_BASE",), rng.randrange(4), 0) for s in stations)
    edges = tuple(Edge(s, t, rng.randrange(1, 40), rng.randrange(5)==0) for s in stations for t in targets)
    xy = {node: (rng.randrange(100), rng.randrange(100)) for node in [*targets, *stations]}
    return demands, units, tuple(xy), edges, xy, 0, 120

def instance(case):
    # All synthetic; direct graph edges make hand computation trivial.
    if case == "equal":
        ds = (Demand("a", "base", ("CAP_BASE",), "a", False),)
        costs = [[2], [9]]
        tags = [("CAP_BASE",)] * 2
    elif case == "suboptimal":
        ds = (Demand("a", "base", ("CAP_BASE",), "a", False), Demand("b", "base", ("CAP_BASE",), "b", False))
        costs = [[2, 3], [4, 50]]
        tags = [("CAP_BASE",)] * 2
    elif case == "scarce":
        ds = (Demand("a", "base", ("CAP_BASE",), "a", False), Demand("b", "support", ("CAP_SUPPORT_A",), "b", True))
        costs = [[2, 3], [4, 50]]
        tags = [("CAP_BASE", "CAP_SUPPORT_A"), ("CAP_BASE",)]
    elif case == "insufficient":
        ds = (Demand("a", "base", ("CAP_BASE",), "a", False), Demand("b", "base", ("CAP_BASE",), "b", True),
              Demand("b", "support", ("CAP_SUPPORT_A",), "b", True))
        costs = [[2, 3]]
        tags = [("CAP_BASE",)]
    else:
        raise ValueError(case)
    targets = sorted({d.target for d in ds})
    units = tuple(Unit(f"u{i}", f"u{i}", "AVAILABLE", True, tag, 0, 0) for i, tag in enumerate(tags))
    xy = {t: (100*i, 0) for i, t in enumerate(targets)}
    xy.update({u.node: (i*10, 10) for i,u in enumerate(units)})
    edges = tuple(Edge(u.node, t, costs[i][j]) for i,u in enumerate(units) for j,t in enumerate(targets))
    return ds, units, tuple(xy), edges, xy, 0, 120

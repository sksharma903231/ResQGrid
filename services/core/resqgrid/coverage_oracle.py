"""Independent exhaustive checker. No production route/candidate/coverage/scoring imports."""
from itertools import product
from math import inf
from random import Random
from .allocation import Demand
from .coverage import Profile, World
from .domain import Unit, Edge


def independent(world, units, demands, now, budget):
    ds = sorted(demands, key=lambda d: d.key)
    nodes = list(world.nodes)
    distances = {(a, b): 0 if a == b else inf for a in nodes for b in nodes}
    for e in world.edges:
        if not e.closed:
            distances[e.start, e.end] = min(distances[e.start, e.end], e.cost_s)
    for k in nodes:
        for a in nodes:
            for b in nodes:
                distances[a, b] = min(distances[a, b], distances[a, k]+distances[k, b])
    idle = {u.unit_id: u for u in units if u.state == "AVAILABLE" and u.ready is True and
            0 <= now-u.observed_s <= world.ttl_s}
    etas = {}
    for i, d in enumerate(ds):
        for uid, u in idle.items():
            if set(d.required_tags) <= set(u.tags) and distances[u.node, d.target] < inf:
                etas[i, uid] = distances[u.node, d.target]+u.turnout_s
    profile_ids = [{uid for uid, u in idle.items() if set(p.tags) <= set(u.tags) and
                    distances[u.node, p.node]+u.turnout_s <= p.threshold_s} for p in world.profiles]
    def gap(a):
        used = set(a)-{None}
        return sum(p.weight for p, ids in zip(world.profiles, profile_ids) if not ids-used)
    def obj(a):
        empty = [ds[i] for i, uid in enumerate(a) if uid is None]
        return (sum(d.high for d in empty), len(empty), len({d.incident_id for d in empty}),
                sum(etas[i, uid] for i, uid in enumerate(a) if uid is not None),
                sum("CAP_SUPPORT_A" in idle[uid].tags and "CAP_SUPPORT_A" not in ds[i].required_tags
                    for i, uid in enumerate(a) if uid is not None),
                tuple(uid if uid is not None else "~" for uid in a))
    choices = [[None]+sorted(uid for j, uid in etas if j == i) for i in range(len(ds))]
    feasible = [a for a in product(*choices) if len(set(a)-{None}) == sum(v is not None for v in a)]
    baseline = min(feasible, key=obj)
    base_obj = obj(baseline)
    guarded = []
    for a in feasible:
        if obj(a)[:3] != base_obj[:3] or obj(a)[3] > base_obj[3]+budget:
            continue
        deltas = {}
        valid = True
        for i, uid in enumerate(baseline):
            if uid is None:
                continue
            if a[i] is None:
                valid = False
                break
            delay = etas[i, a[i]]-etas[i, uid]
            if delay > (0 if ds[i].high else min(10, budget)):
                valid = False
                break
            deltas[ds[i].incident_id] = deltas.get(ds[i].incident_id, 0)+max(0, delay)
        if valid and all(v <= budget for v in deltas.values()):
            guarded.append(a)
    best = min(guarded, key=lambda a: (gap(a), *obj(a)[3:]))
    return {"baseline": base_obj, "coverage": (gap(best), *obj(best)), "assignments": len(feasible),
            "guarded": len(guarded), "profile_ids": [sorted(v) for v in profile_ids]}


def random_case(seed):
    rng = Random(seed)
    n = rng.randint(2, 6)
    nodes = [f"n{i}" for i in range(n)]
    xy = tuple((node, (i*100, 0)) for i, node in enumerate(nodes))
    edges = tuple(Edge(a, b, rng.randint(1, 30), rng.random() < .1)
                  for a in nodes for b in nodes if a != b and rng.random() < .6)
    tag_sets = (("CAP_BASE",), ("CAP_SUPPORT_A",), ("CAP_BASE", "CAP_SUPPORT_A"))
    units = tuple(Unit(f"u{i}", rng.choice(nodes), rng.choice(("AVAILABLE",)*4+("BUSY",)),
                       rng.choice((True, True, True, None)), rng.choice(tag_sets), rng.randint(0, 4), rng.choice((0, 0, 2)))
                  for i in range(rng.randint(1, 5)))
    profiles = tuple(Profile(node, node, "p", rng.choice(tag_sets), rng.randint(0, 5), rng.randint(10, 60))
                     for node in nodes[:rng.randint(1, n)])
    world = World(xy, edges, (), profiles, tuple((p.cell, p.weight) for p in profiles))
    demands = tuple(Demand(f"i{i//2}", f"s{i}", rng.choice(tag_sets), rng.choice(nodes), rng.choice((True, False)))
                    for i in range(rng.randint(1, 4)))
    return world, units, demands, 1, rng.choice((0, 5, 10, 20))

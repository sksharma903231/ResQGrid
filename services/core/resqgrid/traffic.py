"""Bounded, synthetic, single-intersection traffic replay."""
from collections import deque
from dataclasses import dataclass

from .domain import DomainError, Edge


@dataclass(frozen=True)
class SignalPlan:
    phases: tuple[tuple[str, ...], ...]
    conflicts: tuple[tuple[str, str], ...]
    green_s: int
    clearance_s: int

    def __post_init__(self):
        if (not 1 <= len(self.phases) <= 8
                or any(not 1 <= len(phase) <= 8 or len(set(phase)) != len(phase)
                       for phase in self.phases)
                or any(type(value) is not int or not 1 <= value <= 60
                       for value in (self.green_s, self.clearance_s))):
            raise DomainError("INVALID", "Invalid synthetic signal plan")
        movements = {movement for phase in self.phases for movement in phase}
        if (len(movements) > 8 or len(self.conflicts) > 28
                or any(a == b or a not in movements or b not in movements for a, b in self.conflicts)
                or any(a in phase and b in phase for phase in self.phases for a, b in self.conflicts)):
            raise DomainError("INVALID", "Invalid or conflicting signal movements")


@dataclass(frozen=True)
class Arrival:
    vehicle_id: str
    movement: str
    enter_s: int
    emergency: bool = False


def reservation_arrival(
    reservation: dict, edges: tuple[Edge, ...], controlled_edge: tuple[str, str], movement: str,
) -> Arrival:
    """Project an existing confirmed lifecycle route onto one controlled edge."""
    costs = {}
    for edge in edges:
        if not edge.closed:
            pair = (edge.start, edge.end)
            costs[pair] = min(costs.get(pair, edge.cost_s), edge.cost_s)
    path = reservation["path"]
    segments = tuple(zip(path, path[1:]))
    if (segments.count(controlled_edge) != 1 or any(segment not in costs for segment in segments)
            or sum(costs[segment] for segment in segments) != reservation["arrive_s"] - reservation["depart_s"]):
        raise DomainError("INVALID", "Reservation does not match the intersection route")
    approach_s = sum(costs[segment] for segment in segments[:segments.index(controlled_edge)])
    return Arrival(reservation["assignment_id"], movement, reservation["depart_s"] + approach_s, True)


def _simulate(plan: SignalPlan, demand: tuple[Arrival, ...], horizon_s: int, priority: bool) -> dict:
    arrivals = iter(demand)
    upcoming = next(arrivals, None)
    queues = {movement: deque() for phase in plan.phases for movement in phase}
    requests = deque()
    passed = {}
    trace = []
    phase_index = 0
    mode = "NORMAL"
    remaining = plan.green_s
    grant = None

    for now in range(horizon_s):
        while upcoming is not None and upcoming.enter_s == now:
            if priority and upcoming.emergency:
                requests.append(upcoming)
            else:
                queues[upcoming.movement].append(upcoming)
            upcoming = next(arrivals, None)

        if remaining == 0:
            if mode == "NORMAL":
                mode = "CLEAR_BEFORE"
                phase_index = (phase_index + 1) % len(plan.phases)
                remaining = plan.clearance_s
            elif mode == "CLEAR_BEFORE" and requests:
                mode, remaining, grant = "PRIORITY", 1, requests.popleft()
            elif mode == "PRIORITY":
                mode, remaining, grant = "CLEAR_AFTER", plan.clearance_s, None
            else:
                mode, remaining = "NORMAL", plan.green_s

        served = []
        if mode == "NORMAL":
            green = plan.phases[phase_index]
            for movement in green:
                if queues[movement]:
                    served.append(queues[movement].popleft())
        elif mode == "PRIORITY":
            green, served = (grant.movement,), [grant]
        else:
            green = ()
        for vehicle in served:
            passed[vehicle.vehicle_id] = now
        trace.append({"time_s": now, "phase": mode, "green": green,
                      "passed": tuple(vehicle.vehicle_id for vehicle in served)})
        remaining -= 1

    outcomes = []
    for vehicle in demand:
        passage = passed.get(vehicle.vehicle_id)
        outcomes.append({"vehicle_id": vehicle.vehicle_id, "movement": vehicle.movement,
                         "emergency": vehicle.emergency, "enter_s": vehicle.enter_s,
                         "passage_s": passage,
                         "observed_wait_s": (horizon_s if passage is None else passage) - vehicle.enter_s})
    metrics = {}
    for emergency, label in ((True, "emergency"), (False, "civilian")):
        group = [result for result in outcomes if result["emergency"] == emergency]
        metrics[label] = {"vehicles": len(group),
                          "unserved": sum(result["passage_s"] is None for result in group),
                          "total_observed_wait_s": sum(result["observed_wait_s"] for result in group)}
    return {"metrics": metrics, "vehicles": outcomes, "trace": trace}


def compare(plan: SignalPlan, arrivals: tuple[Arrival, ...], horizon_s: int) -> dict:
    """Replay identical arrivals. Emergency wait is added route delay at the signal."""
    movements = {movement for phase in plan.phases for movement in phase}
    if (type(horizon_s) is not int or not 1 <= horizon_s <= 3600 or len(arrivals) > 1024
            or len({vehicle.vehicle_id for vehicle in arrivals}) != len(arrivals)
            or any(not vehicle.vehicle_id or vehicle.movement not in movements
                   or type(vehicle.emergency) is not bool or type(vehicle.enter_s) is not int
                   or not 0 <= vehicle.enter_s < horizon_s for vehicle in arrivals)):
        raise DomainError("INVALID", "Invalid or unbounded synthetic traffic demand")
    demand = tuple(sorted(arrivals, key=lambda vehicle: (vehicle.enter_s, vehicle.vehicle_id)))
    return {"provenance": "SYNTHETIC_SIMULATION_V1", "horizon_s": horizon_s,
            "normal": _simulate(plan, demand, horizon_s, False),
            "priority": _simulate(plan, demand, horizon_s, True)}

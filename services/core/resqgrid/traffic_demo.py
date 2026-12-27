"""Fictional demand shared by the dashboard and benchmark runner."""
from .traffic import Arrival, SignalPlan, compare

PLAN = SignalPlan((("north",), ("east",)), (("north", "east"),), 4, 2)
DEMAND = (
    Arrival("E1", "east", 4, True),
    Arrival("E2", "north", 4, True),
    *(Arrival(f"C{i}", "east", 0) for i in range(8)),
    Arrival("CN", "north", 4),
)


def traffic_demo() -> dict:
    return compare(PLAN, DEMAND, 36)

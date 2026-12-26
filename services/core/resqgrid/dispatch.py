"""Single-slot eligible ETA strategy; not full A/B/C/D (RQ-05–08)."""
from .domain import Unit, Slot, Edge
from .routing import shortest_path


def recommend(slots: tuple[Slot, ...], review: str | None, units: tuple[Unit, ...], nodes: tuple[str, ...], edges: tuple[Edge, ...], target: str | None, now_s: int, ttl_s: int) -> dict:
    if review or len(slots) != 1:
        return {"status": "REVIEW_REQUIRED", "reason": review or "Multi-slot allocation deferred", "candidates": [], "selected": None}
    slot = slots[0]
    candidates = []
    for unit in sorted(units, key=lambda u: u.unit_id):
        reason = None
        if unit.state != "AVAILABLE":
            reason = "Unit unavailable"
        elif unit.ready is not True or not 0 <= now_s - unit.observed_s <= ttl_s:
            reason = "Readiness unknown, stale or false"
        elif not set(slot.required_tags).issubset(unit.tags):
            reason = "Missing required fictional capability"
        route = None if reason else shortest_path(nodes, edges, unit.node, target or "")
        if not reason and route is None:
            reason = "No feasible route"
        candidates.append({"unit_id": unit.unit_id, "eligible": reason is None, "reason": reason or "Available, ready, compatible and reachable", "path": list(route[1]) if route else None, "travel_s": route[0] if route else None, "eta_s": route[0] + unit.turnout_s if route else None})
    eligible = [c for c in candidates if c["eligible"]]
    selected = min(eligible, key=lambda c: (c["eta_s"], c["unit_id"])) if eligible else None
    return {"status": "ELIGIBLE" if selected else "NO_ELIGIBLE", "reason": "Minimum eligible simulated ETA (travel + turnout)" if selected else "No suitable vehicle", "candidates": candidates, "selected": selected, "unmet_slots": [] if selected else [slot.slot_id]}

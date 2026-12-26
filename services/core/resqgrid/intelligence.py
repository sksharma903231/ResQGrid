"""Evidence-only reduction and fictional slot policy (RQ-03/04/06)."""
from .domain import Observation, Slot, FIELDS


def passport(events: tuple[Observation, ...], now_s: int, ttl_s: int) -> dict:
    assertions = {}
    for field in sorted(FIELDS):
        latest = {}
        for e in events:
            if e.field == field and e.received_s <= now_s:
                prior = latest.get(e.source_id)
                if prior is None or (e.occurred_s, e.received_s, e.event_id) > (prior.occurred_s, prior.received_s, prior.event_id):
                    latest[e.source_id] = e
        reports = sorted(latest.values(), key=lambda e: e.event_id)
        fresh = [e for e in reports if now_s - e.occurred_s <= ttl_s]
        evidence_ids = [e.event_id for e in reports]
        status, value = "UNKNOWN", None
        if reports and not fresh:
            status = "STALE"
        elif fresh:
            if len({e.value for e in fresh}) > 1:
                status = "CONTRADICTED"
            else:
                value = fresh[0].value
                status = "CONFIRMED_BY_SIM_REPORT" if any(e.source_kind == "SIM_RESPONDER" for e in fresh) else ("SUSPECTED" if field == "cause" else "REPORTED")
        assertions[field] = {"status": status, "value": value, "evidence_ids": evidence_ids, "as_of_s": now_s}
    # The fixture reports spatial extent, not measured heat, risk or intensity.
    # Use an ordinal extent proxy only when the admitted scale report is supported.
    scale = assertions["scale"]
    extent_known = scale["value"] == "one reported zone"
    severity = {
        "status": "INFERRED" if extent_known else "UNKNOWN",
        "value": "Limited reported extent (one zone); physical severity unknown" if extent_known else None,
        "evidence_ids": scale["evidence_ids"] if extent_known else [],
        "basis": "Fictional scale report only; not a fire-growth or safety prediction",
    }
    return {"incident_id": events[0].incident_id, "assertions": assertions, "severity_estimate": severity,
            "provenance": "SYNTHETIC", "method": "evidence-reducer-v2"}


def requirements(view: dict, base_tags: tuple[str, ...], support_tags: tuple[str, ...]) -> tuple[tuple[Slot, ...], str | None]:
    a = view["assertions"]
    if a["location"]["value"] is None:
        return (), "Location unknown, stale or contradictory"
    flag = a["support_required"]
    if flag["value"] is None:
        return (), "Fictional preplan requirement unknown, stale or contradictory"
    tags = tuple(sorted(set(base_tags + (support_tags if flag["value"] else ()))))
    return (Slot("slot-1", tags),), None

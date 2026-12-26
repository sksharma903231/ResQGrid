"""Evidence-only reduction and fictional slot policy (RQ-03/04/06)."""
from .domain import Observation, Slot, FIELDS, LEGACY_FIELDS, STATIC_FIELDS


def passport(events: tuple[Observation, ...], now_s: int, ttl_s: int, static_ttl_s: int | None = None) -> dict:
    extended = static_ttl_s is not None
    assertions = {}
    def latest_by_source(field):
        latest = {}
        for e in events:
            if e.field == field and e.received_s <= now_s:
                prior = latest.get(e.source_id)
                if prior is None or (e.occurred_s, e.received_s, e.event_id) > (prior.occurred_s, prior.received_s, prior.event_id):
                    latest[e.source_id] = e
        return sorted(latest.values(), key=lambda e: e.event_id)

    activity_sources = []
    for field in sorted((FIELDS - {"support_required"}) if extended else LEGACY_FIELDS):
        reports = latest_by_source(field)
        field_ttl = static_ttl_s if extended and field in STATIC_FIELDS | {"alarm", "location"} else ttl_s
        fresh = [e for e in reports if now_s - e.occurred_s <= field_ttl]
        evidence_ids = [e.event_id for e in reports]
        invalid = []
        if extended and field == "activity_proxy":
            health = {e.source_id: e for e in latest_by_source("detector_integrity")}
            for e in fresh:
                if e.source_kind == "DETECTOR":
                    h = health.get(e.source_id)
                    if h is None or h.value != "NORMAL" or now_s - h.occurred_s > ttl_s:
                        invalid.append(e)
                        if h is not None:
                            evidence_ids.append(h.event_id)
            fresh = [e for e in fresh if e not in invalid]
            activity_sources = fresh
        status, value = "UNKNOWN", None
        if invalid and not fresh:
            status = "FAULT_OR_UNVERIFIED"
        elif reports and not fresh:
            status = "STALE"
        elif fresh:
            if len({e.value for e in fresh}) > 1:
                status = "CONTRADICTED"
            else:
                value = fresh[0].value
                status = ("SUSPECTED" if extended and field == "cause" else
                          "CONFIRMED_BY_SIM_REPORT" if any(e.source_kind == "SIM_RESPONDER" for e in fresh) else
                          "SUSPECTED" if field == "cause" else "REPORTED")
        assertions[field] = {"status": status, "value": value, "evidence_ids": evidence_ids, "as_of_s": now_s}
        if extended:
            assertions[field]["alternatives"] = [{"value": e.value, "event_id": e.event_id, "source_id": e.source_id}
                                                    for e in fresh] if field == "cause" else []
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
    view = {"incident_id": events[0].incident_id, "assertions": assertions, "severity_estimate": severity,
            "provenance": "SYNTHETIC", "method": "evidence-reducer-v2"}
    if extended:
        activity = assertions["activity_proxy"]
        view["severity_estimate"] = {
            "status": "INFERRED" if activity["value"] is not None else "UNKNOWN",
            "value": f"{activity['value']} reported ordinal activity; physical severity unknown" if activity["value"] else None,
            "evidence_ids": activity["evidence_ids"],
            "basis": "Admitted ordinal observations only; not a temperature, fire-growth or life-safety prediction",
        }
        corroborated = (len({e.source_id for e in activity_sources}) >= 2 or
                        any(e.source_kind == "SIM_RESPONDER" for e in activity_sources))
        support_status = ("CONFIRMED" if activity["value"] == "HIGH" else "NOT_INDICATED") if (
            activity["value"] is not None and corroborated) else (
            "POTENTIAL" if activity["value"] == "HIGH" else "NEEDS_REVIEW")
        location = assertions["location"]
        view["resource_requirements"] = [
            {"tag": "CAP_BASE", "status": "CONFIRMED" if location["value"] else "NEEDS_REVIEW",
             "reason": "Fictional base slot requires a reported routable location", "evidence_ids": location["evidence_ids"]},
            {"tag": "CAP_SUPPORT_A", "status": support_status,
             "reason": "Fictional policy: corroborated HIGH or simulated responder HIGH adds tag; unresolved activity requires review",
             "evidence_ids": activity["evidence_ids"]},
        ]
        view["missing_information"] = [field for field, a in assertions.items() if a["value"] is None]
        view["method"] = "evidence-reducer-v3"
        view["policy_version"] = "fictional-activity-policy-v1"
    return view


def requirements(view: dict, base_tags: tuple[str, ...], support_tags: tuple[str, ...]) -> tuple[tuple[Slot, ...], str | None]:
    a = view["assertions"]
    if a["location"]["value"] is None:
        return (), "Location unknown, stale or contradictory"
    if "resource_requirements" in view:
        support = view["resource_requirements"][1]["status"]
        if support in {"POTENTIAL", "NEEDS_REVIEW"}:
            return (), "Fictional capability requirement needs evidence or simulated responder verification"
        tags = tuple(sorted(set(base_tags + (support_tags if support == "CONFIRMED" else ()))))
        return (Slot("slot-1", tags),), None
    flag = a["support_required"]
    if flag["value"] is None:
        return (), "Fictional preplan requirement unknown, stale or contradictory"
    tags = tuple(sorted(set(base_tags + (support_tags if flag["value"] else ()))))
    return (Slot("slot-1", tags),), None

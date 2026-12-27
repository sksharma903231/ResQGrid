# Product requirements & critical specification audit

Status: proposed baseline for owner review; source PROJECT.md §§1–11, 13–14 (no §12 in original). No requirement is implemented.

## Product and non-goals
Problem: congestion, incomplete or delayed information, finite heterogeneous units and competing incidents create trade-offs between immediate service and remaining coverage. Local motivation R1–R4; research R31–R34. Target users are simulated demo operator, dispatcher, responder and evaluator; never actual operational users. Value: reconstruct a decision from its available evidence, compare algorithms on the same inputs, expose unserved requirements and civilian costs. Non-goals: live dispatch, traffic control, physical hardware, actual extinguishing tactics, health/life impact forecasts, commercialization, proprietary deployment integration. All scenario entities synthetic by default.

## Complete audit of source specification
| Section | Assessment | Proposed handling / decision |
|---|---|---|
| 1 | Integrated comparison is viable; immediate alert and five-minute enrichment target lack precise clock/availability definition. | Immediate case on valid minimal event, even if location unknown; no map/AI dependency. The five-minute target refers to *available* simulated evidence by t+300s, not a guarantee of complete facts or arrival. Report delayed/not-yet-observed separately (ADR-003). |
| 2 | Existing dispatch, preplans, signals and prior coverage-aware algorithms overlap; local counts/media secondary; R33 strengthens local equipment-dispatch prior art. | Narrow differentiation, no first-ever or market gap claims. See below. |
| 3 | Rubric transcribed from screenshot; event name, official rules, deadline, eligibility, prior-work disclosure and format unverified. | Owner must supply official rules before scored coding/public release. Do not imply prior discovery started in repository. |
| 4 & 13 | P1 multi-unit requirements conflict with mandatory v1.1 capability counts. Unknown location cannot route; unknown readiness cannot qualify. | P0 count/tag model with small simultaneous degree (up to fixture-bounded cases), P1 richer rendezvous/dynamic replanning; vertical slice can use one slot. Explicit unavailable/infeasible; no unsafe override. Owner approval pending. |
| 5 | A/B can match incompatible vehicles, conflicting with safety; D objective units/weights, order, fairness, search cap, time coupling and coverage unclear. | A/B only evaluator, never confirmable; every comparison counts incompatibility as unmet slots; deterministic snapshots and objective, complete candidate fallback, strong C with same corridor kernel and ablations (ADR-005–007). No real policy claims. |
| 6 | Proposed stack not installed; two languages add schema drift and deployment cost; maps may require network despite no-key default. | Pure core first; local synthetic map sources, one typed boundary, polling and in-memory lock; version pin after spike. No API key default. |
| 7 | Rich demo scope can overwhelm month; priority and UI should not become animated mockups. | Core generates authoritative state; usable map + accessible text companion, real trace; replay actual runs. |
| 8 | 2018 station data stale; UAT incompleteness, licenses and date-sensitive news; no live telemetry. | No current station claims; synthetic graph/fixtures first. Register all sources, permission and provenance before use. |
| 9 | No real integrations; simulated human review must not override hard gates. | No live adapters; deny unsafe or stale confirms; identity is fictional role, public demo session isolation required. |
| 10 | Suggested lifecycle and model picker names are recommendations, not evidence; tests and targets not measured. | Log actual actions, unknown settings, honest commits; verify each gate; non-negotiable safety invariants. |
| 11 | Startup and access decisions outside scope; release/contest constraints unknown. | Defer outreach; confirm owner/rules/permissions/licensing. |
| 13 | Compartment proxies possible; scientific prediction, raw detector data, occupant counts, temperature and area not automatically knowable. No real calibration, mapping from hazards to required resources unsupported. | Separate hidden truth/evidence/intelligence/policy; dimensionless proxy, synthetic categorical observations, independently sourced/preplan fields with uncertainty; fixture capability counts, no actual equipment prescription. CFAST replay only after P0 and qualified review. |
| 14 | Model catalog and UI vary; no confirmed display settings or availability in this run. | Recommend task-fit effort; record actual only when known; no model switching for points. |
| §12 absent | Numbering gap; no implied requirements. | Leave source unchanged. |

## Competitor and research challenge (verified scope, not feature-completeness)
| Comparator | Publicly supported overlap | Implication |
|---|---|---|
| Telangana Dial 112 R4 | CAD, event/location processing, GIS, tracked vehicles and partner dispatch. | Not a replacement or integration. |
| Kite Eye R3, R33 | Tracking, water mapping; department presentation also describes fleet/inventory supporting incident-specific vehicle/equipment dispatch. | Equipment-aware dispatch is not unique; exact optimization internals unknown. |
| C-DAC EmSerV, ClearWay R9–10; Onnyx R11 | Priority systems using V2I or GPS; vendor corridor claims. | Rolling priority not original; vendor performance not our baseline or verified effect. |
| JICA Hyderabad ITS study R6 | Proposed dispatch + optimized routes + priority and restoration. | Combined routing/green corridor already proposed locally. Plan is not deployment. |
| Honeywell R13, First Due R14, Tablet Command R15 | Alarm updates, building/preplans, hazard and resource maps, CAD-linked incident management. | Passport, tracking and dashboard are not differentiators alone. |
| Yang et al. 2005 R31 | Multi-vehicle dispatch, routing, remaining coverage/relocation together. | Even the joint assignment/coverage formulation has older prior art. |
| Fire truck dispatch study R32; firefighting facility/vehicle simulation R34 | Stochastic drives, multi-truck allocation, capability-mix and coverage. | Synthetic deterministic model is narrower; explicitly model correlation and limits. |
| FHWA R35 | Multi-vehicle, multi-intersection preemption as research use case. | Even coordinated priority concept has precedent; evaluate as a simulated policy. |

Defensible hypothesis: a transparent *Hyderabad-inspired* closed experiment that links uncertain evolving incident evidence to bounded multi-incident capability assignment, remaining road-reachable service coverage and queue-based corridor arbitration; reviewers can reproduce paired baselines, examine infeasibility and see trade-offs. Not proven new, patented, better than specific vendors, city representative or safety certified. Test whether D helps relative to C; allow negative results. Need further prior-art search, current official local data, contest rules and domain review (see registry).

## Required behaviors (IDs in traceability matrix)
- **RQ-01–04 Incident/simulation:** create minimal case idempotently; seed/clock/replay; versioned timestamped, sourced observations; distinguish cause/material/power, uncertainty, contradictions, known zero, confirmed vs reported; evidence-only projection and revised requirements.
- **RQ-05–07 Registry/routing/map:** per-unit identity/readiness/turnout/location/assignment/freshness; synthetic compatible slot-count policy and review; H3 index + complete graph-based routing with constraints, local map with accessible views.
- **RQ-08–10 Dispatch:** offline A/B, eligible C and joint D; explain costs, eligibility, remaining coverage and unmet slots; atomic human confirmation; reevaluate on new evidence without silently reassigning.
- **RQ-11–12 Traffic:** queue/phase simulator and bounded competing requests; conflict-free modeled clearance/restoration, finite queue, pedestrian phase lock; no actual controllers.
- **RQ-13–15 Evidence/UI/release:** fair paired benchmark/raw export, distinct wall/sim times and honest outcome; integrated accessible map, incident, responder, benchmark workspace; reproducible key-free default and testing/CI.
- **RQ-16 Safety/security:** no integrations/credentials/private data, role/session boundary, validation/limits and fail-safe. **RQ-17** optional external-model replay (P1) only with permissions/version/example and honest validation. **RQ-18** lifecycle/rules/traceability. **RQ-19** optional verified geodata (P1).

## Acceptance policy
Zero modeled invariant violations in registered tests, exact deterministic outcome replay excluding measured wall time, truthful unserved/capability metrics, complete reviewable flow, no network dependence in default. Numerical latency bounds, acceptable coverage-delay trade-offs, scenario caps and final benchmark seeds fixed *after* first development baseline and *before* holdout. Starting resource caps are engineering proposals, not measurements/official standards; every benchmark failing threshold disclosed. No numerical improvement guaranteed.

## Data status conventions
REAL_PUBLIC (licensed, dated, checked), RESEARCH_DERIVED (source and derivation; validity domain), SYNTHETIC (fixture or generated observation, seed/version), USER_CONFIGURED (input and assumptions). Unknown provenance means not admissible in scientific claim. A fictional scenario informed by research remains SYNTHETIC; derived values carry input refs, unit, time, quality, method/version. All map and ETA labels distinguish real geometry from fictional network/calculation.

## Phase 3A approved refinement
A/B/C/D all share mandatory eligibility (not an unsafe offline baseline); confirmable only under same atomic simulation-only contract. Phase 3A implements bounded simultaneous multi-slot dispatch with separate observed high ordinal tier, review-held demand, shortages, reservations and transparent lexicographic objective. RQ-09 coverage and RQ-11/12 traffic are deliberately deferred. No final benchmark; preliminary paired correctness experiments only.

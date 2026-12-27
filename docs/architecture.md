# System architecture (proposed for review)

Status: Phase 1 design approved; Phase 2A domain and adapter scaffolds implemented, dependency installation and integration verification pending. ADRs in decision-log.md. One deployable local web app + one Python core/API, not microservices. Synthetic default works without external services. Use repository-root versioned JSON fixtures/configs, deterministic core, API adapters, then UI; do not build UI before a tested domain slice.

## Module map and dependency rules

| Path/module (planned) | Responsibilities | Depends on / must not know |
|---|---|---|
| services/core/resqgrid/domain | Immutable value objects, validation, event types, enums, transition guards | Standard library or schema boundary only; no UI/network/DB |
| .../simulation | Scenario truth, clock/event scheduler, proxy progression, sensor/equipment observation generation | domain, fixture interfaces, PRNG; no dispatcher decisions except admitted simulated actions |
| .../intelligence | Evidence reducer, provenance/freshness, derived hypotheses + policy view | observation types and admitted preplan; never ground truth, future evidence or evaluator |
| .../resources | Registry, vehicle readiness, count-slot eligibility | domain + evidence-derived requirement policy; no real equipment advice |
| .../routing | H3 cell index, road graph, costs, path solver & reachability | graph and public/synthetic routing snapshot; no map API |
| .../dispatch | A/B/C/D, eligibility, objective, explanations and solver status | immutable DecisionSnapshot only, routing/resource ports; no direct mutable store/engine |
| .../traffic | Simulated phase/queue FSM and local virtual requests | abstract graph/movements, approved simulated route/reservation; no actual controller protocol |
| .../application | Clock/scenario orchestration, event store, role projections, recommendation and confirmation transaction | domain modules, repo lock; only app updates state |
| .../api | FastAPI boundary, validated request DTOs, schemas, response/redaction, session scope, run bounds | application ports; no business decisions |
| .../evaluation | Controlled runs, canonical input/outcomes, post-hoc truth scorer, metrics/raw export | app orchestration and evaluator-only truth port; never sends truth to strategies |
| apps/web | Next.js TypeScript UI: map, passport, status/dispatch, traffic, responder, experiment | validated role-specific API only, no truth in dispatcher JSON/DOM, no map-driven ETA |
| datasets / simulations / benchmarks | Manifested JSON graph/preplan/resources/parameters/scenarios & experiment plans, raw runs | no actual person/unit/infra info; read-only fixture input |

Data flow:
```text
fixture + version + seed --> scenario engine (hidden truth) --> observable event scheduler
                                    |                               |
                                    |                               v
                                    |                    validated event journal
                                    |                               |
                                    |                    evidence reducer / passport
                                    |                               |
                                    |                     policy slot requirements
                                    |                               v
                                    |    registry + graph snapshot -> decision snapshot
                                    |                               |
                                    |                       strategy A/B/C/D
                                    |                               |
                                    |                   recommendation + explanation
                                    |                               |
                                    |                   simulated review / compare-and-set
                                    |                               |
                                    |           confirmed assignment --> simulated traffic queue
                                    |                               |
                                    +--> evaluator only <--- outcome + audit / travel state
                                                       --> benchmark raw export / report
```
UI reads state/projections and sends explicit commands; no direct truth, signal-state writes, or external traffic endpoints. Evaluator UI isolated session/role; any privileged projection is unavailable from dispatcher API. Benchmark worlds isolated from main demo and each other. Same exogenous inputs, endogenous differences allowed. Review events after confirmation can flag unmet extra need and offer reassessment, not remove confirmed allocation automatically.

## Contract conventions and data dictionary
JSON schema version and enums; all IDs fictional opaque strings; coordinate system WGS84 lon/lat (GeoJSON [lon,lat]; H3 binding takes lat,lon as documented version); distance m, simulated time integer s since scenario epoch, wall timestamps UTC ISO 8601, runtime ms monotonic, dimensionless scores labeled. All numeric fields finite, bounds validated, counts nonnegative integers. Distinguish absent/not sensed, stale, reported, suspected, contradictory, simulated-confirmed, known zero; no confidence probability without calibration. Error reply: code, message, field errors, current revision if conflict, correlation event ID; never expose truth/secret stack.

| Domain record | Minimum fields / invariants |
|---|---|
| ScenarioSpec | scenario_id, schema/config/graph/policy versions, seed, epoch, horizon_s, step_s, entity declarations, manifest IDs; exogenous event schedule immutable |
| HiddenState (evaluator only) | compartment_id, fictional origin, mechanism/fuel categories, geometry/connectivity, dimensionless hazard x, occupancy context, synthetic ventilation/power/suppression states, equipment truth; no public references to hidden truth objects |
| Observation | event_id, scenario_id, source_id/type, occurred_s, received_s (>= occurred), target_id, field, typed value or quality/status, units, evidence class, provenance ref, schema_version; append-only; future received events inaccessible |
| Assertion | field, value/range or null, status (UNKNOWN/REPORTED/SUSPECTED/CONFIRMED_BY_SIM_REPORT/CONTRADICTED), freshness state, evidence_ids, method_version, as_of_s; null never known zero; no confirmation from detector alone |
| IncidentPassport | incident_id, source/time, location or unknown, fictional building/floor/zone + preplan version, separate cause/material/power assertions, scale/severity trend and hazard flags, assistance count/range or unknown, alarm/suppression/pump/water status, current slots/review flags, state, assignment/timeline; each field sourced, timestamps and freshness |
| ResourceUnit | unit_id, station_id, node/coordinates, state AVAILABLE/RESERVED/ASSIGNED/BUSY/OUT_OF_SERVICE, capabilities and readiness known/unknown, allowed access tags, turnout_s, synthetic crew capacity optional, last_observed_s and assignment_id; one active assignment max |
| RequirementSet | incident_id, policy_version, requirement_revision, list of slots {slot_id, capability_predicate, criticality}, evidence_refs, review_needed; fixture-policy only, unknown hard prerequisite blocks confirmation |
| GraphSnapshot | graph_revision, directed nodes and edges with length_m, base_travel_s, congestion multiplier >= 1, restrictions, signal_movement or none, open/closed, observed_s; nonnegative weights |
| DecisionSnapshot | scenario_id, state_revision, sim_s, evidence cutoff, passport projection, known registry, graph and coverage policy version, confirmed assignments; immutable, no hidden truth, no future evidence |
| Recommendation | rec_id deterministic from snapshot/strategy/config, state_rev, policy_rev, slot matches, path(s), estimated arrival_s, rejected reasons, unmet slot IDs, coverage/cost components, status OPTIMAL_BOUNDED_SCOPE / FEASIBLE_LIMIT / NO_ELIGIBLE / REVIEW_REQUIRED, expiry_s; A/B nonconfirmable |
| Assignment/Confirm | confirmation key, rec_id, expected_rev, reviewer fictional role/id, reason, units+incident+slot IDs, approved_s, audit ID, state; compare-and-set all matched units or reject whole request, partial plan explicit |
| Junction / Request | junction_id, conflict graph, phase/state and time entered, queue per movement, downstream capacity, pedestrian active/clearance lock, request ID, assignment ID, movement, predicted arrival_s, deadline/expiry, decision/result; synthetic only |
| RunManifest / RunResult | config+scenario+observations+graph hashes, seed list, strategy/solver/version, exogenous event manifest, run limit, code revision/dirty status, environment, paired ID, slot-level outcome (served/partial/unserved/invalid/horizon), timeline, metrics and actual runtime ms or error |

Optional numerical readings only with defined model, quantity, units and range. Detector event category differs from measurement. Building dimensions/material, occupancy/weather/preplan only from admitted source records; if unknown report UNKNOWN. Schema generation from API spec + fixture contract tests prevent Python/TS drift; exact tooling after spike.

## API contract (proposed)

Namespace /api under simulated session context; each write requires scoped fictional session and expected revision except initial ingest; client retries use idempotency key, request bytes canonicalized. Max sizes and bounds configured/tested; unknown role denied. Session-local default loopback; public hosting gated.
| Method/path | Input → result | Behavior |
|---|---|---|
| POST /api/incidents | event_id, source, occurred_s, optional location/evidence → passport + rev | 201 new, 200 identical retry, 409 same ID different hash; 422 invalid; no optional field prevents valid case |
| GET /api/incidents/{id}; GET /api/units | scoped read → evidence-only DTO + rev + sim_s | 404 unknown; projection allowlist |
| POST /api/scenarios/{id}/reset | config_id, seed, expected_rev → scenario projection | creates fresh isolated run/revision to prevent old confirms; reject unregistered config |
| POST /api/scenarios/{id}/step | expected_rev, bounded seconds → state | monotonic tick, deterministic event order; repeat key does not advance twice |
| GET /api/scenarios/{id} | snapshot metadata | sim time, event revision, pause state, source flags |
| POST /api/dispatch/recommend | expected_rev, strategy C/D, incident IDs → explanation & status | read-only strategy logic, cache by rev/config; A/B evaluator-only; unknown location/requirements review required |
| POST /api/dispatch/confirm | rec_id, expected_rev, confirmation_key, reviewer/reason → assignment(s), new rev | 409 stale/expired or occupied, 403 wrong role, 422 invalid; validate all constraints again, atomic commit + log |
| GET /api/assignments/{id} | simulated responder projection | only assigned case and route, no live instructions |
| GET /api/scenarios/{id}/traffic | phase/queue/request logs | no public direct control mutation |
| POST /api/benchmarks/run | allowlisted suite, seed list, strategy list, bounded opts → run ID | isolated world, capped jobs, synchronous tiny default or 202 bounded async if justified |
| GET /api/benchmarks/{id} | manifest + status/raw JSON or CSV download | evaluator-scoped; include errors and caveats |

Use 400 malformed, 403 role, 404 ID, 409 conflicts, 422 domain/schema validation, 429/413 limit, 500 safe generic error. Dedup scope = scenario/session, stable event ID; repeated same digest returns previously recorded result; late event appended but reducer does not blindly replace newer observation. Order on received_s, stable type/entity/event ID, not insertion or transport jitter. Simultaneous dispatch batches admitted events at same tick; beyond batch, explicit re-review.

## State machines and consistency
- Incident: REPORTED → REVIEW_REQUIRED (uncertainty or missing needs) → ASSIGNED → IN_PROGRESS → RESOLVED; can stay REPORTED until sufficient evidence, review orthogonal to assignment after approval. False alarm disposition recorded, original event retained. Partial slot assignment explicitly distinguished from incident fully served. No automatic closure from sensor silence.
- Unit: AVAILABLE → RESERVED → ASSIGNED → BUSY → AVAILABLE; OUT_OF_SERVICE from admissible status event, not silently allocated; if active unit goes unavailable flag review, preserve audit; release on explicit modeled completion/cancel. A transaction reserves all selected units and marks assignments/audit in same lock. Version increments every mutation; stale recommendation cannot confirm. Single process/lock initially, not safe multi-worker persistence.
- Traffic: ordinary program → clearance locked → priority movement → clearance locked → normal; every phase validated against conflict matrix and pedestrian/downstream locks; invalid state freezes to modeled safe all-stop/error (not real-world timing guidance). Event log links request to confirmed assignment.

## Technology choices and integration limits
Use Python core because simulation and optimization tooling, type annotations/dataclasses/Pydantic boundary; FastAPI proposal for typed HTTP. Next.js TypeScript + MapLibre local GeoJSON sources and H3 (canonical backend H3 IDs, frontend displays; optional H3-JS only cross-check; avoid dual authoritative index). Poll a versioned snapshot; SSE/WebSockets optional. Local graph and heap/Dijkstra initially, exact small enumeration with deterministic work budget; OR-Tools later only if measured bottleneck. JSON and in-memory event store in one process; SQLite if needed, not distributed. A single-language TS or Python UI is lower deployment complexity but sacrifices intended ecosystem/typed UI or map UX; reconsider only after dependency spike. See ADRs. No real map API in P0; local schematic graph/map is honest and key-free. CI versions pinned after installation verified. No public deployment without isolation, limits, owner permission and license check.

## Phase 2B implemented extension (ADR-024)
`progression.py` loads the allowlisted v1 fictional scenario manifest and validates Building geometry and floor counts, computes bounded internal `CompartmentState`, generates immutable `ObservableRun` (delivery DTOs, no ground truth). `Session` owns the sealed delivery schedule; admission is at manual step barrier under RLock, expected revision checked before advance. Reducer v3 only consumes admitted observations and clock/TTL; versioned fictional policy returns explicit requirement statuses and existing Slot; dispatch retains original eligibility/directed Dijkstra/atomic reservation. No new persistence or dependencies. Legacy fixed-clock session remains separate. New dynamic endpoint validates scenario ID, bounded seed and optional replacement session, creates new isolated token (old invalid). No new injected observations; only admitted exact duplicates accepted; dynamic `generate` rejected. Session history summarizes assertion status/value and capability changes, journal/audit retain underlying evidence; do not expose future events or private state. Historical recommendation displays decision revision in UI.

| Implemented contract | Result / behavior |
|---|---|
| GET /api/scenarios | Allowlisted ID, label and synthetic provenance only |
| POST /api/scenario-sessions | scenario_id, seed, optional replace_session_id -> new session ID, initial passport; 201, unknown scenario 422; limit 429 |
| POST /api/sessions/{id}/step | expected_revision -> updated snapshot; fixed 10s step through horizon, 409 stale or completed |
| POST /api/sessions/{id}/incidents | legacy ingestion or dynamic admitted duplicate only |
| existing incident GET/recommend/confirm | evidence-only snapshot, policy, revision-bound reservation; no automatic override |

See docs/phase2b-methodology.md. API and typed UI contracts extended with additive snapshot fields; scope fixed one compartment and one active incident per dynamic run. Legacy test suite preserved. No real infrastructure or H3 integration.

## Phase 3A implemented extension
JointSession owns two sealed Phase 2B observable queues, per-incident journals/history/passport, current slot counts, one shared fleet, graph and CAS revision. The reducer is reused; fictional-multi-slot-v1 projects tags into separate slots. Allocation module receives only eligible visible DTOs and graph; no hidden/future state. Pure candidate_matrix -> A/B/C/D plan outputs; independently tested exhaustive oracle. Shared reservation map keyed case/slot; atomic staged bundle under session RLock with explicit partial, stale/session-bound token checks, idempotency. Prior reservation remains until a later modeled release policy (not implemented). User-approved all strategies use the same mandatory eligibility; no traffic or coverage yet.

| Endpoint | Contract |
|---|---|
| POST /api/joint-sessions | seed, optional replace_session_id -> new session id and snapshot, bounded registry (16); 201 |
| GET /api/joint-sessions/{id} | admitted passport/journal/evidence revision/history/requirements/counts/reservations per incident, fleet, audit |
| POST /api/joint-sessions/{id}/step | expected_revision -> same shared clock advances, all due observations admitted; 409 stale/horizon |
| POST /api/joint-sessions/{id}/compare | expected_revision -> session-bound comparison, four deterministic strategy plans, outputs by slot, review cases, version, objectives |
| POST /api/joint-sessions/{id}/confirm | expected_revision, recommendation_id, strategy, confirmation_key, reason, allow_partial -> atomic bundle snapshot; 409 stale, incompatible or no new assignments, incomplete acknowledgement missing; 422 invalid |
UI /joint links from original UI; uses actual API, candidate/slot and audit views with current vs historical comparison. No second optimizer or clock. Separate registry is deliberately additive, local-only and non-durable. See phase3a-methodology.md.

## Phase 3B architecture proposal (planning gate, 2026-12-27)
See [phase3b-engineering-plan.md](phase3b-engineering-plan.md) sections 2-6 and proposed ADR-027..030. Add isolated coverage session and pure coverage/lifecycle modules to existing observable-only kernel; same revision/eligibility/candidate/atomic reservation semantics, preserve / and /joint and A-D. Versioned synthetic graph incl return arcs; backend H3 adapter not routing, Dcov separate guarded optimizer, no new dependency until review; /coverage typed interface, local SVG inspection with actual backend polygon/route data, accessible list. Station/data ingestion plan deferred to Phase 3C. No new implementation.

### Actual stage-one implementation decisions and limits
Coverage matrix reuses dispatch.recommend for each profile, so repeated shortest-path calls (up to P*U) rather than proposed per-origin cache; the candidate matrix also repeats calls. With heap containing paths, worst-case work includes repeated graph construction and path copies; no claim of cache complexity. Gap per search branch scans at most 48 profiles and removes used IDs; bounded 12 units. Dcov repeats D0 reference calculation when called (separate timings include its reference stage). Full-service query is explicitly separate from normal slack model; no feasibility claims under unknown limit. Geographic counts are unique cells with any/all alternative profiles reachable, not physical area or capability-free geographic reachability. Cell weights partition alternative profiles; capability subtotals exact tag conjunction, non-additive categorical output. Actual H3 not installed, explicit LOCAL_CELL unverified H3 acceptance; no H3 filtering.
Lifecycle uses inherited admitted journal and evidence projector, additive CoverageSession with RLock and staged rollback via deep-copied mutable state, unique slot+generation ledger and session-bound token. Scheduler drains exact timestamps with movement/service ordered before simultaneous delivery, then explicit simulated completion at actual command timestamp (not rounded to UI tick); service elapsed is not containment. Initial station departure and returned/arrived node known, in-transit last known origin. No mid-edge GPS, traffic or physical state. New API/map deferred.

## Phase 3B stage-two adapter (ADR-027/029 implementation)
Additive local-only /api/coverage-sessions registry (16 process-local worlds); registry RLock serializes lookup/command/reset to prevent old-ID writes across reset, while domain retains atomic rollback and CAS. Separate from old sessions. POST create validates strict integer threshold/budget/service and index mode; GET /{sid} returns admitted passports, fleet, map, current metrics and audit. POST /{sid}/compare takes expected_revision; /advance takes expected_revision + target_s; /confirm takes revision + recommendation_id + strategy + key + reason + allow_partial; /complete takes revision + assignment_id + ready + key + reason; /move takes revision + unit_id + target + key + reason. /reset requires current revision, replaces world/token and retains fixture/index provenance. All mutations use domain contracts; stale/competing confirmations 409, malformed body 422, missing session 404, registry limit 429. GET /experiments/recorded serves selected immutable stage-one paired comparison rows entirely separately from live decision inputs.
Map projection attaches immutable fixture nodes/edges/stations/cells, active route timestamps, actual state and display-only backend interpolated position. No frontend routing, coverage logic, incident truth or autonomous confirmations. D/Dcov plans carry actual objective/selected IDs/candidates/coverage/limits; UI marks historical comparisons stale and uses backend values. H3 runtime probe checks native import and pinned 4.4.2; H3 operation failures fail closed; actual unavailable runtime selects explicitly marked local representative circles in AUTO. Data remains fictional and map geometry has no Hyderabad meaning. Browser interaction and CI acceptance require actual successful run.

### Coverage review correction

Coverage clients must echo the complete opaque assignment_id from their own session. The adapter scopes assignment references in GET, compare, mutation results and audit, including matching lifecycle IDs. The domain retains stable per-slot generation identifiers. A wrong-world release yields 409, and the current reservation survives. The nonce provides consistency, not access control. Review-held slots appear separately from the optimizer's pending set. Map dispatchable means idle, ready and fresh before route and capability checks. See [review](../evidence/phase3b-independent-review.md).

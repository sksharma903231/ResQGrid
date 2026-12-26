# ResQGrid — Project Specification & Hackathon Handover

**Version:** 1.1 | **Date:** 26 December 2026 | **Status:** planning; no implementation, benchmarks or partnerships claimed. Revision adds incident-realism requirements and model-selection protocol (§13–14).

**Tagline:** Every Second Matters. **Geography:** Hyderabad, Telangana. **Scope:** digital hackathon, not city-wide operational deployment. **Objective:** deliver a reproducible engineering project and strong Codex evidence; defer startup commercialization.

## 1. Final product decision

ResQGrid is a simulation-tested emergency coordination and decision-support platform. It receives a synthetic building fire incident, immediately creates an incident passport, identifies suitable available response vehicles, jointly recommends assignments and routes for simultaneous incidents, and models safe emergency traffic priority. A simulated dispatcher reviews recommendations before confirming.

**Central highlight: explainable, coverage-aware multi-incident dispatch coupled with simulated rolling green corridors.** A judge can replay identical scenarios, compare four real algorithms, change vehicle/signal availability, and inspect emergency travel time, unmet demand, coverage, civilian delay and safety trade-offs. Our proposed contribution is this integrated, measurable experiment — not an assertion that we invented green corridors, emergency GPS, H3, or fire reporting. Novelty relative to private systems remains unverified.

Pitch: *Fire response decisions are interconnected. ResQGrid tests how incident intelligence, scarce emergency resources and traffic priority can be coordinated across competing incidents instead of treating each vehicle journey independently.*

### What we are not building

- No drone, launcher, extinguisher, physical fire test, actual signal override, public emergency notification, or replacement for 112/Kite Eye.
- No claim that every incident detail can be known automatically. Initial alert arrives immediately; available evidence is enriched over time, missing facts explicitly marked unknown. Target: present available details within five minutes, not guarantee firefighter arrival.
- No production integrations or commercialization work during hackathon. No claim of validated fire safety, lives saved, real-world response improvements or official approval.

## 2. Discovery and market research

Original concepts rejected for this submission: extinguisher-ball launcher and disposable drones (safety, heat, payload, cost, regulatory and hardware validation); tethered suppression drone (existing products and expensive validation); MCB-box automatic suppression (Ceasefire Mini, FireKavach, 1Alert already sell this); smart panel monitoring (existing BMS/condition monitoring); generic alarm/dispatch dashboard and green corridor (established products). These are preliminary strategy-chat decisions, not work executed in the engineering repo.

### Hyderabad evidence

- Local fire officers were quoted in March 2025 reporting recurrent 5–10 minute congestion delays, busy intersections and narrow-road access constraints [R1].
- A June 2026 news report cites 1,711 city fire incidents in 2023 and 2,633 in 2025 (~54% calculated increase); reports coverage shortcomings [R2]. These are reported figures, not independently audited data.
- Kite Eye reportedly tracks fire engines, identifies nearby units, provides routes and water-source information [R3]. Telangana ERSS 112 already describes computer-aided dispatch (CAD), GIS, tracking and partner coordination [R4].
- A December 2026 news report describes a planned AI traffic system covering 429 signals; it is not evidence of completed deployment [R5]. A prior JICA Hyderabad study already proposed emergency dispatch, routing and signal priority [R6].
- Reddit discussions describe congestion near Hyderabad's Botanical Garden/AMB signal and vehicles following ambulances [R7, R8]. Anecdotal only, not representative data or measured emergency improvements.

### Competitor matrix

| Existing product/system | Documented capability | Consequence |
|---|---|---|
| Kite Eye [R3] | Local GPS and nearby fire engine alerts, routes, water sources | Do not claim first fire fleet tracking or dispatch. |
| Telangana ERSS / 112 [R4] | Incident reporting, CAD, GIS and vehicle tracking | Complement rather than replace; no API access assumed. |
| C-DAC EmSerV [R9] | V2I emergency signal priority/geofencing | Green signals are not new. |
| C-DAC ClearWay [R10] | Smartphone GPS and existing traffic-system coordination | Software-only priority is not new. |
| Onnyx EVP [R11–12] | GPS rolling priority; vendor claims >20 Bengaluru junctions and up to 40% travel-time reduction | Direct competitor; vendor metrics not directly comparable. |
| Honeywell CLSS [R13] | Remote fire alarms, real-time events and maintenance | Cloud alarm messaging already exists. |
| First Due [R14] | Property preplans, hazards, building data linked to dispatch | Incident passport alone is not unique. |
| Tablet Command [R15] | Live command maps, resource assignments, CAD integration | Dashboards and resource tracking already available. |
| Academic preemption research [R16] | Dynamic corridor optimization and simulation | Use credible baselines, not strawmen. |

**Unverified gap:** public research does not establish whether/how local private and government deployments jointly optimize multiple incidents, equipment and remaining coverage. Absence of public documentation is not proof of absence. Our claim is a transparent experiment, not proven superiority to a named system.

## 3. Hackathon rubric and mandatory submission

Transcribed from the supplied screenshot:

| Criterion | Marks | Deliverable |
|---|---:|---|
| Lifecycle Coverage and Depth | 30 | Discovery, requirements, architecture, implementation, tests, review, iteration, release |
| Codex Capability Use and Fit | 25 | Actual task-appropriate tool usage and verification |
| Model and Reasoning-Effort Discipline | 20 | Authentic model/settings log, task fit and verification |
| Working Result and Engineering Craft | 15 | Runnable product, real algorithms, reliable UI and tests |
| Problem Worth Solving and Originality | 10 | Local evidence, competitor research, honest differentiation |

Required: public GitHub repo with commit history and AGENTS.md; Codex Evidence Pack of stages/models used; live URL or runnable release. Prize pool ₹6 lakh: first ₹3 lakh, second ₹2 lakh, third ₹1 lakh. Deadline: one month from workshop date. Confirm exact event name, official rules, workshop date, timezone, deadline, prior-work restrictions, team eligibility and evidence format before scored implementation. No guarantee of prize or score.

## 4. Users and product requirements

Roles: demo operator creates seeded scenarios; simulated dispatcher approves recommendations; simulated responder views an assigned incident; evaluator runs and reproduces benchmarks.

Incident passport: case ID, event/source/time, coordinates, building and floor/zone, sensor observations, suspected/confirmed/unknown fire type, occupant assistance reports (privacy-preserving counts), equipment status when supplied, synthetic building preplan, provenance/freshness, current assignment and timeline. Do not infer confirmed fire type or trapped-person counts from a smoke detector. Missing data never blocks case creation.

### P0 — required working MVP

1. City map with H3 cells, public verified station markers or clearly synthetic stations; synthetic vehicles and incidents. Legend/source/freshness labels and permanent SIMULATION notice.
2. Deterministic scenario simulator: seed, fictional compartment/fire scenario, evolving fire state, sensor observations, availability, congestion, clock, pause/step/reset/replay. See mandatory realism requirements in §13.
3. Validated idempotent incident ingestion and automatically updated passport, event history, source-specific evidence, changing severity, suspected cause/material, hazards, and unknown states. The engine must not hand dispatch privileged ground truth.
4. Resource registry: synthetic unit ID/location, station, availability, capability, turnout delay, active assignment, freshness. Availability is per vehicle, not merely station.
5. Route solver using a reproducible graph (synthetic or properly sourced); traffic-aware simulated costs; clearly distinguish map geography, synthetic ETAs and real map API estimates.
6. Four strategies and working coordinated allocation described below; recommendation explanations and explicit infeasibility.
7. Simulated rolling priority; competing request arbitration, safe clearance, no conflicting greens, return to normal phases, queue effects and logs.
8. Simulated dispatcher confirmation, atomic reservation, audit events and responder incident summary. No real dispatch action.
9. Benchmark laboratory: identical scenarios and seeds across strategies, computed outcomes and exportable raw results.
10. Reproducible release/live demo, tests, CI, source/provenance documentation, evidence pack.

**P1 only after P0 works:** verified public road graph, SUMO calibration/replay, multiple unit requirements, documented road accessibility, coverage heatmap, synthetic 2D building floor plan, optional structured AI summary. **P2 after hackathon:** real BMS/112/Kite Eye/traffic infrastructure integration, actual telemetry and pilots. Never promise government access.

Nonfunctional: runnable default without paid keys; deterministic tie-breaking; responsive accessible UI with non-color status indicators; explicit error/empty/stale states; bounded benchmarks; validation and safe fallback; no secrets or private information. The initial alert must succeed without AI, maps or optional sensors.

## 5. Algorithms and evaluation

### H3 and routing

Map incidents and units to H3 cells; use neighbor expansion to shortlist candidates and demand-weighted coverage. H3 is geographic indexing, not a routing algorithm. Do not prematurely stop search when a distant vehicle is faster or uniquely compatible; use full-pool fallback. Use a directed weighted road graph (base time, simulated congestion, junction delay and documented constraints), not hex distance as ETA. [R17]

### Four competing strategies

| ID | Strategy |
|---|---|
| A | Sequential nearest available by straight-line distance; ordinary signals |
| B | Sequential lowest road ETA; ordinary signals |
| C | Sequential eligible equipment-aware greedy ETA + simulated signal priority |
| D | Joint assignment + coverage objective + coordinated simulated signal priority |

All use identical incidents, unit states, seeds, road constraints and actual resource reservation. A/B can expose unmet compatibility in offline comparison but must not appear as suitable real-world recommendations. C is the strong baseline; no deliberate handicaps. Run ablations D without coverage penalty and without priority, and optionally C with the same corridor policy as D to isolate allocation gains.

### Joint optimizer (D)

1. Validate/snapshot state; filter unavailable or incompatible candidates, respecting freshness and active reservations.
2. Compute route alternatives and ETA for eligible unit/incident pairs.
3. Solve small joint assignment (deterministic enumeration/branch-and-bound or OR-Tools). Hard constraints: no unit double-assignment; no unavailable units; capability requirements and feasible paths. Support explicit unserved demand rather than unsafe matches.
4. Minimize normalized weighted arrival time + unmet demand penalty + demand-weighted remaining coverage gap + estimated civilian delay/route contention. Weights are documented demo choices, not official policies. Prioritize critical unmet demand; do not blindly preserve reserve coverage.
5. Evaluate competing corridors and alternative routes with a bounded deterministic heuristic if necessary. State solver limits, infeasibility, timeouts and whether optimality is proven. Explain selected and rejected candidates, cost components, trade-offs and fallback.
6. Human confirmation in simulation; reserve atomically; meaningful events trigger reassessment without silently overriding confirmed assignments.

Coverage: use an explicit simulated travel-time threshold and demand-weighted cells reachable by remaining eligible resources; report definition and weights. Include unit capability in coverage where relevant. Do not treat hex proximity as definitive road access.

### Signal simulation

Model approach/phase, queues, predicted arrival, conflicting demand, safe clearance and restoration. Priority requests are simulated after dispatcher approval. Never turn all conflicting directions green; acknowledge pedestrian/clearance constraints, spillback and congestion. Use identical safety rules in comparisons. For competing requests, use documented deterministic policy and report waiting. No real controller code or connections. Start with reproducible discrete-event queue simulation; SUMO/TraCI optional, never label custom model as SUMO.

### Scenario suite

S1 single incident control; S2 closest unit occupied; S3 incompatible equipment; S4 longer geographic distance but faster road ETA; S5 competing simultaneous incidents with scarce resources; S6 conflicting simulated priority requests; S7 coverage preservation trade-off; S8 infeasible assignment, missing/stale data and duplicates; S9 congestion/obstruction and replan; S10 multi-seed/demand stress runs. Version-control scenarios and configs.

Measure mean/median/P90/worst travel time for served incidents *alongside* unserved count and unmet equipment; reporting-to-case and recommendation latency (software milliseconds distinguished from simulated travel minutes); junction/civilian delay; coverage gap; duplicate assignments; conflict violations/restoration; runtime and failure rate. Use paired identical seeds and disclose variation, sample size, unit definitions, assumptions and regressions. Export raw JSON/CSV, code revision, exact run command and results. No cherry-picking.

Acceptance targets (not achieved results): zero duplicate assignments and incompatible D recommendations, zero conflict violations in modeled tests, reproducible results, case creation with missing optional data, usable end-to-end flow. Seek improvement over strong C on stress scenarios with trade-offs reported; set numerical performance thresholds after initial baseline and before final benchmark. If D loses, report that honestly and investigate. Never convert synthetic improvement into a claimed real-world reduction.

## 6. Technical architecture and repository

Prefer one maintainable application plus a core algorithm service, not a network of unnecessary microservices. Initial technology choices are proposals, not installed or validated dependencies.

| Layer | Default choice | Notes |
|---|---|---|
| Web | Next.js, TypeScript | Map-centric dashboard, accessibility, API client |
| Mapping | MapLibre GL JS, H3-JS | Attributed map data; no paid key required in default demo |
| Core | Python, FastAPI | Pure dispatch, route, traffic and benchmark functions |
| Optimization | Small deterministic solver, OR-Tools optional | Document limits, weights and tie-breaks |
| Storage | Versioned JSON fixtures + in-memory demo state, SQLite if needed | Postgres/PostGIS only if justified |
| Updates | Polling or WebSockets/SSE | Simulated clock and audit events |
| Routing | Local graph; optional Google Routes API | API estimates not emergency-vehicle-validated; key restricted server side |
| Traffic | Deterministic simulator; SUMO/TraCI optional | Closed sandbox; no real traffic controls |
| Testing | pytest, frontend tests, Playwright or equivalent | GitHub Actions CI, clean reproducible run |
| Release | Verified hosted web/API or documented runnable release | Default scenario works without external credentials |

Suggested directory structure:

```text
ResQGrid/
  AGENTS.md
  PROJECT.md
  README.md
  apps/web/
  services/core/
  datasets/               # fixtures, sources, provenance
  simulations/            # scenario definitions
  tests/                  # integration and scenario tests (or colocated)
  benchmarks/             # runner, configs, measured results
  docs/                   # PRD, architecture, ADRs, APIs, safety, setup
  evidence/               # lifecycle, models, reviews, test evidence
  .github/workflows/      # CI
  .env.example
  .gitignore
```

Suggested API contracts: POST /api/incidents; GET /api/incidents/{id}; GET /api/units; POST /api/scenarios/{id}/reset; POST /api/scenarios/{id}/step; POST /api/dispatch/recommend; POST /api/dispatch/confirm; POST /api/benchmarks/run; GET /api/benchmarks/{id}. Define typed schemas, validation errors, time semantics, idempotency and bounded run sizes. Change endpoint names only as a documented implementation decision.

Unit states: AVAILABLE, RESERVED, ASSIGNED, BUSY, OUT_OF_SERVICE. Incident lifecycle: REPORTED, REVIEW_REQUIRED, ASSIGNED, IN_PROGRESS, RESOLVED (simulation). Maintain stable event IDs, freshness and timestamps. Synthetic evidence can be updated independently of assignment. Don't allow race conditions to double-book vehicles.

## 7. UX and demonstration

One coherent command workspace, not disconnected screens. Professional, distinctive visual design; map-first. Every view visibly marked SIMULATION.

- **Map:** H3 overlay, clickable stations/units/incidents, available/busy states, route alternatives, source freshness, coverage legend.
- **Incident panel:** structured passport, new evidence and explicit unknown status.
- **Dispatch panel:** strategy selector, candidate reasons, objective contributions, alternatives, simulated confirmation.
- **Traffic panel:** computed movement and signal phases; pause, step, speed, reset, competing request cases; ordinary operation after priority.
- **Benchmark lab:** same scenarios/seeds, compare A/B/C/D and ablations; export computed results, display regressions and caveats.
- **Responder:** simulated assigned incident and route, not live operational instruction.

Demo video (3–5 minutes unless actual rules differ): problem/prior art; trigger a simulated alarm; add simultaneous incident and change resource availability; compare greedy C vs D, explain selection; show computed priority operation and conflicts/restoration; run benchmark with measured results; show tests, repo, evidence pack, limits. No pre-scripted fake dynamic output passed off as functioning algorithm.

## 8. Data, references and fidelity

Source and date all public data. The available OpenCity fire station map is historical (2018), so cross-check coordinates before claiming current stations; the Telangana Fire Services UAT statistics page has incomplete fields, so do not interpret blanks/zero entries as true incident totals. Public map data does not provide real live traffic controller access or actual fire fleet availability. Keep synthetic units, incidents, building interiors, sensor events, and traffic states unmistakably labelled. Honor licensing and map attributions. Do not publish restricted building plans, private persons or live operational details.

Reference index (prior desk research; retrieve current sources as necessary):

- R1: [Times of India — traffic delays](https://timesofindia.indiatimes.com/city/hyderabad/traffic-congestion-hampers-firefighting-efforts-in-city-leads-to-delayed-emergency-response/articleshow/118653748.cms) (news report).
- R2: [Times of India — city incident counts and station coverage](https://timesofindia.indiatimes.com/city/hyderabad/hyderabad-needs-200-fire-stations-but-has-only-40/articleshow/131642346.cms) (news report).
- R3: [Telangana Today — Kite Eye](https://telanganatoday.com/telangana-fire-departments-kite-eye-technology-proving-invaluable-to-firemen-during-emergencies) (report quoting officials).
- R4: [Telangana Dial 112](https://dial112.telangana.gov.in/) and [workflow](https://dial112.telangana.gov.in/what-happens) (official).
- R5: [Deccan Chronicle — proposed 429-junction AI system](https://www.deccanchronicle.com/amp/southern-states/telangana/ai-enabled-traffic-system-planned-for-429-junctions-2011220) (reported plan).
- R6: [JICA Hyderabad ITS report, emergency vehicle operations](https://openjicareport.jica.go.jp/pdf/12150363_02.pdf#page=130) (planning study).
- R7: [r/Hyderabad — AMB signal](https://www.reddit.com/r/hyderabad/comments/1utrfiz) (anecdotal).
- R8: [r/Dashcamindia — ambulance corridor misuse](https://www.reddit.com/r/Dashcamindia/comments/1r57vn4) (anecdotal).
- R9: [C-DAC EmSerV](https://cdac.gov.in/index.aspx?id=product_details&productId=EmSerV%28EmergencyServiceVehiclePrioritySystem%29) (official).
- R10: [C-DAC annual report, ClearWay](https://cdac.gov.in/index.aspx?id=pdf_Annual-Report_24-25#page=89) (official).
- R11: [Onnyx EVP](https://onnyx.in/emergency-vehicle-preemption-2/) (vendor).
- R12: [ITS India 2026 yearbook](https://itsindiaforum.com/wp-content/uploads/2026/10/ITS_Yearbook2026.pdf#page=80) (vendor-reported results).
- R13: [Honeywell CLSS](https://buildings.honeywell.com/in/en/products/by-category/fire-life-safety/networking-and-integration/communicators/connected-life-safety-services-clss-gateway) (vendor).
- R14: [First Due pre-incident planning](https://www.firstdue.com/products/preincidentplanning) (vendor).
- R15: [Tablet Command](https://www.tabletcommand.com/) (vendor).
- R16: [IEEE dynamic traffic signal control for emergency vehicles](https://ieeexplore.ieee.org/abstract/document/11394332) (research).
- R17: [H3 documentation](https://h3geo.org/).
- R18: [OpenCity Hyderabad historical fire station map](https://data.opencity.in/dataset/hyderabad-fire-stations).
- R19: [Telangana Fire Services station listings, UAT](https://tgfireuat.cgg.gov.in/WebSite/knowurfstn.aspx) (verify currency).
- R20: [Telangana Fire Services statistics, UAT](https://tgfireuat.cgg.gov.in/home/Home/Statistics) (incomplete fields).
- R21: [SUMO traffic lights](https://sumo.dlr.de/docs/Simulation/Traffic_Lights.html) and [TraCI](https://sumo.dlr.de/docs/Tutorials/TraCI4Traffic_Lights.html).
- R22: [Google Routes API](https://developers.google.com/maps/documentation/routes/quick-reference) (verify current pricing/coverage before use).
- R23: [FHWA signalized intersection engineering guide](https://highways.fhwa.dot.gov/sites/fhwa.dot.gov/files/2022-06/fhwasa13027.pdf#page=194) (reference, not Indian deployment authority).
- R24: [OpenStreetMap](https://www.openstreetmap.org/) and [Open Government Data India](https://data.gov.in/) (data sources to investigate).
- R25: [Hyderabad official helplines](https://hyderabad.telangana.gov.in/helpline/).
- R26: [Technopark emergency management plan](https://technopark.in/storage/documents/636.pdf#page=22) (documented campus example).
- R27: [FireKavach](https://firekavach.com/home-fire-safety/), [Ceasefire Mini](https://www.ceasefire.in/mini-pro), [1Alert](https://www.1alert.in/home) (rejected hardware concept prior art).

This is not an exhaustive patent search, verified API access list, survey of every government portal or validation of private competitor implementations.

## 9. Safety and reliability boundaries

- Closed simulation only; no real alarms, calls, dispatch messages, signal overrides, physical tests, unauthorized infrastructure access or live fire experiments. In actual emergencies, normal 101/112 channels remain essential.
- Human review in the modeled workflow; never imply autonomous dispatch authority or prescribed real-world firefighting actions.
- Evidence-backed summaries only; optional AI cannot determine a confirmed fire type or control dispatch. Mark uncertainty. Initial alert creation does not wait for enrichment.
- Prioritize private data protection; no real individuals, restricted building layouts or sensitive infrastructure details in public artifacts.
- Threat model: forged/replayed alarms, stale vehicle status, unauthorized confirmation, data poisoning, API abuse and dependency failure. Implement and test appropriate controls; mark unimplemented production controls as future work.
- Model conflict-free transitions, queue limitations and restoration. Stop safely if invalid state is detected. No claim of certified traffic safety or fire safety.
- Production deployment requires authorized agencies, engineering and safety approval, security and data agreements, and validation beyond this prototype.

## 10. Lifecycle, Codex workflow and evidence pack

Use a fresh project/repository separate from ShopLedger. This document is a handover, not evidence that implementation/tests already occurred. The separate strategy conversation is accurately described as preliminary discovery; do not conceal relevant work or fabricate chronology. Follow full contest rules if they require prior-work or transcript disclosure. Do not share private chats or secrets without authorization.

### Milestones (one-month planning outline)

1. Discovery/setup: confirm rules, project scope, research, PRD, acceptance criteria, AGENTS.md, dataset assumptions and architecture decision records.
2. Vertical slice: simulated event -> passport -> map -> recommendation -> confirmation. Run tests, commit.
3. Dispatch core: A/B/C/D, compatibility, joint assignment, coverage, scenario replay and unit tests.
4. Traffic and benchmarks: queue simulation, priority, fair comparison and ablations, record actual outcomes.
5. Quality/release: integration/e2e tests, accessibility/security review, debugging, refactor, reproducible deployment, evidence and demo.

If time is limited drop optional AI, 3D, advanced data, WebSockets, PostGIS and SUMO first. Preserve real optimization, explainability, fair benchmarks and evidence.

### Model and capability discipline

Use actual available settings appropriate to task: low effort for routine UI/doc changes; medium for common API/tests; high for architecture, complex optimization, difficult debugging or safety review when needed. Model names/settings/logs must reflect actual usage; unknown means unknown. No fabricated transcripts, commits, bugs, test results or model calls. Document high-level rationale and verified results, not private chain-of-thought. Use available capabilities only when appropriate, e.g. repository inspection, planning, editing, shell/testing, browser verification, code review, refactoring, docs. Avoid artificial usage for points.

For every stage log date/time, objective, actual model/effort if known, capability/tool use, acceptance criteria, modified files, commit reference when available, actual test command/result, failures and decision. Include source/dataset provenance, benchmark manifests, architecture and decision records, review findings and fixes, clean build verification and final release. Make real meaningful Git commits; do not backdate or fabricate them. Review generated code and verify via tests. Keep evidence lightweight enough to maintain during work.

AGENTS.md should define architecture boundaries, concise coding conventions, test commands, evidence log requirements, reproducible seeds, no live integrations, no credentials, no regressions and confirmation for destructive work.

### Test plan and definition of done

- Unit: schema validation, out-of-order/duplicate events, availability, equipment, no feasible candidate, stale state, deterministic objective/ties, timeout fallback, route accessibility and H3 fallback.
- Integration: state transitions and atomic reservation; API validation/failures; competing simulated priority, phase clearance, no conflicts, restoration; repeatable benchmark runs, metrics and unserved demand.
- End-to-end: create incident, inspect passport, choose/confirm simulated assignment, replay traffic and export benchmark. Verify desktop/mobile, accessibility/keyboard, empty/error/reset states.
- Done: public repo, authentic history/AGENTS.md; all required P0 features working; CI and tests pass or disclosed open issues; default runnable without paid keys; live URL or clean runnable release verified; raw actual benchmark evidence with caveats; evidence mapped to rubric; video demonstrates real working functionality. No live operational claims.

## 11. Deferred startup and next steps

Do not spend the hackathon on sales, production integration or funding applications. Later investigate customer interviews, government/traffic vendor partnerships, authorized shadow pilots, costs, willingness to pay and security approvals. No pilot, LOI, revenue or grant offer exists. Potential future resources: [Startup Telangana](https://startup.telangana.gov.in/), [T-Hub Lab2Market](https://www.t-hub.co/lab2market), [Telangana eProcurement](https://tender.telangana.gov.in/), [GeM Startup Runway](https://gem.gov.in/Startup_Runway). Check availability/eligibility then.

Open decisions: exact hackathon rules and date; team size/skills; deployment budget/API access; data source validity and attribution; domain/trademark availability; numerical targets after baseline. Technology choices are proposals to validate in the fresh repository.

**First instruction for new engineering chat:** Read PROJECT.md end to end. Inspect the fresh workspace; do not modify ShopLedger. Confirm supplied rules and deadline. Create actual initial project plan, AGENTS.md, repository and lifecycle log, then implement and validate the smallest vertical slice. Make implementation decisions transparently; do not prematurely add optional modules.

**Judge-facing conclusion:** ResQGrid tests how explainable multi-incident allocation, equipment compatibility, remaining coverage and simulated traffic priority can coordinate under competing emergency demand. We compare against strong baselines with reproducible results rather than claiming first-of-its-kind dispatch or fabricated impact.

## 13. Incident realism: mandatory design expansion (version 1.1)

The incident engine is an engineering simulation, not a click-to-fire animation. The operator selects or configures a fictional scenario, but evolving physical-state proxies, sensor observations and incident evidence are generated by deterministic simulation on a shared clock. This must be implemented as domain logic and tested separately from rendering. Aim for operational realism and traceable assumptions, not unsupported fire-physics precision. No real-life firefighting tactics or automatic equipment authorization; all scenario requirements are educational/simulated and must be reviewed by a qualified professional before any adaptation to real use.

### Separation of knowledge layers

1. **Scenario ground truth:** fictional origin, ignition mechanism, fuel/material categories, compartment geometry, occupancy, ventilation, power state, suppression availability and evolving severity. Only simulation engine/evaluator can see this; it is not automatically available to dispatcher or AI.
2. **Observable evidence:** timestamped heat/smoke detector events, water-flow/suppression status, manual reports, simulated camera observations, panel status, sensor faults and dropouts. Generate noisy, delayed, missing and contradictory observations with reproducible seed. Model detector coverage and distinguish alarm events from numerical readings; not all real systems expose raw data.
3. **Incident intelligence:** derived estimates and candidate hypotheses from observable evidence only. Use explicit states (reported, suspected, confirmed by simulated authorized responder, unknown), confidence categories, evidence IDs and data freshness. Never claim causal certainty from a heat or smoke alarm. Incident cause and material burning are separate concepts; power state is a separate hazard. Reports update without delaying the initial notification.
4. **Equipment requirement/dispatch:** scenario-policy capability tags, hard compatibility constraints, uncertainty and review flags. Operator may confirm/change requirements with recorded reason. The optimizer sees the same evidence-derived state used by all comparison baselines. Ground truth can evaluate how often the inference was correct, but cannot leak into decisions.

### Incident passport v1.1 — expanded schema

| Category | Representative fields (all synthetic unless publicly sourced) |
|---|---|
| Identity and localization | case ID, address, coordinates, campus/tower/floor/zone, source, timestamp, localization uncertainty |
| Ignition and fire material | suspected causes with alternative hypotheses, evidence, known/suspected fuel category, electrical energized status (yes/no/unknown), presence of hazardous-material or special-risk flags |
| Scale and progression | affected compartment/zone count, estimated area range where model supports it, qualitative growth stage, simulated severity/risk trend, temperature/smoke readings per available detector, timestamps/quality; optional heat release input/proxy in kW when an identified model supplies it |
| Building | fictional occupancy type, floor count/height, compartment connectivity, ventilation state, area, access limitations, preplan version; no actual restricted building interior |
| Human impacts | synthetic estimated occupant/assistance counts with provenance and uncertainty, evacuation status as reported, missing/unknown distinguished from zero |
| Protection infrastructure | panel alarm/faults, sprinkler activation/flow, wet riser/fire-pump availability, water supply status, power condition, system faults; only where simulated sensed evidence exists |
| Environment and travel | simulated wind/weather inputs when relevant, verified/public road geometry or synthetic alternative, traffic/road availability, estimated access restrictions and stale/missing information |
| Risk and resource review | current severity and escalation reason, capability requirement tags, conflicting evidence, uncertain requirements, currently available suitable units and dispatcher decision history |
| Chronology | detected, initial case, updates, recommendation, approval, estimated arrival, closure; wall-clock computation and simulated event-time kept distinct |

Use Indian fire classification as a research reference, not US labels: Class A ordinary solid combustibles; B flammable liquids; C flammable gases under pressure; D combustible metals; F cooking media. Energized electrical equipment is a distinct hazard, not a fuel class of its own under the cited Indian Railways guidance. Verify current applicable standards before any real deployment. [R28] This prevents a dangerous shortcut such as automatically labeling an electrical ignition as Class C. Store cause, burning material, energy status and uncertainty independently. No universal agent-to-incident or crew-size prescription. Simulated compatible equipment capabilities are defined by fixture-admitted policy and verified in tests, not by an LLM.

### Fire dynamics fidelity ladder (scope-controlled)

- **Required P0:** deterministic state-transition/compartment abstraction with explicit scenario inputs, plausibility constraints, observation noise/delay and changing evidence/severity. No arbitrary random spectacle; record units, assumptions, state transitions, and known limits. Do not display invented point temperatures or area as authoritative; label values synthetic and report ranges where uncertainty is material. Fire progression is an illustrative proxy, not a calibrated prediction.
- **Target P1:** one reproducible comparison to a documented compartment-model example (CFAST) or published fire-model dataset, if legal and feasible. Prefer replaying timestamped outputs offline rather than running slow computation inside the browser. Clearly label source, configured inputs, model assumptions and units. Validate parsing and event replay against the example; this does not validate all scenarios or real response performance.
- **Stretch only:** Fire Dynamics Simulator (FDS) high-fidelity computational-fluid-dynamics scenario, if compute and domain expertise permit. Do not build a homemade CFD solver or claim that 3D flame graphics prove accuracy. NIST notes CFAST/FDS are especially suited to smoke/heat transport when a fire size is predefined; predicting fire growth/spread remains challenging. [R29–30] A well-tested P0 with honest limits is preferred to an unfinished high-fidelity claim.

### Resource capability data (simulation fixtures)

Resource records should capture capability types (standard tender, aerial access support, rescue support, water supply support, specialist hazard support), current equipment readiness, carrying/height constraints only if sourced/fixture-defined, crew availability as synthetic capacity, turnout delay, location, range/access restrictions, availability and freshness. An incident may need multiple units and different capabilities; represent requirements as counts/tags under a documented fictional policy, not a single boolean ladder toggle. Include unknown equipment state, no compatible unit, scarcity, multi-unit rendezvous timing, duplicate reservation and change-of-requirement edge cases. Use compatible available candidates for recommendations, show why others fail and allow simulated dispatcher override only through recorded review; no actual agent selection or tactical firefighting instruction.

### Realistic case suite (complements S1–S10)

- R-S1: fictional high-rise detector reports; origin uncertain; later evidence changes scale and scenario capability requirements.
- R-S2: electrical room incident; initially active power is unknown, subsequent simulated authorized report updates it; distinguish ignition and burning material.
- R-S3: warehouse and high-rise simultaneous cases competing for scarce resources; dynamic evidence and unserved need if no suitable unit.
- R-S4: false alarm or sensor fault/conflicting report; demonstrate review and correction without suppressing the initial case.
- R-S5: partial building-system outage and incomplete data, congested route, road obstruction; show transparent uncertainty and fallback.
- R-S6: worsening or stabilizing synthetic incident while unit en route; passport and recommendation update, confirmed assignment not silently changed.

### Evidence and acceptance checks

Show the incident timeline, ground-truth vs observation distinction (ground truth accessible only in evaluator view), evidence changes, estimate revisions, capability changes and resource recommendation explanation. Test deterministic replay, physically consistent model bounds, delayed/missing/conflicting observations, known-vs-unknown handling, no ground-truth leakage, uncertainty and compatibility, no automatic real-world instructions. Measure incident estimate accuracy against known synthetic ground truth *only* for the scenario definitions; report false/unknown/incorrect outcomes and model limitations. Avoid making precision look like validation. Provide a data dictionary, schema, fixture files, model assumptions and actual benchmark artifacts. Many factors affect real fires; we model a tractable subset, and explicitly list omissions rather than claim every factor is covered.

Additional references:
- R28: [Indian Railways — Classification of Fires and Types of Fire Extinguishers](https://rb.indianrailways.gov.in/public/ourOrganization/public/pdf/Pamphlet%20on%20Classification%20of%20Fires%20%26%20Types%20of%20Fire%20Extinguishers%20%281%29_7ddeb648_1762943498978.pdf#page=2) (references IS 15683:2018 and IS 2190:2010; verify currency).
- R29: [NIST Advanced Fire Modeling](https://www.nist.gov/programs-projects/advanced-fire-modeling).
- R30: [NIST CFAST technical reference](https://www.nist.gov/publications/cfast-consolidated-model-fire-growth-and-smoke-transport).

## 14. Model selection and prompt handoff protocol

For each new engineering task, the strategy chat should provide a short handover containing: stage name, exact recommended ChatGPT/Codex model and reasoning effort label available in the user's picker, why it fits, the actual execution prompt, acceptance criteria, verification/test command(s) if known, evidence log items and escalation criteria. The user selects the model in the engineering project. Verify screenshots or model availability if unclear; do not assume an API model is exposed in the user's plan. Do not label model usage as actual until observed/recorded. Select the lowest adequate effort and escalate only if necessary. Reasoning details remain private; log concise high-level selection rationale and measured outcomes.

| Task | Recommended model if available | Effort |
|---|---|---|
| Routine copy, straightforward docs | GPT-6.2 Sol Instant (or GPT-6.2 Sol low if coding tools required) | Instant / low |
| Repository setup, routine UI components, straightforward API | GPT-6.2 Sol | Medium (low for small isolated fixes) |
| Requirements, system architecture, domain schema, initial AGENTS.md | GPT-6.2 Sol | High |
| Complex multi-incident optimization and fire evidence modeling | GPT-6.3 Astra if available, else GPT-6.2 Sol | High; xhigh only if demonstrably justified and available |
| Browser UX/visual inspection | GPT-6.1 Terra if available, else GPT-6.2 Sol | Medium |
| Normal test creation and debugging | GPT-6.2 Sol | Medium |
| Difficult regressions, safety/correctness review or benchmark critique | GPT-6.3 Astra if available, else GPT-6.2 Sol | High; escalate for unresolved issues |
| Final readme, concise evidence summary, demo narration | GPT-6.2 Sol | Low/medium as appropriate |

Default kickoff: GPT-6.2 Sol, High, because the first task establishes domain safety, requirements, architecture and evidence conventions. For a narrow follow-on coding task, use Medium. Model selection guide: [OpenAI](https://developers.openai.com/api/docs/guides/model-selection), [model catalog](https://developers.openai.com/api/docs/models). Availability and effort labels in ChatGPT may differ from API documentation. Check actual picker, not assumed access. No invented model logs, no quota claims or unnecessary switching purely for rubric marks.

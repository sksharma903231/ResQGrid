# Phase 3B engineering plan - coverage-aware dispatch and resource lifecycle

**2026-12-27 IST | PROPOSED, OWNER REVIEW REQUIRED | SIMULATION ONLY**

Planning gate requested by owner. No Phase 3B application code, dependency changes, dataset ingestion, new test execution, experiment measurements, screenshots or performance claims at this checkpoint. Preserve PROJECT.md, 3A public history and verified A-D contracts. Scope: local synthetic spatial world, capability-specific residual coverage, bounded coverage-aware D extension, explicit time-dependent lifecycle including repositioning, inspectable map, controlled comparisons and Hyderabad ingestion preparation only. No real emergency/traffic integration, physical fire calibration, real coverage estimates or extra AI. Phase 3C separately gated.

## 1. Baseline and research

Public baseline 7758c942cab494b0cfb433f6119f3f2317f0e288: Phase 3A code at 55fdc45, 40 previously executed Python tests, 64/64 independent tiny allocation oracles; dense 8 slots x 12 units reached 100000 visits (FEASIBLE_LIMIT, approximately 1.015s one historical measurement). See phase3a-methodology.md, evidence/tests/phase3a-experiments.json, phase3a-results.txt and evidence/browser/phase3a/README.md. Public CI verified all three jobs at run 52060890623. Preserve root and /joint flows, old 60s clock and A-D outputs. Current graph has no reverse arcs to stations, so **do not reuse it as a return network**; define separately versioned fixture. Current JointSession consumes only admitted ObservableRun schedules, keeps shared revision, per-case evidence and retained reservations. No release/arrivals yet. Extend the kernel rather than duplicate dispatch rules.

Research registry R51-61, plus R17/18/19/31/32/38/40/49/50. Review based on official excerpts, publisher abstracts and metadata, not full-text replication:
- Church & ReVelle maximal covering (1974, R51): maximize demand covered within specified threshold. We evaluate remaining mobile units at current nodes, not facility location selection. Coverage is a weighted discrete threshold metric, not land area or a service outcome.
- Daskin (1983, R52) expected coverage and Gendreau et al. (1997, R53) double coverage: when a unit is busy, nominal coverage may vanish. Count available compatible backups deterministically. Without validated busy probabilities/correlation or demand rates, expected coverage/reliability is not estimable.
- Brotcorne, Laporte & Semet (2003, R55), Gendreau et al. (2001, R56), and Yang, Hamedi & Haghani (2005, R31) motivate dynamic relocation and joint routing with residual coverage. Literature primarily ambulance/fleet research; transfer concept, not thresholds or results, to fictional fire capability tags. No automatic relocation optimizer or stochastic forecast.
- Wu & Hwang (2009, R54) illustrate discrete-event demand/resource simulation. Our closed versioned event clock replaces continuous physical processes; no calibrated service-time distribution.
- H3 canonical indices/boundaries (R17) and local inline GeoJSON (R40); grid distance, geometric radius or hex neighbors do not prove road access. Road reachability remains full-pool and exact on bounded snapshot; no candidate pruning via H3.
- Geographic presence (point/cell, no ETA); capability-specific accessibility (below); weighted alternative demand scenarios (synthetic integer weights); expected future demand (unknown in reality); operational performance (not measured). No official Indian threshold or probability inferred. Empirical validation requires lawful incident/availability/travel data, definitions and expert review; excluded here.

## 2. Spatial fixture and parameter register (proposed)

New datasets/phase3b-v1.json with schema/version, provenance SYNTHETIC, scenario/graph/config versions and canonical SHA256. A bounded illustrative connected component and an isolated node. All coordinates/costs designed for hand checks, not sampled geography. Minimal counterexample fixture distinct from existing 3A:

| Node | x,y local meters | Role |
|---|---|---|
| S1 | 0,0 | fictional station Alpha, U1 (BASE + SUPPORT_A) |
| S2 | 200,0 | fictional station Beta, U2 (BASE) |
| X | 100,100 | current residential incident, base demand representative |
| R | 0,200 | specialist demand representative, later incident |
| Z | 300,200 | isolated road node and profile in unreachable variant |

Directed arcs (s): S1->X 10, S2->X 13, S1->R 8, S2->R 25, X->S1 14, X->S2 16, X->R 22, R->S1 11, R->S2 23. Z has no arcs. Turnout 2s, both ready and available at t0 unless variant; both CAP_BASE, U1 also CAP_SUPPORT_A. Costs chosen for observable competition, different reverse ETA and hand counterexample, not inferred speeds. Variants versioned independently, including equal costs, capacity insufficient, additional occupied unit and multi-unit competition. Validate unique node/edge IDs, integer costs positive for distinct-node arc, node references, directedness. Same-node route cost zero. Stable ID sorting independent of JSON order.

| Quantity | Proposed value/range, source/type | Dependency/limit |
|---|---|---|
| x,y (m) | integer local 0..2000 constructed | display and A nearest ranking only |
| H3 synthetic embedding | lat=180*y/(pi*6371000), lon=180*x/(pi*6371000), degrees; resolution 11 | fictional equator anchor, separate small fixture points; actual boundaries by binding, no real geography |
| profile | unique (cell_id, profile_id), representative node inside cell, nonempty tag conjunction, weight integer 0..100, threshold integer 1..180s | alternative hypothetical single-unit demand, not multislot capacity; positive total weight; reject duplicates |
| weights | P1 BASE at X w=2, P2 SUPPORT_A at R w=3; equal weights 1/1; Z variant w=1 | relative synthetic emphasis, not population, incidence, probability or norms |
| thresholds | default 30s; sensitivity 20/30/60s | includes turnout + directed travel; inclusive, no path fails; no official standard |
| ETA budget B | default 10s total added assigned ETA; 0/5/10/20 sensitivity | fictional policy, aggregate budget not individual nonhigh bound |
| readiness TTL | inherited 120s; observed integer 0..t | stale/unknown/false excluded, explicit reports; mere clock does not refresh |
| clock | 10s ticks, 180s absolute horizon; per-incident 60s evidence horizon shifted by onset | later incident t30; offset occurrence and received; no pre-admission future visibility, ages naturally |
| turnout/service | fixture 2s; min service 10s after arrival, sensitivity 20s | engineered short demo; explicitly simulated completion, not firefighting duration/containment |
| relocation | directed road cost, no emergency turnout on relocation, nonpreemptible until arrival | explicit simulated action to station/allowlisted node; reject no route |
| bounds | 64 nodes, 256 arcs, 24 cells, 48 profiles, 12 vehicles, 8 pending slots, 100000 visits each D0 and Dcov | engineering limits, not scalability or response claims |

Dependency spike after review: select compatible pinned H3 Python 4.x, verify CPython 3.12 Windows/Linux package availability, upstream license/hashes, lock and CI. No version or index generated yet. Use latlng_to_cell / cell_to_boundary, backend canonical; project boundary back to local meters. Reject different intended cells colliding (same cell may have multiple distinct alternative profiles; one explicit representative per cell). Check coordinate order degrees and GeoJSON lon/lat. If install blocked provide explicit LOCAL_GRID/SYNTHETIC no-H3 fallback for nonspatial tests, not fake H3 IDs or a pass for indexing. Review fixed resolution if points collide before registered experiments. R17.

## 3. Residual coverage model

Snapshot t, directed graph G=(V,E) versioned integer edge costs d_e. Eligible idle pool U_t: AVAILABLE, ready exactly true, current known node, 0 <= t-observed_s <= TTL, no active assignment or movement. Exclude stale, occupied, reserved, traveling, unknown, out-of-service. Immediate eligibility remains Phase 3A. Profile p has representative node r_p, tag conjunction T_p, weight w_p and threshold theta_p. Shortest path d(u,r) infinite if no path. e_up=turnout(u)+d(node(u),r_p). A_up=1 iff u in U_t, T_p subset of tags(u), path exists and e_up<=theta_p; else 0 explicit reason. Same snapshot/candidate eligibility primitive; not H3 or straight-line.

For feasible assignment x, M(x)=distinct units assigned to any pending slot, remaining U'=U_t minus M(x). n_p(x)=sum over U' A_up, c_p=1[n_p>=1], b_p=1[n_p>=2]. W=sum w_p>0, covered C=sum w_p*c_p, gap G=W-C, backup B2=sum w_p*b_p. Normalize C/W,G/W,B2/W for display only (exact integer numerators/denominator). Allocation coverage loss L=C(before)-C(after)>=0 on same snapshot. Over time releases and relocation change gap in either direction. By capability/profile type report weighted numerator/denominator, covered/zero/backup profile counts, no configured type -> null not zero. Report distinct reachable cells for selected profile type; overall distinguish ANY vs ALL profile coverage per cell, do not sum profiles as geographic cell count. Weights are alternative demand categories, never double counted within profile; same unit may cover multiple alternatives but cannot serve them simultaneously. Distinct backup units, not tags. Zero-weight profiles diagnostic counts only. No eligible units gives gap W. No path distinct from capability, state/freshness or threshold.

Precompute unit x profile binary reachability via Dijkstra row cache by graph revision/current node: O(U*(V+E) log V+U*P), memory O(U*P+U*V). Initially existing router may use repeated pair calls; document actual complexity and timing; no H3 filtering. Per assignment update counts/bitsets O(P) per removed unit; naive O(U*P), optimize only with oracle. Output profile count, matching IDs/path/min ETA or null, threshold and reasons. Available dataset derived only from admitted registry + synthetic profiles.

### Hand-computable expected assertions (NOT executed)
At initial snapshot above with no Z: X BASE weight2, R SUPPORT_A weight3, threshold30s. U1->X ETA12, ->R ETA10, U2->X ETA15, U2 lacks support. Before X count2, R count1, covered5/5, backup2/5. One nonhigh pending base at X. D0 selects U1 (12s); X count1 R0, covered2/5, loss3/5, backup0/5. Dcov B>=3 selects U2 (15s); X count1 R1, covered5/5, loss0, backup0/5; +3s ETA. B<3 forces D0. High-priority X guard forces D0 ETA12. Add Z BASE weight1: initial5/6, after D0 2/6 vs alternative5/6, Z always unreachable. Threshold12 admits U1->X and 11 does not. Reverse X->S1=14 not 10. Independently compute via Floyd-Warshall, not Dijkstra. If U1 stale, not ready or moving, R uncovered. No measured results.

## 4. Objective and algorithm

Keep A-D unchanged as versioned comparison baselines. D0 = original bounded D; Dcov coverage-epsilon-v1, separate row. Immediate slot variables x_su and z_s retain one distinct eligible unit per slot, one slot per unit, sum_u x_su+z_s=1, fixed prior reservations. Review-held slots withheld and explicit. H = high unmet, U = all unmet, I = number incidents with unmet pending, T = summed assigned ETA seconds, S = specialists on slots not requiring support, K canonical assignment tuple, same as 3A. D0 minimizes (H,U,I,T,S,K).

Avoid arbitrary weighted sum: coverage ahead of shortages may withhold immediate demand; strict ETA-first coverage only breaks ties; weighted sum hides trade-offs. Proposed epsilon-constrained two-stage:
1. Solve D0 under unchanged cap. If OPTIMAL, record q0=(H0,U0,I0), T0, identity and ETA of each high-priority served slot.
2. Among feasible x with q(x)=q0, T(x)<=T0+B, and every high-priority slot served by D0 still served with individual ETA no greater than D0, minimize lexicographic (G(x),T(x),S(x),K(x)). D0 feasible by construction; Dcov cannot worsen shortage vector, served-high ETA or weighted gap relative to D0 on same snapshot if return incumbent. For other slots aggregate budget does not prohibit changed served IDs or individual delays; report all changed IDs and ETA deltas. Backup diagnostic not optimized, may worsen even if gap improves. These are abstract optimization properties, not safety guarantees. Prior reservations never swapped.
3. If reference D0 hits cap, return identical D0 incumbent as REFERENCE_LIMIT (no proof of optimal shortage/ETA or coverage). If coverage pass hits cap, return best feasible incumbent seeded D0, status FEASIBLE_LIMIT, no global optimality/gap. Complete search only -> OPTIMAL within candidate/config constraints. Empty pending/no feasible slots -> unchanged coverage and explicit unmet/held, no empty confirmation. Coverage-off ablation returns exact D0, not B=0 (ETA ties may improve coverage).

Alternatives: bipartite matching/min-cost flow efficient additive costs, but gap has union effects and I groups slots; simple pair costs cannot capture joint depletion. Independent exhaustive product exact tiny instances. B&B reuse simplest. MIP binary c_p<=sum_u A_up*(1-sum_s x_su) and staged objectives viable later (R49); extra dependencies/status not justified now. Greedy marginal coverage heuristic lacks proof. Deterministic B&B stable C visit order, reference incumbent, precomputed A. Safe prune when partial shortage exceeds target q (component upper bound), partial ETA>T0+B, high guard violated. G_partial from idle units after assigned removals <= final G (additional removals cannot restore coverage); prune only G_partial>incumbent gap, equality may improve downstream tie. Reuse/extract current pure traversal carefully, independent oracle not sharing objectives/pruning/path computation. Worst-case (U+1)^number_slots, deterministic 2*100000 visits across stages, coverage O(P) per branch with count updates. Record matrix/solver times, visits/prunes/status; no city-scale claims. Changed graph/config/evidence/revision invalidates token.

## 5. Resource lifecycle and concurrent state

New coverage session fixture consumes admitted schedules, local clock. Only AVAILABLE, ready and fresh eligible; RESERVED/TRAVELING/AT_INCIDENT/RETURNING/REPOSITIONING/RELEASED_PENDING/OUT_OF_SERVICE and initial BUSY are ineligible. RELEASED is an **audit event**, not an instantly teleported station state. After assignment completion and explicit true readiness, available at incident node or start an explicit return. Unknown/false remains ineligible. No hidden fire state used in release. All changes under session RLock, expected_revision, session ID and idempotency key (same request returns captured response; conflict otherwise). Stable assignment ID (slot key+generation), route/cost snapshot, origin/last known node, scheduled times, service earliest end, completion ledger, evidence revision, reason and operator report.

| Transition | Guard and trigger | Result/event |
|---|---|---|
| AVAILABLE -> RESERVED | atomic confirmed bundle, exact current candidate/graph/revision, partial acknowledged, unique units | BUNDLE_RESERVED; depart=t+turnout, arrive=t+ETA |
| RESERVED -> TRAVELING | scheduled departure, matching active assignment | DEPARTED; last known origin and route/time exposed, no invented GPS |
| TRAVELING -> AT_INCIDENT | scheduled arrival, matching assignment | ARRIVED; node=destination, service_possible_at=arrival+min_service_s |
| AT_INCIDENT -> AVAILABLE | explicit complete/release after service_possible_at, true declared readiness and reason | SERVICE_COMPLETED, RELEASED, same slot generation credited; fresh simulated readiness event at incident node |
| AT_INCIDENT -> RELEASED_PENDING / OUT_OF_SERVICE | complete with unknown/false readiness | completed ledger, ineligible; explicit readiness report needed |
| AVAILABLE -> RETURNING / REPOSITIONING | explicit move to station/allowlisted node; fresh ready, no reservation, directed path with positive travel cost | MOVE_STARTED, exact route & travel time (no turnout), no assignment/preemption |
| RETURNING/REPOSITIONING -> AVAILABLE or RELEASED_PENDING | scheduled arrival; readiness declared on move, explicit synthetic move-arrival report | MOVE_ARRIVED at target, available only if declared true |
| AVAILABLE / RELEASED_PENDING -> OUT_OF_SERVICE; OUT_OF_SERVICE / RELEASED_PENDING -> AVAILABLE | simulated status/recovery command, known node, explicit readiness and reason, no active assignment/motion | STATUS_REPORTED; no bypass; initial BUSY fixture not an owned assignment and cannot release |
| reopen completed slot | current admitted confirmed requirement, explicit reason, expected revision, no active generation | new generation, old completion retained; no duplicate automatic reassign, no safety inference |

Completion credits only specific slot generation, not incident resolution. Retain existing reservations even if evidence drops slot; completion history separate from pending/review/reserved. Newly confirmed support independent, no automatic reopen from changed evidence. Step events ordered (effective time, depart before arrive, assignment/move ID), admit observations up to barrier in existing stable order, preserve effective vs processed timestamps, revision, source, old/new state, reason. Zero turnout/zero same-node assignment travel: drain same-t departure then arrival within transaction; move to same node rejects. At horizon180 unfinished/censored occupied. Initial busy unrelated cannot release. Stage ledger/fleet/events/audit copies before atomic publication; stale, malformed, unknown state, conflict, early release/no path fail without mutation. Competing confirm/step/release/move serialized, at most one accepted for same current revision; idempotence separate. No persistence, production auth or public writes.

## 6. Module and API architecture

| Layer | Proposed contract |
|---|---|
| Synthetic fixture + adapter | validate immutable graph, stations, profiles, config/seeds; use existing observation engine/reducer, offset both occurrence/received timestamps for later onset in sealed schedule, no future visibility |
| Domain | pure coverage matrix/score/explanation, Dcov extension existing allocation kernel, lifecycle transition/projection with immutable route/cost snapshot, separate H3 adapter, no FastAPI/UI/truth |
| Application session | additive CoverageSession composition reusing evidence/session/eligibility/reservation primitives; isolated clock, revisioned ledger, immutable config, bounded session/idempotency store; compare pure read-only except bounded token/cache; revalidate under lock |
| FastAPI | additive /api/coverage-sessions create (allowlisted scenario, seed, threshold/budget/weight choices), GET snapshot, POST step, compare, confirm, complete, reposition, status, reopen/reset. Validate bounds/IDs/key/reason; 409 stale/conflict, 422 invalid/no route/early transition, 404 session. Token bound to session, revision, input hash, graph/config/policy/algorithm version + cap/budget. DTO includes current vs historical comparisons, candidate/rejection/path, coverage and audit, current vs last known position, H3 boundary, profile facts and provenance, pending/held/credited. No arbitrary geometry upload or ground truth. |
| Next.js | additive /coverage link from /joint; same-origin loopback, typed API client, same-revision A-D plus Dcov, selection and alternative, stale/conflict/review, confirm/step/reset/complete/reposition/status/reopen; no second optimizer or clock |
| Map | local interactive SVG + accessible list with actual backend H3 boundaries projected to local x,y, directed arcs, stations, incidents, profiles, known/current or last origin vehicle and actual planned routes. Selected/alternative before/after, layer switches, threshold/tag/ETA/count/backup/provenance inspection, legend/patterns/keyboard/text. No external services. MapLibre local GeoJSON feasible R40 but WebGL, extra package/license/bundle risk for tiny synthetic network. Recommend SVG primary, GeoJSON-compatible feature IDs for later 3C, MapLibre only after reviewed dependency spike and no-network test. |

Flow: fixture generator -> sealed observable deliveries -> per-incident journal/passport -> pending slots + admitted fleet/node graph -> candidates and reachability -> A-D + Dcov -> versioned comparison -> simulated review -> lifecycle ledger -> deterministic step -> snapshot/map. Profiles fixed ex ante, not from hidden state or future schedules. Evaluator may know exogenous manifest, not solver. Maintain legacy root and /joint behavior. No new authentication, deploy, traffic, live data or operational recommendations.

## 7. Controlled experiments - pre-implementation registration

Same revision/input canonical SHA256, all A-D for context, D0 vs Dcov primary. Fixed development cases and 64 tiny seeded cases 31001..31064 (1..4 slots, 1..5 vehicles, 1..6 profiles; directed graph incl disconnected, integer tags/weights/readiness/priority varied, positive total); independent exhaustive Cartesian oracle recomputes eligibility, paths by Floyd-Warshall, objective/guard and set coverage independently. Holdout candidate seeds 32001..32032 freeze now, no tuning on holdout; no final scientific benchmark. Record RNG/version, seed, graph/config/input hashes, commit, platform/runtime, actual command, full candidate/assignments/objectives, coverage/weighted gap/backup/zero/unreachable before/after, unmet/held/credited, per-slot ETA delta, specialist counts, solver status, visits/prunes, matrix/solver elapsed ns separately. Repeat timing at least five times same input, median/range; deterministic decisions except timing/metadata. Record all cases and failures. Sensitivities B=0/5/10/20, threshold=20/30/60, weights=2/3 and 1/1, service=10/20 for trajectories. Keep parameters fixed within pairs. Dense 8x12 cap and max graph/profile fixture; no untested performance claims.

| Case | Registered predicted verification (NOT measured) |
|---|---|
| EQ | single eligible or equal best; identical allocation, no gain |
| GAP/ALTERNATIVE | hand X/R: D0 gap3, Dcov gap0 for B>=3, +3s ETA, backup0 both; B=0 unchanged |
| NO_ALT | U2 unavailable, only feasible D0, no coverage gain |
| HIGH_GUARD | X high, U1 ETA12 vs U2 ETA15; guard forces D0 even with coverage loss |
| MULTI/CAPACITY | two competing cases/3 slots, one specialist, fewer units -> explicit high/total/incomplete shortage, no duplicate |
| OVERLAP/ISOLATED/UNKNOWN | overlapping profiles, Z isolated, stale/unknown/occupied excluded; exact distinct counts |
| LATER | same exogenous late R incident onset t30, only admitted evidence used; D0/Dcov may differ in availability after initial dispatch, report later unmet including adverse |
| RELEASE/RETURN | explicit complete after arrival+service, ready at site restores only reachable profiles; unavailable during directed reposition, restored at arrival |
| LIMIT | baseline cap vs coverage pass cap; deterministic D0 fallback or best feasible coverage incumbent, no optimum claim |

Trajectory tests separate from fixed snapshot comparisons: fresh worlds same exogenous manifest/seeds and fixed step/review policy. Confirm selected valid nonempty plan at common decision barriers, explicit simulated partial acknowledgement using fixed rule; identical service/reposition rule (earliest eligible clock barrier, predefined station if path, no action if unavailable), report failed actions. No hidden facts or allocation-dependent generated alarms, different endogenous states allowed. Compare outstanding slots, confirmed ETA sums vs realized synthetic arrivals, weighted coverage per step and optional sum G(t)*delta_t in weight-seconds (step piecewise approximation, not probability). Report slower decisions, worse ETA, backup or later fulfillment and no-gain cases.

## 8. Acceptance tests and implementation sequence

All **PLANNED / NOT RUN** except historical 3A gates. Owner review before code.
| ID | Requirement and measurable acceptance |
|---|---|
| 3B-AT01 | RQ-07/09: exact integer counts/weights in hand fixtures; inclusive threshold, reverse/no path, incompatible/stale/occupied/unknown, overlaps/distinct backups; zero total reject; no pending/all unavailable correct. |
| 3B-AT02 | RQ-07: actual pinned H3 IDs valid at res11, representative index/center roundtrip, boundary order/validity, same cell/profile dedup, deterministic hashes; H3 proximity cannot override road eligibility. |
| 3B-AT03 | RQ-08/09: independent exhaustive oracle matches D0/Dcov objective and canonical identity in hand cases and 64/64 tiny seeds (uncapped); q equal, served high retained and ETA no worse, sum ETA budget, gap no worse, previous units unchanged. |
| 3B-AT04 | RQ-08/13: force both caps independently, exact status and deterministic feasible fallback; dense 8x12 and max spatial bounds measured, no unsupported optimum claim. |
| 3B-AT05 | RQ-05/10: lifecycle effective depart/arrive, early release no mutation, stays at site, readiness false/unknown ineligible, positive directed return time, no path/same-node fail, no teleport/preempt, initial BUSY cannot release, horizon censor, deterministic audit. |
| 3B-AT06 | RQ-06/10: completion same generation only; reopen explicit new generation, new support distinct; evidence change retains old; competing confirm/step/complete/move CAS and idempotent retry, conflicting key rejected, injected staged failure full rollback. |
| 3B-AT07 | RQ-02/04/16: metamorphic varying hidden truth with same admitted evidence/profile/fleet -> same dispatch/coverage; no future timestamps or later incident before delivery; no real services/outbound requests. |
| 3B-AT08 | RQ-07/14: actual browser /coverage select cell/vehicle/incident, inspect profile threshold/tag/ETA/count/provenance, before/after routes and gap, confirm, progress, complete and reposition; stale/missing/error/empty handled, accessibility, simulation warning, screenshot actual runtime. |
| 3B-AT09 | RQ-10/14/15/16: HTTP invalid ID/config/revision/key, old/cross-session token rejected, locked dependencies/pip check, all preceding 40 tests retained/pass, TS/build and three existing production browser flows + new coverage workflow pass, loopback only. |
| 3B-AT10 | RQ-13/18: all registered cases/sensitivities raw export paired hashes, measured timings, failures/statuses, independent aggregation and replay excluding timings; report adverse/equal cases. |
| 3B-AT11 | RQ-19: Hyderabad source/rights/provenance/ingestion plan only; no large graph or unsourced coords, no measured Hyderabad claims. |
| 3B-AT12 | RQ-15/18: RTM/ADR/risks, actual commands/logs/screenshots/checksums, verified model setting or unknown, normal Git/CI or exact blocker, review gate. |

After approval: (1) H3 dependency spike, schema/fixture and hand tests; (2) pure coverage and Dcov, independent oracle, no UI until constraints verified; (3) lifecycle/session and concurrency/API; (4) interactive map and full production browser regression; (5) paired experiments/raw results, security/reproducibility/evidence/CI and final review. Meaningful verified commits each milestone, no scope expansion. If H3 exact results/architecture or high guard unresolved pause. No application tests or benchmark claimed here.

## 9. Decisions for review before implementation

Proposed ADR-027 coverage metric/H3/SVG, ADR-028 guarded epsilon-constrained Dcov, ADR-029 explicit resource lifecycle/reposition, ADR-030 Hyderabad deferral. Review threshold 30s/weights2,3/ETA budget10s; no served-high delays; no automatic relocation or release; available at incident after explicit completion or explicit move; SVG local rather than MapLibre until 3C; Hyderabad data rights review before ingestion. Confirm or revise. Recommend GPT-6.2 Sol High for optimizer proof, lifecycle, concurrency and oracle; GPT-6.3 Astra High if actually available is an alternative, not essential. Medium for routine UI/test/evidence after correctness contracts stable. No switch or inference of future use. Exact current picker/effort unknown, GPT-6.2 family known. Record owner picker confirmation at implementation kickoff.

Next after completed 3B review (not approved now): bounded lawful Hyderabad graph and verified public stations with explicitly fictional fleet and travel assumptions, attributed local map, offline routing comparison. Only then separately review toy traffic/civil-delay kernel. See phase3c-data-ingestion-plan.md.

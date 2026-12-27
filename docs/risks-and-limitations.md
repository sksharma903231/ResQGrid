# Risks, limitations and unresolved decisions

Qualitative severity/likelihood are planning assessments, not empirical probabilities. H=high, M=medium, L=low. Owners are roles (actual assigned people unknown). No real emergency infrastructure connections, physical testing or safety certification. Residual risks remain even if software tests pass.

| ID | Risk / limitation | Impact / likelihood | Mitigation / validation / owner | Status |
|---|---|---|---|---|
| K01 | Contest rules, exact deadline/event identity/eligibility/prior-work terms missing | H/H | Owner provide official link/rules; confirm discussion history disclosure and repo/release rules before scored coding; no invented submission dates | OPEN gate |
| K02 | Prior art defeats broad novelty (R31/R33/R6/R35) | H/H | Research lead narrow claims to auditable comparison; no named vendor superiority, additional prior art, owner approve pitch | OPEN review |
| K03 | §4 P1 vs §13 multi-unit contradiction | H/H | Architect propose bounded P0 slot counts, advanced rendezvous deferred; single-slot vertical slice but schema multi-count | OPEN gate |
| K04 | Proxy mistaken for real fire physics; sensor/cause/assistance speculative | H/H | Model lead dimensionless state, no arbitrary temperature/area/HRR/impact; admitted evidence only, evaluator truth separation, optional reference-model example and domain review | OPEN |
| K05 | Capability policy mistaken for real agent/crew recommendations or electrical misclassification | H/M | Abstract tags/counts, evidence and review flags; R28 guidance verify current BIS standards; no operational mapping or hard-gate bypass | OPEN |
| K06 | Current station/roads and local data unreliable/unlicensed | H/H | Synthetic graph/default, dated attribution/manifest and reviewed licenses, no copied sensitive actual unit/plan data; R18 2018 | OPEN |
| K07 | Hidden-state leakage/future evidence, PRNG drift or confounded comparisons | H/M | Explicit DTOs, isolated evaluator, paired streams, no truth-informed parameters, metamorphic tests; benchmark lead | OPEN |
| K08 | Greedy/coverage optimizer unfair objective or infeasible matching, exponential search | H/M | Pre-registered lexicographic objectives, strong C, exact tiny oracle, work cap, validated fallback, status and unserved slots; no guarantee D wins | OPEN |
| K09 | Phase conflicts or congestion conservation mistakes; foreign sources treated as local | H/M | Pure virtual FSM/queue invariants, blockage/expiry/clearance tests, reject invalid state; no real timing/authority, no modeled safety claim generalized | OPEN |
| K10 | Race/dedupe/out-of-order events overwrite or double-book | H/M | Revision/CAS lock, idempotent hash, stale checks, explicit review, contention tests | OPEN |
| K11 | Too much scope/time for month | H/H | First slice, then core/traffic/benchmarks before polish; defer AI, OSM, FDS, advanced features; no official deadline confirmed | OPEN |
| K12 | Toolchain/OS, native H3/SUMO install trouble, two-language schema drift | M/M | Dependency spike on actual machine, pin and lock, typed schema tests; choose simplest fallback with explicit ADR not fake H3 | OPEN |
| K13 | Hosted demo publicly mutable, forged/replayed alarms, API abuse/data exposure | H/M | Local mock roles not production identity; session isolation, allowlist, auth/rate caps, no external egress, safe error; only host after review | OPEN |
| K14 | Numerical targets/benchmark selection bias/censored outcomes | H/M | Freeze holdout manifest and weights after dev baseline; report complete paired failures, service and delay, environment/latency; no cherry-pick | OPEN |
| K15 | UI aesthetic over core logic, poor accessibility or WebGL/headless failure | M/M | Backend truth, text companion and offline graph fallback, keyboard/error/small screen verification | OPEN |
| K16 | False claims about engineering model/tool/test/history usage | H/M | Real Git commits, actual commands, unknown model/effort if hidden, separate plan vs evidence, no transcripts/private details | OPEN |
| K17 | Local workspace no public repo, release license or deployment budget | M/H | Owner approve repo path/remote, license, budget, release option; no push now | OPEN gate for publication |
| K18 | Scientific model adapter expands scope/compute; reference validation overclaimed | M/H | CFAST example first only if time/rights/domain review, FDS stretch, SUMO local; no automatic extrapolation | DEFERRED |
| K19 | Evidence/manifest includes secrets/real sensitive identifiers | H/M | Synthetic only, anonymized IDs, repo ignore, diff review, no private chats/vendors credentials in repo | OPEN |

## Hard boundaries
No real dispatch, government integration, signal controls, real emergency phone/SMS, operational advice, real restricted building layouts, actual emergency route instructions, scraping private systems, or claims of lives saved/certification. Public research is not permission for integration. No real-world algorithm calibration done. Simulation is illustrative; modeled conflict-free behavior does not certify road safety. Real deployment would require independent qualified fire/transport professionals, applicable current Indian standards, authorized agency and security/data agreements, validation and pilots, wholly outside this project.

## Review checklist
- [ ] Owner confirms multi-slot P0 and traceability/ADR baseline; approves narrow comparator claim.
- [ ] Provide actual hackathon official event/rules, date/timezone/deadline/team/eligibility/prior-work evidence requirements.
- [ ] Owner confirms workspace/repo destination and intended public licensing/publishing later.
- [ ] Confirm time budget and model picker; set dependency versions after controlled spike, no installs yet.
- [ ] Before fixtures: select abstract parameter values/ranges/provenance, no current city stats inferred.
- [ ] Before holdout: lock paired plan, analysis/thresholds, caps and test oracle; disclose limitations.
- [ ] Before release: independently review simulation-only boundaries, security, licenses, actual results and reproducibility.

## Phase 2A continuation status
- K12: public GitHub visible, dependency resolution still blocked inside sandbox. Owner's uv-installed 3.12.16 interpreter was blocked by Windows Application Control (4551), and regular terminal lacked node/npm. Use approved signed runtimes only; do not disable security policy. Direct candidate version metadata is not proof of transitive compatibility.
- K17: public code repository now verified visible (five commits at checkpoint); exact live remote SHA and Actions results not retrieved from sandbox. Public code is not an authorized live service.
- K04/K13: evidence-based extent proxy only, physical severity unknown; API token binding and reset are local simulation safeguards, not production authorization or rate limiting. HTTP and browser contract verification pending.
- K15: browser script authored and syntax checked only; screenshots and responsive/browser assertions not yet verified. No release until dependency locks, integration, build and genuine browser verification are complete.

- Follow-up: approved native runtimes and both dependency locks are now available; core/HTTP 19/19, dependency check, TypeScript and production build pass. Starlette TestClient warns about httpx deprecation (technical debt). Linux lock portability and new CI run pending. Browser process launch and embedded loopback blocked; real screenshot pending owner-run local harness. Previous GitHub Actions run for ae9fda2 did succeed. No real integrations or calibration.

- Browser follow-up: owner executed actual local browser workflow successfully; Codex inspected screenshot, confirmed SHA256 and reran full Python tests and typecheck. Recommendation table is the decision-time snapshot (not live eligibility after reservation); current registry state and reservation shown separately. Explicit decision revision label and broader mobile/accessibility/browser coverage remain UI debt. New CI/remote publication pending; no production authorization, rate limiting, calibrated fire simulation, H3 or multi-slot strategy.

## Phase 2B risks and review gate
- No quantitative fire growth/spread, heat/smoke transport, ventilation, structure, occupancy/evacuation, or suppression calibration. The ordinal decrement under authored ACTIVE is a fixture rule, not a physical model. Geometry contextual only; single compartment, no spatial spread. Cause hypotheses from reports, no hidden cause classifier or scientific measurement. Seed affects delivery jitter, not physical variation. R42–47 support information categories and uncertainty, not constants or legal compliance. Independent qualified review and offline reference comparison outstanding.
- Case creation immediate from fictional manual alarm before delayed detector; manual clock batches received events at next step, no real wall-clock latency or physical time accuracy claimed. Simulated responder role is not authentication. Static graph/fleet and one slot; no H3/optimization/traffic. Readiness TTL inherited; dynamic freshness separate. Current assignment preserved on change; no automatic release. All four are synthetic fixtures, not a representative fire dataset.
- Prior CI verified af52924. Phase 2B 28 tests and local build/typecheck passed; browser launch died before page and loopback connection timed out in Codex; user or CI must run browser harness, no screenshot yet. New CI workflow unverified. Starlette TestClient deprecation unchanged. No license or package additions; new Git publication blocked by DNS. Stop at Phase 2B review gate.

## Phase 3A review and remaining limitations (2026-12-27)
- Phase 2B public CI all three jobs success at e80ea44, inspected owner screenshots and hashes (closure commit 537bb17); Node20 action deprecation warnings and Starlette TestClient/httpx warning remain. Direct DNS to GitHub restricted; closure push failed, not published by agent.
- K08: exact D only when full bounded search ends; dense 8x12 hits 100000 visits (~1 s measured on this host), reports FEASIBLE_LIMIT, feasible incumbent not optimal claim. No independent scalability beyond small instances, no real performance inference. Weak lower bound, repeated route computation; evaluate matching or CP-SAT only as justified. Specialist penalty tie after ETA can consume specialist before later evidence (observed), priority ordinal not triage. Objective may favor incomplete incident count differently from minimizing ETA; report all dimensions. Review-held demand separate from numeric unmet; compare with review list. No arrivals/service/completion/release, congestion, actual staffing/equipment model or rendezvous.
- K10/K13: local one-process RLock, session-bound proposals and atomic staged reservations tested, no durability, identities, cross-process safety, rate limiting, external requests or production authorization. Session registry 16 worlds per mode; reset token invalidated. No mutable unit-status stream in joint fixture. Prior reservations retained even if no longer required; human review/release workflow unresolved.
- K15: typecheck/build and live proxy HTTP smoke passed. Restricted Edge named pipe closed before first page; in-app browser could not reach loopback, no Phase 3A screenshot. User/CI must execute harness in authorized environment; screenshots retained only if genuine. UI text/schematic not map; responsive/keyboard and full browser verification outstanding.
- K14: development experiments include actual negative trade-offs/ties/limited search, not sample of real demand or final benchmark; no traffic/coverage or realized arrival; holdout and final protocol pending.

## Phase 3B planned risks and mitigations
- RQ-09: weighted threshold coverage is a discrete hypothetical snapshot, not land area, simultaneous capacity, expected demand, response reliability or an Indian standard. Backup can deteriorate even when weighted gap improves. One representative per cell; no within-cell road variation.
- RQ-08: added ETA budget is aggregate nonhigh delay constraint, not operational safety; nonhigh slot IDs may change. Preserve served high slots and their reference ETA; previous confirmed allocations immutable. Reference limit -> identical D0, second-stage cap -> feasible only, no optimality gap. More exponential work, no city extrapolation.
- RQ-05/10: artificial short service times, explicitly released at arrival node only, no physical completion claims; no automatic relocation, no live positions; horizon censor, readiness freshness, old unrelated BUSY unreleasable. Single-process lock only, no persistence/auth.
- RQ-07/14: H3 binding compatibility/spatial collisions and actual coordinates untested; no fake H3. Local SVG proposed instead of MapLibre for offline constraints, full-map visual accuracy not asserted. Accessibility/browser tests planned.
- RQ-19: departmental UAT sources unknown currency, historical OpenCity metadata and OSM volunteer map not validated stations/routes. Rights/negative list review required; no mass ingestion or real sensitive info/contacts. No claimed local performance.
- CI Node20 action deprecation warnings observed; separately review supported action versions and actual CI, no changes now. Direct Git DNS remains blocked; public browser verification independent.

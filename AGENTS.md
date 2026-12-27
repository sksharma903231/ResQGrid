# ResQGrid engineering instructions

## Scope and authority
- Read PROJECT.md v1.1, this file, relevant requirements/ADRs and the current Git status. PROJECT.md is the primary project specification; if it conflicts with an ADR or new request, record the conflict and seek owner resolution. Phase 1 docs are proposed until reviewed. No Phase 2 application implementation until owner review/contest rule check.
- ResQGrid is a closed synthetic decision-support experiment. Never access, emulate credentials for, or issue requests to actual emergency dispatch, fire panels, traffic controllers, vehicles or communications infrastructure. Do not build live-control adapters, calling/messaging functions, physical suppression instructions or operational recommendations. Public read-only research is permitted. No private real person, real restricted plan, live unit ID/position or nonpublic infrastructure in fixtures/logs.
- All views and exports must visibly identify SIMULATION and provenance. Do not infer causality or person counts from detector signals, equate electrical ignition with a fuel class, or present synthetic output as certified predictions. Capability policies are fictional tags/counts; do not prescribe suppression agents or crews. Human simulated review never bypasses compatibility, freshness, conflict or reservation invariants.

## Workflow and boundaries
1. Identify traceable requirement IDs, scope, assumptions, acceptance tests and review target; add/update docs before or alongside architecture changes.
2. Inspect worktree; preserve unrelated files. No reset, force push, amend/rebase published history, destructive command or secret exposure without explicit approval. Commit meaningful changes with real timestamps/identity; do not backdate. Do not publish publicly or accept external data licenses without owner review.
3. Keep pure Python domain logic independent of FastAPI, persistence, UI and external services. Ground truth is accessible only from engine/evaluator, not dispatch or passport; use explicit allowlisted projections. UI is display/interaction only, no second optimizer or clock. Validate at trust boundaries; state transitions and resource confirmation are atomic on a revisioned snapshot.
4. Favor simple typed modules, named units (s, m, vehicles, dimensionless scores), enums, stable IDs and explicit unknown/contradicted/stale status; do not use null/zero interchangeably. Python snake_case, annotated public interfaces, immutable value objects, no hidden globals. TypeScript strict, typed API client, no any by default. Keep file/module names descriptive. Do not depend on arbitrary ordering, wall-clock time or incidental random consumption for decisions.
5. Document dependency choice/version, license, lockfiles and local setup; prefer no paid keys or network runtime. Use deterministic scenario-local PRNG streams keyed by seed/entity/event type; canonical serialization and integer tick time where possible. Pin fixtures, config/algorithm version, RNG algorithm, environment and input hash. Runtime latency is measured separately from simulation.
6. Use scoped, validated inputs, bounded requests/runs/queue capacity/test fixtures, local-only default, no secrets, deny unexpected network access, fail closed, no user-input shell execution. Never expose state-changing public demo endpoints until session isolation and abuse limits are tested.

## Tests and review
- Add unit tests for invariants, counterexamples, boundaries and invalid input; integration tests for replay, schema projection, concurrent reservation and traffic transitions; end-to-end test for the actual vertical flow. Keep tests independent of paid APIs, real services and internet. Include no-ground-truth-leakage metamorphic test, zero duplicates and invalid compatible assignments, traffic conflict/restoration, unknown vs zero, no path, stale data.
- Proposed commands after scaffolding: from services/core, python -m pytest; from apps/web, npm ci, npm run lint, npm run typecheck, npm run test, npm run build; from repo, integration/E2E and benchmark scripts TBD. These are intended, not working commands yet. Do not claim tests passed until run; record actual command, cwd, exit code, output or artifact, failures and fixes. Update README commands once verified. Run git diff --check for content changes. Establish CI before release.
- Compare C vs D using identical exogenous seed streams, initial states, observation availability, policy constraints, arrival realization and same traffic rules; report all registered outcomes including unserved/partial, failed runs and regressions. No cherry-picking, fabricated scores or benchmark performance claims. Pre-register weights/thresholds, tune only on development scenarios, hold final suite out.
- Treat warnings/missing dependency tests as issues, not success. Human review must examine algorithms and security invariants; use stronger reasoning for hard correctness tasks only if needed.

## Evidence
- Update evidence/lifecycle-log.md for every stage (observed date/time, goal, requirements, changed paths, command/result, findings, status, commit reference when known; commit log is canonical).
- Update evidence/model-usage.md with actual visible model/effort or unknown, recommended setting separately, rationale/outcome; never infer UI setting or claim inner reasoning. Keep private transcripts/secrets out of public repo.
- Update evidence/capability-usage.md with actual tools/fit/result; store review, debug, tests, benchmark manifests/raw outputs and release verification under evidence or benchmarks with paths. Mark planned/unexecuted explicitly; never create fake test runs. Use existing source IDs and register new sources with publication/access dates, type, locator, support/confidence and limits.
- Stop at review gates, especially scope conflicts, unsupported real-world parameters, external data/license, published release, destructive operations, and before large implementation.

## Autonomous engineering and execution protocol (owner-approved Phase 2B)
- Execute routine Git, dependency, setup, tests, build, local browser, evidence and debugging tasks independently when permitted. Routine commits and normal fast-forward pushes to the existing authorized ResQGrid GitHub repository require no separate confirmation. Verify remote ancestry, commit and CI; never force-push or rewrite history.
- Diagnose real errors and try supported alternatives; request narrowly scoped approval only when available and necessary. Never bypass sandbox, OS security, or repo permissions. Consolidate unavoidable manual intervention (authentication, unavailable execution) into one precise request; verify actual results.
- Inspect genuine screenshots and test artifacts directly where accessible; do not ask the owner for evidence we can inspect ourselves. No invented results or backdating. Record actual model picker only if verified, unknown otherwise.
- Pause for major architecture/scope changes, unjustified consequential scientific assumptions, destructive/costly/unavailable-permission actions, required owner authentication, or formal review gates. Document independent decisions; stop before next phase.

## Engineering efficiency (owner-approved Phase 3C)
- Prefer simple, maintainable solutions. If 10 lines solve a problem correctly, do not write 100.
- Avoid unnecessary abstractions, dependencies, architectural changes and overengineering.
- Read only relevant files. Reuse existing research and verified evidence.
- Do not repeat completed analysis without a concrete reason.
- Run targeted tests during development and full regression tests at milestone completion.
- Use the lowest sufficient reasoning effort.
- Keep responses concise. Report only meaningful results, decisions, failures and blockers.
- Execute routine operations autonomously.
- Optimize token usage without sacrificing correctness or reproducibility.

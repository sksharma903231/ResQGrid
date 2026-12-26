# ResQGrid — Every Second Matters

**SIMULATION ONLY.** Hyderabad-inspired emergency-response engineering experiment, not an operational service, safety-certified system, fire prediction, or traffic controller.

Status: Phase 2A integration checkpoint. Domain and HTTP tests (19/19), dependency locks, frontend typecheck and production build verified on Windows. The owner-executed browser workflow passed and the screenshot was inspected. Publication of this increment and its CI results are pending. No live integration, benchmark or release.

## Purpose

Compare sequential nearest/ETA/equipment-aware dispatch with joint equipment- and coverage-aware allocation plus simulated corridor priority on reproducible, evolving fictional incidents. The contribution is an inspectable experiment and development lifecycle, not first-of-kind dispatch, equipment selection, green corridors or demonstrated real-world benefit.

## Specification and engineering records

- [PROJECT.md](PROJECT.md) — primary, unchanged v1.1 handover; conflicts are recorded rather than silently edited.
- [Product requirements and critical audit](docs/product-requirements.md)
- [Requirements traceability and acceptance tests](docs/requirements-traceability.md)
- [Research registry and verification gaps](docs/source-registry.md)
- [Architecture and interface contracts](docs/architecture.md)
- [Simulation and evaluation methodology](docs/simulation-methodology.md)
- [Decision log](docs/decision-log.md)
- [Risks, assumptions and review gates](docs/risks-and-limitations.md)
- [Development roadmap](docs/development-roadmap.md)
- [Evidence pack](evidence/README.md)

## Repository layout

| Path | Purpose |
|---|---|
| apps/web | Minimal TypeScript simulation workspace |
| services/core | Python domain, simulator, routing and local API |
| datasets | Versioned fixtures, provenance and data dictionary |
| simulations | Seeded scenarios and parameter manifests |
| tests | Cross-module integration, safety and scenario contract tests |
| benchmarks | Paired experiment runner, manifests and measured results |
| docs | Requirements, methodology, architecture, ADRs, review |
| evidence | Actual lifecycle, model, capability, test, review and release records |
| .github/workflows | Phase 2A workflow; prior run on ae9fda2 succeeded |

See the Phase 2A setup section below. Git documentation checks are not application tests. Do not connect to emergency services, send alarms or control live signals. In an actual emergency use established local emergency channels.

## Contributing

Read AGENTS.md and PROJECT.md before changes. Keep changes small, review the diff, verify the behavior, log observed results, then make real commits. Never invent prior work, source authority or performance. Public sharing, contest eligibility, license and release details remain subject to owner review.

## Phase 2A setup and verification

Prerequisites: approved CPython 3.12 (verified Windows 3.12.10), Node.js LTS (verified 26.15.1), npm 11.21.3. Use a new terminal after installing runtimes. On Windows, use the official executable path if the existing terminal has stale PATH. Never bypass Windows Application Control. All commands start in the repository root unless indicated; never bind the services to a public interface.

Backend (PowerShell, from root):
```powershell
cd services/core
python -m venv .venv-312-approved
.\.venv-312-approved\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
.\.venv-312-approved\Scripts\python.exe -m pip check
.\.venv-312-approved\Scripts\python.exe -m unittest discover -s tests -v
.\.venv-312-approved\Scripts\python.exe -m uvicorn resqgrid.api:app --host 127.0.0.1 --port 8000
```
The lock was produced by `uv pip compile requirements.txt --python .venv-312-approved\Scripts\python.exe --generate-hashes -o requirements.lock` and installed successfully with `uv pip sync requirements.lock --python .venv-312-approved\Scripts\python.exe` on Windows; Linux lock compatibility is pending CI. Use `python3.12 -m venv .venv` and `.venv/bin/python` equivalents on Linux/macOS.

Frontend (separate terminal, from root):
```powershell
cd apps/web
npm ci --no-audit --no-fund
npm run typecheck
npm run build
npm run start
```
Open http://127.0.0.1:3000 and enter seed 42. Generate and ingest, replay duplicate, calculate eligible routes, enter a simulated review reason, confirm, inspect audit and reset. The 37-second ETA is a fictional hand-checkable cost, **not** measured Hyderabad response time. See [implementation record](docs/phase2a-implementation.md) and [test evidence](evidence/tests/phase2a-integration-checkpoint.txt).

Browser verification uses `scripts/verify-phase2a-browser.cjs` from the repository root with Playwright 1.62.1 and an approved browser. Existing Edge: set `$env:RESQGRID_BROWSER_CHANNEL='msedge'`. Keep both local servers running; `node scripts/verify-phase2a-browser.cjs`. A successful confirmation checkpoint writes `evidence/browser/phase2a-confirmed.png`. Browser automation in the restricted Codex process failed before navigation (Edge process pipe ended); embedded browser loopback timed out. The subsequent owner-executed Edge run passed all browser assertions; the saved [confirmation screenshot](evidence/browser/phase2a-confirmed.png) was independently inspected. The lock includes Playwright 1.62.1 as a development-only dependency. See the [verification record](evidence/browser/README.md) for reproduction, scope and limits.

GitHub: https://github.com/sksharma903231/ResQGrid (public; prior Actions run https://github.com/sksharma903231/ResQGrid/actions/runs/51980861947 succeeded for ae9fda2). Direct Git DNS still restricted in Codex. New commits must be pushed fast-forward only; no live demo deployment. No actual emergency or traffic infrastructure is used.

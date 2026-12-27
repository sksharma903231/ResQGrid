# ResQGrid — Every Second Matters

**SIMULATION ONLY.** Hyderabad-inspired emergency-response engineering experiment, not an operational service, safety-certified system, fire prediction, or traffic controller.

Status: Phase 2B implementation checkpoint. Phase 2A published and CI passed at af52924; Phase 2B 28/28 Python tests and frontend typecheck/build passed. Four synthetic incident families with evolving evidence and capability review; new browser run, publication and CI pending. No live integration, benchmark or release.

## Run the submission build locally

Clone the repository and use Python 3.12 and Node.js 26. First-time installation needs registry access. The running application uses loopback and requires no API keys.

In the backend terminal, from the checkout root on Linux (Windows PowerShell equivalents follow):

```sh
cd services/core
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements-h3.lock
RESQGRID_REQUIRE_H3=1 .venv/bin/python -m unittest discover -s tests
.venv/bin/python -m uvicorn resqgrid.api:app --host 127.0.0.1 --port 8000
```

```powershell
cd services/core
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements-h3.lock
$env:RESQGRID_REQUIRE_H3='1'
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m uvicorn resqgrid.api:app --host 127.0.0.1 --port 8000
```

In a second terminal from the root:

```sh
cd apps/web
npm ci
npm run build
npm run start
```

Open [the command centre](http://127.0.0.1:3000/command). Use **Incidents** to generate and inspect a simulated incident passport, **Dispatch** to compare joint allocation, and **Coverage** to review and confirm a route. Use the confirmed-route replay link to project the assigned vehicle into a fictional intersection. The **Traffic** workspace also offers a standalone paired scenario, play/step/reset controls and a JSON download.

See the [benchmark results and reproduction commands](benchmarks/README.md), [Codex Evidence Pack](evidence/README.md), [release checks](evidence/release/README.md), and [OpenStreetMap dataset provenance](datasets/hyderabad/README.md). Keep both services bound to loopback for the submission demonstration.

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

## Phase 2B incident intelligence

Use the existing locked environment; no new dependencies. Choose a scenario from the catalog (the Phase 2A fixture remains selectable), enter a seed, generate, then advance 10 simulated seconds at a time. The incident passport, observation journal, requirement decision and revision history update from admitted evidence only. At 60s the scenario stops. Calculate routes when evidence permits, review and confirm; subsequent evidence never silently changes an existing reservation. See [model and parameter dictionary](docs/phase2b-methodology.md), [sample passports](evidence/tests/phase2b-sample-passports.json), and [verification](evidence/tests/phase2b-results.txt).

Run the full Python suite from services/core (`.\.venv-312-approved\Scripts\python.exe -m unittest discover -s tests -v`), then from apps/web `npm run typecheck` and `npm run build`. For the actual browser regression and four-family test, close previous ResQGrid server windows if still running. From repository root in regular PowerShell with approved runtimes:

```powershell
$env:Path = 'C:\Program Files\nodejs;' + $env:Path
$env:RESQGRID_BROWSER_CHANNEL = 'msedge'
node scripts/verify-phase2b-local.cjs
```

This runner builds, starts both loopback services on 8001/3001 (configurable unused ports), runs both Playwright scripts, saves genuine PNGs under evidence/browser/phase2b, and stops only its own child servers. It does not change security settings. If using default ports separately, use root README setup; browser scripts default 3000 and Next backend default 8000. Override RESQGRID_BACKEND_PORT at build and start, RESQGRID_WEB_PORT for browser; both constrained to loopback. After alternate-port verification, run the normal frontend build without the override for default setup. CI has a new Chromium browser job and upload-artifact step; its result is not yet verified. No actual fire, temperature, smoke, real route, or official response policy is claimed.

## Phase 3A joint dispatch laboratory (SIMULATION ONLY)
The existing single-incident route remains at /. Open /joint from the page link. Start the seeded residential + warehouse world; advance 10s; compare A-D (same eligibility, no traffic priority). Review each incident's evidence, slot counts, candidate explanations and objective vector. Confirm a simulated bundle with a reason; explicit partial acknowledgement required if shortage/review-held demand. Advance to 40s after confirming at 10s to observe later specialist demand while prior reservations remain unchanged. Reset creates a new session. No real dispatch.

Reproduce using existing locked dependencies (no new packages):
- services/core: .venv-312-approved/Scripts/python.exe -m unittest discover -s tests -v (on POSIX use python from approved 3.12 environment)
- repo root: services/core/.venv-312-approved/Scripts/python.exe scripts/run-phase3a-experiments.py (optional output path; use new path to preserve committed measured artifact)
- apps/web: npm run typecheck; npm run build
- Actual local production verification from repo root, Windows PowerShell with installed Edge and approved Python env:
  ```powershell
  $env:Path = "C:\Program Files\nodejs;$env:Path"
  $env:RESQGRID_BROWSER_CHANNEL = "msedge"
  $env:RESQGRID_VERIFY_JOINT = "1"
  $env:RESQGRID_BROWSER_ARTIFACT_DIR = Join-Path (Get-Location) "evidence/browser/phase3a"
  node scripts/verify-phase2b-local.cjs
  ```
  Runner rebuilds, starts same-origin Next/FastAPI loopback (default 3001/8001; override unused port vars if required), executes three Playwright workflows. Do not overwrite phase2b evidence. For HTTP-only actual production proxy smoke (not browser), set RESQGRID_VERIFY_HTTP_ONLY=1 before runner; remove it for browser. CI uses headless Chromium. All phase outputs are synthetic; summed ETA is not realized travel. See docs/phase3a-methodology.md and evidence/tests/phase3a-experiments.json.

## Phase 3B planning checkpoint (not implemented)
See [proposed Phase 3B engineering plan](docs/phase3b-engineering-plan.md), [Hyderabad dataset preparation](docs/phase3c-data-ingestion-plan.md), and [Phase 3A browser closure](evidence/browser/phase3a/README.md). No application code, packages or new measured results yet; existing setup unchanged. Owner review required before implementing coverage, resource lifecycle, local map or experiments.

## Phase 3B stage-one core (2026-12-27 IST)
Approved amendments in docs/phase3b-engineering-plan.md. Implemented pure coverage matrix and Dcov, exact event-time session, independent oracle and preliminary experiments. New API/map not exposed. Run from services/core:
```powershell
.\.venv-312-approved\Scripts\python.exe -m pip install --only-binary=:all: --no-deps --require-hashes -r requirements-h3.lock
.\.venv-312-approved\Scripts\python.exe -m unittest discover -s tests -v
```
H3 pin 4.4.2 reviewed CPython 3.12 Windows x86-64/Linux glibc x86-64 wheel hashes. If registry unavailable, local core remains functional; H3 test explicitly skipped, H3 mode refuses missing binding. No fake H3 cell IDs. CI core now installs pinned H3, not yet run remotely. From root run `services/core/.venv-312-approved/Scripts/python.exe scripts/run-phase3b-core-experiments.py <new-output-path>` (keep historical measured JSON). All outcomes synthetic; later-arrival improvement and adverse outcomes both documented. No Phase 3C ingestion.

## Phase 3B stage two - coverage dispatcher integration
Open /coverage from either existing laboratory. The map is a local schematic, not a real map or GPS feed. Start with synthetic threshold 30 s, ETA budget 10 s, and modeled service 10 s (configurable before start). Step to t=1 and compare D/Dcov; select a proposal, inspect cells/vehicles/routes via click or keyboard, enter a fictional review reason, confirm the bundle, advance to t=26 (Dcov default), explicitly complete/release U2 and move it toward S2. Later incident evidence arrives from the fixture at t=30-31; return arrival is t=42 if moved at t=26. Play advances one simulated second per API request; pause stops requests, not event timing. Reset replays the same config in a new ID. Recorded paired experiments include adverse and equal cases.

Verification with pinned Python 3.12 and H3 4.4.2:
```powershell
cd services/core
$env:RESQGRID_REQUIRE_H3 = "1"
.\.venv-312-approved\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:RESQGRID_REQUIRE_H3
cd ../../apps/web
npm run typecheck
npm run build
cd ../..
```
Local AUTO picks actual H3 only if the pinned binding loads and all spatial operations succeed; otherwise explicit LOCAL_CELL only for unavailable native import/version. H3 operations never silently substitute fake indices. A stricter H3 request fails closed. CI requires actual H3 for both backend and full production HTTP/browser workflow. No OS policy changes. To run four production workflows from an authorized regular PowerShell terminal (existing Edge, pinned dependencies, unused loopback ports):
```powershell
$env:Path = "C:\Program Files\nodejs;$env:Path"
$env:RESQGRID_BROWSER_CHANNEL = "msedge"
$env:RESQGRID_VERIFY_JOINT = "1"
$env:RESQGRID_VERIFY_COVERAGE = "1"
$env:RESQGRID_BROWSER_ARTIFACT_DIR = Join-Path (Get-Location) "evidence/browser/phase3b"
node scripts/verify-phase2b-local.cjs
```
For HTTP-only verification, additionally set RESQGRID_VERIFY_HTTP_ONLY=1; remove it for browser tests. Use RESQGRID_BACKEND_PORT and RESQGRID_WEB_PORT for unused ports if needed. Default normal build after alternate ports. CI uses Chromium with pinned H3 and uploads screenshots only when the job succeeds. See [integration evidence](evidence/tests/phase3b-integration-verification.md). Stage-two implementation is local and verified at HTTP level; browser and remote CI remain review-gate evidence until observed passing.

## Independent Phase 3B review

See the [findings, verification matrix and remaining gate](evidence/phase3b-independent-review.md). From the root, run `python scripts/verify-phase3b-replay.py` using the locked Python 3.12 environment. This recomputes development results into a temporary file and compares all recorded cases, trajectories, oracle and feasibility results excluding timing keys. GitHub run 6 passed the native H3 check and three browser flows, then failed the coverage locator. The corrected browser workflow and archive still need verification.

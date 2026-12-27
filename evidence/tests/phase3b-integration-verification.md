# Phase 3B stage-two integration verification (2026-12-27 IST)

Prior published commit 696c9c1bcbfd1fb0f276d538e98076d84a0e29f2 independently observed at https://github.com/sksharma903231/ResQGrid/actions/runs/52067229747 (run 5): Failure, duration 0s, no jobs visible and sign-in required for logs. The plain YAML scalar containing --only-binary=:all: followed by space was a likely parse error, not a confirmed remote annotation. Changed to folded scalar; both core/browser jobs install the reviewed hash-pinned wheel and strict H3 must pass. Remote new run pending.

## Actual local results
| Command/check | Observation |
|---|---|
| Owner-reported previous 55 tests | 54 pass; native H3 ImportError, Application Control policy |
| Fresh import probe via approved CPython | Initially ENVIRONMENT_BLOCKED (to_multipoly DLL); subsequent actual runtime AVAILABLE, 4.4.2 |
| python -m unittest discover -s tests -v | Initial stage-two run 58/58 PASS, 3.867s |
| RESQGRID_REQUIRE_H3=1 python -m unittest discover -s tests -v | Final 59/59 PASS in 3.181s; actual H3 validity/resolution/roundtrip/boundary + mocked unavailable fallback, API concurrent conflict and replay, old tests and 64-seed independent coverage oracle |
| python -m pip check; python -m compileall -q resqgrid tests | No broken requirements; compileall success |
| npm run typecheck | First failed missing Link import on root; fixed; subsequent passes |
| npm run build | Next 16.5.3 production build successful, /coverage route present; final default build compiled 344ms, TypeScript 2.5s (build observation, not response benchmark) |
| node --check scripts/verify-phase3b-browser.cjs; node --check scripts/verify-phase3b-http.cjs; node --check scripts/verify-phase2b-local.cjs | PASS syntax |
| node scripts/verify-phase2b-local.cjs with RESQGRID_VERIFY_COVERAGE=1, RESQGRID_VERIFY_HTTP_ONLY=1, ports 8005/3005 | Actual production HTTP PASS for joint and coverage; new comparison D12/Dcov15, covered weights 2/5 and 5/5, one concurrent confirmation 200 and one 409, release, return, later incident, reset and experiments; index=H3 native=AVAILABLE |
| Same local runner with browser channel msedge, joint+coverage flags, ports 8004/3004 | Production servers ready; first existing browser failed before navigation, named pipe ended; later browser scripts not executed, no PNG. Bundled Chromium absent. |
| git ls-remote --heads origin | DNS failure: could not resolve host github.com |
 
Python 3.12.10, H3 4.4.2; generated native cell IDs and six-vertex boundaries in phase3b-h3-runtime.json. Native import success is not guaranteed in separate Windows processes; no security changes made. Strict CI checks must actually run. Captured test/HTTP/browser outputs are adjacent; local file paths, expired synthetic session IDs, and long browser command lines redacted when present. No new measured performance benchmark, real infrastructure or new geographic dataset.

## Reproduction and remaining gate
Use README commands (regular allowed PowerShell if restricted process cannot open Edge). For Linux CI verify actual strict core job, four production browser workflows and artifact archive. New browser assertions compare D/Dcov backend values, inspect cell/vehicle, exercise reservation/movement/explicit completion/return/later evidence/reset/play-pause. Screenshots only written after corresponding assertions; upload only if full CI job success. No stage-two browser screenshots exist in this checkout. Do not treat HTTP smoke as visual evidence.

See stage-one JSON for 34 snapshots and five paired trajectories; displayed read-only without changing live state. Immediate cost 12->15s and remaining weight 2->5 on default; later summed ETA 51->34 with both fulfilled in one pair, 2->28 adverse in another, equal 27->27 under zero budget. These are synthetic controlled experiments, not official performance.

Follow-up: added explicit current/before vs selected after overlay, algorithm version display, browser assertions for R profile n=1 before and n=0 after D. Re-ran node syntax check, TypeScript and default production build PASS (compiled 398ms; TypeScript 3.3s). Initial implementation commit 3c86b34 recorded. Normal git push origin main failed with DNS could not resolve host github.com; no history rewrite and no remote success claim.

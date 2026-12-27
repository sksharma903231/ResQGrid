# Phase 3B independent engineering review

27 December 2026 IST. Synthetic simulation only. Reviewed published c3709ed5efc4ae19343d8afb29066d6ec6efdfe0. Corrections tested locally at e1d0f58b4e7531a1e0e82641586002607cfd0d96. The repository's existing scripts and independent reference were examined separately from prior summaries.

## Decision and provenance

[Actions 52069127220](https://github.com/sksharma903231/ResQGrid/actions/runs/52069127220) on main failed in 1m43s. Direct review of the Linux [core job](https://github.com/sksharma903231/ResQGrid/actions/runs/52069127220/job/160999641510) showed test_actual_h3_index_boundary_roundtrip ... ok and test_explicit_blocked_runtime_fallback ... ok. Core 16s, web 22s passed. [Browser job](https://github.com/sksharma903231/ResQGrid/actions/runs/52069127220/job/160999641733) failed after 1m34s. Both live proxy tests passed with H3 AVAILABLE in coverage. Log PASS lines confirmed Phase 2A, Phase 2B and Phase 3A browser workflows. Coverage timed out waiting for the later heading at verify-phase3b-browser.cjs:81. The run had no artifact. The seven files under browser/phase3a match the previous SHA256 manifest and belong to earlier work. They cannot attest to this integration.

The corrected workflow requires all ten named PNGs, a commit/run/attempt file and SHA256SUMS on success. Partial files from failed jobs have a separate diagnostic name. To close, verify the published correction or its descendant, native H3, all jobs and all four production workflows, inspect the downloaded archive and the three coverage screenshots, verify SHA256SUMS and record the run and digest. Never use a historical successful archive to close the current revision.

## Findings by severity

No critical issue observed within the bounded synthetic workflow. The following issues were reproduced or found through inspection.

| Severity | Evidence and consequence | Resolution or residual risk |
|---|---|---|
| High | D/U1 and Dcov/U2 had identical assignment IDs at t=26, revision 9. Sending A's completion body to B's URL returned 200 and released B's U2. The URL had to be known. | Regression failed 200 vs 409 before repair. All HTTP assignment and event references are scoped at the adapter. Now 409 with unchanged snapshot. Correct retry remains idempotent. Pure engine identities stay deterministic. This is isolation against mixed references, not authentication. |
| High | Run 6 rejected a malformed heading locator. Legacy byte B7 in two Node regexes decoded as replacement characters, while the page contained a double-encoded separator. The later event assertion had the same defect. | Repaired both UTF-8 sources, used explicit Unicode escapes, added encoding regression and numerical checks for vehicle and later incident projection. Needs full CI browser rerun. |
| Medium | At t=22 a pending base can become review-held. Zero solver unmet then excludes a known requirement. At t=121 readiness can expire despite AVAILABLE state. Allocated diagnostics could still read Reachable. | Show held slots and reviews separately, label ETA sums for served slots, flag stale readiness and disable stale moves. Preserve original eligibility and expose residual reachability explicitly. |
| Medium | An unrelated later alarm incremented initial evidence revision while actual evidence expiry did not. | Record projection changes at the first integer second outside each TTL. Suppress unrelated unchanged history entries for coverage only. Jumps and steps agree through t=122. No reservation silently cleared. |
| Medium | A limited baseline could be described as a coverage search selection even when zero search nodes ran. | Mark retained incumbent. The cap test checks the explanation and status. |
| Medium, open | Single-process global lock serializes sessions. Registry caps at 16 with no expiry. Replays cache snapshots and copy prior command history. Concurrent stale tabs can require reload. | Keep loopback only. Before expansion add bounded cleanup, targeted cache profiling and explicit state refresh. Do not claim multi-worker isolation. |
| Medium, open | One fixed live coverage scenario, D/Dcov only. Status/reopen exist in the domain but lack interactive HTTP controls. Overlapping roads, co-located vehicle markers and raw JSON make evaluation harder. | The broader plan's same-session A-D, scenario selection, status/reopen UI and accessible object list remain gaps. Existing A-D laboratory is separate. Extract typed components and improve inspection before scaling the graph. |
| Low, open | Starlette TestClient deprecation, GitHub Node 20 action warnings, moving runner/runtime major versions and occasional Windows H3 blocking. | Preserve reviewed locks and strict CI. Upgrade dependencies and action revisions under their own tested change. |

## Mathematical and simulation assessment

- For each cell and mutually exclusive profile, count distinct fresh, idle, ready units meeting all tags with directed shortest-path cost plus turnout at most the threshold. Occupied units and no-path pairs cannot contribute. Each weight enters covered demand once if count is positive and backup once if count is at least two. Unweighted any/all use distinct cells. Zero weight gives null weighted fractions. Geographic counts do not measure area. A single vehicle can cover two hypothetical cells while idle but cannot simultaneously serve two slots. This is a residual availability proxy with no probability calibration.
- D minimizes high unmet, total unmet, incidents with unmet, summed ETA, specialist on non-specialist work, then canonical IDs. Dcov retains every served slot and the first three objectives. Added aggregate ETA is bounded by B, high-slot increase by zero, other slot increase by min(B,10 s), and each incident's sum of positive increases by B. A faster slot cannot compensate another within that last cap. Dcov minimizes weighted gap, then ETA, specialist use and IDs. The result can lose backup or delay the next incident. Canonical IDs can systematically favor one tied unit.
- Pruning is safe for the checked model because shortages, accrued nonnegative ETA and residual gap cannot decrease as a partial assignment grows. Distinct served slots and candidate constraints remain hard. At 100000 nodes the dense case returned FEASIBLE_LIMIT for D and REFERENCE_LIMIT for Dcov with zero further search. FEASIBLE_LIMIT on a capped coverage pass retains a feasible incumbent. Hard full-service failure was INFEASIBLE only after exhaustion, UNKNOWN_LIMIT under inconclusive cutoff. No optimality or city-scale claim under a cap.
- The independent implementation uses Floyd-Warshall, Cartesian assignments and a separate scoring function. It shares domain inputs and policy semantics, so it cannot validate those assumptions. Reversed unit, edge, profile and demand order matched on 256 extra development seeds 41001..41256, including checks of one-node cutoffs. The original 64 cases remain separate. Holdout 32001..32032 was untouched.
- Dispatch receives projected evidence and fleet. Future schedules exist inside the simulator. Code inspection and same-prefix tests found no influence on pre-delivery plans. The separate historical experiments endpoint discloses fixture outcomes to evaluators. Human participants can anticipate later events, so these runs are unsuitable as blinded studies. Browser cadence requests advances but never integrates movement. Reservations persist through staleness, service eligibility, and censored horizon. Release requires a separate command.

## Reproduction and measured results

Using the existing locked Windows CPython 3.12.10 environment, Node 26.15.1, npm 11.21.3 and Next 16.5.3. No dependency changes.

- services/core with RESQGRID_REQUIRE_H3=1, python -m unittest discover -s tests -v exited 0, 67 tests passed in 2.233 s including native H3. See [redacted output](tests/phase3b-review-unittest.txt). python -m pip check and python -m compileall -q resqgrid tests passed. Two new API cases first exposed a 200 and a missing held_slots field.
- Root node --check scripts/verify-phase3b-browser.cjs, npm --prefix apps/web run typecheck and npm --prefix apps/web run build exited 0. With RESQGRID_VERIFY_COVERAGE=1, RESQGRID_REQUIRE_H3=1, RESQGRID_VERIFY_HTTP_ONLY=1 and loopback ports 8012/3012 the shared node scripts/verify-phase2b-local.cjs runner built and passed joint and coverage production HTTP checks. Separate sandbox processes could not connect across loopback. Playwright Edge failed before navigation (TransactNamedPipe 0x6D) on regression and direct coverage launches. In-app loopback timed out. No local browser pass.
- Root python scripts/verify-phase3b-replay.py exited 0. [Replay manifest](tests/phase3b-review-replay.json) compares all 34 snapshots, 64 oracle results, five paired trajectories and both feasibility outcomes with the earlier machine-readable results, excluding only timing keys in those sections. Reviewed same input hashes, raw manifests, exogenous streams, actual arrival records, decision barriers, assignments and completion accounting. File provenance and times differ by design.

| Synthetic pair | Later D / Dcov summed ETA in s | Later unmet D / Dcov | Interpretation |
|---|---|---|---|
| Late specialist | 27 / 10 | 1 / 1 | Served slot changes from base to support, so this is not a like-for-like speed gain |
| Later arrival improvement | 51 / 34 | 0 / 0 | Both serve the same two slots |
| Unfavorable late base | 2 / 28 | 0 / 0 | Preserving coverage costs 26 seconds on the next base request |
| Zero budget | 27 / 27 | 1 / 1 | Equal allocation and shortfall |
| Release and return | 27 / 10 | 1 / 1 | Different served slots again |

In four pairs the initial cost rises from 12 to 15 seconds while covered weight rises from 2 to 5 of 5. Zero budget keeps both at 12 and 2. Weights and thresholds are fictional. None of these results measures Hyderabad emergency performance.

## Hackathon evidence review

Rubric weights below are owner-supplied maxima. No estimated scores.

| Criterion | Evidence a judge can inspect | Gap to address |
|---|---|---|
| Lifecycle coverage and depth (30) | Research registry, requirements matrix, ADRs, defect reproduction, corrective commits, replay | Provide one tested release tag with setup, result manifest and final gate status. Several historical sections still describe planned work. |
| Codex capabilities and fit (25) | Git history, actual Actions diagnosis, native probes, tests, HTTP and independent comparisons | Separate owner-run publication, agent-run verification and CI artifacts. Keep provenance with each screenshot. |
| Model and effort discipline (20) | Stage rationale, explicit unknowns, model log | Previous effort labels often requested or unknown. Capture visible selection at future stage starts. Avoid retrospective guesses. |
| Working result and craft (15) | Bounded optimizer, deterministic lifecycle, replayable app and CI | Confirm the corrected fourth browser flow, simplify map inspection and document session limitations. |
| Problem and originality (10) | Local evidence and competitor matrix, transparent adverse case | No verified operational superiority, local calibration or new algorithm claim. The reproducible integrated experiment is the credible contribution. |

Phase 3C recommendation after review and separate approval: one rights-checked, small offline road extract, verified public station provenance, clearly synthetic fleet and travel-time assumptions, independent route samples and preserved synthetic regressions. No ingestion, traffic control or live service work in this review.

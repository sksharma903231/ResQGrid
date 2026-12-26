# CI

Phase 2A checks run Python tests and API import plus frontend typecheck/build. Prior public Actions run 51980861947 succeeded for ae9fda2; lock-based revision not yet pushed or run. Browser workflow is a separate local gate.

Phase 2A commit af52924 Actions run 51983699551 verified successful. Workflow now adds a loopback Chromium browser job for Phase 2A/2B; new CI run not yet verified. Existing core/frontend jobs continue locked dependency setup. Uploads browser screenshots only if both actual scripts pass.

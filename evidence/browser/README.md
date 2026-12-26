# Phase 2A browser verification

Date: 2026-12-26 IST. Owner executed the actual scripted browser assertions in regular Windows PowerShell after restricted Codex browser launch failed. Codex inspected the supplied terminal screenshots and the actual, original screenshot file in the repository. No external services used.

## Reproduction

With the approved Python and Node dependencies installed from locks (root README), start FastAPI on 127.0.0.1:8000 and build/start Next.js on 127.0.0.1:3000 in separate terminals. From the repository root in regular PowerShell:

```powershell
$env:RESQGRID_BROWSER_CHANNEL = 'msedge'
node scripts/verify-phase2a-browser.cjs
```

Playwright 1.62.1 (development-only, Apache-2.0) and installed Microsoft Edge. The owner's terminal output was:

```text
PASS: browser workflow, evidence projection, duplicate alarm, recommendation, reservation, deterministic reset
```

The output also showed the generated screenshot path. Owner terminal images showed the successful production build and actual backend HTTP responses for ingest, recommend, confirmation, reset and replay. They are not included because they display transient session identifiers and local machine information. Exit code not separately captured in the owner terminal; script prints PASS only after all assertions, including reset, finish without error.

## Genuine application screenshot

![Verified simulated reservation](phase2a-confirmed.png)

- Source: Playwright full-page screenshot captured after confirmed reservation, before reset. No modifications or synthetic rendering of evidence.
- File bytes: 188442. SHA256: `D9EA2B2E53FB8039437AA12FBC9D8C8961BF959FFDBEDDEB8F9FE9EE49140F08`.
- Seed 42; six observations; revision 7 after atomic reservation; seven audit entries, final entry SIMULATED_RESERVATION.
- SIM-02 selected, 37 fictional seconds (32 travel + 5 turnout). SIM-01 55 fictional seconds; SIM-03 unavailable; SIM-04 lacks required fictional capability. The recommendation table is the earlier decision snapshot; the registry and confirmation sections show the new reservation state.
- Test asserts duplicate does not change revision 6, projection contains inferred/unknown without hidden ground-truth labels, eligible selection and exclusions, confirmation, audit, reset to revision 6 with no reservation, and no page errors. Domain/HTTP suite separately checks contradictory input, hidden truth isolation, no feasible resources, and competing reservations.

## Limits

This is one fixture and one browser, not a cross-browser/mobile/accessibility suite, production security test, scientific validation or real Hyderabad emergency-response benchmark. Codex independently reran 19 Python tests, dependency check and TypeScript, but did not claim a successful restricted browser run. New GitHub Actions and publication of this increment remain pending.

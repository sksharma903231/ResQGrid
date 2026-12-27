# Loopback release verification

Use the pinned dependencies and production launch instructions in the [README](../../README.md). The [GitHub Actions workflow](https://github.com/sksharma903231/ResQGrid/actions/workflows/phase2a.yml) checks each published commit from a fresh checkout on Linux. It installs hash-locked Python dependencies and the npm lock, builds Next.js, and exercises the two production servers over loopback. A successful run archives hashed screenshots and the command and traffic walkthrough.

The release candidate was also checked on Windows with 78 core tests under native H3, a production web build, dependency consistency checks, npm advisory audit and both existing oracle runners. The replay browser check rejects external requests and verifies keyboard scrubbing, clearance, reset, JSON download and narrow-screen layout. The coverage HTTP workflow checks simultaneous confirmation, cross-session lookup and repeatable state. The confirmed-route traffic endpoint is read-only, requires a current session ID and derives its only extra arrival from a confirmed route. Both servers bind to loopback and the backend restricts Host values. An isolated pip-audit run against both Python lockfiles reported no known vulnerabilities. These are scoped application and advisory checks.

The runnable release is the public repository checkout with locked dependencies. Its traffic timings and results are synthetic. There is no public live service. The CI recording is an automated product walkthrough. A narrated contest presentation and external contest submission require the confirmed event terms.

The initial integrated submission candidate at `c136fc4` passed all three jobs in [GitHub Actions run 52098515567](https://github.com/sksharma903231/ResQGrid/actions/runs/52098515567). The workflow page lists subsequent runs by commit.

To record a slower walkthrough from the same running production build, run `node scripts/verify-command-browser.cjs` after installing the locked Playwright Chromium. Set `RESQGRID_DEMO_HOLD_MS=26000` to hold each demonstration checkpoint long enough for a presentation. The browser verify script uses live simulated workflows and saves a WebM alongside its screenshots.

## Unified command-centre preview

The default page drives the existing scenario evidence, coverage optimizer, dispatch lifecycle, directed OSM routing, and traffic kernel with one virtual clock. The preview sends a bounded scenario, time and at most two simulated confirmations to `/api/simulator`. The function reconstructs and validates the run on each request so cold starts and separate instances preserve deterministic behavior without shared mutable state. Reset starts a new browser replay. The preview hosts the unified workflow. The original labs remain runnable on loopback.

Run `node scripts/verify-unified-browser.cjs` with the locked Playwright Chromium and both local services running to capture the single-page walkthrough and desktop/mobile screenshots. The hosted build exports the Next.js UI and runs the same Python replay via the project-root Vercel function.

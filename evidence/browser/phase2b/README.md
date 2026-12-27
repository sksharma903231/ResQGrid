# Phase 2B browser verification evidence

Owner reported successful execution of both production browser workflows at commit e80ea4444f61b86eddce73d032e9e3dcc85172b3. Files inspected by Codex on 2026-12-27 IST: actual PNGs (not generated mockups), matching the fixture, timestamps and workflow assertions. Phase2A confirmed SIM-02; residential t10 selected SIM-04, t40 HIGH and reserved SIM-02; warehouse t50 STALE and REVIEW_REQUIRED. PNGs alone do not establish every test assertion. Independently, signed-out public GitHub Actions run [52052150897](https://github.com/sksharma903231/ResQGrid/actions/runs/52052150897) for e80ea44 reports Success, 57s; core 13s, web 18s, browser 49s; artifact verified-browser-screenshots exists 3.56 MB, digest sha256:bfe19765816511ec4ba7a5f6dbe8c14d6bb36d8de4a0eabc630cb08e4050d8ed. GitHub logs require sign-in; artifact is not asserted identical to owner PNGs. Three Node 20 action deprecation warnings observed.

| File | Bytes | Dimensions | SHA256 |
|---|---:|---|---|
| phase2a-confirmed.png | 193842 | 1440x3028 | D49F540C2757DC9B01764FE4FCA2828EE8136F6CFA9CC0633DAAA7F57F6D1F2D |
| residential-confirmed.png | 653496 | 1440x8343 | A79CB86A0A086603797BE843B24E30AAB0BB06A653DC4E1CD4264707CDF41D9E |
| residential-initial.png | 482061 | 1440x6419 | ACED242B216666DB246CE41B6F827419B4C07E58F89443B7639A331A5BFD841D |
| warehouse-stale.png | 618407 | 1440x7973 | 059BC5AB00425AEF83469924E768E1FEDFF4455D2CCDA23048351696147DEFD2 |

Reproduction from repo root after locked dependency setup: set RESQGRID_BROWSER_CHANNEL=msedge on Windows if using installed Edge; node scripts/verify-phase2b-local.cjs (builds, launches isolated loopback servers, executes both Playwright scripts; writes this directory). Use a clean checkout for reproduction rather than overwriting historical evidence. Actual owner execution details beyond reported success and observed output files unknown. All results synthetic.

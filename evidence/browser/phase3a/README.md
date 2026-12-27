# Phase 3A production browser evidence

Verified 2026-12-27 IST, after owner reported all three production workflows passed and publication at 7758c942cab494b0cfb433f6119f3f2317f0e288. Local PNGs were supplied through the existing workspace, not generated or modified in this review. All seven were visually inspected, hashed using PowerShell Get-FileHash -Algorithm SHA256, and matched against the fixture and committed browser script checkpoints. The exact local execution command, process environment and terminal output are not independently captured here. The PNGs corroborate the reported result, but do not alone prove every browser assertion.

Independently verified signed-out public [Actions run 52060890623](https://github.com/sksharma903231/ResQGrid/actions/runs/52060890623), commit 7758c94, main: **Success**, total duration 1m 3s; core 14s, web 20s, browser 56s. Committed workflow installs pinned dependencies, runs core unittest suite and production type/build, then HTTP smoke and three Playwright workflows; screenshot archive is uploaded only on success. Public run lists verified-browser-screenshots (4.69 MB, archive SHA256 d6944a4b4c04876cf4f6743f717d38a8bcd2bd4cd81dad8b13f670d031e0787b). Individual CI files not downloaded/compared; archive digest is not a checksum of the local PNGs. Three Node 20 action deprecation warnings observed; maintenance debt, not failures.

| File | Bytes | SHA256 | Observed visible checkpoint |
|---|---:|---|---|
| joint-confirmed.png | 177839 | 5F6F7C7742042EBE5F9EF3936E869A281A58CCD868D1ADAEDFF1090FE283CC89 | t10 revision 45: residential base J-01 and warehouse base J-03 reserved, sum ETA 28s |
| joint-shortage-after-evidence.png | 208010 | 32931ADC80E080F2C1E038AD7B65E442499D18EF42963459E22FB2C54C93DE26 | t40 revision 72: support shortage, one high unmet, previous two reserved; no confirmable new bundle |
| joint-three-slot-bundle.png | 230255 | 05411A65A4A517635533C83CC9D4F8771F46BBBF9D03FA2D581FBD3171E9B6B4 | separate reset path t40: J-02 base, J-01 support, J-03 warehouse base; 45s summed ETA |
| phase2a-confirmed.png | 195966 | 9629D1E5D7F503633D704686B96C082177032349BB3FE71BC2F3C4E4F137941B | seed 42, SIM-02 reserved, ETA 37s, audit |
| residential-initial.png | 484194 | 166D143FF5BF9E62811E7EC6DEB9B7383EBA8DB246D14750F11A8AF618294FDD | t10 LOW, base only, SIM-04 recommended |
| residential-confirmed.png | 655736 | 899D2BED265A937E6369B8D04660195EFF48A9BAA1920660E460F745A24C4C67 | t40 HIGH, base + support, SIM-02 reserved |
| warehouse-stale.png | 620493 | F49462DFA5522A20DB3B86B2866D65491E2E4D1902CE394ECB01589408BC1211 | t50 STALE, unknown, REVIEW_REQUIRED |

Reproduce from a clean checkout of 7758c94 with README locked Python/Node setup. Windows PowerShell (approved installed Edge):
```powershell
$env:Path = "C:\Program Files\nodejs;$env:Path"
$env:RESQGRID_BROWSER_CHANNEL = "msedge"
$env:RESQGRID_VERIFY_JOINT = "1"
Remove-Item Env:RESQGRID_VERIFY_HTTP_ONLY -ErrorAction SilentlyContinue
$env:RESQGRID_BROWSER_ARTIFACT_DIR = Join-Path (Get-Location) "test-results/phase3a-replay"
node scripts/verify-phase2b-local.cjs
```
Runner starts/stops its own loopback servers; use unused ports if necessary. Do not overwrite these historical artifacts. CI reproduction: see .github/workflows/phase2a.yml (workflow at published commit). Browser screenshots are synthetic only, not a real emergency or measured response. Exact byte equality across browser installations is not expected. No new local browser execution claimed at this gate; independently verified published CI and supplied artifact contents.

Git: local main and cached origin/main matched 7758c942 prior to closure; configured origin is https://github.com/sksharma903231/ResQGrid.git. Direct git ls-remote failed DNS in restricted environment; public GitHub browser showed successful run for that commit.

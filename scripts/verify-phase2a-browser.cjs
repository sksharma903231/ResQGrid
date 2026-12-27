// Run against the actual local Next production server and FastAPI backend.
// Requires Playwright and its approved Chromium installation. No network beyond loopback.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { createRequire } = require("node:module");
const webRequire = createRequire(path.join(__dirname, "..", "apps", "web", "package.json"));
const { chromium } = webRequire("playwright");

async function main() {
  const channel = process.env.RESQGRID_BROWSER_CHANNEL;
  const browser = await chromium.launch({ headless: true, ...(channel ? { channel } : {}) });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const port = Number(process.env.RESQGRID_WEB_PORT || 3000);
    assert.ok(Number.isInteger(port) && port >= 1024 && port <= 65535);
    const response = await page.goto(`http://127.0.0.1:${port}/incident`, { waitUntil: "networkidle" });
    assert.equal(response.status(), 200);
    await page.getByText("SIMULATION ONLY", { exact: true }).waitFor();
    await page.getByRole("spinbutton", { name: "Seed" }).fill("42");
    await page.getByRole("button", { name: "Generate and ingest" }).click();
    await page.getByRole("status").filter({ hasText: "Synthetic replay completed." }).waitFor();
    const passport = page.locator("section").filter({ has: page.getByRole("heading", { name: "2. Incident passport" }) });
    assert.match(await passport.innerText(), /Revision 6/);
    assert.match(await passport.innerText(), /INFERRED/);
    assert.match(await passport.innerText(), /UNKNOWN/);
    assert.doesNotMatch(await passport.innerText(), /hidden_truth|engine-only/);
    await page.getByRole("button", { name: "Replay duplicate alarm" }).click();
    await page.getByRole("status").filter({ hasText: "revision unchanged" }).waitFor();
    assert.match(await passport.innerText(), /Revision 6/);
    await page.getByRole("button", { name: "Calculate eligible routes" }).click();
    await page.getByText("SIM-02", { exact: true }).last().waitFor();
    const recommendation = page.locator("section").filter({ has: page.getByRole("heading", { name: "3. Resource recommendation" }) });
    await recommendation.getByText("Minimum eligible simulated ETA", { exact: false }).waitFor();
    assert.match(await recommendation.innerText(), /37s/);
    assert.match(await recommendation.innerText(), /Unit unavailable/);
    assert.match(await recommendation.innerText(), /Missing required fictional capability/);
    await page.getByRole("textbox", { name: "Review reason" }).fill("Synthetic browser verification");
    await page.getByRole("button", { name: "Confirm simulation reservation" }).click();
    await page.getByText("Reserved SIM-02", { exact: false }).waitFor();
    await page.getByText("SIMULATED_RESERVATION", { exact: false }).waitFor();
    assert.match(await passport.innerText(), /Revision 7/);
    const screenshot = path.join(process.env.RESQGRID_BROWSER_ARTIFACT_DIR || path.join(__dirname, "..", "evidence", "browser"), "phase2a-confirmed.png");
    fs.mkdirSync(path.dirname(screenshot), { recursive: true });
    await page.screenshot({path: screenshot, fullPage: true});
    await page.getByRole("button", { name: "Reset and replay" }).click();
    await page.getByRole("status").filter({ hasText: "Synthetic replay completed." }).waitFor();
    assert.match(await passport.innerText(), /Revision 6/);
    assert.equal(await page.getByText("Reserved SIM-02", { exact: false }).count(), 0);
    assert.equal(await page.getByText("SIMULATED_RESERVATION", { exact: false }).count(), 0);
    assert.deepEqual(errors, []);
    console.log("PASS: browser workflow, evidence projection, duplicate alarm, recommendation, reservation, deterministic reset");
    console.log("Screenshot:", screenshot);
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createRequire} = require("node:module");
const {chromium} = createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main() {
  const origin = "http://127.0.0.1:" + (process.env.RESQGRID_WEB_PORT || 3000);
  const out = process.env.RESQGRID_BROWSER_ARTIFACT_DIR || path.join(__dirname, "..", "evidence", "browser");
  fs.mkdirSync(out, {recursive: true});
  const browser = await chromium.launch({headless: true});
  try {
    const context = await browser.newContext({
      viewport: {width: 1365, height: 930},
      recordVideo: {dir: path.join(out, "walkthrough")},
    });
    const external = [];
    await context.route("**/*", route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url());
      return route.abort();
    });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(origin + "/command");
    await page.getByRole("heading", {name: "Command centre"}).waitFor();
    await page.screenshot({path: path.join(out, "command-centre.png"), fullPage: true});
    await page.getByRole("link", {name: /Intersection replay/}).click();
    await page.getByRole("heading", {name: "Full-run comparison"}).waitFor();
    const first = await page.request.get(origin + "/api/traffic/replay");
    assert.ok(first.ok());
    const data = await first.json();
    assert.deepEqual(data, await (await page.request.get(origin + "/api/traffic/replay")).json());
    assert.equal(data.priority.metrics.emergency.total_observed_wait_s, 13);
    assert.equal(data.priority.metrics.civilian.total_observed_wait_s, 158);
    const slider = page.getByRole("slider", {name: "Time (s)"});
    await slider.focus();
    await slider.press("Home");
    for (let tick = 0; tick < 6; tick++) await slider.press("ArrowRight");
    await page.locator(".signal-phase").getByText("Emergency priority", {exact: true}).waitFor();
    assert.equal(await page.getByLabel("Simulation time").textContent(), "6 / 35 s");
    assert.equal(await page.getByText("E1", {exact: true}).count(), 2);
    await page.screenshot({path: path.join(out, "intersection-priority.png"), fullPage: true});
    await page.getByRole("button", {name: "Step", exact: true}).click();
    await page.getByText("All-red clearance", {exact: true}).waitFor();
    await page.getByRole("button", {name: "Reset", exact: true}).click();
    assert.equal(await page.getByLabel("Simulation time").textContent(), "0 / 35 s");
    const downloaded = page.waitForEvent("download");
    await page.getByRole("link", {name: "Download replay JSON"}).click();
    assert.equal((await downloaded).suggestedFilename(), "resqgrid-traffic-replay.json");
    await page.setViewportSize({width: 390, height: 844});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({path: path.join(out, "intersection-mobile.png"), fullPage: true});
    assert.deepEqual(external, []);
    assert.deepEqual(errors, []);
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(out, "command-traffic-walkthrough.webm"));
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

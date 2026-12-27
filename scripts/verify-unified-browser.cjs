const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createRequire} = require("node:module");
const {chromium} = createRequire(path.join(__dirname, "..", "apps", "web", "package.json"))("playwright");

async function main() {
  const origin = process.env.RESQGRID_PREVIEW_URL || "http://127.0.0.1:" + (process.env.RESQGRID_WEB_PORT || 3000);
  const output = process.env.RESQGRID_BROWSER_ARTIFACT_DIR || path.resolve("test-results/unified");
  fs.mkdirSync(output, {recursive: true});
  const browser = await chromium.launch({headless: true, ...(process.env.RESQGRID_BROWSER_CHANNEL ? {channel: process.env.RESQGRID_BROWSER_CHANNEL} : {})});
  try {
    const context = await browser.newContext({
      viewport: {width: 1440, height: 1000}, recordVideo: {dir: output, size: {width: 1440, height: 1000}},
      ...(process.env.RESQGRID_PREVIEW_BYPASS ? {extraHTTPHeaders: {"x-vercel-protection-bypass": process.env.RESQGRID_PREVIEW_BYPASS}} : {}),
    });
    const page = await context.newPage();
    const errors = [];
    const foreignRequests = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("request", request => { if (new URL(request.url()).origin !== origin) foreignRequests.push(request.url()); });
    const button = (name) => page.getByRole("button", {name, exact: true});
    const getFrame = action => Promise.all([
      page.waitForResponse(response => response.url().endsWith("/api/simulator") && response.request().method() === "POST"),
      action(),
    ]).then(async ([response]) => {
      assert.equal(response.status(), 200, await response.text());
      return response.json();
    });
    await page.goto(origin + "/prototype");
    await page.getByRole("heading", {name: "Emergency Command Centre"}).waitFor();
    await page.getByRole("group", {name: "Interactive Hyderabad road map"}).waitFor();
    await button("Fire station 1").focus();
    await page.keyboard.press("Enter");
    await page.getByText("Fictional station staging location on sourced roads.", {exact: false}).waitFor();
    await button("Zoom in").click();
    await button("Fit map").click();
    await page.getByLabel("Scenario").selectOption("warehouse");
    await page.getByLabel("Scenario").selectOption("residential");
    await getFrame(() => button("▶ Start Simulation").click());
    await page.getByLabel("Speed").selectOption("8");
    await button("Confirm simulated dispatch").waitFor();
    await button("▶ Play").waitFor();
    assert.equal(await page.getByLabel("Simulation time").textContent(), "00:10");
    await page.getByText("unverified appliance issue").first().waitFor();
    await page.screenshot({path: path.join(output, "unified-recommendation.png"), fullPage: true});
    const reservation = await getFrame(() => button("Confirm simulated dispatch").click());
    assert.equal(reservation.routes[0].depart_s, 12);
    assert.equal(reservation.coverage.backup_weight, 0);
    await page.getByText("Confirmed by simulated dispatcher").waitFor();
    for (let t = 11; t <= 15; t++) {
      const current = await getFrame(() => button("Step +1s").click());
      assert.equal(current.time_s, t);
      if (t === 15) {
        const route = reservation.routes[0];
        const position = frame => frame.fleet.find(unit => unit.id === route.unit_id).position_m;
        assert.notDeepEqual(position(current), position(reservation));
        assert.equal(current.fleet.find(unit => unit.id === route.unit_id).state, "TRAVELING");
      }
    }
    await page.screenshot({path: path.join(output, "unified-dispatch.png"), fullPage: true});
    for (let t = 16; t <= reservation.routes[0].signal_pass_s; t++) {
      const current = await getFrame(() => button("Step +1s").click());
      assert.equal(current.time_s, t);
    }
    await page.getByText("Emergency priority", {exact: true}).waitFor();
    await page.getByText("priority passage", {exact: true}).waitFor();
    await page.screenshot({path: path.join(output, "unified-priority.png"), fullPage: true});
    await button("▶ Play").click();
    await page.getByText("Access clearance not verified", {exact: true}).waitFor();
    await page.getByText("arrived", {exact: true}).waitFor();
    await page.getByText("Follow-up recommendation", {exact: true}).waitFor();
    await button("▶ Play").waitFor();
    const second = await getFrame(() => button("Confirm simulated dispatch").click());
    assert.equal(second.routes.length, 2);
    assert.equal(second.coverage.covered_weight, 0);
    await page.screenshot({path: path.join(output, "unified-response.png"), fullPage: true});
    assert.equal(new URL(page.url()).pathname, "/prototype");
    await page.setViewportSize({width: 390, height: 844});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({path: path.join(output, "unified-mobile.png"), fullPage: true});
    await button("Reset").click();
    await button("▶ Start Simulation").waitFor();
    assert.equal(await page.getByLabel("Simulation time").textContent(), "00:00");
    assert.deepEqual(errors, []);
    assert.deepEqual(foreignRequests, []);
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(output, "unified-walkthrough.webm"));
    console.log("PASS: Hyderabad map, evidence, automatic recommendation, confirmed dispatch, route movement, priority, coverage, mobile and reset on one page");
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });

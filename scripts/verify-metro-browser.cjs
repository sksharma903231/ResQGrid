const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createRequire} = require("node:module");
const {chromium} = createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main() {
  const origin = process.env.RESQGRID_PREVIEW_URL || "http://127.0.0.1:" + (process.env.RESQGRID_WEB_PORT || 3000);
  const out = process.env.RESQGRID_BROWSER_ARTIFACT_DIR || path.resolve("test-results/metro");
  fs.mkdirSync(out, {recursive: true});
  const browser = await chromium.launch({headless: true});
  try {
    const context = await browser.newContext({ viewport: {width: 1440, height: 1000}, recordVideo: {dir: out, size: {width: 1440, height: 1000}} });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const button = name => page.getByRole("button", {name, exact: true});
    const command = action => Promise.all([
      page.waitForResponse(r => r.url().endsWith("/api/metro") && r.request().method() === "POST"),
      action(),
    ]).then(async ([r]) => { assert.equal(r.status(), 200, await r.text()); return r.json(); });
    await page.goto(origin);
    await page.getByRole("heading", {name: "Hyderabad Command Centre"}).waitFor();
    const map = page.getByRole("region", {name: "Interactive Hyderabad basemap"});
    await map.locator(".leaflet-control-zoom").waitFor();
    if (process.env.RESQGRID_REQUIRE_MAP_TILES === "1") await map.locator("img.leaflet-tile-loaded").first().waitFor();
    await map.click({position: {x: 250, y: 200}});
    assert.notEqual(await page.getByLabel("Latitude", {exact: true}).inputValue(), "");
    async function add(lat, lon, building, severity) {
      await page.getByLabel("Latitude", {exact: true}).fill(String(lat));
      await page.getByLabel("Longitude", {exact: true}).fill(String(lon));
      await page.getByLabel("Building type").selectOption(building);
      await page.getByLabel("Simulated severity").selectOption(String(severity));
      return command(() => button("Create incident and send alarm").click());
    }
    let frame = await add(17.326635, 78.476638, "warehouse", 1);
    assert.equal(frame.resqgrid.incidents[0].passport.assertions.alarm.value, true);
    assert.equal(frame.resqgrid.incidents[0].passport.assertions.cause.status, "UNKNOWN");
    await button("Add Incident").click();
    frame = await add(17.481179, 78.247424, "residential", 3);
    assert.equal(frame.placements.length, 2);
    assert.notDeepEqual(frame.placements[0].position, frame.placements[1].position);
    await page.getByLabel("Step size").selectOption("15");
    await button("Start Simulation").click();
    await button("Pause").click();
    frame = await command(() => button("Step +15s").click());
    assert.equal(frame.time, 15);
    frame = await command(() => button("Dispatch").click());
    assert.notDeepEqual(frame.baseline.routes.map(r => r.unit_id), frame.resqgrid.routes.map(r => r.unit_id));
    assert.ok(frame.resqgrid.routes.every(route => route.path.length > 2));
    const before = frame.resqgrid.units;
    frame = await command(() => button("Step +15s").click());
    assert.ok(frame.resqgrid.units.some(v => v.state === "TRAVELING" &&
      v.position.some((c, i) => c !== before.find(u => u.id === v.id).position[i])));
    await command(() => button("Step +15s").click());
    await button("Add Incident").click();
    frame = await add(17.333413, 78.409689, "kitchen", 2);
    assert.equal(frame.placements.length, 3);
    assert.equal(frame.placements[2].time, 45);
    assert.ok(frame.resqgrid.units.some(u => u.state === "TRAVELING"));
    await command(() => button("Step +15s").click());
    frame = await command(() => button("Dispatch").click());
    assert.ok(frame.resqgrid.routes.some(r => r.incident_id === frame.placements[2].id));
    await page.screenshot({path: path.join(out,"metro-map.png"),fullPage: true});
    await button("Compare").click();
    await page.getByRole("heading", {name:"Compare dispatch outcomes"}).waitFor();
    await page.getByText(/Allocations differ for this run/).waitFor();
    await page.getByText(/Its modeled arrival is 357s later/).waitFor();
    await page.getByLabel("Step size").selectOption("30");
    await button("Play").click();
    await page.waitForFunction(() => Number(document.querySelector('output[aria-label="Simulation time"]')?.textContent?.split(":")[0]) >= 11,
      undefined, {timeout: 90000});
    await button("Pause").click();
    await page.getByText(/U5 base response · arrived/).waitFor();
    const fulfilled = page.getByRole("row").filter({hasText:"Requirements fulfilled on scene"});
    assert.deepEqual(await fulfilled.getByRole("cell").allTextContents(), ["1", "1"]);
    const unmet = page.getByRole("row").filter({hasText:"Requirements awaiting assignment or review"});
    assert.ok((await unmet.getByRole("cell").allTextContents()).every(value => Number(value) > 0));
    await page.getByRole("heading", {name:"Compare dispatch outcomes"}).scrollIntoViewIfNeeded();
    await page.screenshot({path: path.join(out,"metro-comparison.png"),fullPage: true});
    await page.setViewportSize({width: 390,height: 844});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({path: path.join(out,"metro-mobile.png"),fullPage: true});
    await button("Reset").click();
    assert.equal(await page.getByLabel("Simulation time").textContent(), "00:00");
    assert.deepEqual(errors, []);
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(out,"metro-walkthrough.webm"));
    console.log("PASS: basemap, user location, automatic alarm, three incidents, competing allocation, movement, comparison, mobile and reset");
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode=1; });

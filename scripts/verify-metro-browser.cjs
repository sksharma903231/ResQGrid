const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createRequire} = require("node:module");
const {chromium} = createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main() {
  const origin = process.env.RESQGRID_PREVIEW_URL || "http://127.0.0.1:" + (process.env.RESQGRID_WEB_PORT || 3000);
  const out = process.env.RESQGRID_BROWSER_ARTIFACT_DIR || path.resolve("test-results/metro-fidelity");
  fs.mkdirSync(out, {recursive: true});
  const browser = await chromium.launch({headless: true});
  try {
    const context = await browser.newContext({viewport:{width:1440,height:1000},
      recordVideo:{dir:out,size:{width:1440,height:1000}}});
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const button = name => page.getByRole("button", {name, exact:true});
    const command = action => Promise.all([
      page.waitForResponse(r => r.url().endsWith("/api/metro") && r.request().method() === "POST"),
      action(),
    ]).then(async ([r]) => { assert.equal(r.status(), 200, await r.text()); return r.json(); });
    const step = seconds => command(() => button("Step +" + seconds + "s").click());
    const speed = seconds => page.getByLabel("Step size").selectOption(String(seconds));
    await page.goto(origin);
    await page.getByRole("heading",{name:"Hyderabad Command Centre"}).waitFor();
    const map = page.getByRole("region",{name:"Interactive Hyderabad basemap"});
    await map.locator(".leaflet-control-zoom").waitFor();
    if (process.env.RESQGRID_REQUIRE_MAP_TILES === "1") await map.locator("img.leaflet-tile-loaded").first().waitFor();
    await map.click({position:{x:250,y:200}});
    assert.notEqual(await page.getByLabel("Latitude",{exact:true}).inputValue(),"");
    async function add(lat, lon, building, severity) {
      await page.getByLabel("Latitude",{exact:true}).fill(String(lat));
      await page.getByLabel("Longitude",{exact:true}).fill(String(lon));
      await page.getByLabel("Building type").selectOption(building);
      await page.getByLabel("Simulated severity").selectOption(String(severity));
      return command(() => button("Create incident and send alarm").click());
    }
    await page.getByLabel("Traffic profile").selectOption("weekday-night");
    let frame = await add(17.423, 78.465, "residential", 3);
    assert.equal(frame.resqgrid.incidents[0].passport.assertions.alarm.value, true);
    assert.equal(frame.resqgrid.incidents[0].passport.assertions.cause.status, "UNKNOWN");
    await speed(15);
    await button("Start Simulation").click();
    await button("Pause").click();
    frame = await step(15);
    assert.equal(frame.time,15);
    frame = await command(() => button("Dispatch").click());
    const route = frame.resqgrid.routes.find(r => r.signals.length);
    assert.ok(route);
    const first = route.signals[0];
    assert.ok(first.pass > first.enter);
    const truck = map.locator('[data-truck="' + route.unit_id + '"]');
    const before = await truck.getAttribute("data-position");
    await button("Follow fire truck " + route.unit_id).click();
    await truck.and(map.locator(".truck-followed")).waitFor();
    assert.ok(Number(await map.getAttribute("data-zoom")) >= 15);
    await step(15);
    await page.waitForFunction(({id,start}) => document.querySelector('[data-truck="'+id+'"]')?.dataset.position !== start,
      {id:route.unit_id,start:before});
    await page.screenshot({path:path.join(out,"metro-map.png"),fullPage:true});
    await step(15);
    await speed(5);
    await step(5);
    frame = await step(5);
    await speed(1);
    for (let t = frame.time; t < first.enter; t++) frame = await step(1);
    await truck.and(map.locator('[data-motion="waiting"]')).waitFor();
    if (first.pass - first.enter >= 2) await step(1);
    await page.waitForFunction(({id, pos}) => {
      const marker = document.querySelector('[data-truck="'+id+'"]');
      return marker?.dataset.motion === "waiting" && marker?.dataset.position === pos;
    }, {id:route.unit_id,pos:route.path[first.index].join(",")});
    await page.screenshot({path:path.join(out,"metro-signal-stop.png"),fullPage:true});
    let t = first.pass - frame.time;
    if (first.pass - first.enter >= 2) t--;
    for (; t > 0; t--) await step(1);
    await page.getByTestId("signal-phase").and(page.locator('[data-phase="PRIORITY"]')).waitFor();
    await page.screenshot({path:path.join(out,"metro-signal-priority.png"),fullPage:true});
    await step(1);
    await page.waitForFunction(({id,pos}) => document.querySelector('[data-truck="'+id+'"]')?.dataset.position !== pos,
      {id:route.unit_id,pos:route.path[first.index].join(",")});
    await button("Add Incident").click();
    const later = await add(17.389, 78.488, "kitchen", 2);
    assert.equal(later.placements.length, 2);
    assert.ok(later.resqgrid.units.some(unit => unit.state === "TRAVELING"));
    await speed(15);
    await step(15);
    const dispatched = await command(() => button("Dispatch").click());
    assert.ok(dispatched.resqgrid.routes.some(r => r.incident_id === later.placements[1].id));
    const peak = await command(() => page.getByLabel("Traffic profile").selectOption("weekday-evening"));
    assert.deepEqual(peak.placements, dispatched.placements);
    assert.equal(peak.time, dispatched.time);
    assert.ok(peak.resqgrid.routes.find(r => r.incident_id === later.placements[0].id && r.slot_id === route.slot_id).arrive_s > route.arrive_s);
    await button("Compare").click();
    await page.getByRole("heading",{name:"Compare dispatch outcomes"}).waitFor();
    await page.getByRole("heading",{name:"Compare dispatch outcomes"}).scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(out,"metro-comparison.png"),fullPage:true});
    await page.setViewportSize({width:390,height:844});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({path:path.join(out,"metro-mobile.png"),fullPage:true});
    await button("Reset").click();
    assert.equal(await page.getByLabel("Simulation time").textContent(),"00:00");
    await page.setViewportSize({width:1440,height:1000});
    await page.getByLabel("Traffic profile").selectOption("weekday-night");
    const building = await add(17.401147, 78.456947, "residential", 1);
    assert.equal(building.placements[0].access_road, "residential");
    assert.ok(building.placements[0].access_m <= 15);
    await speed(15);
    await button("Start Simulation").click();
    await button("Pause").click();
    const options = await step(15);
    const option = options.resqgrid.decisions.find(d => d.alternate);
    assert.ok(option.alternate.eta > option.eta);
    assert.ok(option.traffic.length);
    await page.getByRole("checkbox",{name:/Use alternate routes/}).check();
    await page.screenshot({path:path.join(out,"metro-alternates.png"),fullPage:true});
    const drive = await command(() => button("Dispatch").click());
    const selected = drive.resqgrid.routes.find(r => r.unit_id === option.unit);
    assert.equal(selected.alternate,true);
    assert.deepEqual(selected.path,option.alternate.path);
    await button("Follow fire truck " + selected.unit_id).click();
    await speed(30);
    await button("Play").click();
    await page.waitForFunction(({id, stop}) => {
      const marker = document.querySelector('[data-truck="'+id+'"]');
      return marker?.dataset.motion === "at_incident" && marker.dataset.position === stop;
    }, {id:selected.unit_id,stop:building.placements[0].position.join(",")}, {timeout:100000});
    await button("Pause").click();
    await page.screenshot({path:path.join(out,"metro-building-access.png"),fullPage:true});
    assert.deepEqual(errors,[]);
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(out,"metro-walkthrough.webm"));
    console.log("PASS: sourced station map, automatic alarm, followed moving truck, mapped signal hold and priority passage, later dispatch, same-input peak replay, selected alternate, and residential access arrival");
  } finally { await browser.close(); }
}
main().catch(e => {console.error(e); process.exitCode=1;});

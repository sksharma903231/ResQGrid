const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createRequire} = require("node:module");
const {chromium} = createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main() {
  const origin = process.env.RESQGRID_PREVIEW_URL || "http://127.0.0.1:" + (process.env.RESQGRID_WEB_PORT || 3000);
  const out = process.env.RESQGRID_BROWSER_ARTIFACT_DIR || path.resolve("test-results/automatic");
  fs.mkdirSync(out, {recursive:true});
  const browser = await chromium.launch({headless:true});
  try {
    const context = await browser.newContext({viewport:{width:1440,height:1000}, recordVideo:{dir:out,size:{width:1440,height:1000}}});
    const page = await context.newPage();
    const errors = [], frames = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("response", async response => {
      if (response.url().endsWith("/api/metro") && response.request().method() === "POST" && response.ok()) {
        frames.push(await response.json());
      }
    });
    const button = name => page.getByRole("button",{name,exact:true});
    async function captureMap(name) {
      await page.locator(".operations").scrollIntoViewIfNeeded();
      if (process.env.RESQGRID_REQUIRE_MAP_TILES === "1") {
        await page.waitForFunction(() => {
          const host = document.querySelector(".city-map");
          const credit = host?.querySelector(".leaflet-control-attribution");
          if (!host?.classList.contains("leaflet-container") || !credit) return false;
          const view = host.getBoundingClientRect(), label = credit.getBoundingClientRect();
          const ready = [...host.querySelectorAll("img.leaflet-tile-loaded")].filter(tile => {
            const r = tile.getBoundingClientRect();
            return r.bottom > view.top && r.top < view.bottom && r.right > view.left && r.left < view.right;
          });
          return ready.length >= 4 && label.bottom > view.bottom - 12 && label.bottom < view.bottom + 12;
        }, undefined, {timeout:20000});
      }
      await page.screenshot({path:path.join(out,name),animations:"disabled"});
    }
    async function observed(predicate, timeout=30000) {
      const start = Date.now();
      while (Date.now() - start < timeout) {
        const frame = frames.find(predicate);
        if (frame) return frame;
        await new Promise(resolve => setTimeout(resolve,120));
      }
      throw new Error("Timed out waiting for the expected simulation frame");
    }
    await page.goto(origin,{waitUntil:"domcontentloaded"});
    const map = page.getByRole("region",{name:"Interactive Hyderabad basemap"});
    await map.locator(".leaflet-control-zoom").waitFor();
    if (process.env.RESQGRID_REQUIRE_MAP_TILES === "1") await map.locator("img.leaflet-tile-loaded").first().waitFor();
    await page.waitForFunction(() => !!document.querySelector("[data-congestion-bands]")?.dataset.congestionBands);
    await button("How ResQGrid Works").click();
    const help = page.getByRole("dialog");
    await help.getByRole("heading",{name:"How ResQGrid Works"}).waitFor();
    await page.screenshot({path:path.join(out,"metro-onboarding.png"),fullPage:true});
    const wallStart = Date.now();
    await help.getByRole("button",{name:"Try Quick Demo",exact:true}).click();
    await page.getByText("Amrutha Ville",{exact:true}).waitFor();
    await page.getByText(/4 mapped floors/).waitFor();
    assert.match(await map.getAttribute("class"), /leaflet-container/);
    const initial = await observed(f => f.time === 0);
    assert.equal(initial.resqgrid.routes.length,0);
    assert.equal(initial.placements[0].building.tags.name,"Amrutha Ville");
    const reserved = await observed(f => f.resqgrid.routes.length > 0);
    const route = reserved.resqgrid.routes[0];
    assert.ok(!reserved.resqgrid.timeline.some(e => e.kind==="DEPARTED"));
    const allocated = reserved.resqgrid.timeline.find(e => e.kind==="BUNDLE_RESERVED").sim_s;
    assert.equal(route.depart_s-allocated,25);
    const alarm = reserved.resqgrid.incidents[0].alarm_s;
    assert.equal(alarm,4);
    assert.ok(allocated>=alarm+12);
    if (await button("Follow fire truck "+route.unit_id).isVisible()) await button("Follow fire truck "+route.unit_id).click();
    const truck = map.locator('[data-truck="'+route.unit_id+'"]');
    await truck.and(map.locator(".truck-followed")).waitFor();
    const before = await truck.getAttribute("data-position");
    await page.waitForFunction(({id,pos}) => {
      const node=document.querySelector('[data-truck="'+id+'"]');
      return node?.dataset.position !== pos && node?.dataset.motion === "traveling";
    },{id:route.unit_id,pos:before},{timeout:30000});
    await map.locator('[data-truck="'+route.unit_id+'"]').hover();
    await page.getByRole("tooltip").filter({hasText:"Fire truck "+route.unit_id}).waitFor();
    await captureMap("metro-map.png");
    const finished = await observed(f => f.resqgrid.routes.length > 0 && f.resqgrid.routes.every(r => r.released_s !== null),110000);
    const demoSeconds = ((Date.now()-wallStart)/1000).toFixed(1);
    assert.ok(Number(demoSeconds) < 120);
    console.log("Automatic demo reached release in "+demoSeconds+"s");
    for (const outcome of finished.resqgrid.routes) assert.equal(outcome.released_s-outcome.arrive_s,150);
    await page.getByText(/Released to reserve fleet/).first().waitFor();
    await captureMap("metro-automatic-release.png");
    await button("Compare").click();
    await page.getByRole("heading",{name:"Compare dispatch outcomes"}).waitFor();
    const fulfilled = page.getByRole("row").filter({hasText:"Requirements fulfilled on scene"});
    assert.ok((await fulfilled.getByRole("cell").allTextContents()).every(value => Number(value)>0));
    await page.screenshot({path:path.join(out,"metro-comparison.png"),fullPage:true});
    const stopped = route.signals.find(s => s.pass>s.enter+1);
    assert.ok(stopped);
    const scrub = async time => {
      const cursor=frames.length;
      await page.getByRole("slider",{name:"Simulation timeline"}).fill(String(time));
      await observed(f => frames.indexOf(f)>=cursor && f.time===time);
    };
    await scrub(stopped.pass-1);
    await truck.and(map.locator('[data-motion="waiting"]')).waitFor();
    const held=await truck.getAttribute("data-position");
    assert.equal(held,route.path[stopped.index].join(","));
    await captureMap("metro-signal-stop.png");
    await scrub(stopped.pass);
    await page.getByTestId("signal-phase").and(page.locator('[data-phase="PRIORITY"]')).waitFor();
    await captureMap("metro-signal-priority.png");
    await page.getByText("Map legend",{exact:true}).click();
    await page.getByRole("checkbox",{name:"Road congestion"}).uncheck();
    await page.getByRole("checkbox",{name:"Road congestion"}).check();
    await scrub(0);
    await button("Skip to next event").click();
    await page.getByLabel("Simulation time").filter({hasText:"00:04"}).waitFor();
    await page.getByLabel("Playback").selectOption("1");
    await page.setViewportSize({width:390,height:844});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth));
    await page.screenshot({path:path.join(out,"metro-mobile.png"),fullPage:true});
    await button("Reset").click();
    assert.equal(await page.getByLabel("Simulation time").textContent(),"00:00");
    assert.deepEqual(errors,[]);
    const video=page.video();
    await context.close();
    await video.saveAs(path.join(out,"metro-walkthrough.webm"));
    console.log("PASS: onboarding, named OSM building, automatic alarm and assessment, 25s crew preparation, real motion, signals, service and release, compare and mobile");
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode=1; });

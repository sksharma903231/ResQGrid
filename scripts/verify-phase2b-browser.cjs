// Real production web/API workflow on loopback only. Pinned Playwright 1.62.1.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { createRequire } = require("node:module");
const { chromium } = createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main() {
  const channel = process.env.RESQGRID_BROWSER_CHANNEL;
  const browser = await chromium.launch({headless:true, ...(channel ? {channel} : {})});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1000}});
    const errors=[];
    page.on("pageerror", e=>errors.push(e.message));
    const port=Number(process.env.RESQGRID_WEB_PORT||3000);
    assert.ok(Number.isInteger(port)&&port>=1024&&port<=65535);
    const response=await page.goto(`http://127.0.0.1:${port}/incident`,{waitUntil:"networkidle"});
    assert.equal(response.status(),200);
    const passport=page.locator("section").filter({has:page.getByRole("heading",{name:"2. Incident passport"})});
    const recommendation=page.locator("section").filter({has:page.getByRole("heading",{name:"3. Resource recommendation"})});
    const status=page.getByRole("status");
    const out=process.env.RESQGRID_BROWSER_ARTIFACT_DIR||path.join(__dirname,"..","evidence","browser","phase2b");
    fs.mkdirSync(out,{recursive:true});
    const start=async id=>{
      await page.getByRole("combobox",{name:"Scenario"}).selectOption(id);
      await page.getByRole("button",{name:/Generate and ingest|Reset and replay/}).click();
      await status.filter({hasText:"Synthetic scenario initialized"}).waitFor();
      assert.match(await passport.innerText(),/Simulated t=0s/);
      assert.match(await passport.innerText(),/UNKNOWN/);
    };
    const advance=async t=>{
      await page.getByRole("button",{name:"Advance 10 seconds"}).click();
      await status.filter({hasText:"Simulation advanced"}).waitFor();
      await passport.getByText(new RegExp(`Simulated t=${t}s`)).waitFor();
      assert.doesNotMatch(await passport.innerText(),/hidden_truth|initial_activity|deliveries/);
    };
    const recommend=async expected=>{
      await page.getByRole("button",{name:"Calculate eligible routes"}).click();
      if(expected==="REVIEW_REQUIRED") await recommendation.getByText(/REVIEW_REQUIRED/).waitFor();
      else await recommendation.getByText(new RegExp(`Selected: ${expected}`)).waitFor();
    };
    await page.getByText("SIMULATION ONLY",{exact:true}).waitFor();
    await page.getByRole("spinbutton",{name:"Seed"}).fill("42");
    await start("residential");
    await page.getByRole("button",{name:"Replay duplicate alarm"}).click();
    await status.filter({hasText:"revision unchanged"}).waitFor();
    await advance(10); await recommend("SIM-04");
    await page.screenshot({path:path.join(out,"residential-initial.png"),fullPage:true});
    await advance(20); await advance(30); await recommend("REVIEW_REQUIRED");
    assert.match(await passport.innerText(),/CONTRADICTED/);
    await advance(40); await recommend("SIM-02");
    assert.match(await passport.innerText(),/CAP_SUPPORT_A: CONFIRMED/);
    await page.getByRole("textbox",{name:"Review reason"}).fill("Synthetic Phase 2B browser review");
    await page.getByRole("button",{name:"Confirm simulation reservation"}).click();
    await page.getByText(/Reserved SIM-02/).waitFor();
    await page.screenshot({path:path.join(out,"residential-confirmed.png"),fullPage:true});
    await advance(50); await page.getByText(/existing reservation retained/).waitFor();
    await advance(60);
    assert.equal(await page.getByRole("button",{name:"Advance 10 seconds"}).isDisabled(),true);
    await start("residential");
    assert.equal(await page.getByText(/Reserved SIM-02/).count(),0);
    await advance(10); await recommend("SIM-04");
    for(const id of ["it-park","kitchen","warehouse"]){
      await start(id);
      for(let t=10;t<=60;t+=10){
        await advance(t);
        if(id==="it-park"&&t===30){
          assert.match(await passport.innerText(),/FAULT/);
          assert.match(await passport.innerText(),/alternative ignition hypothesis/);
          assert.match(await passport.innerText(),/CONTRADICTED/);
        }
        if(id==="kitchen"&&t===30)assert.match(await passport.innerText(),/ACTIVE/);
        if(id==="warehouse"&&t===50){
          assert.match(await passport.innerText(),/STALE/);
          await recommend("REVIEW_REQUIRED");
          await page.screenshot({path:path.join(out,"warehouse-stale.png"),fullPage:true});
        }
      }
    }
    assert.deepEqual(errors,[]);
    console.log("PASS: Phase 2B four scenario families, duplicate alarm, changing evidence and capability, confirmation, retained reservation, stale evidence and replay");
    console.log("Screenshots:",out);
  } finally { await browser.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1});

const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {createRequire}=require("node:module");
const {chromium}=createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main(){
 const channel=process.env.RESQGRID_BROWSER_CHANNEL;
 const browser=await chromium.launch({headless:true,...(channel?{channel}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  const port=Number(process.env.RESQGRID_WEB_PORT||3000);
  assert.ok(Number.isInteger(port)&&port>=1024&&port<=65535);
  const url="http://127.0.0.1:"+port+"/coverage";
  assert.equal((await page.goto(url,{waitUntil:"networkidle"})).status(),200);
  const status=page.getByRole("status");
  async function responseTo(action,path){
   const [r]=await Promise.all([page.waitForResponse(r=>r.url().includes("/api/coverage-sessions")&&r.url().endsWith(path)&&r.request().method()==="POST"),action()]);
   assert.ok(r.ok(),await r.text());return r.json();
  }
  const click=(name)=>page.getByRole("button",{name,exact:true}).click();
  let initial=await responseTo(()=>click("Start coverage session"),"/api/coverage-sessions");
  await status.filter({hasText:"Coverage session initialized"}).waitFor();
  if(process.env.RESQGRID_REQUIRE_H3==="1")assert.equal(initial.snapshot.map.index_mode,"H3");
  assert.match(await page.getByTestId("index-mode").innerText(),new RegExp(initial.snapshot.map.index_mode));
  let state=await responseTo(()=>click("Step 1 second"),"/advance");
  await page.getByText(/Simulated t=1s/).waitFor();
  const first=state;
  let rec=await responseTo(()=>click("Compare D and Dcov"),"/compare");
  await status.filter({hasText:"Compared D and Dcov"}).waitFor();
  assert.equal(await page.getByTestId("eta-delta").innerText(),rec.plans.Dcov.aggregate_delta_eta_s+"s");
  assert.equal(rec.plans.Dcov.aggregate_delta_eta_s,3);
  const rows=page.getByTestId("coverage-comparison").locator("tbody tr");
  assert.match(await rows.nth(0).innerText(),/12\s+2\/5/);
  assert.match(await rows.nth(1).innerText(),/15\s+5\/5/);
  await page.getByRole("button",{name:"Cell R",exact:true}).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("heading",{name:"Cell R",exact:true}).waitFor();
  assert.match(await page.locator(".coverage-inspector").first().innerText(),/CAP_SUPPORT_A/);
  const out=process.env.RESQGRID_BROWSER_ARTIFACT_DIR||path.join(__dirname,"..","evidence","browser","phase3b");
  fs.mkdirSync(out,{recursive:true});
  await page.getByTestId("coverage-comparison").scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(out,"coverage-comparison.png"),fullPage:true});
  await page.getByRole("textbox",{name:"Review reason"}).fill("Synthetic browser review");
  state=await responseTo(()=>click("Confirm Dcov bundle"),"/confirm");
  await status.filter({hasText:"Simulated confirm accepted"}).waitFor();
  assert.equal(state.incidents[0].reservations[0].unit_id,"U2");
  async function advance(t){
   await page.getByRole("spinbutton",{name:"Advance to (s)"}).fill(String(t));
   const s=await responseTo(()=>click("Advance to time"),"/advance");
   await page.getByText(new RegExp("Simulated t="+t+"s")).waitFor();return s;
  }
  state=await advance(9);
  assert.equal(state.map.vehicles.find(v=>v.unit_id==="U2").state,"TRAVELING");
  await page.getByRole("button",{name:"Vehicle U2",exact:true}).focus();await page.keyboard.press("Enter");
  await page.getByRole("heading",{name:"Vehicle U2",exact:true}).waitFor();
  assert.match(await page.locator(".coverage-inspector").first().innerText(),/TRAVELING/);
  await page.screenshot({path:path.join(out,"coverage-traveling.png"),fullPage:true});
  state=await advance(26);
  await page.getByRole("textbox",{name:"Review reason"}).fill("Synthetic completion");
  state=await responseTo(()=>click("Complete and release U2"),"/complete");
  assert.equal(state.completed[0].completed_s,26);
  await page.getByRole("textbox",{name:"Review reason"}).fill("Synthetic return");
  state=await responseTo(()=>click("Move U2"),"/move");
  assert.equal(state.map.vehicles.find(v=>v.unit_id==="U2").state,"RETURNING");
  state=await advance(31);assert.equal(state.incidents.length,2);
  await responseTo(()=>click("Compare D and Dcov"),"/compare");
  await page.getByRole("heading",{name:/later · evidence revision/}).waitFor();
  state=await advance(42);
  assert.equal(state.map.vehicles.find(v=>v.unit_id==="U2").state,"AVAILABLE");
  assert.match(await page.getByTestId("coverage-audit").innerText(),/42s · MOVE_ARRIVED/);
  await page.screenshot({path:path.join(out,"coverage-returned.png"),fullPage:true});
  const reset=await responseTo(()=>click("Reset coverage session"),"/reset");
  assert.notEqual(reset.session_id,initial.session_id);
  state=await responseTo(()=>click("Step 1 second"),"/advance");assert.deepEqual(state,first);
  await responseTo(()=>click("Play"),"/advance");
  await click("Pause");
  await page.getByRole("button",{name:"Reset coverage session"}).waitFor({state:"visible"});
  await page.waitForFunction(()=>Array.from(document.querySelectorAll("button")).some(b=>b.textContent==="Reset coverage session"&&!b.disabled));
  const paused=await page.getByTestId("coverage-clock").innerText();
  await page.waitForTimeout(1000);
  assert.equal(await page.getByTestId("coverage-clock").innerText(),paused);
  assert.deepEqual(errors,[]);
  console.log("PASS: coverage comparison API/UI values, map inspection, exact travel/release/return, later evidence, deterministic replay; index="+initial.snapshot.map.index_mode);
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});

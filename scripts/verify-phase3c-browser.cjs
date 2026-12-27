// Run only against a genuinely installed geographic snapshot, never the synthetic test fixture.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {createRequire}=require("node:module");
const {chromium}=createRequire(path.join(__dirname,"..","apps","web","package.json"))("playwright");

async function main(){
 const browser=await chromium.launch({headless:true,...(process.env.RESQGRID_BROWSER_CHANNEL?{channel:process.env.RESQGRID_BROWSER_CHANNEL}:{})});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  const port=Number(process.env.RESQGRID_WEB_PORT||3000);
  assert.equal((await page.goto("http://127.0.0.1:"+port+"/coverage",{waitUntil:"networkidle"})).status(),200);
  await page.getByRole("combobox",{name:"Dataset"}).selectOption("HYDERABAD_OSM");
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  async function post(action,endpoint){
   const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith(endpoint)&&r.request().method()==="POST"),action()]);
   assert.ok(r.ok(),await r.text());return r.json();
  }
  const created=await post(()=>click("Start coverage session"),"/api/coverage-sessions");
  const start=created.snapshot;
  assert.equal(start.map.provenance,"OSM_ROADS_SYNTHETIC_SCENARIO");
  assert.equal(start.map.index_mode,"H3");
  assert.equal(start.map.geography.station_provenance,"FICTIONAL_STAGING");
  assert.match(await page.getByTestId("geographic-provenance").innerText(),/OpenStreetMap contributors/);
  let state=await post(()=>click("Step 1 second"),"/advance");
  const rec=await post(()=>click("Compare D and Dcov"),"/compare");
  await page.getByTestId("eta-delta").waitFor();
  assert.equal(await page.getByTestId("eta-delta").innerText(),rec.plans.Dcov.aggregate_delta_eta_s+"s");
  const decision=rec.plans.Dcov.decisions.find(d=>d.selected);
  assert.ok(decision,"Expected feasible initial fictional allocation");
  const edges=new Map(start.map.edges.map(e=>[e.start+"/"+e.end,e]));
  const route=decision.selected.path;
  assert.ok(route.slice(1).every((n,i)=>edges.has(route[i]+"/"+n)));
  const cell=start.map.cells[0];
  await page.getByRole("button",{name:"Cell "+cell.cell,exact:true}).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("heading",{name:"Cell "+cell.cell,exact:true}).waitFor();
  const inspection=JSON.parse(await page.locator(".coverage-inspector").first().innerText());
  assert.equal(inspection.index,cell.index);
  assert.deepEqual(inspection.profiles,rec.plans.Dcov.coverage_after.rows.filter(r=>r.cell===cell.cell));
  await page.getByRole("textbox",{name:"Review reason"}).fill("Fictional geographic verification");
  await page.getByRole("checkbox",{name:/Acknowledge/}).check();
  state=await post(()=>click("Confirm Dcov bundle"),"/confirm");
  const reservation=state.incidents[0].reservations[0];
  assert.equal(reservation.unit_id,decision.selected.unit_id);
  await page.getByRole("spinbutton",{name:"Advance to (s)"}).fill(String(reservation.service_possible_s));
  state=await post(()=>click("Advance to time"),"/advance");
  assert.equal(state.map.vehicles.find(v=>v.unit_id===reservation.unit_id).state,"AT_INCIDENT");
  await page.getByRole("textbox",{name:"Review reason"}).fill("Fictional release");
  state=await post(()=>click("Complete and release "+reservation.unit_id),"/complete");
  assert.equal(state.completed[0].completed_s,reservation.service_possible_s);
  await page.getByRole("status").filter({hasText:"Simulated complete accepted"}).waitFor();
  assert.deepEqual(errors,[]);
  const out=process.env.RESQGRID_BROWSER_ARTIFACT_DIR||path.join(__dirname,"..","evidence","browser","phase3c");
  fs.mkdirSync(out,{recursive:true});
  await page.screenshot({path:path.join(out,"hyderabad-released.png"),fullPage:true});
  const reset=await post(()=>click("Reset coverage session"),"/reset");
  assert.deepEqual(reset.snapshot,start);
  console.log("PASS: installed OSM snapshot, native H3, route, API/UI comparison, lifecycle and replay");
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});

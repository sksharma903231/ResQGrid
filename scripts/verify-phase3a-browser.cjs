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
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    const port=Number(process.env.RESQGRID_WEB_PORT||3000);
    assert.ok(Number.isInteger(port)&&port>=1024&&port<=65535);
    assert.equal((await page.goto("http://127.0.0.1:"+port+"/joint",{waitUntil:"networkidle"})).status(),200);
    await page.getByText("SIMULATION ONLY",{exact:true}).waitFor();
    await page.getByRole("button",{name:"Start joint scenario"}).click();
    const status=page.getByRole("status");
    await status.filter({hasText:"Joint scenario initialized"}).waitFor();
    assert.equal(await page.getByTestId("joint-incident").count(),2);
    async function step(t){
      await page.getByRole("button",{name:"Advance 10 seconds"}).click();
      await status.filter({hasText:"Simulation advanced"}).waitFor();
      await page.getByText(new RegExp("Simulated t="+t+"s")).waitFor();
    }
    async function compare(){
      await page.getByRole("button",{name:"Compare A–D"}).click();
      await status.filter({hasText:"Compared four strategies"}).waitFor();
      assert.equal(await page.getByTestId("comparison-table").locator("tbody tr").count(),4);
    }
    const out=process.env.RESQGRID_BROWSER_ARTIFACT_DIR||path.join(__dirname,"..","evidence","browser","phase3a");
    fs.mkdirSync(out,{recursive:true});
    await step(10);await compare();
    await page.getByRole("textbox",{name:"Review reason"}).fill("Synthetic browser bundle review");
    await page.getByRole("button",{name:"Confirm simulated bundle (2)"}).click();
    await status.filter({hasText:"Simulated bundle reserved"}).waitFor();
    assert.equal(await page.getByTestId("joint-incident").getByText(/J-0[13] → base/).count(),2);
    await page.screenshot({path:path.join(out,"joint-confirmed.png"),fullPage:true});
    for(const t of [20,30,40])await step(t);
    await page.getByText(/Historical comparison; refresh required/).waitFor();
    await compare();
    await page.getByText(/residential \/ support: UNMET/).waitFor();
    assert.equal(await page.getByTestId("joint-incident").getByText(/J-0[13] → base/).count(),2);
    assert.equal(await page.getByRole("button",{name:"Confirm simulated bundle (0)"}).isDisabled(),true);
    await page.screenshot({path:path.join(out,"joint-shortage-after-evidence.png"),fullPage:true});
    await page.getByRole("button",{name:"Reset joint scenario"}).click();
    await status.filter({hasText:"Joint scenario initialized"}).waitFor();
    assert.equal(await page.getByTestId("joint-incident").getByText(/J-0[13] → base/).count(),0);
    for(const t of [10,20,30,40])await step(t);
    await compare();
    await page.getByRole("textbox",{name:"Review reason"}).fill("Synthetic three-slot bundle review");
    await page.getByRole("button",{name:"Confirm simulated bundle (3)"}).click();
    await status.filter({hasText:"Simulated bundle reserved"}).waitFor();
    assert.equal(await page.getByTestId("joint-incident").getByText(/J-0[123] → (base|support)/).count(),3);
    await page.screenshot({path:path.join(out,"joint-three-slot-bundle.png"),fullPage:true});
    assert.deepEqual(errors,[]);
    console.log("PASS: joint browser comparison, atomic bundle, preserved reservations, evidence shortage and deterministic reset");
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});

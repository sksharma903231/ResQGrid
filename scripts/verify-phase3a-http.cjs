/* Real loopback HTTP/production proxy check, not a browser workflow. */
const assert=require("node:assert/strict");
async function main(){
  const port=Number(process.env.RESQGRID_WEB_PORT||3000);
  assert.ok(Number.isInteger(port)&&port>=1024&&port<=65535);
  const root="http://127.0.0.1:"+port;
  const html=await fetch(root+"/joint");
  assert.equal(html.status,200);
  assert.match(await html.text(),/Joint dispatch laboratory/);
  async function post(path,body,expected=200){
    const r=await fetch(root+"/api/joint-sessions"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    assert.equal(r.status,expected,await r.clone().text());
    return r.json();
  }
  const started=await post("",{seed:42},201);
  const base="/"+started.session_id;
  let snap=await post(base+"/step",{expected_revision:started.snapshot.revision});
  assert.equal(snap.incidents.length,2);
  let rec=await post(base+"/compare",{expected_revision:snap.revision});
  assert.deepEqual(Object.keys(rec.plans),["A","B","C","D"]);
  snap=await post(base+"/confirm",{expected_revision:snap.revision,recommendation_id:rec.recommendation_id,strategy:"D",confirmation_key:"http-only",reason:"Synthetic HTTP smoke",allow_partial:false});
  assert.equal(snap.incidents.reduce((n,c)=>n+c.reservations.length,0),2);
  for(let t=20;t<=40;t+=10)snap=await post(base+"/step",{expected_revision:snap.revision});
  rec=await post(base+"/compare",{expected_revision:snap.revision});
  assert.equal(rec.plans.D.objective.total_unmet,1);
  assert.equal(snap.incidents.reduce((n,c)=>n+c.reservations.length,0),2);
  console.log("PASS: production Next route, same-origin proxy, live FastAPI multi-incident compare/confirm, advancement and preserved reservations (HTTP only; not browser)");
}
main().catch(e=>{console.error(e);process.exitCode=1});

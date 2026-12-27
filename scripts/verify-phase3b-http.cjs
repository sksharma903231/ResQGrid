const assert=require("node:assert/strict");
async function main(){
 const port=Number(process.env.RESQGRID_WEB_PORT||3000);const root="http://127.0.0.1:"+port;
 assert.ok(Number.isInteger(port)&&port>=1024&&port<=65535);
 assert.equal((await fetch(root+"/coverage")).status,200);
 const base=root+"/api/coverage-sessions";
 async function post(path,data,code=200){const r=await fetch(base+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});const text=await r.text();assert.equal(r.status,code,text);return JSON.parse(text)}
 const r=await post("",{},201), sid="/"+r.session_id;
 let s=await post(sid+"/advance",{expected_revision:r.snapshot.revision,target_s:1});
 const first=s;
 assert.equal((await fetch(base+sid+'/traffic')).status,409);
 const p=await post(sid+"/compare",{expected_revision:s.revision});
 assert.equal(p.plans.D.objective.total_eta_s,12);assert.equal(p.plans.Dcov.objective.total_eta_s,15);
 assert.equal(p.plans.Dcov.baseline_coverage_after.covered_weight,2);assert.equal(p.plans.Dcov.coverage_after.covered_weight,5);
 if(process.env.RESQGRID_REQUIRE_H3==="1")assert.equal(s.map.index_mode,"H3");
 const c={expected_revision:s.revision,recommendation_id:p.recommendation_id,strategy:"Dcov",reason:"Synthetic HTTP review",allow_partial:true};
 const race=await Promise.all(["a","b"].map(key=>fetch(base+sid+"/confirm",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...c,key})})));
 assert.deepEqual(race.map(r=>r.status).sort(),[200,409]);
 s=await race.find(r=>r.ok).json();
 const assignment=s.incidents[0].reservations[0];
 const replayResponse=await fetch(base+sid+"/traffic");
 assert.equal(replayResponse.status,200);
 const replay=await replayResponse.json();
 assert.deepEqual(replay.confirmed_approach.edge,assignment.path.slice(-2));
 assert.equal(replay.normal.metrics.emergency.vehicles,3);
 assert.equal(replay.priority.metrics.emergency.vehicles,3);
 assert.equal((await fetch(base+"/unknown/traffic")).status,404);
 assert.equal((await fetch(base+sid)).headers.get("access-control-allow-origin"),null);
 s=await post(sid+"/advance",{expected_revision:s.revision,target_s:26});
 s=await post(sid+"/complete",{expected_revision:s.revision,assignment_id:assignment.assignment_id,ready:true,key:"complete",reason:"Synthetic HTTP completion"});
 s=await post(sid+"/move",{expected_revision:s.revision,unit_id:"U2",target:"S2",key:"move",reason:"Synthetic HTTP return"});
 s=await post(sid+"/advance",{expected_revision:s.revision,target_s:42});
 assert.equal(s.incidents.length,2);assert.equal(s.map.vehicles.find(v=>v.unit_id==="U2").observed_s,42);
 const reset=await post(sid+"/reset",{expected_revision:s.revision},201);
 s=await post("/"+reset.session_id+"/advance",{expected_revision:reset.snapshot.revision,target_s:1});assert.deepEqual(s,first);
 const experiments=await (await fetch(base+"/experiments/recorded")).json();assert.equal(experiments.trajectories.length,5);
 console.log("PASS: production proxy coverage lifecycle, concurrency, numerical values, subsequent incident, reset, recorded experiments; index="+s.map.index_mode+"; native="+s.map.h3_runtime.status);
}
main().catch(e=>{console.error(e);process.exitCode=1});

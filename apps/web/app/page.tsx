"use client";
import { useState } from "react";
type Observation = {event_id:string;incident_id:string;source_id:string;source_kind:string;field:string;value:string|number|boolean;occurred_s:number;received_s:number};
type Assertion = {status:string;value:string|number|boolean|null;evidence_ids:string[]};
type Candidate = {unit_id:string;eligible:boolean;reason:string;path:string[]|null;eta_s:number|null;travel_s:number|null};
type Snapshot = {revision:number;sim_s:number;passport:{incident_id:string;assertions:Record<string,Assertion>};slots:{slot_id:string;required_tags:string[]}[];review_reason:string|null;assignment:{unit_id:string;state:string;eta_s:number;route:string[]}|null;units:{unit_id:string;state:string}[];audit:{revision:number;kind:string;sim_s:number}[]};
type Recommendation = {revision:number;recommendation_id:string;status:string;reason:string;selected:Candidate|null;candidates:Candidate[]};
async function api<T>(path:string, data?:unknown):Promise<T> {
  const response=await fetch("/api/"+path,{method:data===undefined?"GET":"POST",headers:{"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data)});
  const result=await response.json();
  if(!response.ok) throw new Error(typeof result.message==="string"?result.message:"Request failed ("+response.status+")");
  return result as T;
}
export default function Home(){
  const [seed,setSeed]=useState(42);
  const [sid,setSid]=useState("");
  const [state,setState]=useState<Snapshot|null>(null);
  const [rec,setRec]=useState<Recommendation|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [reason,setReason]=useState("");
  async function run(action:()=>Promise<void>){setBusy(true);setError("");try{await action()}catch(e){setError(e instanceof Error?e.message:"Unknown error")}finally{setBusy(false)}}
  const incidentPath=state?"sessions/"+sid+"/incidents/"+state.passport.incident_id:"";
  return <main><header><div><strong>ResQGrid</strong><h1>Incident response laboratory</h1></div><span className="badge">SIMULATION ONLY</span></header>
    <p>Fictional evidence, route costs and units. No real emergency or traffic connection.</p>
    <section><h2>1. Synthetic incident</h2><label>Seed <input type="number" min={0} max={2147483647} value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
      <button disabled={busy} onClick={()=>run(async()=>{setRec(null);setState(null);setReason("");const session=await api<{session_id:string}>("sessions",{});setSid(session.session_id);const prefix="sessions/"+session.session_id;const generated=await api<{events:Observation[]}>(prefix+"/generate",{seed});for(const event of generated.events){const s=await api<Snapshot>(prefix+"/incidents",event);setState(s)}})}>Generate and ingest</button></section>
    {error&&<p role="alert" className="error">{error}</p>}
    {state&&<><section><h2>2. Incident passport</h2><p>{state.passport.incident_id} · Simulated t={state.sim_s}s · Revision {state.revision}</p>
    <table><thead><tr><th>Observable field</th><th>Value</th><th>Evidence status</th></tr></thead><tbody>{Object.entries(state.passport.assertions).map(([field,a])=><tr key={field}><td>{field}</td><td>{a.value===null?"Unknown":String(a.value)}</td><td>{a.status}<small>{a.evidence_ids.join(", ")}</small></td></tr>)}</tbody></table>
    <p>Required fictional capabilities: {state.slots.map(s=>s.required_tags.join(" + ")).join("; ")||"Awaiting review"}</p>{state.review_reason&&<p>{state.review_reason}</p>}</section>
    <section><h2>3. Recommendation</h2><button disabled={busy||!!state.assignment} onClick={()=>run(async()=>setRec(await api<Recommendation>(incidentPath+"/recommend",{expected_revision:state.revision})))}>Calculate eligible routes</button>
    {rec&&<><p>{rec.status} — {rec.reason}</p><table><thead><tr><th>Unit</th><th>Eligibility / explanation</th><th>Estimated simulated seconds</th></tr></thead><tbody>{rec.candidates.map(c=><tr key={c.unit_id}><td>{c.unit_id}</td><td>{c.reason}{c.path&&<small>{c.path.join(" → ")}</small>}</td><td>{c.eta_s??"—"}</td></tr>)}</tbody></table>{rec.selected&&<p>Selected: <strong>{rec.selected.unit_id}</strong> ({rec.selected.eta_s}s)</p>}</>}</section>
    <section><h2>4. Simulated dispatcher confirmation</h2>{state.assignment?<p>Reserved {state.assignment.unit_id} — {state.assignment.state}; route {state.assignment.route.join(" → ")}</p>:<><label>Review reason <input value={reason} maxLength={200} onChange={e=>setReason(e.target.value)}/></label><button disabled={busy||!rec?.selected||!reason.trim()} onClick={()=>run(async()=>{if(!rec)return;setState(await api<Snapshot>(incidentPath+"/confirm",{recommendation_id:rec.recommendation_id,expected_revision:rec.revision,confirmation_key:"review-"+rec.recommendation_id,reason}))})}>Confirm simulation reservation</button></>}</section>
    <section><h2>Audit timeline</h2><ol>{state.audit.map(a=><li key={a.revision}>#{a.revision} · {a.sim_s}s · {a.kind}</li>)}</ol></section></>}
  </main>
}

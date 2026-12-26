"use client";

import { useState } from "react";

type Observation = {event_id:string;incident_id:string;source_id:string;source_kind:string;field:string;value:string|number|boolean;occurred_s:number;received_s:number};
type Assertion = {status:string;value:string|number|boolean|null;evidence_ids:string[]};
type Candidate = {unit_id:string;eligible:boolean;reason:string;path:string[]|null;eta_s:number|null;travel_s:number|null};
type Snapshot = {
  revision:number;sim_s:number;
  passport:{incident_id:string;provenance:string;assertions:Record<string,Assertion>;severity_estimate:Assertion & {basis:string}};
  observations:Observation[];
  slots:{slot_id:string;required_tags:string[]}[];
  review_reason:string|null; re_review_needed:boolean;
  assignment:{unit_id:string;state:string;eta_s:number;route:string[];reason:string}|null;
  units:{unit_id:string;state:string;tags:string[];ready:boolean|null}[];
  audit:{revision:number;kind:string;sim_s:number;incident_id?:string;event_id?:string;unit_id?:string;reason?:string}[];
};
type Recommendation = {revision:number;recommendation_id:string;status:string;reason:string;selected:Candidate|null;candidates:Candidate[]};

async function api<T>(path:string, data?:unknown):Promise<T> {
  const response=await fetch("/api/"+path, {
    method:data===undefined?"GET":"POST",
    headers:{"Content-Type":"application/json"},
    body:data===undefined?undefined:JSON.stringify(data),
    cache:"no-store"
  });
  const result=await response.json().catch(()=>null);
  if(!response.ok) {
    const message=result?.message??result?.detail;
    throw new Error(typeof message==="string"?message:"Request failed (HTTP "+response.status+")");
  }
  if(result===null) throw new Error("Server returned no JSON");
  return result as T;
}

const display = (v: Assertion["value"]) => v===null?"Unknown":String(v);

export default function Home(){
  const [seed,setSeed]=useState(42);
  const [activeSeed,setActiveSeed]=useState<number|null>(null);
  const [sid,setSid]=useState("");
  const [state,setState]=useState<Snapshot|null>(null);
  const [rec,setRec]=useState<Recommendation|null>(null);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const [reason,setReason]=useState("");
  async function run(action:()=>Promise<void>){
    setBusy(true);setError("");setNotice("");
    try{await action()}catch(e){setError(e instanceof Error?e.message:"Unknown error")}
    finally{setBusy(false)}
  }
  const incidentPath=state?"sessions/"+sid+"/incidents/"+state.passport.incident_id:"";

  async function generate(){
    if(!Number.isInteger(seed)||seed<0||seed>2147483647)throw new Error("Enter a whole-number seed in the allowed range.");
    const session=await api<{session_id:string}>(sid?"sessions/"+sid+"/reset":"sessions",{});
    setSid(session.session_id);setState(null);setRec(null);setReason("");setActiveSeed(seed);
    const prefix="sessions/"+session.session_id;
    const generated=await api<{events:Observation[]}>(prefix+"/generate",{seed});
    for(const event of generated.events) {
      setState(await api<Snapshot>(prefix+"/incidents",event));
    }
    setNotice("Synthetic replay completed.");
  }

  return <main>
    <header><div><strong>ResQGrid</strong><h1>Incident response laboratory</h1></div><span className="badge">SIMULATION ONLY</span></header>
    <p>Fictional evidence, capability requirements, route costs and units. No real emergency or traffic connection.</p>
    <section>
      <h2>1. Synthetic incident</h2>
      <label>Seed <input type="number" min={0} max={2147483647} step={1} value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
      <button disabled={busy} onClick={()=>run(generate)}>{sid?"Reset and replay":"Generate and ingest"}</button>
      {activeSeed!==null&&<p>Active scenario seed: {activeSeed}. Timestamp values are synthetic scenario seconds, not wall time.</p>}
      {state&&<button disabled={busy} onClick={()=>run(async()=>{
        const alarm=state.observations.find(e=>e.field==="alarm");
        if(!alarm)throw new Error("No alarm to replay");
        const result=await api<Snapshot>("sessions/"+sid+"/incidents",alarm);
        setState(result);
        setNotice(result.revision===state.revision?"Duplicate alarm: existing case preserved; revision unchanged.":"State changed; refresh recommendation.");
        if(result.revision!==state.revision)setRec(null);
      })}>Replay duplicate alarm</button>}
    </section>
    {error&&<p role="alert" className="error">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {state&&<>
      <section>
        <h2>2. Incident passport</h2>
        <p>{state.passport.incident_id} | Simulated t={state.sim_s}s | Revision {state.revision} | {state.passport.provenance}</p>
        <table><thead><tr><th>Field</th><th>Value</th><th>Evidence status</th></tr></thead><tbody>
          {Object.entries(state.passport.assertions).map(([field,a])=><tr key={field}><td>{field}</td><td>{display(a.value)}</td><td>{a.status}<small>{a.evidence_ids.join(", ")}</small></td></tr>)}
        </tbody></table>
        <p><strong>Estimated severity (evidence-only proxy):</strong> {display(state.passport.severity_estimate.value)} — {state.passport.severity_estimate.status}</p>
        <small>{state.passport.severity_estimate.basis}. Evidence: {state.passport.severity_estimate.evidence_ids.join(", ")||"None"}</small>
        <p>Required fictional capabilities: {state.slots.map(s=>s.required_tags.join(" + ")).join("; ")||"Awaiting review"}</p>
        {state.review_reason&&<p>{state.review_reason}</p>}
        <h3>Supporting observations</h3>
        <table><thead><tr><th>Field / observed value</th><th>Source</th><th>Occurred / received</th></tr></thead><tbody>
          {state.observations.map(e=><tr key={e.event_id}><td>{e.field}: {String(e.value)}<small>{e.event_id}</small></td><td>{e.source_kind}<small>{e.source_id}</small></td><td>{e.occurred_s}s / {e.received_s}s</td></tr>)}
        </tbody></table>
      </section>
      <section>
        <h2>3. Resource recommendation</h2>
        <table><thead><tr><th>Fictional unit</th><th>State / readiness</th><th>Fictional tags</th></tr></thead><tbody>
          {state.units.map(u=><tr key={u.unit_id}><td>{u.unit_id}</td><td>{u.state} / {u.ready===null?"unknown":u.ready?"ready":"not ready"}</td><td>{u.tags.join(", ")}</td></tr>)}
        </tbody></table>
        <button disabled={busy||!!state.assignment} onClick={()=>run(async()=>setRec(await api<Recommendation>(incidentPath+"/recommend",{expected_revision:state.revision})))}>Calculate eligible routes</button>
        {rec&&<>
          <p>{rec.status} — {rec.reason}</p>
          <table><thead><tr><th>Unit</th><th>Eligibility / explanation</th><th>Simulated ETA</th></tr></thead><tbody>
            {rec.candidates.map(c=><tr key={c.unit_id}><td>{c.unit_id}</td><td>{c.reason}{c.path&&<small>{c.path.join(" → ")}</small>}</td><td>{c.eta_s===null?"—":c.eta_s+"s"}{c.travel_s!==null&&c.eta_s!==null&&<small>{c.travel_s}s travel + {c.eta_s-c.travel_s}s turnout</small>}</td></tr>)}
          </tbody></table>
          {rec.selected&&<p>Selected: <strong>{rec.selected.unit_id}</strong> ({rec.selected.eta_s}s)</p>}
        </>}
      </section>
      <section>
        <h2>4. Simulated dispatcher confirmation</h2>
        {state.assignment?<><p>Reserved {state.assignment.unit_id} — {state.assignment.state}; route {state.assignment.route.join(" → ")}</p><p>Review: {state.assignment.reason}</p>{state.re_review_needed&&<p>New evidence requires simulated re-review; existing reservation retained.</p>}</>:<>
          <label>Review reason <input value={reason} maxLength={200} onChange={e=>setReason(e.target.value)}/></label>
          <button disabled={busy||!rec?.selected||rec.revision!==state.revision||!reason.trim()} onClick={()=>run(async()=>{
            if(!rec)return;
            setState(await api<Snapshot>(incidentPath+"/confirm",{recommendation_id:rec.recommendation_id,expected_revision:rec.revision,confirmation_key:"review-"+rec.recommendation_id,reason}));
          })}>Confirm simulation reservation</button>
        </>}
      </section>
      <section>
        <h2>Audit timeline</h2>
        <ol>{state.audit.map(a=><li key={a.revision}>#{a.revision} | {a.sim_s}s | {a.kind}{a.unit_id?" | "+a.unit_id:""}{a.event_id&&<small>{a.event_id}</small>}{a.reason&&<small>{a.reason}</small>}</li>)}</ol>
      </section>
    </>}
  </main>
}

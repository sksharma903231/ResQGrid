"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

type Observation = {event_id:string;incident_id:string;source_id:string;source_kind:string;field:string;value:string|number|boolean;occurred_s:number;received_s:number};
type Assertion = {status:string;value:string|number|boolean|null;evidence_ids:string[];alternatives?:{value:string|number|boolean;event_id:string;source_id:string}[]};
type Requirement = {tag:string;status:string;reason:string;evidence_ids:string[]};
type History = {revision:number;sim_s:number;changed_fields:string[];severity_estimate:Assertion;resource_requirements:Requirement[];requirements_changed:boolean};
type Candidate = {unit_id:string;eligible:boolean;reason:string;path:string[]|null;eta_s:number|null;travel_s:number|null};
type Snapshot = {
  revision:number;sim_s:number;
  passport:{incident_id:string;provenance:string;assertions:Record<string,Assertion>;severity_estimate:Assertion & {basis:string};resource_requirements?:Requirement[];missing_information?:string[];policy_version?:string};
  progression?:{scenario_id:string;step_s:number;horizon_s:number;mode:string};
  revision_history?:History[];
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
  const [scenario,setScenario]=useState("legacy");
  const [catalog,setCatalog]=useState<{id:string;label:string}[]>([]);
  const [catalogError,setCatalogError]=useState("");
  useEffect(()=>{let active=true;api<{scenarios:{id:string;label:string}[]}>("scenarios").then(result=>{
    if(active)setCatalog(result.scenarios);
  }).catch(()=>{if(active)setCatalogError("Scenario catalog unavailable; legacy fixture remains available.")});return()=>{active=false}},[]);
  async function run(action:()=>Promise<void>){
    setBusy(true);setError("");setNotice("");
    try{await action()}catch(e){setError(e instanceof Error?e.message:"Unknown error")}
    finally{setBusy(false)}
  }
  const incidentPath=state?"sessions/"+sid+"/incidents/"+state.passport.incident_id:"";

  async function generate(){
    if(!Number.isInteger(seed)||seed<0||seed>2147483647)throw new Error("Enter a whole-number seed in the allowed range.");
    if(scenario!=="legacy"){
      const session=await api<{session_id:string;snapshot:Snapshot}>("scenario-sessions",{scenario_id:scenario,seed,replace_session_id:sid||null});
      setSid(session.session_id);setState(session.snapshot);setRec(null);setReason("");setActiveSeed(seed);
      setNotice("Synthetic scenario initialized. Clock paused between manual steps.");return;
    }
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
    <header><div><strong>ResQGrid</strong><h1>Incident response laboratory</h1></div><span className="badge">SIMULATION ONLY</span></header><p><Link href="/coverage">Coverage dispatch laboratory</Link></p>
    <p>Fictional evidence, capability requirements, route costs and units. No real emergency or traffic connection.</p><p><a href="/joint">Open joint dispatch laboratory →</a></p>
    <section>
      <h2>1. Synthetic incident</h2>
      <label>Scenario <select value={scenario} disabled={busy} onChange={e=>setScenario(e.target.value)}><option value="legacy">Phase 2A fixed fixture</option>{catalog.map(f=><option key={f.id} value={f.id}>{f.label}</option>)}</select></label>
      {catalogError&&<p role="alert">{catalogError}</p>}
      <label>Seed <input type="number" min={0} max={2147483647} step={1} value={seed} onChange={e=>setSeed(Number(e.target.value))}/></label>
      <button disabled={busy} onClick={()=>run(generate)}>{sid?"Reset and replay":"Generate and ingest"}</button>
      {activeSeed!==null&&<p>Active scenario seed: {activeSeed}. Timestamp values are synthetic scenario seconds, not wall time.</p>}
      {state?.progression&&<><p>Active scenario: {catalog.find(f=>f.id===state.progression?.scenario_id)?.label||state.progression.scenario_id} | {state.sim_s}s / {state.progression.horizon_s}s | {state.sim_s===state.progression.horizon_s?"Horizon reached":"Paused between steps"}</p>
      <button disabled={busy||state.sim_s>=state.progression.horizon_s} onClick={()=>run(async()=>{
        const next=await api<Snapshot>("sessions/"+sid+"/step",{expected_revision:state.revision});
        setState(next);setNotice("Simulation advanced; evidence and requirements re-evaluated.");
      })}>Advance {state.progression.step_s} seconds</button></>}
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
          {Object.entries(state.passport.assertions).map(([field,a])=><tr key={field}><td>{field}</td><td>{display(a.value)}{a.alternatives?.map(h=><small key={h.event_id}>Reported hypothesis: {String(h.value)} ({h.source_id})</small>)}</td><td>{a.status}<small>{a.evidence_ids.join(", ")}</small></td></tr>)}
        </tbody></table>
        <p><strong>Estimated severity (evidence-only proxy):</strong> {display(state.passport.severity_estimate.value)} — {state.passport.severity_estimate.status}</p>
        <small>{state.passport.severity_estimate.basis}. Evidence: {state.passport.severity_estimate.evidence_ids.join(", ")||"None"}</small>
        <p>Required fictional capabilities: {state.slots.map(s=>s.required_tags.join(" + ")).join("; ")||"Awaiting review"}</p>
        {state.passport.resource_requirements&&<><h3>Capability evidence — {state.passport.policy_version}</h3><ul>{state.passport.resource_requirements.map(r=><li key={r.tag}><strong>{r.tag}: {r.status}</strong> — {r.reason}<small>{r.evidence_ids.join(", ")||"No admitted evidence"}</small></li>)}</ul>
        <p>Missing, stale or conflicting information: {state.passport.missing_information?.join(", ")||"None in this model"}</p></>}
        {state.review_reason&&<p>{state.review_reason}</p>}
        <h3>Supporting observations</h3>
        <table><thead><tr><th>Field / observed value</th><th>Source</th><th>Occurred / received</th></tr></thead><tbody>
          {state.observations.map(e=><tr key={e.event_id}><td>{e.field}: {String(e.value)}<small>{e.event_id}</small></td><td>{e.source_kind}<small>{e.source_id}</small></td><td>{e.occurred_s}s / {e.received_s}s</td></tr>)}
        </tbody></table>
      </section>
      {state.revision_history&&<section><h2>Incident passport revisions</h2><table><thead><tr><th>Time / revision</th><th>Activity estimate</th><th>Requirement decision</th><th>Changed evidence fields</th></tr></thead><tbody>{state.revision_history.map(h=><tr key={h.revision}><td>{h.sim_s}s / #{h.revision}</td><td>{display(h.severity_estimate.value)}</td><td>{h.resource_requirements.map(r=>r.tag+": "+r.status).join("; ")}{h.requirements_changed&&<small>Requirement decision changed</small>}</td><td>{h.changed_fields.join(", ")||"No value/status change"}</td></tr>)}</tbody></table></section>}
      <section>
        <h2>3. Resource recommendation</h2>
        <table><thead><tr><th>Fictional unit</th><th>State / readiness</th><th>Fictional tags</th></tr></thead><tbody>
          {state.units.map(u=><tr key={u.unit_id}><td>{u.unit_id}</td><td>{u.state} / {u.ready===null?"unknown":u.ready?"ready":"not ready"}</td><td>{u.tags.join(", ")}</td></tr>)}
        </tbody></table>
        <button disabled={busy||!!state.assignment} onClick={()=>run(async()=>setRec(await api<Recommendation>(incidentPath+"/recommend",{expected_revision:state.revision})))}>Calculate eligible routes</button>
        {rec&&<>
          <p>Decision at revision {rec.revision}. {rec.revision!==state.revision?"Historical recommendation — current evidence or resource state has changed.":"Current recommendation."}</p>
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

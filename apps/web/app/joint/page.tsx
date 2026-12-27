"use client";

import {useState} from "react";
import Link from "next/link";

type Assertion={value:string|number|boolean|null;status:string;evidence_ids:string[]};
type Observation={event_id:string;field:string;value:string|number|boolean;source_id:string;source_kind:string;occurred_s:number;received_s:number};
type Requirement={tag:string;status:string;reason:string;evidence_ids:string[]};
type Slot={slot_id:string;required_tags:string[];state:string;high:boolean;evidence_ids:string[]};
type Reservation={incident_id:string;slot_id:string;unit_id:string;eta_s:number;path:string[];current_requirement?:boolean;revision:number;strategy:string;reason:string};
type Case={incident_id:string;scenario_id:string;evidence_revision:number;passport:{assertions:Record<string,Assertion>;severity_estimate:Assertion;resource_requirements:Requirement[];missing_information:string[]};observations:Observation[];requirements:Slot[];capability_counts:Record<string,{required:number;reserved:number;pending:number;review:number}>;review_reason:string|null;reservations:Reservation[];re_review_needed:boolean;history:{sim_s:number;evidence_revision:number;resource_requirements:Requirement[]}[]};
type Unit={unit_id:string;state:string;ready:boolean|null;tags:string[];node:string;turnout_s:number};
type Snapshot={revision:number;sim_s:number;step_s:number;horizon_s:number;policy_version:string;incidents:Case[];units:Unit[];audit:{revision:number;sim_s:number;kind:string;reason?:string;partial?:boolean;reservations?:Reservation[]}[]};
type Candidate={unit_id:string;eligible:boolean;eta_s:number|null;distance_sq_m2:number;path:string[]|null;decision:string};
type Decision={incident_id:string;slot_id:string;required_tags:string[];high:boolean;evidence_ids:string[];selected:Candidate|null;candidates:Candidate[];unmet:boolean};
type Strategy="A"|"B"|"C"|"D";
type Plan={strategy:Strategy;label:string;status:string;algorithm:string;objective:{high_priority_unmet:number;total_unmet:number;incidents_with_unmet:number;total_eta_s:number;specialist_on_base:number};search_nodes:number;work_limit:number;decisions:Decision[]};
type Comparison={revision:number;recommendation_id:string;policy_version:string;plans:Record<Strategy,Plan>;reviews:{incident_id:string;reason:string;withheld_confirmed_slots:string[]}[]};
const strategies:Strategy[]=["A","B","C","D"];

async function api<T>(path:string,data?:unknown):Promise<T>{
  const r=await fetch("/api/joint-sessions"+path,{method:data===undefined?"GET":"POST",headers:{"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data),cache:"no-store"});
  const out=await r.json().catch(()=>null);
  if(!r.ok)throw new Error(typeof out?.message==="string"?out.message:typeof out?.detail==="string"?out.detail:"Request failed ("+r.status+")");
  return out as T;
}

export default function Joint(){
  const [seed,setSeed]=useState(42),[sid,setSid]=useState(""),[snap,setSnap]=useState<Snapshot|null>(null);
  const [comparison,setComparison]=useState<Comparison|null>(null),[strategy,setStrategy]=useState<Strategy>("D");
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
  const [reason,setReason]=useState(""),[partial,setPartial]=useState(false);
  const active=comparison?.revision===snap?.revision;
  const plan=comparison?.plans[strategy];
  const partialRequired=Boolean(comparison?.reviews.length||plan?.objective.total_unmet);
  const count=plan?.decisions.filter(d=>d.selected).length??0;
  const caseName=(id:string)=>snap?.incidents.find(c=>c.incident_id===id)?.scenario_id??id;
  async function run(fn:()=>Promise<void>){setBusy(true);setError("");setNotice("");try{await fn()}catch(e){setError(e instanceof Error?e.message:"Request failed")}finally{setBusy(false)}}
  async function start(){
    if(!Number.isInteger(seed)||seed<0||seed>2147483647)throw new Error("Enter a valid integer seed.");
    const r=await api<{session_id:string;snapshot:Snapshot}>("",{seed,replace_session_id:sid||null});
    setSid(r.session_id);setSnap(r.snapshot);setComparison(null);setReason("");setPartial(false);setNotice("Joint scenario initialized");
  }
  async function step(){
    if(!snap)return;
    setSnap(await api<Snapshot>("/"+sid+"/step",{expected_revision:snap.revision}));setPartial(false);setNotice("Simulation advanced");
  }
  async function refresh(){
    if(!snap)return;
    setComparison(await api<Comparison>("/"+sid+"/compare",{expected_revision:snap.revision}));setPartial(false);setNotice("Compared four strategies on identical evidence and fleet");
  }
  async function confirm(){
    if(!snap||!comparison||!active||!reason.trim())return;
    setSnap(await api<Snapshot>("/"+sid+"/confirm",{expected_revision:snap.revision,recommendation_id:comparison.recommendation_id,strategy,confirmation_key:"review-"+comparison.revision+"-"+strategy,reason,allow_partial:partial}));
    setNotice("Simulated bundle reserved");setPartial(false);setReason("");
  }
  return <main className="joint-main">
    <header><div><strong>ResQGrid</strong><h1>Joint dispatch laboratory</h1></div><span className="badge">SIMULATION ONLY</span></header><p><Link href="/coverage">Coverage dispatch laboratory</Link></p>
    <p><Link href="/incident">← Single-incident laboratory</Link></p>
    <p>Fictional residential and warehouse incidents share a synthetic fleet and road graph. No actual dispatch or traffic control.</p>
    <section>
      <h2>Scenario and clock</h2>
      <label>Seed <input type="number" min={0} max={2147483647} value={seed} onChange={e=>setSeed(e.target.valueAsNumber)} disabled={busy}/></label>
      <button disabled={busy} onClick={()=>run(start)}>{snap?"Reset joint scenario":"Start joint scenario"}</button>
      {snap&&<><button disabled={busy||snap.sim_s>=snap.horizon_s} onClick={()=>run(step)}>Advance {snap.step_s} seconds</button><p>Simulated t={snap.sim_s}s / {snap.horizon_s}s · Revision {snap.revision} · {snap.policy_version}</p></>}
      {error&&<p role="alert" className="error">{error}</p>}<p role="status">{notice}</p>
    </section>
    {snap&&<>
      <div className="joint-incidents">
      {snap.incidents.map(c=><section key={c.incident_id} data-testid="joint-incident">
        <h2>{c.scenario_id}</h2><small>{c.incident_id} · Evidence revision {c.evidence_revision}</small>
        <p>{c.passport.severity_estimate.value??"Unknown ordinal activity"} — {c.passport.severity_estimate.status}</p>
        {c.review_reason&&<p className="warning">{c.review_reason}</p>}
        {c.re_review_needed&&<p className="warning">Evidence changed. Existing reservations retained; re-review required.</p>}
        <h3>Fictional requirement slots</h3>{Object.entries(c.capability_counts).map(([tag,v])=><p key={tag}>{tag}: {v.required} required · {v.reserved} reserved · {v.pending} pending · {v.review} review-held</p>)}
        {c.requirements.length===0&&<p>No confirmed routable slot.</p>}
        <ul>{c.requirements.map(s=><li key={s.slot_id}>{s.slot_id}: {s.required_tags.join(" + ")} · {s.state} {s.high?"· High reported activity":""}<small>Evidence: {s.evidence_ids.join(", ")||"None"}</small></li>)}</ul>
        {c.passport.resource_requirements.map(r=><p key={r.tag}>{r.tag}: <strong>{r.status}</strong><small>{r.reason} · Evidence: {r.evidence_ids.join(", ")||"None"}</small></p>)}
        <h3>Confirmed reservations</h3>
        {c.reservations.length===0?<p>None</p>:<ul>{c.reservations.map(r=><li key={r.slot_id}>{r.unit_id} → {r.slot_id}, ETA {r.eta_s}s · {r.current_requirement?"Current slot":"Retained, no current slot"}<small>{r.path.join(" → ")} · {r.strategy} · {r.reason}</small></li>)}</ul>}
        <details><summary>Passport &amp; evidence ({c.observations.length} observations)</summary>
          <table><thead><tr><th>Field</th><th>Value / status</th></tr></thead><tbody>{Object.entries(c.passport.assertions).map(([k,a])=><tr key={k}><td>{k}</td><td>{a.value===null?"Unknown":String(a.value)} · {a.status}<small>{a.evidence_ids.join(", ")}</small></td></tr>)}</tbody></table>
          <table><thead><tr><th>Observation</th><th>Source / time (s)</th></tr></thead><tbody>{c.observations.map(o=><tr key={o.event_id}><td>{o.field}: {String(o.value)}<small>{o.event_id}</small></td><td>{o.source_kind} / {o.source_id}<small>{o.occurred_s} / {o.received_s}</small></td></tr>)}</tbody></table>
          <h3>Evidence revision history</h3>{c.history.map(h=><p key={h.evidence_revision}>t={h.sim_s}s: {h.resource_requirements.map(r=>r.tag+" "+r.status).join("; ")}</p>)}
        </details>
      </section>)}</div>
      <section><h2>Shared fleet</h2><table><thead><tr><th>Unit</th><th>State / ready</th><th>Capabilities</th><th>Location / turnout</th></tr></thead><tbody>{snap.units.map(u=><tr key={u.unit_id}><td>{u.unit_id}</td><td>{u.state} / {String(u.ready??"unknown")}</td><td>{u.tags.join(", ")}</td><td>{u.node} / {u.turnout_s}s</td></tr>)}</tbody></table></section>
      <section><h2>Strategy comparison</h2><button disabled={busy} onClick={()=>run(refresh)}>Compare A–D</button>
        {comparison&&<><p>Decision revision {comparison.revision} — {active?"Current comparison":"Historical comparison; refresh required"}. Objective counts new eligible slots only; review-held demand shown separately.</p>
        {comparison.reviews.map(r=><p className="warning" key={r.incident_id}>{caseName(r.incident_id)}: {r.reason} · Withheld confirmed slots: {r.withheld_confirmed_slots.join(", ")||"none"}</p>)}
        <table data-testid="comparison-table"><thead><tr><th>Strategy</th><th>High unmet</th><th>Total unmet</th><th>Incomplete incidents</th><th>Sum ETA (s)</th><th>Specialist on base</th><th>Status</th></tr></thead>
          <tbody>{strategies.map(s=>{const p=comparison.plans[s];return <tr key={s}><td><label><input type="radio" name="strategy" checked={strategy===s} disabled={busy} onChange={()=>{setStrategy(s);setPartial(false)}}/>{s} · {p.label}</label></td><td>{p.objective.high_priority_unmet}</td><td>{p.objective.total_unmet}</td><td>{p.objective.incidents_with_unmet}</td><td>{p.objective.total_eta_s}</td><td>{p.objective.specialist_on_base}</td><td>{p.status}<small>{p.search_nodes? p.search_nodes+" search nodes":""}</small></td></tr>})}</tbody></table>
        <p>Compare lexicographically from left to right (lower is better); final tie by canonical slot and unit IDs. ETAs are synthetic, not physical response times.</p>
        {plan&&<><h3>Strategy {strategy}: {plan.label}</h3><small>{plan.algorithm} · {comparison.policy_version}</small>
          {!plan.decisions.length&&<p>No pending allocatable slots.</p>}
          {plan.decisions.map(d=><div className="decision" key={d.incident_id+"/"+d.slot_id}>
            <strong>{caseName(d.incident_id)} / {d.slot_id}: {d.selected?d.selected.unit_id+" · "+d.selected.eta_s+"s":"UNMET"}</strong>
            <small>{d.required_tags.join(" + ")} · Evidence: {d.evidence_ids.join(", ")}</small>
            {d.selected&&<p>Route: {d.selected.path?.join(" → ")}</p>}
            <details><summary>Eligible and rejected alternatives</summary><table><thead><tr><th>Unit</th><th>Eligible</th><th>ETA (s)</th><th>Distance² (m²)</th><th>Decision</th></tr></thead><tbody>{d.candidates.map(c=><tr key={c.unit_id}><td>{c.unit_id}</td><td>{c.eligible?"Yes":"No"}</td><td>{c.eta_s??"—"}</td><td>{c.distance_sq_m2}</td><td>{c.decision}</td></tr>)}</tbody></table></details>
          </div>)}
          <h3>Simulated dispatcher confirmation</h3>
          <label>Review reason <input maxLength={200} value={reason} disabled={busy} onChange={e=>setReason(e.target.value)}/></label>
          {partialRequired&&<label className="warning"><input type="checkbox" checked={partial} onChange={e=>setPartial(e.target.checked)} disabled={busy}/> Explicitly accept partial fulfillment / review-held demand</label>}
          <button disabled={busy||!active||!count||!reason.trim()||(partialRequired&&!partial)} onClick={()=>run(confirm)}>Confirm simulated bundle ({count})</button>
        </>}
      </>}
      </section>
      <section><h2>Audit timeline</h2>{snap.audit.filter(a=>a.kind!=="OBSERVATION_ACCEPTED").map(a=><p key={a.revision}>#{a.revision} · {a.sim_s}s · {a.kind}{a.partial?" · PARTIAL":""}{a.reservations?.map(r=>" · "+r.unit_id+" → "+caseName(r.incident_id)+"/"+r.slot_id)} {a.reason}</p>)}<details><summary>All audit events ({snap.audit.length})</summary><pre>{JSON.stringify(snap.audit,null,2)}</pre></details></section>
    </>}
  </main>
}

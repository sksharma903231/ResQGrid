"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import "../simulator.css";

type Point = [number, number];
type Setup = {
  horizon_s: number; scenarios: { id: string; label: string }[]; sites: Record<string, string>;
  nodes: Record<string, Point>; latlon: Record<string, Point>; roads: [string, string][];
  stations: { node: string; label: string }[]; fleet: { id: string; node: string; tags: string[] }[];
  coverage_sites: { node: string; weight: number }[]; snapshot_at: string;
};
type Evidence = { value: string | boolean | number | null; status: string; alternatives?: { value: string }[] };
type Fleet = { id: string; tags: string[]; state: string; position_m: Point };
type Traffic = { phase: string; green: string[]; queues: Record<string, number>; wait_s: { emergency: number; civilian: number } };
type Route = { unit_id: string; path: string[]; depart_s: number; arrive_s: number; signal_enter_s?: number; signal_pass_s?: number };
type Frame = {
  time_s: number;
  incident: { node: string; passport: { assertions: Record<string, Evidence> }; requirements: { slot_id: string; required_tags: string[]; state: string }[]; review_reason: string | null };
  fleet: Fleet[]; routes: Route[];
  recommendation: { assignments: { slot: string; unit: string; eta_s: number; path: string[] }[]; can_confirm: boolean } | null;
  coverage: { covered_weight: number; backup_weight: number; weight: number; rows: { node: string; n: number }[] };
  timeline: { time_s: number; kind: string; text: string; value: string | boolean | number | null }[];
  traffic: { node: string; normal: Traffic; priority: Traffic };
};

const readable = (value: string) => value.toLowerCase().replaceAll("_", " ");
const displayState = (unit: Fleet, route: Route | undefined, now: number) =>
  route?.signal_enter_s !== undefined && route.signal_pass_s !== undefined &&
  now >= route.signal_enter_s && now < route.signal_pass_s ? "Waiting at signal" : readable(unit.state);
const capabilities: Record<string, string> = { CAP_BASE: "Base response", CAP_SUPPORT_A: "Specialist support" };
const fieldLabels: Record<string, string> = { cause: "Suspected cause", scale: "Reported scale", activity_proxy: "Activity", hazard: "Hazards", power_state: "Power status", occupancy_report: "Occupancy", evacuation_status: "Evacuation" };

async function getData<T>(input?: { scenario: string; time_s: number; confirmations: number[] }, signal?: AbortSignal): Promise<T> {
  const response = await fetch("/api/simulator", { cache: "no-store", signal,
    ...(input && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input) }) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.message ?? "Simulation request failed");
  return data;
}

function MapView({ setup, frame, scenario }: { setup: Setup; frame?: Frame; scenario: string }) {
  const [zoom, setZoom] = useState(1);
  const [focus, setFocus] = useState<{ label: string; point: Point; text: string }>();
  const incident = frame?.incident.node ?? setup.sites[scenario];
  const xs = Object.values(setup.nodes).map(p => p[0]);
  const ys = Object.values(setup.nodes).map(p => p[1]);
  const minX = Math.min(...xs) - 52, maxX = Math.max(...xs) + 52;
  const minY = Math.min(...ys) - 55, maxY = Math.max(...ys) + 55;
  const center = focus?.point ?? [(minX + maxX) / 2, (minY + maxY) / 2];
  const w = (maxX - minX) / zoom, h = (maxY - minY) / zoom;
  const fleet = frame?.fleet ?? setup.fleet.map(u => ({ id: u.id, tags: u.tags, state: "AVAILABLE", position_m: setup.nodes[u.node] }));
  const paths = [
    ...(frame?.routes ?? []).map(r => ({ path: r.path, unit_id: r.unit_id, confirmed: true })),
    ...(frame?.recommendation?.assignments ?? []).map(r => ({ path: r.path, unit_id: r.unit, confirmed: false })),
  ];
  const coords = (path: string[]) => path.map(node => { const [x, y] = setup.nodes[node]; return `${x},${-y}`; }).join(" ");
  const marker = (point: Point, label: string, text: string, kind: string, content: React.ReactNode) =>
    <g className={`map-marker ${kind}`} transform={`translate(${point[0]} ${-point[1]})`}
      role="button" tabIndex={0} aria-label={label} onClick={() => setFocus({ label, point, text })}
      onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setFocus({ label, point, text }); } }}>
      <circle r="22" className="marker-target" /><title>{label}</title>{content}
    </g>;
  return <section className="sim-map" aria-label="Hyderabad operations map">
    <header className="map-header"><div><h2>Hyderabad</h2><p>Bounded OpenStreetMap road network</p></div>
      <div className="map-actions"><button aria-label="Zoom out" onClick={() => setZoom(Math.max(1, zoom - .35))} disabled={zoom === 1}>−</button>
        <button aria-label="Zoom in" onClick={() => setZoom(Math.min(2.75, zoom + .35))} disabled={zoom >= 2.75}>+</button>
        <button onClick={() => { setZoom(1); setFocus(undefined); }}>Fit map</button></div>
    </header>
    <svg role="group" aria-label="Interactive Hyderabad road map" viewBox={`${(zoom === 1 ? (minX + maxX) / 2 : center[0]) - w / 2} ${-(zoom === 1 ? (minY + maxY) / 2 : center[1]) - h / 2} ${w} ${h}`}>
      <defs>
        <pattern id="map-grid" width="36" height="36" patternUnits="userSpaceOnUse"><path d="M 36 0 L 0 0 0 36" fill="none" stroke="#243747" strokeWidth="1" /></pattern>
      </defs>
      <rect x="-2000" y="-2000" width="4000" height="4000" fill="url(#map-grid)" />
      {frame?.coverage.rows.map(row => <circle key={row.node} cx={setup.nodes[row.node][0]} cy={-setup.nodes[row.node][1]} r="34"
        className={`coverage-orb ${row.n > 1 ? "backup" : row.n ? "covered" : "gap"}`}><title>{row.n} compatible ready units in range</title></circle>)}
      {setup.roads.map(([a, b]) => <polyline key={a + b} points={coords([a, b])} className="map-road-outline" />)}
      {setup.roads.map(([a, b]) => <polyline key={a + b} points={coords([a, b])} className="map-road" />)}
      {paths.map((r, i) => <polyline key={r.unit_id} points={coords(r.path)} className={`map-route ${r.confirmed ? "confirmed" : "proposed"} route-${i}`} />)}
      {setup.stations.map((s, i) => <g key={s.node}>{marker(setup.nodes[s.node], s.label, "Fictional station staging location on sourced roads.", "station",
        <><rect x="-13" y="-13" width="26" height="26" rx="5" /><text y="5" textAnchor="middle">S{i + 1}</text></>)}</g>)}
      {incident && marker(setup.nodes[incident], "Incident location", "Fictional incident location assigned to an OSM road node.", "incident",
        <><circle r="24" className="incident-halo" /><path d="M0 -12 L12 0 L0 12 L-12 0Z" /><text x="17" y="4">Incident</text></>)}
      {frame && marker([setup.nodes[frame.traffic.node][0] + 18, setup.nodes[frame.traffic.node][1] + 17], "Simulated traffic signal",
        "Fictional signal at the controlled approach. Inspect queues in Traffic below.", "junction",
        <><rect x="-8" y="-12" width="16" height="24" rx="5" /><circle r="4" fill={frame.traffic.priority.green.includes("east") ? "#57e3ab" : "#ff757d"} /></>)}
      {fleet.map((unit, index) => {
        const [x, y] = unit.position_m;
        const nearby = fleet.some(other => other.id !== unit.id && Math.hypot(x - other.position_m[0], y - other.position_m[1]) < 16);
        const offset = nearby ? (index === 0 ? -18 : 18) : 0;
        return <g key={unit.id}>{marker([x + offset, y - 17], `Vehicle ${unit.id}`, `${displayState(unit, frame?.routes.find(r => r.unit_id === unit.id), frame?.time_s ?? 0)} · ${unit.tags.map(t => capabilities[t] ?? t).join(", ")}`, "vehicle",
          <><line x1="0" y1="-9" x2={-offset} y2="-17" stroke="#9de5ff" strokeWidth="2" /><rect x="-15" y="-9" width="30" height="18" rx="5" /><text textAnchor="middle" y="4">{unit.id}</text></>)}</g>;
      })}
    </svg>
    <div className="map-orientation" aria-hidden="true"><span>↑ N</span></div>
    <div className="map-caption">
      {focus ? <p><strong>{focus.label}</strong> · {focus.text}</p> : <p><strong>Map layers</strong> · Stations, fleet, incidents, signals and residual coverage</p>}
      <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
    </div>
  </section>;
}

function DispatchPanel({ frame, onConfirm, busy }: { frame?: Frame; onConfirm: () => void; busy: boolean }) {
  const plan = frame?.recommendation;
  return <section className="sim-panel dispatch-panel">
    <h2>Dispatch</h2>
    {!frame && <p>Start the simulation to admit incident reports and calculate eligible routes.</p>}
    {frame && frame.routes.length > 0 && <><p className="dispatch-status">Confirmed by simulated dispatcher</p>
      {frame.routes.map(route => {
        const unit = frame.fleet.find(candidate => candidate.id === route.unit_id);
        return <div key={route.unit_id} className="dispatch-row">
          <b>{route.unit_id}</b><span>{unit ? displayState(unit, route, frame.time_s) : "Assigned"}</span>
          <small>Depart {route.depart_s}s · Arrival {route.arrive_s}s
            {route.signal_enter_s !== undefined && route.signal_pass_s !== undefined &&
              ` · Signal delay ${route.signal_pass_s - route.signal_enter_s}s`}</small>
        </div>;
      })}</>}
    {frame && (plan?.assignments.length ? <>
      <p className="proposal-note">{frame.routes.length ? "Follow-up recommendation" : "Review the proposed allocation."}</p>
      {plan.assignments.map(assignment => <div key={assignment.slot} className="dispatch-row">
        <b>{assignment.unit}</b><span>{assignment.slot}</span><small>{assignment.eta_s}s free-flow ETA</small>
      </div>)}
      <button className="sim-primary" disabled={!plan.can_confirm || busy} onClick={onConfirm}>Confirm simulated dispatch</button>
    </> : !frame.routes.length && <p>{frame.incident.review_reason ?? "Awaiting an eligible resource recommendation."}</p>)}
  </section>;
}

export default function Simulator() {
  const [setup, setSetup] = useState<Setup>();
  const [scenario, setScenario] = useState("residential");
  const [frame, setFrame] = useState<Frame>();
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(2);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const confirmations = useRef<number[]>([]);
  const reviewPaused = useRef(-1);
  const locked = useRef(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getData<Setup>(undefined, controller.signal).then(setSetup).catch(e => {
      if (!controller.signal.aborted) setError(String(e.message));
    });
    return () => controller.abort();
  }, [loadAttempt]);

  const now = frame?.time_s ?? 0;
  const end = setup?.horizon_s ?? 180;
  async function update(time: number, confirm: number[], start = false) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    try {
      const next = await getData<Frame>({ scenario, time_s: time, confirmations: confirm });
      confirmations.current = confirm;
      setFrame(next);
      if (start) setPlaying(true);
      if (next.recommendation?.can_confirm && reviewPaused.current !== confirm.length) {
        reviewPaused.current = confirm.length;
        setPlaying(false);
      }
      if (time === end) setPlaying(false);
    } catch (e) {
      setPlaying(false);
      setError(e instanceof Error ? e.message : "Simulation request failed");
    } finally {
      setBusy(false);
      locked.current = false;
    }
  }
  useEffect(() => {
    if (!playing || busy || now >= end) return;
    const timer = window.setTimeout(() => void update(Math.min(end, now + 1), confirmations.current), 1000 / speed);
    return () => window.clearTimeout(timer);
  });
  function reset() {
    setPlaying(false);
    confirmations.current = [];
    reviewPaused.current = -1;
    setFrame(undefined);
    setError("");
  }
  const assertions = frame?.incident.passport.assertions;
  const traffic = frame?.traffic;
  return <main className="simulator">
    <header className="sim-top">
      <div><p className="sim-kicker">ResQGrid</p><h1>Emergency Command Centre</h1></div>
      <div className="top-actions"><span className="sim-badge"><i /> Simulation only</span>
        {process.env.NEXT_PUBLIC_RESQGRID_PREVIEW !== "1" &&
          <details className="advanced"><summary>Advanced labs</summary>
            <div><Link href="/incident">Incident intelligence</Link><Link href="/joint">Joint dispatch</Link>
              <Link href="/coverage">Coverage analysis</Link><Link href="/traffic">Traffic replay</Link></div>
          </details>}
      </div>
    </header>
    <div className="sim-toolbar" aria-label="Simulation controls">
      <label>Scenario<select value={scenario} disabled={Boolean(frame) || busy} onChange={e => setScenario(e.target.value)}>
        {(setup?.scenarios ?? [{ id: "residential", label: "High-rise residential" }]).map(s => <option key={s.id} value={s.id}>{s.label}</option>)}
      </select></label>
      {frame ? <div className="sim-controls">
        <button onClick={() => setPlaying(!playing)} disabled={now === end}>{playing ? "Ⅱ Pause" : "▶ Play"}</button>
        <button disabled={busy || playing || now === end} onClick={() => void update(now + 1, confirmations.current)}>Step +1s</button>
        <label>Speed<select value={speed} onChange={e => setSpeed(Number(e.target.value))}><option value={1}>1×</option><option value={2}>2×</option><option value={4}>4×</option><option value={8}>8×</option></select></label>
        <button onClick={reset} disabled={busy}>Reset</button>
      </div> : <button className="sim-primary" disabled={!setup || busy} onClick={() => void update(0, [], true)}>▶ Start Simulation</button>}
      <div className="sim-clock"><span>Simulation time</span><output aria-label="Simulation time">{String(Math.floor(now / 60)).padStart(2, "0")}:{String(now % 60).padStart(2, "0")}</output></div>
    </div>
    {error && <p role="alert" className="sim-error">{error} {!setup && <button onClick={() => { setError(""); setLoadAttempt(attempt => attempt + 1); }}>Retry</button>}</p>}
    <div className="sim-grid">
      {setup ? <MapView key={scenario} setup={setup} frame={frame} scenario={scenario} /> :
        <section className="sim-map sim-loading" aria-label="Hyderabad operations map"><p role="status">Loading Hyderabad road network…</p></section>}
      <aside className="sim-sidebar">
        <section className="sim-panel"><h2>Incident evidence</h2>
          <p className="incident-name">{(assertions?.building_name?.value as string) ?? setup?.scenarios.find(s => s.id === scenario)?.label ?? "High-rise residential"}</p>
          <dl className="evidence-fields">{Object.entries(fieldLabels).map(([key, label]) => {
            const evidence = assertions?.[key];
            return <div key={key}><dt>{label}</dt><dd>{evidence?.value == null ? readable(evidence?.status ?? "UNKNOWN") : String(evidence.value)}
              {evidence?.status === "CONTRADICTED" && evidence.alternatives?.length ? <small>{evidence.alternatives.map(a => a.value).join(" / ")}</small> : null}</dd></div>;
          })}</dl>
          <h3>Resource requirements</h3>
          {frame?.incident.requirements.length ? <ul className="req-list">{frame.incident.requirements.map(r =>
            <li key={r.slot_id}>{r.required_tags.map(t => capabilities[t] ?? t).join(", ")} <span>{readable(r.state)}</span></li>)}</ul> :
            <p>Awaiting verified location and capability evidence.</p>}
        </section>
        <DispatchPanel frame={frame} busy={busy} onConfirm={() => { setPlaying(false); void update(now, [...confirmations.current, now]); }} />
      </aside>
    </div>
    <div className="sim-bottom">
      <section className="sim-panel"><h2>Residual coverage</h2>
        {frame ? <div className="coverage-stats"><div><strong>{frame.coverage.covered_weight}/{frame.coverage.weight}</strong><span>Demand weight covered</span></div>
          <div><strong>{frame.coverage.backup_weight}/{frame.coverage.weight}</strong><span>Demand weight with backup</span></div></div>
          : <p>Coverage updates as resources are committed.</p>}
      </section>
      <section className="sim-panel"><h2>Traffic and performance</h2>
        {traffic ? <><div className="traffic-status"><b>{traffic.priority.phase === "PRIORITY" ? "Emergency priority" : traffic.priority.phase === "NORMAL" ? "Ordinary green" : "All-red clearance"}</b>
          {(["north", "east"] as const).map(approach => <span key={approach}><i className={traffic.priority.green.includes(approach) ? "is-green" : ""} />{approach} · {traffic.priority.queues[approach]} queued</span>)}</div>
          <table><thead><tr><th>Wait to date</th><th>Normal</th><th>Priority</th></tr></thead>
            <tbody><tr><th scope="row">Emergency delay</th><td>{traffic.normal.wait_s.emergency}s</td><td>{traffic.priority.wait_s.emergency}s</td></tr>
              <tr><th scope="row">Civilian wait</th><td>{traffic.normal.wait_s.civilian}s</td><td>{traffic.priority.wait_s.civilian}s</td></tr></tbody></table></>
          : <p>Both policies replay identical fictional arrivals.</p>}
      </section>
      <section className="sim-panel timeline-panel"><h2>Event timeline</h2>
        {frame?.timeline.length ? <ol aria-label="Simulation events">{[...frame.timeline].reverse().map((event, i) => <li key={i}>
          <time>{event.time_s}s</time><div><b>{readable(event.text)}</b><span>{readable(event.kind)}{event.value !== null ? ` · ${String(event.value)}` : ""}</span></div>
        </li>)}</ol> : <p>Events appear as reports are received.</p>}
      </section>
    </div>
    <footer className="sim-foot">Hyderabad roads from OpenStreetMap{setup ? ` · snapshot ${setup.snapshot_at.slice(0, 10)}` : ""}. Station locations, incidents, fleet capabilities and traffic are fictional.</footer>
  </main>;
}

"use client";

import { useEffect, useRef, useState } from "react";
import type { Map as LeafletMap, LayerGroup } from "leaflet";
import Link from "next/link";
import "leaflet/dist/leaflet.css";
import "./metro.css";

type Point = [number, number];
type Setup = { bbox: [number, number, number, number]; nodes: number; arcs: number; orr: Point[][]; end: number;
  scenarios: { id: string; label: string }[]; stations: { id: string; position: Point; specialist: boolean }[] };
type IncidentInput = { type: string; severity: number; extent: string; sensors: boolean; lat: number; lon: number; time: number };
type Placement = { id: string; position: Point; selected: Point; time: number };
type Route = { unit_id: string; incident_id: string; slot_id: string; depart_s: number; arrive_s: number; arrived: boolean; path: Point[] };
type Unit = { id: string; state: string; specialist: boolean; position: Point };
type Decision = { incident: string; slot: string; unit: string | null; eta: number | null; path: Point[] };
type Case = { id: string; passport: { assertions: Record<string, { value: unknown; status: string; alternatives?: {value: unknown}[] }> };
  requirements: { slot_id: string; state: string }[]; review: string | null;
  evidence: { event_id: string; received_s: number; field: string; source_kind: string; value: unknown }[] };
type Arm = { units: Unit[]; incidents: Case[]; decisions: Decision[]; routes: Route[];
  coverage: { covered: number; weight: number; backup: number; zones: { position: Point; count: number }[] };
  waits: { emergency: number; civilian: number }; plan_status: string; traffic: { position: Point; phase: string; green: string[]; queues: Record<string, number> }[];
  timeline: { revision: number; kind: string; sim_s: number; unit_id?: string }[] };
type Frame = { time: number; placements: Placement[]; baseline: Arm; resqgrid: Arm };
type Policy = "baseline" | "resqgrid";

const names = { baseline: "Nearest eligible", resqgrid: "ResQGrid" };
const words = (value: string) => value.toLowerCase().replaceAll("_", " ");
const clock = (seconds: number) => [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, "0")).join(":");
const slotName = (slot: string) => slot === "support" ? "Specialist support" : "Base response";

async function api<T>(data?: unknown): Promise<T> {
  const result = await fetch("/api/metro", data ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) } : {});
  const body = await result.json();
  if (!result.ok) throw new Error(body.message ?? "The simulation request failed.");
  return body;
}

function MetroMap({ setup, frame, policy, point, pick, selecting, selectCase }: {
  setup: Setup; frame?: Frame; policy: Policy; point?: Point; pick: (point: Point) => void; selecting: boolean; selectCase: (index: number) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const layers = useRef<LayerGroup | null>(null);
  const actions = useRef({ pick, selecting, selectCase });
  actions.current = { pick, selecting, selectCase };
  const [leaflet, setLeaflet] = useState<typeof import("leaflet")>();

  useEffect(() => {
    if (!host.current) return;
    let cancelled = false;
    import("leaflet").then(L => {
      if (cancelled || !host.current) return;
      const bounds = L.latLngBounds([setup.bbox[0], setup.bbox[1]], [setup.bbox[2], setup.bbox[3]]);
      const instance = L.map(host.current, { zoomControl: true, zoomSnap: .25, zoomDelta: .5, minZoom: 9, maxZoom: 17, preferCanvas: true });
      instance.fitBounds(bounds, { padding: [12, 12] });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
        maxZoom: 19,
      }).addTo(instance);
      L.rectangle(bounds, { color: "#066c77", weight: 2, dashArray: "5 6", fill: false, interactive: false }).addTo(instance);
      L.polyline(setup.orr, { color: "#a44602", weight: 3, opacity: .84, interactive: false }).addTo(instance);
      L.control.scale({ imperial: false }).addTo(instance);
      instance.on("click", event => {
        if (actions.current.selecting) actions.current.pick([event.latlng.lat, event.latlng.lng]);
      });
      map.current = instance;
      layers.current = L.layerGroup().addTo(instance);
      setLeaflet(L);
    });
    return () => { cancelled = true; map.current?.remove(); map.current = null; layers.current = null; };
  }, [setup]);

  useEffect(() => {
    if (!leaflet || !layers.current) return;
    const L = leaflet, group = layers.current;
    group.clearLayers();
    const arm = frame?.[policy];
    const icon = (label: string, style: string) => L.divIcon({ className: "city-marker", html: `<span class="${style}">${label}</span>`, iconSize: [38, 28], iconAnchor: [19, 14] });
    arm?.coverage.zones.forEach(zone => L.circleMarker(zone.position, {
      radius: 21, color: zone.count ? "#0b806e" : "#b91c24", weight: 2, fillOpacity: .18, interactive: false,
    }).addTo(group));
    setup.stations.forEach((s, i) => L.marker(s.position, { icon: icon(`S${i+1}`, "station-label"), title: `Fictional station ${i+1}` })
      .bindTooltip(`Fictional station ${i+1}`).addTo(group));
    arm?.decisions.filter(d => d.path.length > 1).forEach(d => L.polyline(d.path, {
      color: "#006d81", opacity: .85, weight: 4, dashArray: "7 6", interactive: false,
    }).addTo(group));
    arm?.routes.forEach(r => L.polyline(r.path, { color: "#007687", weight: 5, opacity: .9 })
      .bindTooltip(`${r.unit_id} · ${slotName(r.slot_id)} · ETA at ${clock(r.arrive_s)}`).addTo(group));
    frame?.placements.forEach((incident, i) => {
      if (incident.position[0] !== incident.selected[0] || incident.position[1] !== incident.selected[1]) {
        L.polyline([incident.selected, incident.position], { color: "#a62742", weight: 2, dashArray: "2 5", interactive: false }).addTo(group);
      }
      L.marker(incident.selected, { icon: icon(String(i+1), "incident-label"), title: `Incident ${i+1}` })
        .on("click", () => actions.current.selectCase(i)).bindTooltip(`Incident ${i+1}`).addTo(group);
    });
    (arm?.units ?? []).forEach(unit => L.circleMarker(unit.position, {
      radius: 7, color: "#103040", weight: 2, fillOpacity: 1, fillColor: unit.specialist ? "#f1b747" : "#6de9e2",
    }).bindTooltip(`${unit.id} · ${words(unit.state)}`).addTo(group));
    arm?.traffic.forEach(signal => L.circleMarker(signal.position, {
      radius: 5, color: "#172c34", weight: 2, fillOpacity: 1, fillColor: signal.green.includes("east") ? "#4ee48c" : "#ef5260",
    }).bindTooltip(`${words(signal.phase)} · East ${signal.queues.east} queued · North ${signal.queues.north} queued`).addTo(group));
    if (point) L.circleMarker(point, { radius: 10, color: "#a62742", weight: 3, fillOpacity: .3, interactive: false }).addTo(group);
  }, [leaflet, setup, frame, policy, point]);

  return <div className="city-map-wrap">
    <div className={`city-map ${selecting ? "picking" : ""}`} ref={host} role="region" aria-label="Interactive Hyderabad basemap" />
    <div className="map-key"><span><i /> ORR</span><span><i /> Incident</span><span><i /> Route</span><span><i /> Signal</span></div>
  </div>;
}

function Compare({ frame }: { frame: Frame }) {
  const arms = [frame.baseline, frame.resqgrid];
  const available = (arm: Arm, specialist = false) => arm.units.filter(u => u.state === "AVAILABLE" && (!specialist || u.specialist)).length;
  const totals = arms.map(arm => {
    const requirements = arm.incidents.flatMap(c => c.requirements.map(r => ({ ...r, incident: c.id })));
    const staffed = requirements.filter(r => r.state === "RESERVED");
    return { unmet: requirements.length - staffed.length, fulfilled: staffed.filter(r =>
      arm.routes.some(route => route.incident_id === r.incident && route.slot_id === r.slot_id && route.arrived)).length };
  });
  const rows = [
    ["Requirements fulfilled on scene", ...totals.map(t => t.fulfilled)],
    ["Requirements awaiting assignment or review", ...totals.map(t => t.unmet)],
    ["Demand zones covered", ...arms.map(a => `${a.coverage.covered}/${a.coverage.weight}`)],
    ["Zones with backup", ...arms.map(a => a.coverage.backup)],
    ["Available fleet", ...arms.map(a => available(a))],
    ["Available specialists", ...arms.map(a => available(a, true))],
    ["Emergency delay to date", ...arms.map(a => `${a.waits.emergency}s`)],
    ["Civilian wait to date", ...arms.map(a => `${a.waits.civilian}s`)],
  ];
  const different = frame.placements.some(p => {
    const units = (arm: Arm) => arm.routes.filter(r => r.incident_id === p.id).map(r => `${r.slot_id}:${r.unit_id}`).sort().join(",");
    return units(arms[0]) !== units(arms[1]);
  });
  return <section className="city-card compare" id="compare"><h2>Compare dispatch outcomes</h2>
    <p>Both runs use the same incidents, evidence, dispatch times, fleet, roads and signal rules. Nearest eligible picks vehicles sequentially by road ETA. ResQGrid jointly protects fulfillment and trades bounded ETA for remaining coverage.</p>
    <div className="metric-table"><table><thead><tr><th scope="col">At {clock(frame.time)}</th><th scope="col">Nearest eligible</th><th scope="col">ResQGrid</th></tr></thead>
      <tbody>{rows.map(([label, first, second]) => <tr key={label}><th scope="row">{label}</th><td>{first}</td><td>{second}</td></tr>)}</tbody></table></div>
    <p>Current search status: {words(frame.resqgrid.plan_status)}. Both policies use the same simulated emergency priority rules.</p>
    <h3>Incident arrivals and allocations</h3>
    {frame.placements.map((p, i) => <div className="compare-case" key={p.id}>
      <strong>Incident {i+1} · alarm at {clock(p.time)}</strong>
      {arms.map((arm, j) => <div key={j}><b>{j ? names.resqgrid : names.baseline}</b><span>{arm.routes.filter(r => r.incident_id === p.id)
        .map(r => `${r.unit_id} ${slotName(r.slot_id).toLowerCase()} · ${r.arrived ? "arrived" : "ETA"} ${clock(r.arrive_s)}`).join(" / ") || "No vehicle assigned"}</span></div>)}
      {arms[1].routes.filter(r => r.incident_id === p.id).map(route => {
        const prior = arms[0].routes.find(r => r.incident_id === p.id && r.slot_id === route.slot_id);
        if (!prior || prior.unit_id === route.unit_id) return null;
        const delta = route.arrive_s - prior.arrive_s;
        return <p key={route.slot_id}>{slotName(route.slot_id)}: ResQGrid assigns {route.unit_id} instead of {prior.unit_id}.
          {delta ? ` Its modeled arrival is ${Math.abs(delta)}s ${delta > 0 ? "later" : "earlier"}.` : " The modeled arrival time is equal."}</p>;
      })}
    </div>)}
    <p>{different ? "Allocations differ for this run. Check which requirements were served, which units remained free, and where arrival times or civilian waiting increased." :
      "Confirmed allocations are the same so far. Add another incident while vehicles are committed to compare how each policy handles the remaining fleet."}</p>
  </section>;
}

export default function HyderabadSimulator() {
  const [setup, setSetup] = useState<Setup>();
  const [frame, setFrame] = useState<Frame>();
  const [incidents, setIncidents] = useState<IncidentInput[]>([]);
  const [dispatches, setDispatches] = useState<number[]>([]);
  const [placing, setPlacing] = useState(true);
  const [point, setPoint] = useState<Point>();
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [building, setBuilding] = useState("residential");
  const [severity, setSeverity] = useState(1);
  const [sensors, setSensors] = useState(true);
  const [extent, setExtent] = useState("one reported zone");
  const [begun, setBegun] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [busy, setBusy] = useState(false);
  const [speed, setSpeed] = useState(5);
  const [policy, setPolicy] = useState<Policy>("resqgrid");
  const [selected, setSelected] = useState(0);
  const [compare, setCompare] = useState(false);
  const [error, setError] = useState("");
  const locked = useRef(false);
  useEffect(() => { void api<Setup>().then(setSetup).catch(e => setError(e.message)); }, []);
  const now = frame?.time ?? 0;
  const canDispatch = Boolean(frame && begun && now < (setup?.end ?? 0) && !dispatches.includes(now) &&
    [frame.baseline, frame.resqgrid].some(arm => arm.decisions.some(d => d.unit)));

  async function request(time: number, rows = incidents, commands = dispatches) {
    if (locked.current) return false;
    locked.current = true;
    setBusy(true);
    setError("");
    try {
      setFrame(await api<Frame>({ time, incidents: rows, dispatches: commands }));
      setIncidents(rows);
      setDispatches(commands);
      return true;
    } catch (e) {
      setPlaying(false);
      setError(e instanceof Error ? e.message : "Unable to advance the simulation");
      return false;
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!playing || !setup || now >= setup.end || busy || placing) return;
    const timer = setTimeout(() => void request(Math.min(setup.end, now + speed)), 450);
    return () => clearTimeout(timer);
  });

  function choose(p: Point) {
    setPoint(p);
    setLat(p[0].toFixed(6));
    setLon(p[1].toFixed(6));
  }

  async function addIncident() {
    if (!lat.trim() || !lon.trim() || !Number.isFinite(Number(lat)) || !Number.isFinite(Number(lon))) {
      setError("Choose a location on the map or enter coordinates.");
      return;
    }
    const rows = [...incidents, { type: building, severity, sensors, extent, lat: Number(lat), lon: Number(lon), time: now }];
    if (await request(now, rows)) {
      setSelected(rows.length - 1);
      setPlacing(false);
      setPoint(undefined);
    }
  }

  function reset() {
    setPlaying(false); setBegun(false); setFrame(undefined); setIncidents([]); setDispatches([]);
    setPoint(undefined); setLat(""); setLon(""); setSelected(0); setPlacing(true); setCompare(false); setError("");
  }

  const arm = frame?.[policy];
  const placement = frame?.placements[selected];
  const incident = arm?.incidents.find(c => c.id === placement?.id);
  const pending = arm?.decisions.filter(d => d.incident === incident?.id) ?? [];
  const signal = arm?.traffic[selected];
  return <main className="metro">
    <header className="metro-top"><div><p>RESQGRID</p><h1>Hyderabad Command Centre</h1></div>
      <div className="metro-links"><span className="metro-badge">Simulation only</span>
        <details><summary>Advanced</summary><div>
          <Link href="/prototype">Original simulator</Link><Link href="/incident">Incident intelligence</Link>
          <Link href="/joint">Joint dispatch</Link><Link href="/coverage">Coverage</Link><Link href="/traffic">Traffic replay</Link>
        </div></details>
      </div>
    </header>
    <div className="metro-controls" aria-label="Simulation controls">
      {!begun ? <button className="main-action" disabled={!incidents.length || busy} onClick={() => { setBegun(true); setPlaying(true); }}>Start Simulation</button>
        : <button onClick={() => setPlaying(!playing)} disabled={placing || now >= (setup?.end ?? 0)}>{playing ? "Pause" : "Play"}</button>}
      <button disabled={!begun || busy || playing || now >= (setup?.end ?? 0)}
        onClick={() => void request(Math.min(setup?.end ?? now, now + speed))}>Step +{speed}s</button>
      <label>Step size <select value={speed} onChange={e => setSpeed(Number(e.target.value))}><option value={1}>1s</option>
        <option value={5}>5s</option><option value={15}>15s</option><option value={30}>30s</option></select></label>
      <button disabled={busy || incidents.length >= 4} onClick={() => { setPlaying(false); setPlacing(true); setPoint(undefined); setLat(""); setLon(""); }}>Add Incident</button>
      <button className={canDispatch ? "main-action" : ""} disabled={!canDispatch || busy} onClick={() => {
        setPlaying(false); void request(now, incidents, [...dispatches, now]); }}>Dispatch</button>
      <button disabled={!frame} onClick={() => { setCompare(!compare); if (!compare) setTimeout(() => document.getElementById("compare")?.scrollIntoView({behavior: "smooth"}), 0); }}>Compare</button>
      <button disabled={busy} onClick={reset}>Reset</button>
      <output aria-label="Simulation time">{clock(now)}</output>
    </div>
    {error && <p className="metro-error" role="alert">{error}</p>}
    <div className="metro-grid">
      <section className="city-card operations"><header><div><h2>Hyderabad operations map</h2>
        <p>{setup ? `${setup.nodes.toLocaleString("en-IN")} connected road nodes · ${setup.arcs.toLocaleString("en-IN")} directed segments` : "Loading licensed map data…"}</p></div>
        <label>Map view <select value={policy} onChange={e => setPolicy(e.target.value as Policy)}><option value="resqgrid">ResQGrid</option>
          <option value="baseline">Nearest eligible</option></select></label></header>
        {setup && <MetroMap setup={setup} frame={frame} policy={policy} point={point} pick={choose} selecting={placing} selectCase={setSelected} />}
      </section>
      <div className="metro-side">
        {placing && <section className="city-card incident-form"><h2>Place a fire incident</h2>
          <p>Click the map inside the routing boundary or enter coordinates. Dispatch snaps to a supported road within 1 km.</p>
          <div className="city-form">
            <label>Latitude<input value={lat} onChange={e => setLat(e.target.value)} inputMode="decimal" /></label>
            <label>Longitude<input value={lon} onChange={e => setLon(e.target.value)} inputMode="decimal" /></label>
            <label>Building type<select value={building} onChange={e => setBuilding(e.target.value)}>
              {setup?.scenarios.map(s => <option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
            <label>Simulated severity<select value={severity} onChange={e => setSeverity(Number(e.target.value))}>
              <option value={1}>Low</option><option value={2}>Medium</option><option value={3}>High</option></select></label>
            <label>Reported extent<select value={extent} onChange={e => setExtent(e.target.value)}><option>one reported zone</option>
              <option>multiple reported zones</option></select></label>
            <label className="sensor-check"><input type="checkbox" checked={sensors} onChange={e => setSensors(e.target.checked)} /> Detector and panel data available</label>
          </div>
          <button className="main-action" disabled={!setup || busy} onClick={() => void addIncident()}>Create incident and send alarm</button>
          {frame && <button onClick={() => setPlacing(false)}>Cancel placement</button>}
        </section>}
        {incident && <section className="city-card passport"><header><h2>Incident passport</h2><label>Incident<select value={selected} onChange={e => setSelected(Number(e.target.value))}>
          {frame?.placements.map((p, i) => <option key={p.id} value={i}>Incident {i+1}</option>)}</select></label></header>
          <dl>{Object.entries({ building_name: "Building", cause: "Suspected cause", scale: "Reported scale",
            activity_proxy: "Observed activity", hazard: "Hazard", detector_integrity: "Detector integrity" }).map(([key, label]) => {
            const finding = incident.passport.assertions[key];
            return <div key={key}><dt>{label}</dt><dd>{finding?.value == null ? words(finding?.status ?? "UNKNOWN") : String(finding.value)}
              {finding?.alternatives && finding.alternatives.length > 1 && <small>{finding.alternatives.map(a => String(a.value)).join(" / ")}</small>}</dd></div>;
          })}</dl>
          <h3>Resource requirements</h3>
          {incident.requirements.length ? <ul>{incident.requirements.map(r => <li key={r.slot_id}>{slotName(r.slot_id)} · {words(r.state)}</li>)}</ul> :
            <p>Waiting for a verified location report.</p>}
          {incident.review && <p>{incident.review}</p>}
          {pending.map(d => <p key={d.slot}>{d.unit ? `${d.unit} recommended for ${slotName(d.slot).toLowerCase()} · ETA ${clock(d.eta ?? 0)}` :
            `No compatible vehicle available for ${slotName(d.slot).toLowerCase()}`}</p>)}
        </section>}
        {arm && <section className="city-card fleet"><h2>Response and reserve fleet</h2>
          <div className="fleet-list">{arm.units.map(u => <div key={u.id}><b>{u.id}</b><span>{u.specialist ? "Specialist" : "Base"}</span><strong>{words(u.state)}</strong></div>)}</div>
          <p>{arm.coverage.covered}/{arm.coverage.weight} modeled zones covered · {arm.coverage.backup} with backup</p>
          {signal && <p>Signal: {words(signal.phase)} · East queue {signal.queues.east} · North queue {signal.queues.north}</p>}
        </section>}
      </div>
    </div>
    {compare && frame && <Compare frame={frame} />}
    {arm && <section className="city-card city-events"><h2>Recent events · {names[policy]}</h2>
      <ol>{[...arm.timeline.map(e => ({ k: `d${e.revision}`, t: e.sim_s, text: `${words(e.kind)} ${e.unit_id ?? ""}` })),
        ...(incident?.evidence ?? []).map(e => ({ k: e.event_id, t: e.received_s, text: `${words(e.source_kind)} · ${words(e.field)}: ${String(e.value)}` }))]
        .sort((a, b) => b.t - a.t).slice(0, 12).map(e => <li key={e.k}><time>{clock(e.t)}</time>{e.text}</li>)}</ol>
      </section>}
    <footer>Roads and ORR from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> under ODbL.
      Fleet locations, fires, timings and sensors are fictional. Routing uses a bounded major-road network and modeled signal approaches.</footer>
  </main>;
}

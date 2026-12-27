"use client";

import { useEffect, useState } from "react";

type Vehicle = { vehicle_id: string; movement: string; emergency: boolean; enter_s: number; passage_s: number | null };
type Step = { green: string[]; phase: string; passed: string[] };
type Metric = { vehicles: number; unserved: number; total_observed_wait_s: number };
type Arm = { trace: Step[]; vehicles: Vehicle[]; metrics: { emergency: Metric; civilian: Metric } };
type Replay = { confirmed_approach?: {edge: [string, string]; enter_s: number; vehicle_id: string}; horizon_s: number; normal: Arm; priority: Arm };

function Intersection({ arm, time, title }: { arm: Arm; time: number; title: string }) {
  const step = arm.trace[time];
  return <section className="traffic-arm">
    <h2>{title}</h2>
    <p className="signal-phase">{step.phase === "NORMAL" ? "Ordinary phase" : step.phase === "PRIORITY" ? "Emergency priority" : "All-red clearance"}</p>
    <div className="intersection" aria-label="Schematic of north and east approaches">
      {["north", "east"].map(movement => {
        const green = step.green.includes(movement);
        const queue = arm.vehicles.filter(v => v.movement === movement && v.enter_s <= time && (v.passage_s === null || v.passage_s > time));
        return <div key={movement} className={`approach ${movement}`}>
          <div><span className={`signal ${green ? "green" : "red"}`} />{movement === "north" ? "North" : "East"} · {green ? "Green" : "Red"}</div>
          <div className="queue" aria-label={`${queue.length} waiting`}>{queue.length ? queue.map(v =>
            <span key={v.vehicle_id} className={v.emergency ? "emergency" : ""} title={v.vehicle_id}>{v.vehicle_id}</span>) : "Queue clear"}</div>
        </div>;
      })}
      <div className="crossing"><strong>Passage</strong><span>{step.passed.join(", ") || "—"}</span></div>
    </div>
  </section>;
}

export default function TrafficPage() {
  const [replay, setReplay] = useState<Replay>();
  const [error, setError] = useState(false);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [endpoint, setEndpoint] = useState('/api/traffic/replay');
  const end = (replay?.horizon_s ?? 1) - 1;
  useEffect(() => {
    const sid = window.location.hash.slice(1);
    const replayUrl = /^[a-f0-9]{32}$/.test(sid) ? `/api/coverage-sessions/${sid}/traffic` : "/api/traffic/replay";
    setEndpoint(replayUrl);
    const syncReplay = () => {
      const next = window.location.hash.slice(1);
      setEndpoint(/^[a-f0-9]{32}$/.test(next) ? `/api/coverage-sessions/${next}/traffic` : "/api/traffic/replay");
    };
    window.addEventListener("hashchange", syncReplay);
    return () => window.removeEventListener("hashchange", syncReplay);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setReplay(undefined);
    setError(false);
    setTime(0);
    setPlaying(false);
    fetch(endpoint, {signal: controller.signal, cache: "no-store"})
      .then(response => {
        if (!response.ok) throw new Error("Replay unavailable");
        return response.json();
      })
      .then(setReplay)
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [endpoint]);
  const active = playing && time < end;
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setTime(value => Math.min(value + 1, end)), 650);
    return () => window.clearInterval(timer);
  }, [active, end]);
  return <main className="command-main">
    <header><div><h1>Intersection replay</h1><p>Identical arrivals, one synthetic intersection, two signal policies.</p></div><span className="badge">SIMULATION ONLY</span></header>
    {error && <p role="alert">Replay unavailable. Check that the backend is running and the selected coverage session still has an active assignment.</p>}
    {!replay && !error && <p role="status">Loading replay…</p>}
    {replay && <>
      {replay.confirmed_approach && <p>Confirmed vehicle E3 joins the fictional east approach at {replay.confirmed_approach.enter_s} s. Its arrival is projected from the final edge of the confirmed route.</p>}
      <section className="playback">
        <button onClick={() => { if (time === end) setTime(0); setPlaying(!active); }}>{active ? "Pause" : "Play"}</button>
        <button onClick={() => { setPlaying(false); setTime(Math.min(time + 1, end)); }} disabled={time === end}>Step</button>
        <button onClick={() => { setPlaying(false); setTime(0); }}>Reset</button>
        <label>Time (s) <input type="range" min={0} max={end} value={time} onChange={e => { setPlaying(false); setTime(Number(e.target.value)); }} /></label>
        <output aria-label="Simulation time">{time} / {end} s</output>
      </section>
      <div className="command-grid"><Intersection arm={replay.normal} time={time} title="Normal operation" /><Intersection arm={replay.priority} time={time} title="Emergency priority" /></div>
      <section><h2>Full-run comparison</h2>
        <table><thead><tr><th scope="col">Total across vehicles</th><th scope="col">Normal</th><th scope="col">Priority</th></tr></thead>
        <tbody>{(["emergency", "civilian"] as const).map(kind =>
          <tr key={kind}><th scope="row">{kind === "emergency" ? "Emergency travel delay" : "Civilian waiting"}</th>
            {[replay.normal, replay.priority].map((arm, i) => <td key={i}>{arm.metrics[kind].total_observed_wait_s} s · {arm.metrics[kind].unserved} unserved</td>)}</tr>
        )}</tbody></table>
        <p>Blue queue labels mark emergency vehicles. Outstanding waits are measured through the replay cutoff.</p>
        <a href={endpoint} download="resqgrid-traffic-replay.json">Download replay JSON</a>
      </section>
    </>}
  </main>;
}

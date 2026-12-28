"use client";

import { useEffect, useRef, useState } from "react";
import type { Map as LeafletMap, LayerGroup, Marker } from "leaflet";
import Link from "next/link";
import "leaflet/dist/leaflet.css";
import "./metro.css";

type Point = [number, number];
type Setup = { bbox: [number, number, number, number]; nodes: number; arcs: number; orr: Point[][]; end: number;
  scenarios: { id: string; label: string }[];
  stations: { id: string; name: string; position: Point; staging: Point; specialist: boolean; osm: string }[];
  neighborhood_tiles: [number, number, number, number][]; signals: [number, number, number][]; demo: {lat: number; lon: number; type: string; severity: number}; routable_signals: number; signal_snapshot_at: string;
  traffic_profiles: { id: string; label: string }[]; default_traffic_profile: string;
};
type IncidentInput = { type: string; severity: number; extent: string; sensors: boolean; lat: number; lon: number; time: number };
type Building = { osm_id: number; category: string | null; suggested_model: string | null; tags: Record<string, string>; outline: Point[] };
type Placement = { id: string; position: Point; selected: Point; time: number; access_m: number; access_road: string; building: Building | null };
type TrafficStrip = { band: "light" | "moderate" | "heavy" | "severe"; path: Point[] };
const trafficColor = { light: "#168143", moderate: "#dd8700", heavy: "#c52c33", severe: "#791429" };
type Route = { unit_id: string; incident_id: string; slot_id: string; depart_s: number; arrive_s: number; arrived: boolean; released_s: number | null; release_due_s: number; distance_m: number; speed_kmh: number; signal_delay_s: number; reason: string; path: Point[]; traffic: TrafficStrip[]; alternate: boolean; legs: [number, number][];
  signals: { index: number; id: number; enter: number; pass: number; movement: string }[] };
type Unit = { id: string; state: string; tags: string[]; specialist: boolean; position: Point };
type Decision = { incident: string; slot: string; unit: string | null; eta: number | null; path: Point[]; traffic?: TrafficStrip[]; alternate?: { eta: number; path: Point[] } };
type Case = { id: string; alarm_s: number | null; passport: { assertions: Record<string, { value: unknown; status: string; alternatives?: {value: unknown}[] }> };
  requirements: { slot_id: string; state: string }[]; review: string | null;
  evidence: { event_id: string; received_s: number; field: string; source_kind: string; value: unknown }[] };
type Arm = { next_milestone: number | null; next_event: number | null; units: Unit[]; incidents: Case[]; decisions: Decision[]; routes: Route[];
  coverage: { covered: number; weight: number; backup: number; zones: { position: Point; count: number }[] };
  waits: { emergency: number; civilian: number }; plan_status: string; traffic: { id: number; position: Point; phase: string; green: string[]; queues: Record<string, number>; requests: number }[];
  timeline: { revision: number; kind: string; sim_s: number; unit_id?: string }[] };
type Frame = { time: number; traffic_profile: string; placements: Placement[]; baseline: Arm; resqgrid: Arm };
type Policy = "baseline" | "resqgrid";

const names = { baseline: "Nearest eligible", resqgrid: "ResQGrid" };
const words = (value: string) => value.toLowerCase().replaceAll("_", " ");
const clock = (seconds: number) => [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, "0")).join(":");
const eventLabel: Record<string, string> = {
  ASSESSMENT_COMPLETE: "Assessment complete", ASSESSMENT_HELD: "Assessment held for evidence",
  BUNDLE_RESERVED: "Resource allocated · crew preparation", DEPARTED: "Departed",
  ARRIVED: "Arrived at road access · service starts", SERVICE_COMPLETED: "Service completed", RELEASED: "Released to reserve fleet",
};
const slotName = (slot: string) => slot === "support" ? "Specialist support" : "Base response";

async function api<T>(data?: unknown, params?: URLSearchParams, signal?: AbortSignal): Promise<T> {
  const result = await fetch("/api/metro" + (params ? "?" + params : ""), data ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data), signal } : { signal });
  const body = await result.json();
  if (!result.ok) throw new Error(body.message ?? "The simulation request failed.");
  return body;
}

function truckPoint(route: Route | undefined, now: number, initial: Point): Point {
  if (!route || !route.legs.length) return initial;
  let start = 0, end = route.legs.length;
  while (start < end) {
    const half = (start + end) >>> 1;
    if (route.legs[half][1] <= now) start = half + 1;
    else end = half;
  }
  if (start === route.legs.length) return route.path.at(-1)!;
  const [depart, arrive] = route.legs[start];
  const position = Math.max(0, (now - depart) / (arrive - depart));
  const a = route.path[start], b = route.path[start + 1];
  return [a[0] + (b[0] - a[0]) * position, a[1] + (b[1] - a[1]) * position];
}

const mapLegend = {
  incidents: "Incidents and building outlines", stations: "Fire stations", trucks: "Fire trucks",
  coverage: "Coverage samples", congestion: "Road congestion", signals: "Mapped signals and priority", routes: "Routes and alternates",
};

function MetroMap({ setup, frame, policy, point, pick, selecting, selectCase, followId, preferAlternate, chooseAlternate,
  profile, selection, chooseUnit, playback }: {
  setup: Setup; frame?: Frame; policy: Policy; point?: Point; pick: (point: Point) => void; selecting: boolean; selectCase: (index: number) => void; followId?: string; preferAlternate: boolean; chooseAlternate: (enabled: boolean) => void; profile: string; selection?: string; chooseUnit: (id: string) => void; playback: number;
}) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const layers = useRef<LayerGroup | null>(null);
  const signalLayer = useRef<LayerGroup | null>(null);
  const congestionLayer = useRef<LayerGroup | null>(null);
  const trucks = useRef(new Map<string, Marker>());
  const renderedTime = useRef<number | null>(null);
  const lastPolicy = useRef(policy);
  const follow = useRef<string | undefined>(undefined);
  const actions = useRef({ pick, selecting, selectCase, chooseAlternate, chooseUnit });
  actions.current = { pick, selecting, selectCase, chooseAlternate, chooseUnit };
  const [inspection, setInspection] = useState("");
  const [visible, setVisible] = useState<Record<keyof typeof mapLegend, boolean>>({
    incidents: true, stations: true, trucks: true, coverage: true, congestion: true, signals: true, routes: true,
  });
  const [leaflet, setLeaflet] = useState<typeof import("leaflet")>();

  useEffect(() => {
    if (!host.current) return;
    let cancelled = false;
    let mapResize: ResizeObserver | undefined;
    import("leaflet").then(L => {
      if (cancelled || !host.current) return;
      const bounds = L.latLngBounds([setup.bbox[0], setup.bbox[1]], [setup.bbox[2], setup.bbox[3]]);
      const instance = L.map(host.current, { zoomControl: true, zoomSnap: .25, zoomDelta: .5, minZoom: 9, maxZoom: 17, preferCanvas: true });
      instance.fitBounds(bounds, { padding: [12, 12] });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
        maxZoom: 19, keepBuffer: 4, updateWhenIdle: true,
      }).addTo(instance);
      L.rectangle(bounds, { color: "#066c77", weight: 2, dashArray: "5 6", fill: false, interactive: false }).addTo(instance);
      setup.neighborhood_tiles.forEach(([south, west, north, east]) =>
        L.rectangle([[south, west], [north, east]], {color: "#435c72", weight: 1, dashArray: "2 5", fill: false})
          .bindTooltip("Mapped neighborhood street coverage").addTo(instance));
      L.polyline(setup.orr, { color: "#a44602", weight: 3, opacity: .84, interactive: false }).addTo(instance);
      L.control.scale({ imperial: false }).addTo(instance);
      instance.on("click", event => {
        if (actions.current.selecting) actions.current.pick([event.latlng.lat, event.latlng.lng]);
      });
      map.current = instance;
      mapResize = new ResizeObserver(() => instance.invalidateSize({pan: false, debounceMoveend: true}));
      mapResize.observe(host.current);
      congestionLayer.current = L.layerGroup().addTo(instance);
      layers.current = L.layerGroup().addTo(instance);
      signalLayer.current = L.layerGroup().addTo(instance);
      setLeaflet(L);
    });
    return () => { cancelled = true; mapResize?.disconnect(); map.current?.remove(); map.current = null; layers.current = null; signalLayer.current = null; congestionLayer.current = null; trucks.current.clear(); };
  }, [setup]);

  useEffect(() => {
    if (!leaflet || !layers.current) return;
    const L = leaflet, group = layers.current;
    group.clearLayers();
    const arm = frame?.[policy];
    const icon = (label: string, style: string) => L.divIcon({ className: "city-marker", html: `<span class="${style}">${label}</span>`, iconSize: [38, 28], iconAnchor: [19, 14] });
    if (visible.coverage) arm?.coverage.zones.forEach(zone => L.circleMarker(zone.position, {
      radius: 21, color: zone.count ? "#0b806e" : "#b91c24", weight: 2, fillOpacity: .18,
    }).bindTooltip(`Coverage: ${zone.count} eligible units within 180s`).on("click", () => setInspection(`Coverage sample · ${zone.count} eligible units within 180s`)).addTo(group));
    if (visible.stations) setup.stations.forEach((s, i) => L.marker(s.position, { icon: icon(`S${i+1}`, "station-label"), title: s.name })
      .bindTooltip(s.name).on("click", () => setInspection(`${s.name} fire station · sourced OSM location; fleet simulated`)).addTo(group));
    const drawTraffic = (strips: TrafficStrip[], active: boolean) => {
      strips.forEach(strip => L.polyline(strip.path, {
        color: trafficColor[strip.band], weight: active ? 5 : 4, opacity: .96,
        dashArray: active ? undefined : "7 5", interactive: false,
      }).addTo(group));
    };
    if (visible.routes) arm?.decisions.filter(d => d.path.length > 1).forEach(d => {
      if (d.alternate) L.polyline(d.alternate.path, {
        color: preferAlternate ? "#496dc2" : "#6c7585", weight: preferAlternate ? 6 : 4,
        dashArray: "6 6", opacity: .85,
      }).bindTooltip(`Alternate for ${d.unit} · ${clock(d.alternate.eta)} running ETA`)
        .on("click", () => actions.current.chooseAlternate(true)).addTo(group);
      drawTraffic(d.traffic ?? [], false);
      L.polyline(d.path, {weight: 10, opacity: 0})
        .bindTooltip(`Fastest route for ${d.unit} · ${clock(d.eta ?? 0)} running ETA`)
        .on("click", () => actions.current.chooseAlternate(false)).addTo(group);
    });
    const selectedRoute = arm?.routes.filter(r => r.unit_id === selection).at(-1);
    if (visible.routes) arm?.routes.filter(r => r.released_s === null || r === selectedRoute).forEach(r => {
      if (r === selectedRoute) L.polyline(r.path, {color:"#075a80",weight:10,opacity:.9,interactive:false}).addTo(group);
      drawTraffic(r.traffic, true);
      for (const grant of r.signals.filter(signal => signal.pass === frame?.time)) {
        L.polyline(r.path.slice(grant.index, grant.index + 2),
          {color:"#10c8ec", weight:8, dashArray:"5 4", opacity:1, interactive:false}).addTo(group);
      }
      L.polyline(r.path, { color: "#007687", weight: 9, opacity: .04 })
        .bindTooltip(`${r.unit_id} · ${r.alternate ? "Alternate route" : "Fastest route"} · Road arrival ${clock(r.arrive_s)}`)
        .on("click", () => { actions.current.chooseUnit(r.unit_id); setInspection(`${r.unit_id} route · ${r.distance_m} m · arrival ${clock(r.arrive_s)}`); }).addTo(group);
    });
    if (visible.incidents) frame?.placements.forEach((incident, i) => {
      if (incident.building) L.polygon(incident.building.outline, {color:"#773b7b",weight:2,fillOpacity:.11})
        .bindTooltip(incident.building.tags.name ?? "Mapped building footprint").on("click", () => actions.current.selectCase(i)).addTo(group);
      if (incident.id === selectedRoute?.incident_id) L.circleMarker(incident.selected, {radius:19,color:"#087aa5",weight:3,fill:false,interactive:false}).addTo(group);
      if (incident.position[0] !== incident.selected[0] || incident.position[1] !== incident.selected[1]) {
        L.polyline([incident.selected, incident.position], { color: "#323454", weight: 3, dashArray: "2 5", interactive: false }).addTo(group);
        L.circleMarker(incident.position, {radius: 5, color: "#34355a", fillColor: "#fff", fillOpacity: 1, weight: 2})
          .bindTooltip(`Truck access point · ${incident.access_m} m straight-line to incident pin`)
          .on("click", () => setInspection(`Truck access · ${incident.access_m} m to the incident pin; entrance unverified`)).addTo(group);
      }
      L.marker(incident.selected, { icon: icon(String(i+1), "incident-label"), title: `Incident ${i+1}` })
        .on("click", () => { actions.current.selectCase(i); setInspection(`Incident ${i+1} · ${incident.building?.tags.name ?? "Unidentified building"}`); }).bindTooltip(`Incident ${i+1}`).addTo(group);
    });
    if (point) L.circleMarker(point, { radius: 10, color: "#a62742", weight: 3, fillOpacity: .3, interactive: false }).addTo(group);
  }, [leaflet, setup, frame, policy, point, preferAlternate, selection, visible]);

  useEffect(() => {
    if (!leaflet || !map.current || !signalLayer.current) return;
    const L = leaflet, instance = map.current, layer = signalLayer.current;
    const arm = frame?.[policy];
    const ahead = arm?.routes.find(route => route.unit_id === followId)?.signals.find(signal => signal.pass >= (frame?.time ?? 0));
    const live = new Map((arm?.traffic ?? []).map(signal => [signal.id, signal]));
    const render = () => {
      layer.clearLayers();
      if (host.current) host.current.dataset.zoom = String(instance.getZoom());
      if (!visible.signals) return;
      if (instance.getZoom() >= 13) {
        const bounds = instance.getBounds();
        for (const [id, lat, lon] of setup.signals) {
          if (live.has(id) || !bounds.contains([lat, lon])) continue;
          L.circleMarker([lat, lon], { radius: 4, color: "#3a4650", weight: 1, fillColor: "#e3e1d5", fillOpacity: 1 })
            .bindTooltip("Mapped traffic signal").on("click", () => setInspection(`Signal ${id} · OSM location only; no active simulated route request`)).addTo(layer);
        }
      }
      for (const signal of live.values()) {
        const clearance = signal.phase.startsWith("CLEAR");
        const movement = ahead?.id === signal.id ? ahead.movement : "east";
        const color = signal.green.includes(movement) ? "#269941" : "#da3343";
        L.circleMarker(signal.position, { radius: 6, color: clearance ? "#e99a27" : "#142731", weight: clearance ? 3 : 2, fillOpacity: 1, fillColor: color })
          .bindTooltip(`${words(signal.phase)} · North ${signal.queues.north} · East ${signal.queues.east} queued · ${signal.requests} priority requests`)
          .on("click", () => setInspection(`Signal ${signal.id} · ${words(signal.phase)} · green: ${signal.green.join(", ") || "none"} · north ${signal.queues.north} / east ${signal.queues.east} queued`)).addTo(layer);
      }
    };
    render();
    instance.on("moveend zoomend", render);
    return () => { instance.off("moveend zoomend", render); };
  }, [leaflet, setup, frame, policy, followId, visible.signals]);

  useEffect(() => {
    if (!leaflet || !map.current || !congestionLayer.current) return;
    const L = leaflet, instance = map.current, layer = congestionLayer.current;
    let timer: ReturnType<typeof setTimeout>;
    let controller: AbortController | undefined;
    const update = () => {
      clearTimeout(timer);
      controller?.abort();
      if (!visible.congestion) { layer.clearLayers(); return; }
      timer = setTimeout(() => {
        controller = new AbortController();
        const {signal} = controller;
        const bounds = instance.getBounds();
        const params = new URLSearchParams({traffic: profile, south: String(bounds.getSouth()), west: String(bounds.getWest()),
          north: String(bounds.getNorth()), east: String(bounds.getEast()), zoom: String(Math.floor(instance.getZoom()))});
        void api<{bands: Partial<Record<TrafficStrip["band"], Point[][]>>}>(undefined, params, signal).then(data => {
          if (signal.aborted) return;
          layer.clearLayers();
          if (host.current) host.current.dataset.congestionBands = Object.keys(data.bands).join(",");
          for (const [key, lines] of Object.entries(data.bands)) {
            const band = key as TrafficStrip["band"];
            L.polyline(lines, {color: trafficColor[band], weight: 2.8, opacity: .63})
              .bindTooltip(`${band} modeled congestion`)
              .on("click", () => setInspection(`${band} modeled road congestion compared with overnight speeds`)).addTo(layer);
          }
        }).catch(() => { if (!signal.aborted) layer.clearLayers(); });
      }, 180);
    };
    update();
    instance.on("moveend zoomend", update);
    return () => { instance.off("moveend zoomend", update); clearTimeout(timer); controller?.abort(); };
  }, [leaflet, profile, visible.congestion]);

  useEffect(() => {
    if (!leaflet || !map.current) return;
    const L = leaflet, instance = map.current, arm = frame?.[policy];
    const vehicles = arm?.units ?? setup.stations.map(s => ({id: s.id, position: s.staging, state: "AVAILABLE", specialist: s.specialist}));
    const target = frame?.time ?? 0;
    const previousTime = renderedTime.current ?? target;
    const initial = lastPolicy.current === policy && target >= previousTime && target - previousTime <= playback * 2 ? previousTime : target;
    lastPolicy.current = policy;
    const animationStart = performance.now();
    const duration = initial === target ? 0 : Math.min(850, Math.max(160, 1000 * (target-initial) / playback));
    const paths = new Map(arm?.routes.map(route => [route.unit_id, route]));
    for (const unit of vehicles) {
      if (!trucks.current.has(unit.id)) {
        const icon = L.divIcon({className: "city-truck", iconSize: [36, 35], iconAnchor: [18, 18],
          html: `<span aria-hidden="true">🚒</span><b>${unit.id}</b>`});
        trucks.current.set(unit.id, L.marker(unit.position, {icon, title: `Fire truck ${unit.id}`, zIndexOffset: 500})
          .bindTooltip(`Fire truck ${unit.id}`).on("click", () => actions.current.chooseUnit(unit.id)).addTo(instance));
      }
      trucks.current.get(unit.id)?.getElement()?.setAttribute("data-truck", unit.id);
    }
    let handle = 0;
    const render = (wall: number) => {
      const fraction = duration ? Math.min(1, (wall - animationStart) / duration) : 1;
      const simulated = initial + Math.max(0, fraction) * (target - initial);
      renderedTime.current = simulated;
      for (const unit of vehicles) {
        const route = paths.get(unit.id);
        const truck = trucks.current.get(unit.id)!;
        const position = truckPoint(route, simulated, unit.position);
        truck.setLatLng(position);
        const signal = route?.signals.find(s => s.enter <= simulated && simulated < s.pass);
        const el = truck.getElement();
        if (el) {
          el.dataset.position = position.join(",");
          el.dataset.motion = signal ? "waiting" : unit.state.toLowerCase();
          el.classList.toggle("truck-waiting", Boolean(signal));
          el.classList.toggle("truck-specialist", unit.specialist);
          el.classList.toggle("truck-followed", unit.id === followId || unit.id === selection);
          el.style.visibility = visible.trucks ? "visible" : "hidden";
        }
        if (unit.id === followId) {
          if (follow.current !== followId) {
            instance.invalidateSize({pan: false});
            instance.setView(position, Math.max(instance.getZoom(), 15), {animate: false});
          } else {
            const pixel = instance.latLngToContainerPoint(position);
            if (Math.abs(pixel.x - instance.getSize().x / 2) > 65 || Math.abs(pixel.y - instance.getSize().y / 2) > 65) {
              instance.panTo(position, {animate: false});
            }
          }
        }
      }
      follow.current = followId;
      if (fraction < 1) handle = requestAnimationFrame(render);
    };
    handle = requestAnimationFrame(render);
    return () => cancelAnimationFrame(handle);
  }, [leaflet, setup, frame, policy, followId, selection, visible.trucks, playback]);

  return <div className="city-map-wrap">
    <div className={`city-map ${selecting ? "picking" : ""}`} ref={host} role="region" aria-label="Interactive Hyderabad basemap" />
    <details className="map-key"><summary>Map legend</summary>
      <div>{Object.entries(mapLegend).map(([key, label]) => {
        const layer = key as keyof typeof mapLegend;
        return <label key={key}><input type="checkbox" checked={visible[layer]}
          onChange={e => setVisible({...visible, [layer]: e.target.checked})} />{label}</label>;
      })}</div>
      <div className="band-key">{Object.entries(trafficColor).map(([band, color]) => <span key={band}><i style={{background:color}} />{band}</span>)}</div>
      <small>Thin lines show modeled demand. Bold lines are routes. Cyan dashes mark an active priority passage.</small>
    </details>
    {inspection && <p className="map-inspection" role="status">{inspection}</p>}
  </div>;
}

function Compare({ frame }: { frame: Frame }) {
  const arms = [frame.baseline, frame.resqgrid];
  const available = (arm: Arm, specialist = false) => arm.units.filter(u => u.state === "AVAILABLE" && (!specialist || u.specialist)).length;
  const totals = arms.map(arm => {
    const requirements = arm.incidents.flatMap(c => c.requirements.map(r => ({ ...r, incident: c.id })));
    const staffed = requirements.filter(r => r.state === "RESERVED" || r.state === "COMPLETED");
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

function BuildingFacts({ building }: { building: Building | null | undefined }) {
  if (building === undefined) return null;
  if (!building) return <p>No mapped building footprint at this pin. Choose a simulation classification below.</p>;
  const tags = building.tags;
  return <div className="mapped-building">
    <strong>{tags.name ?? "Unnamed mapped building"}</strong>
    <p>{building.category ? words(building.category) : "Category unrecorded"}
      {tags["building:levels"] ? ` · ${tags["building:levels"]} mapped floors` : ""}
      {tags.height ? ` · mapped height ${tags.height}` : ""}</p>
    {tags["addr:street"] && <p>{[tags["addr:housenumber"], tags["addr:street"]].filter(Boolean).join(" ")}</p>}
    <a href={`https://www.openstreetmap.org/way/${building.osm_id}`}>OpenStreetMap building record</a>
  </div>;
}

function HowItWorks({ dialog, demo, custom }: { dialog: React.RefObject<HTMLDialogElement | null>; demo: () => void; custom: () => void }) {
  return <dialog ref={dialog} className="metro-help" aria-labelledby="help-title">
    <form method="dialog"><button className="help-close" aria-label="Close help">×</button></form>
    <h2 id="help-title">How ResQGrid Works</h2>
    <p>Explore how a city can dispatch a limited fleet to concurrent emergencies while preserving coverage for the next call.</p>
    <ol><li>Try the ready-to-run demo, or click a building to place an incident.</li>
      <li>Check mapped details and correct the simulated building model or sensor inputs.</li>
      <li>Start playback. An alarm and assessment precede automatic allocation. Evidence gaps hold dispatch.</li>
      <li>Inspect a truck, follow its route, or skip to the next event or arrival.</li>
      <li>Compare nearest-eligible and joint dispatch under identical inputs. The joint policy can keep a scarce specialist available for the next call, sometimes at the cost of a longer arrival.</li></ol>
    <h3>Reading the map</h3><p>Use Map legend to toggle incidents, stations, trucks, modeled coverage, congestion, signal points or routes. Click a marker or line for details. A green route band means light modeled congestion. A signal showing Priority is a separate event.</p>
    <h3>Data and limits</h3><p>Street and building tags are from OpenStreetMap. Fleet, incident evidence, travel factors, signal timing and service durations are simulated. A truck can drive to a modeled road access point. Missing building attributes and private access remain unverified.</p>
    <div className="help-actions"><button className="main-action" onClick={() => { dialog.current?.close(); demo(); }}>Try Quick Demo</button>
      <button onClick={() => { dialog.current?.close(); custom(); }}>Create Your Own Scenario</button></div>
  </dialog>;
}

export default function HyderabadSimulator() {
  const [setup, setSetup] = useState<Setup>();
  const [frame, setFrame] = useState<Frame>();
  const [incidents, setIncidents] = useState<IncidentInput[]>([]);
  const [preferAlternate, setPreferAlternate] = useState(false);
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
  const [speed, setSpeed] = useState(10);
  const [policy, setPolicy] = useState<Policy>("resqgrid");
  const [profile, setProfile] = useState("weekday-day");
  const [followVehicle, setFollowVehicle] = useState<string>();
  const [selected, setSelected] = useState(0);
  const [compare, setCompare] = useState(false);
  const [error, setError] = useState("");
  const [mapBuilding, setMapBuilding] = useState<Building | null>();
  const [selection, setSelection] = useState<string>();
  const [seek, setSeek] = useState<number | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const clockAnchor = useRef({wall: 0, sim: 0});
  const classificationEdited = useRef(false);
  const demoFollowed = useRef(false);
  const locked = useRef(false);
  useEffect(() => { void api<Setup>().then(setSetup).catch(e => setError(e.message)); }, []);
  const now = frame?.time ?? 0;
  const end = setup?.end ?? 2400;
  useEffect(() => {
    const unit = frame?.resqgrid.routes[0]?.unit_id;
    if (demoMode && unit && !demoFollowed.current) {
      demoFollowed.current = true;
      setSelection(unit);
      setFollowVehicle(unit);
    }
  }, [demoMode, frame]);
  const nextEvent = [frame?.baseline.next_event, frame?.resqgrid.next_event]
    .filter((t): t is number => typeof t === "number").sort((a,b) => a-b)[0];
  const arrivals = (frame?.[policy].routes ?? []).filter(route => (selection ? route.unit_id === selection : true)
    && route.arrive_s > now && route.arrive_s <= end).map(route => route.arrive_s);
  const nextArrival = arrivals.length ? Math.min(...arrivals) : undefined;

  async function request(time: number, rows = incidents, trafficProfile = profile, alternate = preferAlternate) {
    if (locked.current) return false;
    locked.current = true;
    setBusy(true);
    setError("");
    try {
      const result = await api<Frame>({ time, incidents: rows, dispatches: [], traffic_profile: trafficProfile,
        automatic: true, auto_alternate: alternate });
      setFrame(result);
      setProfile(trafficProfile);
      setIncidents(rows);
      if (demoMode && result.resqgrid.routes.length > 0 &&
          result.resqgrid.routes.every(route => route.released_s !== null)) setPlaying(false);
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
    if (!playing || now >= end || busy || placing) return;
    const timer = setTimeout(() => {
      const virtual = clockAnchor.current.sim + Math.floor((performance.now() - clockAnchor.current.wall) * speed / 1000);
      if (virtual > now) void request(Math.min(end, virtual, demoMode ? frame?.resqgrid.next_milestone ?? end : end));
    }, speed === 1 ? 650 : 380);
    return () => clearTimeout(timer);
  });

  useEffect(() => {
    if (seek === null || busy) return;
    const timer = setTimeout(() => { setSeek(null); void request(seek); }, 200);
    return () => clearTimeout(timer);
  });

  useEffect(() => {
    if (!placing || !lat.trim() || !lon.trim() || !Number.isFinite(Number(lat)) || !Number.isFinite(Number(lon))) {
      setMapBuilding(undefined);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      const query = new URLSearchParams({building: "1", lat, lon});
      void api<{building: Building | null}>(undefined, query, controller.signal).then(data => {
        setMapBuilding(data.building);
        if (!classificationEdited.current && data.building?.suggested_model) setBuilding(data.building.suggested_model);
      }).catch(() => { if (!controller.signal.aborted) setMapBuilding(undefined); });
    }, 200);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [placing, lat, lon]);

  function play() {
    clockAnchor.current = {wall: performance.now(), sim: now};
    setPlaying(true);
  }

  async function quickDemo() {
    if (!setup || busy) return;
    reset();
    const row = {...setup.demo, extent: "one reported zone", sensors: true, time: 0};
    if (await request(0, [row], "weekday-night", false)) {
      setSelected(0); setBegun(true); setPlacing(false); setDemoMode(true); setSpeed(120);
      clockAnchor.current = {wall: performance.now(), sim: 0};
      setPlaying(true);
    }
  }

  function choose(p: Point) {
    classificationEdited.current = false;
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
    demoFollowed.current = false; setPlaying(false); setBegun(false); setFrame(undefined); setIncidents([]); setPreferAlternate(false); setSelection(undefined); setDemoMode(false); setSeek(null);
    setFollowVehicle(undefined); setPoint(undefined); setLat(""); setLon(""); setSelected(0); setPlacing(true); setCompare(false); setError("");
  }

  const arm = frame?.[policy];
  const placement = frame?.placements[selected] ?? frame?.placements[0];
  const incident = arm?.incidents.find(c => c.id === placement?.id);
  const pending = arm?.decisions.filter(d => d.incident === incident?.id) ?? [];
  const selectedUnit = arm?.units.find(unit => unit.id === selection);
  const selectedRoute = arm?.routes.filter(r => r.unit_id === selection).at(-1);
  function inspectUnit(id: string) {
    setSelection(id);
    const route = arm?.routes.filter(r => r.unit_id === id).at(-1);
    const index = frame?.placements.findIndex(row => row.id === route?.incident_id) ?? -1;
    if (index >= 0) setSelected(index);
  }
  const currentRoute = arm?.routes.filter(route => route.incident_id === placement?.id).at(-1);
  const stage = currentRoute?.released_s != null ? 8 : currentRoute?.arrived ? 7 :
    currentRoute && now >= currentRoute.depart_s ? (now === currentRoute.depart_s ? 5 : 6) : currentRoute ? 4 : incident ?
      (arm?.timeline.some(e => e.kind.startsWith("ASSESSMENT")) ? 2 : 1) : 0;
  const followedRoute = arm?.routes.filter(r => r.unit_id === followVehicle).at(-1);
  const nextSignal = followedRoute?.signals.find(s => s.pass >= now);
  const signal = arm?.traffic.find(s => s.id === nextSignal?.id) ?? arm?.traffic.find(s => s.requests > 0) ?? arm?.traffic.at(0);
  return <main className="metro">
    <header className="metro-top"><div><p>RESQGRID</p><h1>Hyderabad Command Centre</h1></div>
      <div className="metro-links"><span className="metro-badge">Simulation only</span>
        <button onClick={() => dialog.current?.showModal()}>How ResQGrid Works</button><details><summary>Advanced</summary><div>
          <Link href="/prototype">Original simulator</Link><Link href="/incident">Incident intelligence</Link>
          <Link href="/joint">Joint dispatch</Link><Link href="/coverage">Coverage</Link><Link href="/traffic">Traffic replay</Link>
        </div></details>
      </div>
    </header>
    <HowItWorks dialog={dialog} demo={() => void quickDemo()} custom={reset} />
    <section className="metro-welcome"><p>See how automatic fire dispatch balances response time and city coverage.</p>
      <button className="main-action" disabled={!setup || busy} onClick={() => void quickDemo()}>Try Quick Demo</button>
      <button disabled={busy} onClick={reset}>Create Your Own Scenario</button></section>
    <div className="metro-controls" aria-label="Simulation controls">
      {!begun ? <button className="main-action" disabled={!incidents.length || busy} onClick={() => { setBegun(true); play(); }}>Start Simulation</button>
        : <button onClick={() => playing ? setPlaying(false) : play()} disabled={placing || now >= (setup?.end ?? 0)}>{playing ? "Pause" : "Play"}</button>}
      <button disabled={!begun || busy || playing || now >= end} onClick={() => void request(Math.min(end, now + 1))}>Step +1s</button>
      <label>Playback <select value={speed} onChange={e => {
        clockAnchor.current = {wall: performance.now(), sim: now};
        setSpeed(Number(e.target.value));
      }}>{[1, 10, 60, 120].map(rate => <option key={rate} value={rate}>{rate}×</option>)}</select></label>
      <button disabled={busy || nextEvent === undefined} onClick={() => { setPlaying(false); void request(nextEvent); }}>Skip to next event</button>
      <button disabled={busy || nextArrival === undefined} onClick={() => { setPlaying(false); if (nextArrival !== undefined) void request(nextArrival); }}>Skip to arrival</button>
      <label>Traffic profile <select value={profile} disabled={busy} onChange={e => {
        const nextProfile = e.target.value;
        setPlaying(false);
        if (frame) void request(now, incidents, nextProfile);
        else setProfile(nextProfile);
      }}>
        {setup?.traffic_profiles.map(t => <option key={t.id} value={t.id}>{t.label}</option>)}</select></label>
      <label className="route-choice"><input type="checkbox" checked={preferAlternate}
        disabled={busy || Boolean(frame?.resqgrid.routes.length || frame?.baseline.routes.length)}
        onChange={e => setPreferAlternate(e.target.checked)} /> Prefer an alternate route</label>
      <button disabled={busy || incidents.length >= 4} onClick={() => { setPlaying(false); setDemoMode(false); setPlacing(true); setPoint(undefined); setLat(""); setLon(""); }}>Add Incident</button>
      <button disabled={!frame} onClick={() => { setCompare(!compare); if (!compare) setTimeout(() => document.getElementById("compare")?.scrollIntoView({behavior: "smooth"}), 0); }}>Compare</button>
      <button disabled={busy} onClick={reset}>Reset</button>
      <output aria-label="Simulation time">{clock(now)}</output>
    </div>
    {frame && <label className="timeline-range">Simulation timeline <input type="range" min={0} max={end}
      value={seek ?? now} onChange={e => { setPlaying(false); setSeek(Number(e.target.value)); }} /></label>}
    {frame && <ol className="response-workflow" aria-label="Automatic response workflow">
      {["Detection", "Alarm", "Assessment", "Allocation", "Preparation", "Departure", "Travel", "Arrival & service", "Release"].map((label, index) =>
        <li key={label} data-complete={index < stage || (index === 8 && stage === 8)} aria-current={index === stage ? "step" : undefined}>{label}</li>)}
    </ol>}
    <p className="profile-note">Synthetic traffic compared with overnight road speeds. Changing the profile replays the same incidents and dispatch times.</p>
    {error && <p className="metro-error" role="alert">{error}</p>}
    <div className="metro-grid">
      <section className="city-card operations"><header><div><h2>Hyderabad operations map</h2>
        <p>{setup ? `${setup.arcs.toLocaleString("en-IN")} directed road segments · ${setup.signals.length} mapped signals` : "Loading licensed map data…"}</p></div>
        <label>Map view <select value={policy} onChange={e => setPolicy(e.target.value as Policy)}><option value="resqgrid">ResQGrid</option>
          <option value="baseline">Nearest eligible</option></select></label></header>
        {setup && <MetroMap setup={setup} frame={frame} policy={policy} point={point} pick={choose} selecting={placing} selectCase={setSelected} followId={followVehicle} profile={profile} playback={speed} selection={selection} chooseUnit={inspectUnit} preferAlternate={preferAlternate} chooseAlternate={value => { if (!frame?.resqgrid.routes.length && !frame?.baseline.routes.length) setPreferAlternate(value); }} />}
      </section>
      <div className="metro-side">
        {placing && <section className="city-card incident-form"><h2>Place a fire incident</h2>
          <p>Click the map inside the routing boundary or enter coordinates. The truck routes to the closest connected road access. The dotted line shows the remaining straight-line distance to the building pin.</p>
          <BuildingFacts building={mapBuilding} />
          <div className="city-form">
            <label>Latitude<input value={lat} onChange={e => setLat(e.target.value)} inputMode="decimal" /></label>
            <label>Longitude<input value={lon} onChange={e => setLon(e.target.value)} inputMode="decimal" /></label>
            <label>Simulated building type<select value={building} onChange={e => { classificationEdited.current = true; setBuilding(e.target.value); }}>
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
        {incident && <section className="city-card passport"><header><h2>Incident passport</h2><label>Incident<select value={Math.min(selected, (frame?.placements.length ?? 1) - 1)} onChange={e => setSelected(Number(e.target.value))}>
          {frame?.placements.map((p, i) => <option key={p.id} value={i}>Incident {i+1}</option>)}</select></label></header>
          <BuildingFacts building={placement?.building} />
          <dl>{Object.entries({ cause: "Suspected cause", scale: "Reported scale",
            activity_proxy: "Observed activity", hazard: "Hazard", detector_integrity: "Detector integrity" }).map(([key, label]) => {
            const finding = incident.passport.assertions[key];
            return <div key={key}><dt>{label}</dt><dd>{finding?.value == null ? words(finding?.status ?? "UNKNOWN") : String(finding.value)}
              {finding?.alternatives && finding.alternatives.length > 1 && <small>{finding.alternatives.map(a => String(a.value)).join(" / ")}</small>}</dd></div>;
          })}</dl>
          <h3>Resource requirements</h3>
          {incident.requirements.length ? <ul>{incident.requirements.map(r => <li key={r.slot_id}>{slotName(r.slot_id)} · {words(r.state)}</li>)}</ul> :
            <p>Waiting for a verified location report.</p>}
          {incident.review && <p>{incident.review}</p>}
          {placement && <p><strong>Building access:</strong> {placement.access_m} m from the {words(placement.access_road)} road access point to the pin. Entrance access is unverified.</p>}
          {pending.map(d => <p key={d.slot}>{d.unit ? `${d.unit} recommended for ${slotName(d.slot).toLowerCase()} · ETA ${clock(d.eta ?? 0)}` :
            `No compatible vehicle available for ${slotName(d.slot).toLowerCase()}`}
            {d.alternate && <small> Alternate {clock(d.alternate.eta)} · +{d.alternate.eta - (d.eta ?? 0)}s before signal holds</small>}</p>)}
        </section>}
        {arm && <section className="city-card fleet"><h2>Response and reserve fleet</h2>
          <p>Station locations sourced. Truck inventory and readiness simulated.</p>
          <div className="fleet-list">{arm.units.map(u => {
            const stopped = arm.routes.find(r => r.unit_id === u.id)?.signals.some(s => s.enter <= now && now < s.pass);
            return <div key={u.id}><button aria-label={`Inspect fire truck ${u.id}`} onClick={() => inspectUnit(u.id)}>{u.id}</button><span>{u.specialist ? "Specialist" : "Base"}</span>
              <strong>{stopped ? "Waiting at signal" : u.state === "AT_INCIDENT" ? "On scene · service" : u.state === "RESERVED" ? "Preparing" : words(u.state)}</strong>
              <button aria-label={followVehicle === u.id ? `Stop following ${u.id}` : `Follow fire truck ${u.id}`}
                aria-pressed={followVehicle === u.id} onClick={() => { inspectUnit(u.id); setFollowVehicle(followVehicle === u.id ? undefined : u.id); }}>
                {followVehicle === u.id ? "Following" : "Follow"}
              </button></div>;
          })}</div>
          <p>{arm.coverage.covered}/{arm.coverage.weight} modeled zones covered · {arm.coverage.backup} with backup</p>
          {signal && <p data-testid="signal-phase" data-phase={signal.phase}>Signal {signal.id}: {signal.phase.startsWith("CLEAR") ? "All-red clearance" : words(signal.phase)}
            {" · "}Green {signal.green.join(", ") || "none"} · East queue {signal.queues.east} · North queue {signal.queues.north} · {signal.requests} priority waiting</p>}
        </section>}
        {selectedUnit && <section className="city-card truck-inspection"><h2>Vehicle {selectedUnit.id}</h2>
          <p>{setup?.stations.find(s => s.id === selectedUnit.id)?.name} · {words(selectedUnit.state)}</p>
          <p>{selectedUnit.tags.includes("CAP_SUPPORT_A") ? "Base response and specialist support" : "Base response"}</p>
          {selectedRoute && <>
            <p>{(selectedRoute.distance_m / 1000).toFixed(2)} km · {selectedRoute.speed_kmh} km/h · {selectedRoute.signal_delay_s}s signal delay</p>
            <p>Road arrival {clock(selectedRoute.arrive_s)} · {selectedRoute.released_s !== null ? `Released at ${clock(selectedRoute.released_s)}` : `Service ends ${clock(selectedRoute.release_due_s)}`}</p>
            <p>{selectedRoute.reason}</p>
            <p>Upcoming signals: {selectedRoute.signals.filter(s => s.pass > now).slice(0, 3).map(s => `#${s.id} at ${clock(s.enter)}`).join(", ") || "none"}</p>
          </>}
        </section>}
      </div>
    </div>
    {compare && frame && <Compare frame={frame} />}
    {arm && <section className="city-card city-events"><h2>Recent events · {names[policy]}</h2>
      <ol>{[...(frame?.placements ?? []).map(p => ({k: p.id, t: p.time, text: "Detection recorded"})),
        ...arm.incidents.filter(c => c.alarm_s !== null).map(c => ({k:`alarm-${c.id}`,t:c.alarm_s ?? 0,text:"Alarm transmitted to dispatcher"})),
        ...arm.timeline.map(e => ({ k: `d${e.revision}`, t: e.sim_s, text: `${eventLabel[e.kind] ?? words(e.kind)} ${e.unit_id ?? ""}` })),
        ...(incident?.evidence ?? []).map(e => ({ k: e.event_id, t: e.received_s, text: e.field === "alarm" ? "Alarm received by dispatcher" : `${words(e.source_kind)} · ${words(e.field)}: ${String(e.value)}` }))]
        .sort((a, b) => b.t - a.t).slice(0, 12).map(e => <li key={e.k}><time>{clock(e.t)}</time>{e.text}</li>)}</ol>
      </section>}
    <footer>Roads and ORR from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> under ODbL.
      Station markers use sourced coordinates. Fleet, demand and signal phases are simulated. No live traffic feed. Mapped signals appear at closer zoom levels.</footer>
  </main>;
}

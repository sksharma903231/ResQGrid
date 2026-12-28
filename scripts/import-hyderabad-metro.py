"""Prepare the directed Hyderabad metro graph and a display-only ORR layer."""
from collections import defaultdict
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/core"))
from resqgrid.hyderabad import access_ok, directions

BBOX = (17.18, 78.21, 17.65, 78.72)
CLASSES = {"motorway", "trunk", "primary", "secondary", "tertiary", "residential", "living_street", "unclassified", "service"}
raw = Path(sys.argv[1]).read_bytes()
retrieved = sys.argv[2]
source = sys.argv[3]
data = json.loads(raw)
snapshot = data["osm3s"]["timestamp_osm_base"]
if (len(raw) > 45_000_000 or data.get("remark") or len(data["elements"]) > 500_000
        or datetime.fromisoformat(snapshot) > datetime.fromisoformat(retrieved)):
    raise ValueError("Incomplete or oversized extract")
elements = data["elements"]
local_source = None
if len(sys.argv) > 7:
    local_bytes = Path(sys.argv[7]).read_bytes()
    local = json.loads(local_bytes)
    local_at = local["osm3s"]["timestamp_osm_base"]
    if (len(local_bytes) > 60_000_000 or local.get("remark")
            or datetime.fromisoformat(local_at) > datetime.fromisoformat(sys.argv[8])):
        raise ValueError("Incomplete neighborhood extract")
    local_source = {"bbox": [17.34, 78.39, 17.48, 78.55], "snapshot_at": local_at,
                    "retrieved_at": sys.argv[8], "endpoint": sys.argv[9],
                    "raw_sha256": sha256(local_bytes).hexdigest(), "tiles": local["tiles"]}
    merged = {(row["type"], row["id"]): row for row in local["elements"]}
    merged.update({(row["type"], row["id"]): row for row in elements})
    elements = merged.values()
restricted = {m["ref"] for e in elements if e["type"] == "relation"
              and e.get("tags", {}).get("type", "").startswith("restriction")
              for m in e["members"] if m["type"] == "way"}
all_coords = {e["id"]: [round(e["lat"], 6), round(e["lon"], 6)]
              for e in elements if e["type"] == "node"}
nodes = {e["id"]: all_coords[e["id"]] for e in elements if e["type"] == "node"
         and BBOX[0] <= e["lat"] <= BBOX[2] and BBOX[1] <= e["lon"] <= BBOX[3]
         and access_ok(e.get("tags", {})) and e.get("tags", {}).get("barrier") in (None, "no")}
arcs = {}
orr = []
ways = {}
outgoing, incoming = defaultdict(set), defaultdict(set)
for e in elements:
    if e["type"] != "way":
        continue
    tags = e["tags"]
    road = tags["highway"]
    ref = tags.get("ref", "")
    name = tags.get("name", "")
    if road == "motorway" and ("Outer Ring Road" in name or ref in {"ORR", "Nehru Outer Ring Road"}):
        orr.append([all_coords[n] for n in e["nodes"] if n in all_coords])
    if (road.removesuffix("_link") not in CLASSES or e["id"] in restricted or not access_ok(tags)
            or tags.get("service") in {"parking_aisle", "drive-through", "emergency_access"}
            or tags.get("area") == "yes" or tags.get("construction") or tags.get("proposed")):
        continue
    travel = directions(tags)
    if "oneway" not in tags and road in {"motorway", "motorway_link"}:
        travel = (1,) if travel else ()
    ways[str(e["id"])] = {key: value for key, value in tags.items()
                         if key in {"highway", "oneway", "junction", "lanes", "maxspeed", "ref", "name", "access"}
                         or key.startswith(("lanes:", "maxspeed:", "oneway:"))}
    for a, b in zip(e["nodes"], e["nodes"][1:]):
        if a == b or a not in nodes or b not in nodes or nodes[a] == nodes[b]:
            continue
        for direction in travel:
            x, y = (a, b) if direction == 1 else (b, a)
            arcs.setdefault((x, y), e["id"])
            outgoing[x].add(y)
            incoming[y].add(x)


def reach(edges, root):
    seen, pending = {root}, [root]
    while pending:
        for other in edges[pending.pop()] - seen:
            seen.add(other)
            pending.append(other)
    return seen


center = min(outgoing.keys() & incoming.keys(),
             key=lambda n: (nodes[n][0] - 17.42)**2 + (nodes[n][1] - 78.46)**2)
keep = reach(outgoing, center) & reach(incoming, center)
if not orr or len(keep) < 2000 or len(keep) > 260_000:
    raise ValueError(f"Expected substantial connected graph plus ORR: {len(keep)} nodes, {len(orr)} ORR ways")
ids = sorted(keep)
idx = {n: i for i, n in enumerate(ids)}
result = {"bbox": BBOX, "source": source, "snapshot_at": snapshot, "retrieved_at": retrieved,
          "raw_sha256": sha256(raw).hexdigest(), "license": "ODbL-1.0", "orr": orr,
          "nodes": [[n, *nodes[n]] for n in ids],
          "arcs": [[idx[a], idx[b], w] for (a, b), w in sorted(arcs.items()) if a in keep and b in keep]}
result["local_source"] = local_source
used_ways = {str(way) for _, _, way in result["arcs"]}
result["ways"] = {key: ways[key] for key in sorted(used_ways)}
result["arc_forward"] = []
# Preserve direction relative to the source way for directional tags.
order = {item["id"]: {tuple(pair) for pair in zip(item["nodes"], item["nodes"][1:])}
         for item in elements if item["type"] == "way" and str(item["id"]) in used_ways}
result["arc_forward"] = [int((ids[a], ids[b]) in order[way]) for a, b, way in result["arcs"]]
result["signals"] = []
if len(sys.argv) > 4:
    points_bytes = Path(sys.argv[4]).read_bytes()
    points = json.loads(points_bytes)
    if len(points_bytes) > 5_000_000 or points.get("remark"):
        raise ValueError("Incomplete signal extract")
    result["signal_source"] = {"snapshot_at": points["osm3s"]["timestamp_osm_base"],
                               "retrieved_at": sys.argv[5], "endpoint": sys.argv[6],
                               "raw_sha256": sha256(points_bytes).hexdigest()}
    for item in points["elements"]:
        tags = item.get("tags", {})
        if item["type"] == "node" and tags.get("highway") == "traffic_signals":
            result["signals"].append([item["id"], item["lat"], item["lon"], idx.get(item["id"]),
                                      tags.get("traffic_signals:direction")])
target = ROOT / "datasets/hyderabad/metro.json.gz"
target.write_bytes(gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0))
print(f"{len(ids)} nodes, {len(result['arcs'])} directed arcs, {len(orr)} ORR segments, {target.stat().st_size} bytes")

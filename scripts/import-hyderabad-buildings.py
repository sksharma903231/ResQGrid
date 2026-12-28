"""Import the named or vertically described OSM building footprints."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import sys

folder = Path(sys.argv[1])
tiles, buildings = [], {}
for source in sorted(folder.glob("buildings-*-source.txt")):
    stem = source.name.removesuffix("-source.txt")
    response = (folder / f"{stem}.json").read_bytes()
    data = json.loads(response)
    if data.get("remark"):
        raise ValueError(stem)
    bbox = re.search(r"\((\d+\.\d+,\d+\.\d+,\d+\.\d+,\d+\.\d+)\)",
                     (folder / f"{stem}.overpass").read_text()).group(1)
    tiles.append({"bbox": list(map(float, bbox.split(","))), "endpoint": source.read_text().strip(),
                  "snapshot_at": data["osm3s"]["timestamp_osm_base"], "raw_sha256": sha256(response).hexdigest()})
    for row in data["elements"]:
        outline = [(p["lat"], p["lon"]) for p in row["geometry"]]
        if len(outline) > 3 and outline[0] == outline[-1]:
            tags = {k: v for k, v in row["tags"].items() if k in {"name", "building", "building:levels",
                    "height", "roof:levels", "addr:street", "addr:housenumber", "addr:postcode", "building:use"}}
            buildings[row["id"]] = [row["id"], outline, tags]
if not buildings:
    raise ValueError("No verified building features")
result = {"license": "ODbL-1.0", "tiles": tiles, "buildings": list(buildings.values())}
Path("datasets/hyderabad/buildings.json.gz").write_bytes(gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0))
print(len(buildings), "building footprints")

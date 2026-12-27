"""Run once after obtaining the public Overpass JSON; offline and reproducible."""
import argparse
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services/core"))
from resqgrid.hyderabad import DATA, prepare, build
from resqgrid.coverage import spatial_cells

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("extract", type=Path)
parser.add_argument("--retrieved-at", required=True, help="Actual retrieval ISO-8601 timestamp with timezone")
parser.add_argument('--source', help='Overpass endpoint used to retrieve the extract')
args = parser.parse_args()
data = prepare(args.extract.read_bytes(), args.retrieved_at)
if args.source:
    data['source'] = args.source
world, _, initial, later = build(data)
cells = spatial_cells(world, "H3")  # fail closed before publishing a geographic snapshot
DATA.parent.mkdir(parents=True, exist_ok=True)
DATA.write_text(json.dumps(data, indent=2, sort_keys=True)+"\n", encoding="utf-8")
print(f"Imported {len(world.nodes)} nodes, {len(world.edges)} arcs; fictional staging {world.stations}, incidents {initial}, {later}; native H3 {len(cells)} cells")

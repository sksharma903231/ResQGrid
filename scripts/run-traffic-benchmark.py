"""Export paired traffic experiments from the existing fictional demand."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/core"))
from resqgrid.traffic import compare
from resqgrid.traffic_demo import DEMAND, PLAN

cases = {
    "competing": (DEMAND, 36),
    "civilian-only": (tuple(vehicle for vehicle in DEMAND if not vehicle.emergency), 36),
    "cutoff": (DEMAND, 15),
}
results = {}
for name, (arrivals, horizon) in cases.items():
    inputs = {"plan": asdict(PLAN), "arrivals": [asdict(vehicle) for vehicle in arrivals], "horizon_s": horizon}
    encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()
    results[name] = {"inputs": inputs, "input_sha256": sha256(encoded).hexdigest(),
                     "replay": compare(PLAN, arrivals, horizon)}
    print(name, {arm: results[name]["replay"][arm]["metrics"] for arm in ("normal", "priority")})
sources = ("services/core/resqgrid/traffic.py", "services/core/resqgrid/traffic_demo.py",
           "scripts/run-traffic-benchmark.py")
data = {"simulation": True, "source_sha256_normalized_lf": {
    path: sha256((ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for path in sources
}, "cases": results}
Path(sys.argv[1]).write_bytes((json.dumps(data, indent=2, sort_keys=True) + "\n").encode())

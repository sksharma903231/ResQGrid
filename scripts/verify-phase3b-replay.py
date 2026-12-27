"""Replay the committed development sample without overwriting its recorded timings."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ROOT / "evidence/tests/phase3b-core-experiments.json"


def stable(value):
    if isinstance(value, list):
        return [stable(item) for item in value]
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items()
                if k not in {"timing", "prep_timing", "production_timing", "oracle_timing"}}
    return value


def main():
    with TemporaryDirectory() as directory:
        target = Path(directory) / "review.json"
        subprocess.run([sys.executable, str(ROOT / "scripts/run-phase3b-core-experiments.py"), str(target)],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        replay = json.loads(target.read_text(encoding="utf-8"))
    source = json.loads(HISTORICAL.read_text(encoding="utf-8"))
    results = {}
    for key in ("cases", "trajectories", "oracle", "feasibility_status"):
        if stable(replay[key]) != stable(source[key]):
            raise SystemExit(f"Replay differs in {key}. Inspect both versions before updating evidence.")
        results[key] = len(source[key])
    print(json.dumps({
        "simulation": True, "purpose": "Phase 3B development replay, no new benchmark",
        "historical_lf_sha256": sha256(HISTORICAL.read_bytes().replace(b"\\r\\n", b"\\n")).hexdigest(),
        "replay_parent": replay["parent_commit"], "python": replay["python"],
        "replay_source_sha256_normalized_lf": replay["source_sha256_normalized_lf"],
        "matched_excluding_timings": results,
        "later_outcomes": [{"case": t["case"], "pair": [
            {"strategy": item["strategy"], "input_sha256": item["input_sha256"],
             "later": item["comparisons"][1]} for item in t["pair"]]} for t in replay["trajectories"]]
    }, indent=2))


if __name__ == "__main__":
    main()

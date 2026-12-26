"""Export actual deterministic evidence-only sample snapshots, not a benchmark."""
from pathlib import Path
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "core"))
from resqgrid.progression import load_scenarios, generate_run
from resqgrid.simulation import load_fixture, public_config
from resqgrid.application import Session


def main():
    data = load_scenarios()
    output = {"purpose": "SYNTHETIC fixture replay, not a benchmark", "seed": 42, "scenarios": []}
    fields = ("location", "compartment", "cause", "activity_proxy", "detector_integrity", "suppression_status",
              "power_state", "water_status", "assistance_count", "occupancy_report", "hazard", "evacuation_status")
    for family in data["families"]:
        run = generate_run(data, family["id"], 42)
        session = Session(**public_config(load_fixture()), run=run)
        samples = []
        for t in range(0, run.horizon_s+1, run.step_s):
            state = session.snapshot(run.incident_id) if t == 0 else session.advance(session.revision)
            passport = state["passport"]
            rec = session.recommendation(run.incident_id, session.revision)
            assertions = {k: {"status": passport["assertions"][k]["status"], "value": passport["assertions"][k]["value"],
                              "evidence_ids": passport["assertions"][k]["evidence_ids"]} for k in fields}
            samples.append({"sim_s": t, "revision": state["revision"], "assertions": assertions,
                            "severity_estimate": passport["severity_estimate"], "resource_requirements": passport["resource_requirements"],
                            "recommendation": {"status": rec["status"], "selected": rec["selected"], "reason": rec["reason"]},
                            "observation_count": len(state["observations"])})
        output["scenarios"].append({"id": family["id"], "samples": samples, "admitted_observation_journal": state["observations"]})
    dest = ROOT / "evidence" / "tests" / "phase2b-sample-passports.json"
    dest.write_text(json.dumps(output, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print(f"Exported {len(output['scenarios'])} families x 7 snapshots to {dest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

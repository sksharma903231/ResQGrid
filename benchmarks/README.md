# Comparative benchmarks

All results use fictional demand and simulation inputs. The development scenarios are public and have been reused for verification.

| Comparison | Recorded results | Reproduce from the repository root with Python 3.12 |
|---|---|---|
| Normal signal operation vs emergency priority | [Raw traffic replay, inputs, counts and hashes](traffic-replay.json) | `python scripts/run-traffic-benchmark.py traffic-results.json` |
| A/B/C/D dispatch and independent oracle | [Existing raw dispatch results](../evidence/tests/phase3a-experiments.json) | `python scripts/run-phase3a-experiments.py joint-results.json` |
| D/Dcov coverage and independent oracle | [Existing raw coverage results](../evidence/tests/phase3b-core-experiments.json) | `python scripts/run-phase3b-core-experiments.py coverage-results.json` |

Use the locked runtime in the root README. Traffic output reproduces byte-for-byte. Dispatch and coverage reports include wall time and run metadata, which vary between runs. Their fixtures, objective values and deterministic work limits enable comparison across runs.

In the full competing-request replay, both policies serve all 11 vehicles. Emergency delay totals 35 s under normal operation and 13 s under priority. Civilian waiting rises from 116 s to 158 s. The civilian-only control gives identical results. The truncated run records observed wait and separates unserved vehicles from completed passages.

The release checks reran both existing oracle suites with 64/64 matches each. In the suboptimal-greedy dispatch fixture, C and D cover the same slots with aggregate ETAs of 52 s and 7 s respectively. In the unfavorable late-base trajectory, coverage-first raises the later summed ETA from 2 s to 28 s. The raw reports include solver limits and equal-outcome cases. These are synthetic development comparisons.

## Interactive Hyderabad metro comparison

[The previous metro regression](https://github.com/sksharma903231/ResQGrid/blob/eca4a18/services/core/tests/test_metro.py) recorded a three-location development replay before the sourced-station and traffic updates, including an alarm at simulated t=45 s while previous vehicles are moving. Dispatch approvals occur at 15 and 60 s. At the second incident, Dcov brings specialist support from 2,298 s to 1,527 s, while its base response arrives at 1,884 s versus 1,527 s with nearest eligible. At the first incident, Dcov arrives 24 s later. The later incident has the same base arrival of 1,047 s in both arms. At the 650 s metric snapshot, both policies cover 2 modeled zones. Emergency delay is 0 s versus 4 s and civilian waiting is 3,820 s in both arms. Those outcomes use the same input and the same traffic rules.

The current [matched-input traffic-period comparison](../docs/hyderabad-traffic-model.md) uses the sourced station set and mapped signal holds.

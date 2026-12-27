# Synthetic single-intersection traffic replay

The backend replay covers the PROJECT.md requirements for conflict-free simulated priority, queues, ordinary phase restoration, and paired evaluation (roadmap AT-11 through AT-13, scoped to one intersection).

Use `resqgrid.traffic.compare(plan, arrivals, horizon_s)` with a synthetic signal plan and arrival schedule. The result includes both arms, per-second greens and passages, per-vehicle waits, and metrics by vehicle class. The caller supplies the complete set of incompatible movement pairs. Each allowed movement can serve one vehicle per second. The run accepts up to eight movements, 1,024 vehicles, and 3,600 seconds.

Both arms use the same arrivals. Normal operation serves each movement in arrival order, breaking ties by vehicle ID. Priority assumes a separate emergency approach queue. It completes the ordinary green, clears the intersection, grants the oldest request one crossing tick, clears again, and resumes at the next ordinary phase. The next priority grant must follow another ordinary green. All-red clearance prevents new entries while the preceding movement clears. All durations are fictional integer seconds.

`reservation_arrival` uses the confirmed coverage-session path and departure time. It sums existing directed edge costs up to the controlled edge and checks that the path cost matches the recorded lifecycle arrival. The replay estimates the extra delay at that edge without modifying the confirmed dispatch session. The crossing tick itself represents the same free-flow passage in both arms.

Waiting is elapsed time from queue entry to passage start. Emergency waiting is the delay added to the free-flow route. Vehicles still queued at the common cutoff contribute observed waiting through the cutoff and are reported as unserved, so their eventual delay remains unknown.

The test fixture uses a four-second green and two-second all-red interval. Across identical demand (two emergency vehicles, nine civilians), all vehicles pass within 36 seconds. Emergency delay totals 35 seconds under normal operation and 13 under priority. Civilian waiting totals 116 seconds under normal operation and 158 under priority. These are fixture results for a single synthetic intersection.

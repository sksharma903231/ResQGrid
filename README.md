# ResQGrid — Every Second Matters

**SIMULATION ONLY.** Hyderabad-inspired emergency-response engineering experiment, not an operational service, safety-certified system, fire prediction, or traffic controller.

Status: Phase 1 planning baseline, **awaiting review**. No application, integrations, tests of application behavior, measured performance, public remote, or release exists yet.

## Purpose

Compare sequential nearest/ETA/equipment-aware dispatch with joint equipment- and coverage-aware allocation plus simulated corridor priority on reproducible, evolving fictional incidents. The contribution is an inspectable experiment and development lifecycle, not first-of-kind dispatch, equipment selection, green corridors or demonstrated real-world benefit.

## Specification and engineering records

- [PROJECT.md](PROJECT.md) — primary, unchanged v1.1 handover; conflicts are recorded rather than silently edited.
- [Product requirements and critical audit](docs/product-requirements.md)
- [Requirements traceability and acceptance tests](docs/requirements-traceability.md)
- [Research registry and verification gaps](docs/source-registry.md)
- [Architecture and interface contracts](docs/architecture.md)
- [Simulation and evaluation methodology](docs/simulation-methodology.md)
- [Decision log](docs/decision-log.md)
- [Risks, assumptions and review gates](docs/risks-and-limitations.md)
- [Development roadmap](docs/development-roadmap.md)
- [Evidence pack](evidence/README.md)

## Repository layout

| Path | Purpose |
|---|---|
| apps/web | Proposed TypeScript command workspace |
| services/core | Proposed Python domain, simulator, optimization and API |
| datasets | Versioned fixtures, provenance and data dictionary |
| simulations | Seeded scenarios and parameter manifests |
| tests | Cross-module integration, safety and scenario contract tests |
| benchmarks | Paired experiment runner, manifests and measured results |
| docs | Requirements, methodology, architecture, ADRs, review |
| evidence | Actual lifecycle, model, capability, test, review and release records |
| .github/workflows | Future CI (not configured) |

No run command is offered until the vertical slice exists and is actually verified. Start with the roadmap review. Git documentation checks are not application tests. Do not connect to emergency services, send alarms or control live signals. In an actual emergency use established local emergency channels.

## Contributing

Read AGENTS.md and PROJECT.md before changes. Keep changes small, review the diff, verify the behavior, log observed results, then make real commits. Never invent prior work, source authority or performance. Public sharing, contest eligibility, license and release details remain subject to owner review.

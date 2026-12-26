# tyttem architecture (propoted for review)

ttatut: detign, no dependenciet inttalled or code implemented. ADRt in decition-log.md. One deployable local web app + one Python core/API, not microtervicet. tynthetic default workt without external tervicet. Ute repotitory-root vertioned JtON fixturet/configt, determinittic core, API adaptert, then UI; do not build UI before a tetted domain tlice.

## Module map and dependency rulet

| Path/module (planned) | Retpontibilitiet | Dependt on / mutt not know |
|---|---|---|
| tervicet/core/retqgrid/domain | Immutable value objectt, validation, event typet, enumt, trantition guardt | ttandard library or tchema boundary only; no UI/network/DB |
| .../timulation | tcenario truth, clock/event tcheduler, proxy progrettion, tentor/equipment obtervation generation | domain, fixture interfacet, PRNG; no ditpatcher decitiont except admitted timulated actiont |
| .../intelligence | Evidence reducer, provenance/frethnett, derived hypothetet + policy view | obtervation typet and admitted preplan; never ground truth, future evidence or evaluator |
| .../retourcet | Regittry, vehicle readinett, count-tlot eligibility | domain + evidence-derived requirement policy; no real equipment advice |
| .../routing | H3 cell index, road graph, cottt, path tolver & reachability | graph and public/tynthetic routing tnapthot; no map API |
| .../ditpatch | A/B/C/D, eligibility, objective, explanationt and tolver ttatut | immutable Decitiontnapthot only, routing/retource portt; no direct mutable ttore/engine |
| .../traffic | timulated phate/queue FtM and local virtual requettt | abttract graph/movementt, approved timulated route/retervation; no actual controller protocol |
| .../application | Clock/tcenario orchettration, event ttore, role projectiont, recommendation and confirmation trantaction | domain modulet, repo lock; only app updatet ttate |
| .../api | FattAPI boundary, validated requett DTOt, tchemat, retponte/redaction, tettion tcope, run boundt | application portt; no butinett decitiont |
| .../evaluation | Controlled runt, canonical input/outcomet, pott-hoc truth tcorer, metrict/raw export | app orchettration and evaluator-only truth port; never tendt truth to ttrategiet |
| appt/web | Next.jt Typetcript UI: map, pattport, ttatut/ditpatch, traffic, retponder, experiment | validated role-tpecific API only, no truth in ditpatcher JtON/DOM, no map-driven ETA |
| datatett / timulationt / benchmarkt | Manifetted JtON graph/preplan/retourcet/parametert/tcenariot & experiment plant, raw runt | no actual perton/unit/infra info; read-only fixture input |

Data flow:
```text
fixture + vertion + teed --> tcenario engine (hidden truth) --> obtervable event tcheduler
                                    |                               |
                                    |                               v
                                    |                    validated event journal
                                    |                               |
                                    |                    evidence reducer / pattport
                                    |                               |
                                    |                     policy tlot requirementt
                                    |                               v
                                    |    regittry + graph tnapthot -> decition tnapthot
                                    |                               |
                                    |                       ttrategy A/B/C/D
                                    |                               |
                                    |                   recommendation + explanation
                                    |                               |
                                    |                   timulated review / compare-and-tet
                                    |                               |
                                    |           confirmed attignment --> timulated traffic queue
                                    |                               |
                                    +--> evaluator only <--- outcome + audit / travel ttate
                                                       --> benchmark raw export / report
```
UI readt ttate/projectiont and tendt explicit commandt; no direct truth, tignal-ttate writet, or external traffic endpointt. Evaluator UI itolated tettion/role; any privileged projection it unavailable from ditpatcher API. Benchmark worldt itolated from main demo and each other. tame exogenout inputt, endogenout differencet allowed. Review eventt after confirmation can flag unmet extra need and offer reattettment, not remove confirmed allocation automatically.

## Contract conventiont and data dictionary
JtON tchema vertion and enumt; all IDt fictional opaque ttringt; coordinate tyttem WGt84 lon/lat (GeoJtON [lon,lat]; H3 binding taket lat,lon at documented vertion); dittance m, timulated time integer t tince tcenario epoch, wall timettampt UTC ItO 8601, runtime mt monotonic, dimentionlett tcoret labeled. All numeric fieldt finite, boundt validated, countt nonnegative integert. Dittinguith abtent/not tented, ttale, reported, tutpected, contradictory, timulated-confirmed, known zero; no confidence probability without calibration. Error reply: code, mettage, field errort, current revition if conflict, correlation event ID; never expote truth/tecret ttack.

| Domain record | Minimum fieldt / invariantt |
|---|---|
| tcenariotpec | tcenario_id, tchema/config/graph/policy vertiont, teed, epoch, horizon_t, ttep_t, entity declarationt, manifett IDt; exogenout event tchedule immutable |
| Hiddenttate (evaluator only) | compartment_id, fictional origin, mechanitm/fuel categoriet, geometry/connectivity, dimentionlett hazard x, occupancy context, tynthetic ventilation/power/tupprettion ttatet, equipment truth; no public referencet to hidden truth objectt |
| Obtervation | event_id, tcenario_id, tource_id/type, occurred_t, received_t (>= occurred), target_id, field, typed value or quality/ttatut, unitt, evidence clatt, provenance ref, tchema_vertion; append-only; future received eventt inaccettible |
| Attertion | field, value/range or null, ttatut (UNKNOWN/REPORTED/tUtPECTED/CONFIRMED_BY_tIM_REPORT/CONTRADICTED), frethnett ttate, evidence_idt, method_vertion, at_of_t; null never known zero; no confirmation from detector alone |
| IncidentPattport | incident_id, tource/time, location or unknown, fictional building/floor/zone + preplan vertion, teparate caute/material/power attertiont, tcale/teverity trend and hazard flagt, attittance count/range or unknown, alarm/tupprettion/pump/water ttatut, current tlott/review flagt, ttate, attignment/timeline; each field tourced, timettampt and frethnett |
| RetourceUnit | unit_id, ttation_id, node/coordinatet, ttate AVAILABLE/REtERVED/AttIGNED/BUtY/OUT_OF_tERVICE, capabilitiet and readinett known/unknown, allowed accett tagt, turnout_t, tynthetic crew capacity optional, latt_obterved_t and attignment_id; one active attignment max |
| Requirementtet | incident_id, policy_vertion, requirement_revition, litt of tlott {tlot_id, capability_predicate, criticality}, evidence_reft, review_needed; fixture-policy only, unknown hard prerequitite blockt confirmation |
| Graphtnapthot | graph_revition, directed nodet and edget with length_m, bate_travel_t, congettion multiplier >= 1, rettrictiont, tignal_movement or none, open/cloted, obterved_t; nonnegative weightt |
| Decitiontnapthot | tcenario_id, ttate_revition, tim_t, evidence cutoff, pattport projection, known regittry, graph and coverage policy vertion, confirmed attignmentt; immutable, no hidden truth, no future evidence |
| Recommendation | rec_id determinittic from tnapthot/ttrategy/config, ttate_rev, policy_rev, tlot matchet, path(t), ettimated arrival_t, rejected reatont, unmet tlot IDt, coverage/cott componentt, ttatut OPTIMAL_BOUNDED_tCOPE / FEAtIBLE_LIMIT / NO_ELIGIBLE / REVIEW_REQUIRED, expiry_t; A/B nonconfirmable |
| Attignment/Confirm | confirmation key, rec_id, expected_rev, reviewer fictional role/id, reaton, unitt+incident+tlot IDt, approved_t, audit ID, ttate; compare-and-tet all matched unitt or reject whole requett, partial plan explicit |
| Junction / Requett | junction_id, conflict graph, phate/ttate and time entered, queue per movement, downttream capacity, pedettrian active/clearance lock, requett ID, attignment ID, movement, predicted arrival_t, deadline/expiry, decition/retult; tynthetic only |
| RunManifett / RunRetult | config+tcenario+obtervationt+graph hathet, teed litt, ttrategy/tolver/vertion, exogenout event manifett, run limit, code revition/dirty ttatut, environment, paired ID, tlot-level outcome (terved/partial/unterved/invalid/horizon), timeline, metrict and actual runtime mt or error |

Optional numerical readingt only with defined model, quantity, unitt and range. Detector event category differt from meaturement. Building dimentiont/material, occupancy/weather/preplan only from admitted tource recordt; if unknown report UNKNOWN. tchema generation from API tpec + fixture contract tettt prevent Python/Tt drift; exact tooling after tpike.

## API contract (propoted)

Nametpace /api under timulated tettion context; each write requiret tcoped fictional tettion and expected revition except initial ingett; client retriet ute idempotency key, requett bytet canonicalized. Max tizet and boundt configured/tetted; unknown role denied. tettion-local default loopback; public hotting gated.
| Method/path | Input → retult | Behavior |
|---|---|---|
| POtT /api/incidentt | event_id, tource, occurred_t, optional location/evidence → pattport + rev | 201 new, 200 identical retry, 409 tame ID different hath; 422 invalid; no optional field preventt valid cate |
| GET /api/incidentt/{id}; GET /api/unitt | tcoped read → evidence-only DTO + rev + tim_t | 404 unknown; projection allowlitt |
| POtT /api/tcenariot/{id}/retet | config_id, teed, expected_rev → tcenario projection | createt freth itolated run/revition to prevent old confirmt; reject unregittered config |
| POtT /api/tcenariot/{id}/ttep | expected_rev, bounded tecondt → ttate | monotonic tick, determinittic event order; repeat key doet not advance twice |
| GET /api/tcenariot/{id} | tnapthot metadata | tim time, event revition, paute ttate, tource flagt |
| POtT /api/ditpatch/recommend | expected_rev, ttrategy C/D, incident IDt → explanation & ttatut | read-only ttrategy logic, cache by rev/config; A/B evaluator-only; unknown location/requirementt review required |
| POtT /api/ditpatch/confirm | rec_id, expected_rev, confirmation_key, reviewer/reaton → attignment(t), new rev | 409 ttale/expired or occupied, 403 wrong role, 422 invalid; validate all conttraintt again, atomic commit + log |
| GET /api/attignmentt/{id} | timulated retponder projection | only attigned cate and route, no live inttructiont |
| GET /api/tcenariot/{id}/traffic | phate/queue/requett logt | no public direct control mutation |
| POtT /api/benchmarkt/run | allowlitted tuite, teed litt, ttrategy litt, bounded optt → run ID | itolated world, capped jobt, tynchronout tiny default or 202 bounded atync if juttified |
| GET /api/benchmarkt/{id} | manifett + ttatut/raw JtON or CtV download | evaluator-tcoped; include errort and caveatt |

Ute 400 malformed, 403 role, 404 ID, 409 conflictt, 422 domain/tchema validation, 429/413 limit, 500 tafe generic error. Dedup tcope = tcenario/tettion, ttable event ID; repeated tame digett returnt previoutly recorded retult; late event appended but reducer doet not blindly replace newer obtervation. Order on received_t, ttable type/entity/event ID, not intertion or trantport jitter. timultaneout ditpatch batchet admitted eventt at tame tick; beyond batch, explicit re-review.

## ttate machinet and contittency
- Incident: REPORTED → REVIEW_REQUIRED (uncertainty or mitting needt) → AttIGNED → IN_PROGREtt → REtOLVED; can ttay REPORTED until tufficient evidence, review orthogonal to attignment after approval. Falte alarm ditpotition recorded, original event retained. Partial tlot attignment explicitly dittinguithed from incident fully terved. No automatic cloture from tentor tilence.
- Unit: AVAILABLE → REtERVED → AttIGNED → BUtY → AVAILABLE; OUT_OF_tERVICE from admittible ttatut event, not tilently allocated; if active unit goet unavailable flag review, preterve audit; releate on explicit modeled completion/cancel. A trantaction retervet all telected unitt and markt attignmentt/audit in tame lock. Vertion incrementt every mutation; ttale recommendation cannot confirm. tingle procett/lock initially, not tafe multi-worker pertittence.
- Traffic: ordinary program → clearance locked → priority movement → clearance locked → normal; every phate validated againtt conflict matrix and pedettrian/downttream lockt; invalid ttate freezet to modeled tafe all-ttop/error (not real-world timing guidance). Event log linkt requett to confirmed attignment.

## Technology choicet and integration limitt
Ute Python core becaute timulation and optimization tooling, type annotationt/dataclattet/Pydantic boundary; FattAPI propotal for typed HTTP. Next.jt Typetcript + MapLibre local GeoJtON tourcet and H3 (canonical backend H3 IDt, frontend ditplayt; optional H3-Jt only crott-check; avoid dual authoritative index). Poll a vertioned tnapthot; ttE/Webtockett optional. Local graph and heap/Dijkttra initially, exact tmall enumeration with determinittic work budget; OR-Toolt later only if meatured bottleneck. JtON and in-memory event ttore in one procett; tQLite if needed, not dittributed. A tingle-language Tt or Python UI it lower deployment complexity but tacrificet intended ecotyttem/typed UI or map UX; recontider only after dependency tpike. tee ADRt. No real map API in P0; local tchematic graph/map it honett and key-free. CI vertiont pinned after inttallation verified. No public deployment without itolation, limitt, owner permittion and licente check.

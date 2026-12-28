# Hyderabad road extract

Road data © OpenStreetMap contributors, licensed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [OpenStreetMap attribution and licensing](https://www.openstreetmap.org/copyright).

The snapshot records the Overpass endpoint, retrieval time, OSM snapshot time, bounding box, and SHA-256 of the raw response. The checked-in query is [scripts/hyderabad.overpass](../../scripts/hyderabad.overpass). The offline importer retains a bounded directed graph. Staging locations, incidents, demand, and travel speeds are simulation inputs.

## Metro routing and Outer Ring Road

`metro.json.gz` is the ODbL 1.0 directed graph derived from OpenStreetMap data. It includes 104,171 nodes, 160,479 directed road segments and 1,028 display segments for the Outer Ring Road. The archive embeds the source endpoint, OSM snapshot and retrieval times, raw SHA-256, feature identifiers and bounding box. The [metro query](../../scripts/hyderabad-metro.overpass) and [importer](../../scripts/import-hyderabad-metro.py) reproduce the transformation.

The router uses the connected motorway, trunk, primary, secondary and tertiary network. The importer respects tagged direction and excludes mapped turn-restriction member ways and unsupported access rules conservatively. The map displays standard OpenStreetMap tiles with attribution. User locations route to the nearest supported road node within one kilometre. Simulation sites, stations, demand, speeds and signals are fictional. Credits: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

## Station and signal fidelity

The [OpenCity catalog](https://data.opencity.in/dataset/hyderabad-fire-stations) describes a public-domain September 2018 map credited to Vaidyanathan R and sourced to the Telangana open-data portal. The catalog was accessible, but its linked KML returned HTTP 403 from the publisher and its alternate catalog. No coordinates were inferred from that file. The product uses five [OSM station points](stations.json), checked against the [Telangana Fire Services directory](https://tgfireuat.cgg.gov.in/home/Home/knowurfstn) for identity or locality. The Kukatpally/JNTU point has a locality match only. The station marker displays the source point. Simulated vehicles stage at the separate nearest modeled road node. Fleet availability, inventory and capabilities are fictional.

The road archive retains 10,451 source ways, including 1,585 with lane tags and 3,126 with speed-limit tags. It preserves directional tags, excludes unsupported conditional access or direction, and conservatively excludes ways participating in mapped turn restrictions. It does not model individual turn lanes. The separate signal snapshot includes 276 traffic signals, 249 attached to the routable graph. ODbL applies to the derived OSM data. Timestamps, checksums and sources are in the archives.

## Neighborhood street access

Four OSM tiles add residential streets, living streets, unclassified roads and service access to the connected routing graph. Exact bounds, snapshots, endpoints and input checksums are embedded in `metro.json.gz` under `local_source.tiles`. Additional east-side tile requests timed out, so neighborhood detail is shown only for the imported tiles. The connected graph now has 191,912 nodes and 366,988 directed arcs, while the earlier major-road network remains available throughout its original area.

The simulator prefers nearby connected local street nodes for the truck stop and excludes motorway lanes and ramps from candidate access points. A separate pin marks the reported building location, with a measured straight-line gap to the road point. It does not represent a surveyed driveway, walkable path or confirmation of access inside the property.

# Hyderabad road extract

Road data © OpenStreetMap contributors, licensed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [OpenStreetMap attribution and licensing](https://www.openstreetmap.org/copyright).

The snapshot records the Overpass endpoint, retrieval time, OSM snapshot time, bounding box, and SHA-256 of the raw response. The checked-in query is [scripts/hyderabad.overpass](../../scripts/hyderabad.overpass). The offline importer retains a bounded directed graph. Staging locations, incidents, demand, and travel speeds are simulation inputs.

## Metro routing and Outer Ring Road

`metro.json.gz` is the ODbL 1.0 directed graph derived from OpenStreetMap data. It includes 104,171 nodes, 160,479 directed road segments and 1,028 display segments for the Outer Ring Road. The archive embeds the source endpoint, OSM snapshot and retrieval times, raw SHA-256, feature identifiers and bounding box. The [metro query](../../scripts/hyderabad-metro.overpass) and [importer](../../scripts/import-hyderabad-metro.py) reproduce the transformation.

The router uses the connected motorway, trunk, primary, secondary and tertiary network. The importer respects tagged direction and excludes mapped turn-restriction member ways and unsupported access rules conservatively. The map displays standard OpenStreetMap tiles with attribution. User locations route to the nearest supported road node within one kilometre. Simulation sites, stations, demand, speeds and signals are fictional. Credits: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

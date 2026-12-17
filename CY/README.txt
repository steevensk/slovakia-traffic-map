V30 CYCLING-INFRASTRUCTURE + DESIGNATED-ROUTE CANDIDATE
========================================================
Baseline: V29.1 production traffic map.
Status: development / visual-validation candidate. V29.1 remains PROD.

WHAT V30 ADDS
-------------
1. Physical cycling infrastructure
   - Solid bright-cyan line with thin dark outline.
   - Existing prebuilt coverage: Austria/Burgenland (GIP), Czech 4-region scope,
     and Polish Małopolskie / Slaskie / Opolskie (OSM-derived).
   - Clickable cycling-infrastructure popup shows, where available:
     name/reference, infrastructure type, surface, displayed segment length,
     region/country and source.

2. Live completion of missing physical-infrastructure coverage
   - At zoom 10+, the browser requests current OSM cycling data for the visible
     map area where required for Slovakia, Hungary and Podkarpackie.
   - Only hard/paved-surface cycling features are added to the cyan layer.
   - Results are cached for the browser session to reduce repeated queries.
   - No manual .osm.pbf upload is required.

3. Designated cycling routes
   - Separate blue/white dashed layer, visible from zoom 9+.
   - Loaded on demand from OSM route=bicycle relations for the visible map area.
   - Covers the current traffic-map scopes: Slovakia, Hungary, the four southern
     Polish voivodeships, the four Czech preview regions and Burgenland.
   - Route popups show, where available: name, ref/number, route network
     (international/national/regional/local), operator, visible segment length,
     underlying way type and surface.
   - The route continues across ordinary roads/paths where OSM maps it as part of
     the designated route.
   - Route designation DOES NOT imply low motor traffic. Existing traffic colours
     remain the source for traffic assessment where traffic-count data exist.

LIVE DATA DESIGN
----------------
The live OSM data are requested from public Overpass API endpoints only when the
user zooms into an area. This avoids shipping or manually uploading very large
country PBF files. A second public endpoint is configured as a fallback.

If the live OSM service is temporarily unavailable, the traffic map and the
prebuilt cycling-infrastructure layer remain functional; only newly requested
live cycling/route features may be missing until the service is available again.

DATA / VISUAL RULES
-------------------
- Traffic data and traffic styling are unchanged from V29.1.
- Motorways/expressways remain excluded from the traffic datasets.
- Solid cyan means physical cycling infrastructure.
- Blue/white dashed means designated cycling route.
- The designated-route layer is placed above traffic using a dashed treatment so
  traffic colours remain visible between route dashes.
- Country filters are applied to both traffic and live route features.

FILES
-----
index.html
slovakia_traffic_2022_2023.geojson
hungary_traffic_2024.geojson
poland_traffic_2025.geojson
czech_traffic_2025.geojson
austria_burgenland_traffic_2025_pilot.geojson
cycling_infrastructure_v30.geojson
V30_QA.txt
README.txt

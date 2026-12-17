Traffic map V30 - cycling infrastructure development build
Date: 2026-12-17
Baseline: V29.1 production

Purpose
- Add the first separate cycling-infrastructure overlay without changing the existing traffic-severity logic, country traffic datasets, road search behavior, filters or popup calculations.
- Preserve the V29.1 Slovak zero-padded road-search fix.

Cycling infrastructure styling
- Bright cyan line with a thin contrasting dark outline.
- Rendered in its own Leaflet pane below the traffic layer, so traffic colours remain the primary visual signal.
- Hidden at overview zoom levels <=7, partially visible at zoom 8, fully visible from zoom 9.
- Optional toggle: "Show paved cycling infrastructure".
- Dashed light-blue/white styling is intentionally deferred for later visual evaluation.

Cycling data included in this V30 build
- Austria / Burgenland: GIP 26.04 BIKE_INFO, using confirmed paved separated/shared paths, cycle lanes and bicycle streets. Because the supplied B/L GIP network is not an administrative-boundary file, municipal BIKE_INFO features are selected spatially near the Burgenland AT1 road network; treat the outer edge of this overlay as pilot/approximate coverage.
- Czechia: OpenStreetMap extracts for Jihomoravsky, Zlinsky, Moravskoslezsky and Olomoucky.
- Poland: OpenStreetMap extracts for Malopolskie, Slaskie and Opolskie.
- Slovakia, Hungary and Podkarpackie cycling overlay are NOT yet included because matching OSM source extracts were not available in the supplied project files.

Conservative infrastructure filter
- Confirmed paved/hard-surface cycling infrastructure only.
- Nearby fragments are grouped across gaps up to about 150 m.
- Corridors >=1 km are retained; named/strategic fragments >=300 m are retained as an exception.
- OSM source classes include separated cycleways, designated paved shared paths, cycle lanes and cycle tracks.
- GIP uses physical/shared cycle paths, cycle lanes/multi-purpose strips and bicycle streets; signed route-only/low-traffic recommendations are not drawn as physical infrastructure.

Files
- index.html
- cycling_infrastructure_v30.geojson
- slovakia_traffic_2022_2023.geojson
- hungary_traffic_2024.geojson
- poland_traffic_2025.geojson
- czech_traffic_2025.geojson
- austria_burgenland_traffic_2025_pilot.geojson

Status
- DEVELOPMENT / visual-validation candidate.
- V29.1 remains the current production version until V30 is visually reviewed and accepted.

CZECHIA 3-REGION FINAL V23

Regions finalized in this release:
- Jihomoravský
- Zlínský
- Moravskoslezský

Traffic source: ŘSD CSD 2025 V2 workbook
Geometry source: OpenStreetMap Geofabrik regional extracts dated 2026-12-10

Czech strict-QA sections included: 1012
D: 54
I: 210
II: 485
III: 263

V23 changes over V22:
- OpenStreetMap Standard is the default basemap.
- Esri World Street Map is retained as an optional legacy basemap for comparison/rollback.
- Traffic datasets, Czech geometry, traffic classification, popups, heavy-vehicle logic and zoom-tier logic are unchanged from V22.
- Czech search placeholder updated with a Czech road/town example; search behavior unchanged.

Czech geometry methodology is accepted for reuse on additional regions:
- CSD 2025 V2 provides traffic values and section metadata.
- OSM provides road geometry only.
- Strict endpoint inference and route matching.
- Official CSD section length is a mandatory QA control.
- Maximum accepted geometry-length deviation: 20%.
- Uncertain sections are withheld rather than approximated.
- D/I/II are recovered first; Class III is added under the same QA rule.
- Existing SK/HU/PL datasets must remain byte-for-byte unchanged during CZ expansion.

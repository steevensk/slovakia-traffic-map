CANDIDATE v24 – Czech 3-region recovery review

This candidate keeps the v23 UI/basemaps and replaces only the Czech traffic GeoJSON with the enhanced recovery result.

Usable CSD scope: 2118 sections
Visualized: 1639 sections (77.4%)
Change vs v23: +627 sections

Coverage by region:
- Jihomoravský: 708/818 (86.6%)
- Moravskoslezský: 619/839 (73.8%)
- Zlínský: 312/461 (67.7%)

Coverage by class:
- D: 68/78 (87.2%)
- I: 385/548 (70.3%)
- II: 802/968 (82.9%)
- III: 384/524 (73.3%)

Remaining exclusion reasons:
- no_route: 112
- start_endpoint_unresolved: 100
- end_endpoint_unresolved: 95
- length_mismatch_after_hybrid_rule: 93
- both_endpoints_unresolved: 49
- suffix_road_identity_ambiguous: 21
- no_osm_ref_geometry: 7
- ambiguous_route: 2

Key QA change: correct-road identity remains mandatory, but short sections are no longer rejected solely because a small absolute boundary error produces a large percentage error. Administrative boundaries and internal chain anchors are also used.

Use manual_qa_czech_v24.csv for targeted visual review of newly recovered sections.

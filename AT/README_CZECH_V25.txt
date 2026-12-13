CZECH TRAFFIC RECOVERY CANDIDATE v25

Scope: Jihomoravsky + Zlinsky + Moravskoslezsky.
Source traffic: RSD CSD 2025 V2.
Geometry: OpenStreetMap Geofabrik extracts dated 2026-12-10.

Coverage: 1907 / 2118 usable D/I/II/III sections = 90.0%.

By region:
- Jihomoravsky: 790 / 818 = 96.6%
- Zlinsky: 384 / 461 = 83.3%
- Moravskoslezsky: 733 / 839 = 87.4%

By class:
- D: 77 / 78 = 98.7%
- I: 445 / 548 = 81.2%
- II: 912 / 968 = 94.2%
- III: 473 / 524 = 90.3%

QA principle:
- Correct road identity is mandatory.
- Boundary uncertainty is tolerated when the road corridor is unambiguous.
- Relative and absolute length differences are both considered, especially for short sections.
- Ambiguous competing road branches remain excluded.

New v25 recovery classes:
- B-sandwich: missing run between validated neighboring CSD sections.
- B-propagated / B-directional-ref: one-sided continuation using official cumulative length and validated heading.
- B-ref-gap: short unreferenced OSM connectors bridge temporary ref gaps.
- B-corridor: local road-corridor routing between validated boundaries.
- B-whole-road: single CSD section mapped to one clear OSM road corridor.
- B-whole-road-group: entire road group recovered where all sections share identical traffic values.

Manual review:
See manual_qa_czech_v25.csv. It contains 12 deliberately difficult examples with midpoint GPS coordinates.

Existing SK/HU/PL traffic datasets and v24 UI/basemap behavior are unchanged.

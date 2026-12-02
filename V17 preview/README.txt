South Poland traffic candidate v17

UI baseline: v14/v16; no intentional look-and-feel redesign.
SK and HU GeoJSON files copied unchanged from v16.

Poland sections loaded: 1326
Existing Podkarpackie + accepted national roads from v16: 755
New accepted DW sections (Małopolskie/Śląskie/Opolskie): 571 of 620 official DW sections (92.1%).
Withheld DW sections: 49. These are listed in poland_dw_geometry_qa_v17.csv with include_v17=NO.

New DW acceptance rule:
- automatic OK, or
- REVIEW only when measurement-point snap <= 500 m and reconstructed/official length ratio is 0.65–1.35.
Clearly unreliable or unanchored sections are withheld rather than drawn.

Manual acceptance sample: manual_qa_roads_v17.csv

Counts by region/network:
- Małopolskie / DW: 203
- Małopolskie / NATIONAL: 168
- Opolskie / DW: 107
- Opolskie / NATIONAL: 99
- Podkarpackie / DW: 176
- Podkarpackie / NATIONAL: 131
- Śląskie / DW: 261
- Śląskie / NATIONAL: 181

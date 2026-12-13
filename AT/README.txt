South Poland traffic candidate v18

Based on v17/v14 UI baseline.
Polish features: 1332.

Changes from v17:
- Corrected DW942 overlapping geometry.
- Recovered DW925 sections 24178, 24179, 24180 from official chainage + OSM continuity.
- Recovered DW921 sections 24161 and 24162.
- Recovered DW935 section 24296 with constrained OSM routing.
- DW933 section 24207 and DW937 section 24224 remain withheld because current OSM geometry does not reconcile sufficiently with official section length/boundaries.
- Remaining DW925 sections 24266, 24267, 24182 remain withheld after an OSM-ref discontinuity; no traffic values are invented.
- DK79/DK86 and similar urban gaps may be genuine GPR source gaps in cities with powiat rights.
- Popup Why + annual-average content consolidated into one line; traffic total/heavy count and final comfort assessment use the road colour.
- Existing traffic thresholds retained; 10k+ is now explicit in the legend and high-volume colours are more distinct (strong red / dark burgundy).

SK/HU GeoJSON files unchanged.

v19 final pre-production tuning:
- Popup uses "Daily average"; annual-baseline context moved to footer.
- Zoom performance optimized by splitting traffic rendering into major / Class II / Class III tiers.
- Major roads are no longer restyled on zoom.
- Class II/III redraw only when crossing a visibility/prominence threshold; hidden tiers are removed from the renderer.
- Zoom thresholds and visual appearance are unchanged from v18.

Czech recovery candidate v25: 1907/2118 usable sections (90.0%). See README_CZECH_V25.txt.

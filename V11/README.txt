Slovakia + Hungary traffic map - truck exposure logic v8

Upload these three files to the GitHub repository root:
- index.html
- slovakia_traffic_2022_2023.geojson
- hungary_traffic_2024.geojson

Truck exposure adjustment:
- <250 trucks/day: no band increase
- 250-999 trucks/day: +1 band
- 1,000+ trucks/day: +2 bands
- if truck share is 30% or more and the road already has at least 250 trucks/day: +1 additional band
- total adjustment capped at +3 bands

This release keeps the mobile interaction/layout fixes from v7 unchanged.


v9 changes:
- Uses a common Heavy vehicles definition for exposure logic.
- Slovakia: SSC T category (goods/commercial vehicles + buses).
- Hungary: official aadt_heavy_motor (buses + truck classes), with component-sum fallback.
- Popup wording changed to plain-language annual/weekday vehicle totals and heavy-vehicle share.


SK+HU+PL Podkarpackie candidate
--------------------------------
Base UI/UX: slovakia_hungary_search_v10 (production baseline).
Added: podkarpackie_traffic_2025.geojson extracted from finalized Podkarpackie visualization V15.
SK and HU GeoJSON files are unchanged from v10.
Polish weekday estimates are intentionally not modelled; annual average remains displayed for PL if a weekday is selected.
This is a test candidate, not yet production.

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

Candidate v12 changes
---------------------
- Added zoom-dependent road prominence using one common hierarchy across SK/HU/PL:
  * Motorway/expressway and Class I remain fully visible at wide zooms.
  * Class II is hidden at z<=6, faint at z7, medium at z8, full from z9.
  * Class III/minor roads are hidden through z8, faint at z9, medium at z10, full from z11.
- Traffic colours and the existing v10 traffic-severity line-width logic are preserved; zoom only scales prominence by road class.
- Hidden minor roads remain searchable; road search zooms in far enough for them to become visible.
- Polish popup now follows the SK/HU structure more closely.
- Polish weekday block explicitly states that weekday estimates are unavailable instead of using a separate QA-style message.
- Polish footer simplified to Podkarpackie + road + GPR section + source; geometry QA wording removed from the user popup.
- Polish weekday modelling remains deferred.
- SK and HU GeoJSON files remain byte-for-byte identical to v10 production.

v13 tuning vs v12:
- Zoom prominence thresholds shifted one level earlier so Class II/III roads become visible sooner while preserving the same default map extent and traffic colour logic.

v14 changes vs v13:
- Popup cleanup across SK/HU/PL:
  * removed the separate heavy-vehicle exposure badge;
  * moved Why? directly below the traffic verdict;
  * renamed +N bands to +N traffic severity bands;
  * removed the repeated final traffic rating from Why?;
  * moved "Both road directions combined" into the footer section.
- Polish popup keeps the same compact weekday-unavailable message.
- Town search now requests Nominatim namedetails and prefers the local-language place name by country:
  * Slovakia -> name:sk
  * Hungary -> name:hu
  * Poland -> name:pl
  with fallback to the generic OSM/Nominatim name.
- Road-number search logic is unchanged.
- SK, HU and PL traffic GeoJSON files are unchanged from v13.


V15 SOUTH-POLAND NATIONAL-ROAD EXPANSION PREVIEW
- Keeps full Podkarpackie dataset from v14 (DW + national roads).
- Adds validated GDDKiA GPR 2025 national-road sections for Małopolskie, Śląskie and Opolskie.
- DW roads for the three new voivodeships are NOT included in this preview because official GPR DW results do not include line geometry; matching requires the same regional OSM geometry pipeline used for Podkarpackie.
- Do not deploy this preview as the final multi-region production release.

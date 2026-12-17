Traffic map V29.2-c1 - bug-fix candidate (NOT production)
Date: 2026-12-17
Base: PROD V29.1 (releases/prod_v29_1). Only index.html changed.
The five traffic GeoJSON files are byte-for-byte copies of V29.1.

Changes
1. Sections without a traffic count are hidden (5 Polish sections on DW 925 / DW 921
   were drawn as "Very quiet" with 0 vehicles). The status line says how many were hidden.
2. Tap or click on a road opens the details panel on every device. Tablets wider than
   768 px previously got no details. Desktop keeps the hover preview and can now pin
   details with a click.
3. Weekday selection recolours the map (decision 2026-12-17): Slovak and Hungarian roads
   use the modelled weekday estimate, including the heavy-vehicle adjustment for that
   day. PL/CZ/AT stay on the annual average. "Annual average" gives the same colours as V29.1.
4. Mobile: short header title (the long subtitle shows on desktop only), legend is
   collapsible and starts collapsed on phones, and no longer sits behind the attribution.
5. Data credits (traffic sources, OSM ODbL, GIP CC BY 4.0) are a separate attribution
   entry that stays when the Esri base map is chosen.
6. Rating text in popups is dark with a colour swatch (yellow text on white was unreadable);
   traffic figures are bold dark text.
7. Polish source notes (roadworks remark on 4 DW 865 sections, historical 2020/21 proxy
   on DW 864) are shown in the popup.
8. Summary: heavy-vehicle share uses the same day basis as the average and leaves out
   Burgenland (no heavy-vehicle data).
9. Legend: one label per colour (8 bands) and a note on weekday colouring.
10. Title and town-search message now include Austria.
11. All data values in popups are HTML-escaped.
12. Map bounds are only computed for the initial fit, not on every filter change.

Not changed: traffic bands, colours, heavy-vehicle thresholds, road search
(Slovak zero-padding fix intact), "Show roads up to" filter (still annual average
before the heavy-vehicle adjustment), data files.

QA (smoke_test.py, headless Chrome over HTTP, 22/22 pass; V29.1 fails 5 of the same checks)
- Desktop 1280 px, tablet 1024 px touch, phone 390 px touch: no uncaught JS errors.
- All five country statuses loaded; 12,524 visible sections (12,529 minus 5 without count).
- Search: 75 / I/75 / I 75 -> Slovakia 000075, 47 sections; 63, I/63, 500, II/500, DW835, B50 OK.
- Saturday recolours the map; back to Annual average gives identical canvas output.
- Tap/click opens details on desktop, tablet and phone.
- OSM and GIP credits visible with the Esri base map.
- Phone header fits its bar; legend starts collapsed.
Not tested here: real devices, live tiles (blocked in the test environment), live
Nominatim town search.

Run the test yourself:
  pip install playwright && python -m playwright install chromium
  python -m http.server is NOT needed; the script serves the folder itself:
  python smoke_test.py "C:\Claude\Traffic Visualization\candidates\v29_2_c1"

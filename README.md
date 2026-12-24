# Traffic map for cyclists · V29.8 (production)

Live at https://steevensk.github.io/slovakia-traffic-map/ since 24 December 2026, replacing V29.7 (kept in `V29.7-candidate/` and in the project folder as `releases/prod_v29_7.zip`). The `*.geojson` files directly in the repository root are the V29.1 data, kept for rollback and no longer loaded; the map reads `data/`. Test versions stay in their own folders (`V29.8-candidate/` is the same build).

## What changed since V29.7

Only Hungary's workday and weekend values. Yearly averages, data files, other countries, bands and colours are the same.

- **Heavy vehicles have their own weekly pattern.** They used to rise and fall with all traffic, which made weekend trucks and buses about 2.3 times too high and workday ones too low. Now: workday 125%, weekend 37% of the yearly average.
- **All traffic uses measured patterns** for the profiles a to f. The former factors had no documented source.
- **Source:** Magyar Közút, "A közúti forgalom figyelemmel kísérése 2025", 200 stations outside motorways, read by `pipeline/hungary_weekly_factors.py`. Limits: Saturday is derived, only 20 stations are on four- or five-digit roads, and the holiday profiles e and f rest on 13 and 11 stations.
- **Bars by day:** Monday to Friday are equal in Hungary, because the source has one workday average.
- **Effect on 6,333 sections:** weekend ratings improve on 1,111 (5,613 km) and get worse on 402 (1,872 km); workday ratings improve on 128 (645 km) and get worse on 436 (2,314 km).

## What changed in V29.7 (since V29.6)

Only the search and the road names. Data files, traffic values, ratings and colours are the same.

- **The prefix counts.** DK and DW mean Poland, B, L and P Austria, and I/, II/ and III/ the Slovak or Czech class. A country helps too ("75 SK"). Other roads with the same number are offered by a link instead of being mixed in. A plain number still lists every country, roads on screen first.
- **Austria:** a B road is one result instead of one per dataset. L roads name their state, because each state numbers its own.
- **Choosing a road opens its overview:** lowest and highest traffic, length, and km per rating for the chosen day. A road with one section opens that section. The map leaves room for the panel and the overview.
- **Messages:** motorways and European routes say they are not on the map. Road numbers are no longer sent to the town search. Small roads are no longer called "hidden by your filters" only because the map is zoomed out.
- **Slovak numbers without padding:** "75" instead of "000075", also in the road details. "000075" still works in the search.

## What changed in V29.6 (since V29.5)

Traffic values, ratings, colours and road lines are the same. `tests/ratings_test.mjs` confirms the ratings.

- **First view.** "Show roads up to" is the first setting in the panel. The list of loaded countries is one closed line under "Visible roads".
- **Smaller, later downloads.** A country's data is downloaded when it is first switched on, so Austria no longer loads for everyone and a link with one country loads only that one. A road number found nowhere is looked up in the countries not loaded yet; otherwise "Search Austria too" offers it. The data files keep only the properties the map and tests read (`FIELDS` in `tools/prepare_data.py`); the full records stay in the source files and in `V29.5-candidate/data/`. First visit: 26.0 to 17.4 MB raw, 5.2 to 4.0 MB compressed.
- **Messages on the map** while data is loading (with a percentage), when a country could not be loaded ("Try again"), and when no road matches the filters ("Reset filters"). A download without any answer for 30 seconds counts as failed. A road with an unusable record is left out and logged instead of stopping the map.
- **Links.** Values that cannot be read are replaced by the standard ones, with a message. A link pasted into an open map is followed.
- **Privacy and security.** The Esri base map is gone. About has a privacy note. A content security policy in `index.html` allows only this site's own scripts, OpenStreetMap map images and Nominatim town search. A new outside service must be added there.
- **Tests:** `tests/loading_test.py` covers all of this.

## What changed in V29.5 (since V29.4)

- **Hungary: 237 more sections on the map** (6,333 instead of 6,096). 410 of 421 wrong lines, and 180 doubtful ones, are redrawn along OpenStreetMap roads with the same number. The 11 sections that could not be redrawn with confidence are in `docs/hungary_hidden_sections_v29_5.csv`. Traffic values of the sections already shown are identical; one of them (road 47, km 199.95 to 206.67) is hidden now because its line does not meet the next section.
- **Salzburg: 247 counters of the 2025 census** (dataset `ATS`), 769 km, with heavy vehicles and measured workday and weekend values. They replace 318 of the 382 km of EU noise-mapping roads in Salzburg, which had an annual total only.
- `tools/prepare_data.py --only ID` updates single datasets and keeps the others.

## What changed in V29.4

- **Phone legend.** The source credit on the map is now one short line that opens the full list in About. The former five-line credit covered the collapsed legend on phones, so tapping it did nothing.
- **Visible messages.** "Location not available" and "Link copied" appear at the bottom of the map instead of inside the filter panel, which is closed on phones.
- **Hungary: 205 wrongly drawn sections hidden** (1,230 km on 62 roads). Their lines zigzagged or were squashed into a short stub. The list is in `docs/hungary_hidden_sections.csv`; all other sections are unchanged. Replaced in V29.5: most are redrawn, see above.
- **Austria is shaded as "No data" while it is switched off.** `data/manifest.json` now lists two covered areas, `default` (without Austria) and `full`.
- **About** says that sources count different vehicles as heavy (Slovakia includes light vans up to 3.5 t).
- **Preview, off by default:** `#heavy=common` rates Slovakia on an estimated truck-and-bus number (`HEAVY_COMMON` in `js/config.js`). It changes the rating only, is labelled on the map, and is not approved for production.

## What changed in V29.3 (since V29.1)

Lower Austria added from 128 permanent counters (B roads drawn halfway to the next counter, L roads 1 km at the counter, measured weekday values), plus 115 km of busy roads without a counter from the EU noise-mapping data (annual value only).

Hungary updated to the 2025 counts (Magyar Közút, published October 2026). Czechia extended from 4 to all 13 regions in the census and re-placed using the section ends from ŘSD's census map: 7,268 of 8,025 sections placed (91%), 129 V29.1 lines carried over, 7,397 in total (was 2,401).

Upper Austria added from 134 permanent counters (Land Oberösterreich, latest full-year count, mostly 2025): B roads drawn halfway to the next counter (1,299 km), L roads 1 km at the counter, with heavy vehicles and a measured workday value. All other states (Vienna, Carinthia, Salzburg, Styria, Tyrol, Vorarlberg, and gaps in Burgenland and Upper Austria) get their busy B, L and P roads from the 2025 EU noise-mapping file: 2,371 km, annual value only. Roads that are not busy stay uncoloured where no counter exists (no Austria-wide source has them). At 77 of 80 Upper Austria counters below 8,200 vehicles/day the road is indeed missing from the noise file, and all 37 above 12,000 are in it.

Burgenland pilot replaced by the official counting-section list: 263 of 327 sections (1,093 km) with the latest count per section, including heavy vehicles. The cycling-infrastructure block from the pilot is gone.

V29.2 fixes (no-count sections hidden, tap/click details on every device, weekday recolouring, mobile header and legend, credits independent of the base map, readable rating text, Polish source notes, summary basis, legend labels, Austria in titles, escaping) plus:

**Code**
- "Show my location" and the town-search pin no longer block hover and click on roads (they now sit in their own non-clickable layer).
- Optional colour-blind friendly colours (Map settings toggle); the choice is remembered on that device and kept in shared links. The usual colours stay the default.
- Split into `index.html`, `css/app.css` and small modules in `js/` (config, data loading, rating model, map layers, popup, search, main).
- Leaflet 1.9.4 is hosted in `vendor/leaflet/` instead of three outside CDNs.
- Each country's own field names are converted on load into one common shape (`js/data.js`, one adapter per source). The rest of the code no longer branches by country.
- Road layers are built once (halo and line; the line also takes clicks, so there is no invisible hit layer). Filter, day and zoom changes only restyle them. The road canvas extends 25% beyond the screen, and the no-data shading is a single SVG shape that is moved, not repainted, while panning. In tests a map move or zoom redraws in about 33 ms instead of about 205 ms.
- Datasets are listed in `data/manifest.json` with SHA-256 checksums, which also serve as cache-busting keys.

**Data files** (`tools/prepare_data.py`)
- Coordinates rounded to 5 decimals and redundant points removed (max. deviation about 2 m). Every feature and every property was identical to V29.1 (since V29.6 only the properties in use are kept). The script verifies this on each run.
- Download: 26.9 MB → 15.2 MB raw, **7.4 MB → 3.0 MB gzipped**.
- `data/coverage.geojson`: area covered by the datasets, used for the grey "no data" shading.

**Map**
- Calmer overview: up to zoom 8, busy roads (over 3,000 vehicles/day) are drawn thinner and fainter so quiet roads stand out. Class I roads are thinner at zoom 6–7, quiet class III roads already show (thin) at zoom 7, and quieter roads are drawn on top of busier ones. The same rule applies in every country.
- Grey shading outside the covered areas, explained in the legend.
- Day choice is a three-way switch: Annual average, Workday (Mon–Fri average) and Weekend (Sat–Sun average). Single days and the Polish summer option were dropped; old links with a single day open the matching workday or weekend view. Workday uses measured GPR 2025 values on the 440 Polish national-road sections that have them, and Lower Austria uses its measured workday and Saturday/Sunday values.
- Austria (counters in Lower Austria, Burgenland and Upper Austria; busy roads from EU noise mapping elsewhere) has one country switch and one loading line, tagged "Work in progress" and switched off by default.
- The Slovak class II/III weekday-profile setting was removed; Slovak weekday estimates always use the average of the H, Z and R profiles.
- "Show roads up to" is a four-way switch: Calm (very quiet to moderate, up to 2,000/day), Busy (adds noticeable and busy, up to 5,000), Heavy (adds heavy and very heavy, up to 20,000) and All. Old links with a single band open the smallest group that contains it.
- Warm design: full-screen map with a floating panel, chips for countries and road classes, switches for on/off settings ("Heavy-vehicle impact on rating", shading and colour-blind colours together under "Map settings"), light and dark mode (follows the system until the sun/moon button is used; `#mode=light|dark|auto`). Basemap tiles are toned to the theme and darkened in dark mode; road outlines turn dark in dark mode. Fonts (Source Serif 4, Inter; SIL Open Font License) are self-hosted in `vendor/fonts/`. One type scale (15–16 px titles, 13 px text, 12 px notes).
- Road card: road and class, a coloured rating badge, one key line (vehicles/day · heavy vehicles as number and share, with an estimate/measured/annual-average tag), how many bands heavy vehicles add, the 7-day chart (heavy vehicles in dark grey, chosen days in the accent colour), a short note only for less exact sections, and folded "Source details" (section, station, source, geometry, confidence). Everything moved out of the card is explained in About.
- Legend: colour bar with short labels, "Vehicles per day, both directions" and a "No data" swatch; heavy-vehicle thresholds and day notes moved to About.
- Chips at the top of the map always show what is applied: roads shown (Calm / up to busy / up to heavy / all) and the day, plus road classes and "Rating without heavy-vehicle impact" when they differ from the default. Tapping a chip opens its setting; × resets it. One scrolling line on phones.

**Interface**
- The view, day and filters are kept in the address (`#map=zoom/lat/lng&day=Sat…`), with a "Copy link to this view" button.
- "Show my location" button and a metric scale bar. An embedding page must allow geolocation for the button to work inside an iframe.
- "Show roads rated up to" filters by the rating shown on the map. The old raw-count filter is replaced.
- "About the data" panel with plain-language methodology, sources, reliability and credits. Shorter header.
- On phones the Filters button shows how many filters differ from the default.
- Favicon, page description and link-preview tags (`og-image.png`; on promotion it must sit in the root next to `index.html`).
- Visible keyboard focus, labelled controls, Escape closes panels.
- Search marks roads hidden by filters, turns the needed filters on when chosen, and outlines the road for 8 seconds.

**Unchanged:** traffic bands, colours, heavy-vehicle thresholds, Slovak zero-padded road search, motorway exclusion.

## Adding or replacing a dataset (for example a new year)

1. Put the new GeoJSON with the same field names into the source folder and update the file name in `DATASETS` in `tools/prepare_data.py` (label, year, source text).
2. Run `python tools/prepare_data.py --src <source folder> --out data`. It writes the slimmed file, the coverage area and the manifest, and verifies the result.
3. If the new source uses different field names, add or adjust the adapter for that country in `js/data.js`.
4. Run the tests (below), then review in the browser.

## Tests

- `node tests/ratings_test.mjs`: checks all 62,620 ratings (5 days × every section) against an independent copy of the V29.1/V29.2 rules.
- `python tests/smoke_test.py`: real-browser test at desktop, tablet and phone sizes (43 checks). Needs `pip install playwright` and `python -m playwright install chromium`.
- `python tests/loading_test.py`: loading, links, errors and the security policy, with the same tools.
- `python tools/check_data.py`: data files match the manifest checksums.

The workflow `.github/workflows/test-map.yml` in the repository runs all three on GitHub after each push that touches this folder.

## Run locally

`python -m http.server` in this folder, then open http://localhost:8000. Opening `index.html` directly from disk does not work, because browsers block loading the data files that way.

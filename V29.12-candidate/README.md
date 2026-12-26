# Traffic map for cyclists · V29.12 candidate

**Dropped: this version did not go live (Stefan, 25 December 2026).** Test version of 24 December 2026, second build, for review. It builds on V29.11 (production).

## What changed since V29.11

Prague's busier streets outside the inner districts, 168 sections (155 km). Everything else is the same: values, ratings, bands, colours and lines of the other roads (`tests/ratings_test.mjs`).

- **Source:** the city's traffic table for 2025 (TSK), a new dataset `CZP` in `data/prague_traffic_2025.geojson`. It belongs to the Czechia switch; older links with `c=CZ` show it too.
- **Inner city left out:** the first build showed all 663 sections that could be placed. Stefan found little value in it, because nearly every street is red and cyclists use cycle paths there. Sections with at least half of their length in the districts Praha 1 to 10 (495 sections) are therefore left out (his choice, 24 December 2026).
- **Values:** the table has an average **workday** only, shown as published. The **annual average** (86% of a workday) and the **weekend** (63%) are estimates with the same factors for every street, from TSK's yearbook for 2024. Trucks follow the pattern of ŘSD's census (78% and 25%), city buses follow all vehicles. The details mark both as "estimate".
- **Heavy vehicles:** trucks and all buses, including city buses. The table does not say from which weight a truck counts.
- **Lines:** the table names streets and junctions without positions. `pipeline/build_prague.py` finds each section by street name, crossing streets and length on OpenStreetMap. After the first round, all section ends agreed within 200 m at 424 of 429 junctions shared by several sections.
- **Also not shown:** 223 sections (188 km, anywhere in the city) that could not be placed with confidence, and 68 (87 km) that are motorways, expressways, the ring road, tunnels or ramps. The full list is `docs/prague_sections_v29_12.csv`.
- **Road details** say "city street" instead of a road class. The road-class filter uses the class of the street in OpenStreetMap (trunk and primary: I, secondary: II, others: III).

## What changed in V29.11 (since V29.10)

Only Czech roads. Traffic values, ratings, bands, colours and the other countries are the same.

- **445 more Czech sections** (1,029 km), so 7,838 instead of 7,397. Most are roads renumbered since, such as the old I/3 beside the D3 motorway.
- **99 sections moved** (166 km). 88 were drawn more than 300 m from the place ŘSD's census map shows, some of them 70 to 90 km away (I/35 through Olomouc). 11 neighbours that covered their place were redrawn with them.
- **4 sections removed** (4 km): two are a motorway now, two could not be placed with confidence.
- **183 counted sections (435 km) are still missing**, including 12 that are a motorway now. The full list is `docs/czech_added_moved_sections_v29_11.csv`.
- **New line in the road details** where the number changed: "Counted as I/3 in the data sheet; now II/603." Today's number comes from OpenStreetMap (`roadNow` in the data).
- **Method:** `pipeline/fill_czech_gaps.py` draws a section along the OpenStreetMap road that follows ŘSD's 2020 section line, whatever its number.
- **Checks:** of 1,000 well-placed sections redrawn without using road numbers, 977 lie on the same road for over 70% of their length. Among the moved sections, 97 of 109 ends that name another road now lie within 300 m of it; before, 49 did.
- **Limit:** where a motorway opened after the count, the old road may be quieter than shown.

## What changed in V29.10 (since V29.9)

Readability and languages. Traffic values, ratings, bands, road lines and the road colours are the same (`tests/ratings_test.mjs`).

**Languages: English, Slovak, Hungarian**
- All texts are in `js/lang/en.js`, `sk.js` and `hu.js`, looked up by key through `js/i18n.js`. A visitor downloads only the chosen one, plus English. `tests/languages_test.mjs` fails if a language lacks a text.
- **Start language** (`js/boot.js`): `#lang=sk` in the link, else the last choice, else the browser's language, else English. A link with `lang=` keeps it; the normal "Copy link" leaves it out, so each visitor sees their own language.
- Switching keeps the view, the filters and the open road. Numbers, plural forms and road details follow the language. Polish source notes, official names of sources and Upper Austrian counter types stay in the original.
- **To add a language:** copy `js/lang/en.js`, translate it, add `ds.*` texts for the sources table (see `sk.js`), and add the code to `LANGS`, `js/boot.js` and the two switches in `index.html`.
- Stefan read the Slovak and Hungarian texts on 24 December 2026: not perfect, but acceptable.

**Readability**
- **Dark mode:** very dark lines (extremely heavy roads, contrast 1.7 to 1) get a light rim from zoom 9 up, and faintly below that. The colour itself is the approved one.
- **Text:** nothing under 12 px (the legend had 9.5 px). The legend is a list with full numbers.
- **Contrast:** text at least 4.5 to 1, edges of switches and fields at least 3 to 1. For this the orange accent is slightly darker in light mode.
- **Colour vision deficiency (CVD):** the setting is called "CVD-friendly colours", with an explanation, and can also be switched on in the legend. The palettes are unchanged.
- **Keyboard:** the first Tab stop leads to the map. Arrows move it, Enter opens the road nearest to a cross, Escape goes back. Tab stays inside About while it is open and no longer enters the closed filter panel on phones.
- The subtitle under the title is gone; the language switch is there.

New tests: `tests/languages_test.mjs` and `tests/readability_test.py`. The workflow runs both.

## What changed in V29.9 (since V29.8)

Only the Czech workday and weekend values. Yearly averages, road lines, other countries, bands and colours are the same.

- **Czech roads now have workday and weekend values**, with heavy vehicles separate, on all 7,397 sections. They used to stay on the yearly average.
- **They are estimates**, and the map says so. ŘSD publishes them per section in the 2025 census (columns `IPD_*` and `IVD_*`), but derives them from four-hour counts and patterns of automatic counters. Weekend values leave out public holidays. There are no values for single days, so there are no bars by day.
- **Effect:** weekend ratings improve on 4,246 sections (13,203 km) and get worse on 1 (8 km); workday ratings improve on 2 (8 km) and get worse on 1,252 (4,154 km).
- The Czech data file grows from 8.4 to 9.0 MB (2.0 to 2.1 MB compressed). `pipeline/add_czech_day_values.py` adds the values.

## What changed in V29.8 (since V29.7)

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

## Tests

- `python tools/check_data.py`: data files match the manifest checksums.
- `python tools/check_geometry.py`: road lines match their official length. Needs `pip install shapely pyproj`.
- `node tests/ratings_test.mjs`: every rating equals an independent copy of the approved V29.1 rules.
- `python tests/smoke_test.py`: real-browser test at desktop, tablet and phone sizes. Needs `pip install playwright` and `python -m playwright install chromium`.
- `python tests/loading_test.py`: loading, links, errors and the security policy, with the same tools.

The workflow `.github/workflows/test-map.yml` runs all of them for production and the candidate, and publishes the site only if they pass.

## Adding or replacing a dataset

1. Put the new GeoJSON with the same field names into the source folder and update the file name in `DATASETS` in `tools/prepare_data.py` (label, year, source text).
2. Run `python tools/prepare_data.py --src <source folder> --out data`. It writes the slimmed file, the covered areas and the manifest, and verifies the result.
3. If the new source uses different field names, add or adjust the adapter for that country in `js/data.js`.
4. Run the tests, then review in the browser.

After changing a file in `data/` directly, rebuild the covered areas with `python tools/prepare_data.py --out data --coverage-only`.

## Run locally

`python -m http.server` in this folder, then open http://localhost:8000.

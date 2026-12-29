# Traffic map for cyclists · V29.17 (production)

Live at https://steevensk.github.io/slovakia-traffic-map/ since 29 December 2026, replacing V29.16 (kept in `V29.16-candidate/` and in the project folder as `releases/prod_v29_16.zip`). V29.12, the Prague streets, never went live. The `*.geojson` files directly in the repository root are the V29.1 data, kept for rollback and no longer loaded; the map reads `data/`. Test versions stay in their own folders (`V29.17-candidate/` is the same build). The 404 page (`404.html`, `js/404.js`) exists only in the root and is in the same three languages.

## What changed since V29.16

More Austrian traffic counts and a better rule for L roads. Everything outside Austria is the same.

- **Austria grows from 6,822 to 11,205 km**, L roads from 1,328 to 4,405 km. Roads with at most 3,000 vehicles a day grow from 1,091 to 4,203 km. (First build c1: 10,396, 3,597 and 3,421 km.)
- **New dataset `ATR`, 1,361 values (and 15 stretches across a state border):** Carinthia 2024 (950 values), Tyrol 2025 (162 counters, 9 of them from the hourly counts October 2025 to September 2026, with measured workday and weekend values), Vorarlberg 2020 (115 counters), and sections of the ministry's 2020 count on B roads without a newer counter: 124 in Upper Austria, 10 in Styria.
- **L roads, second build (c2), chosen by Stefan:** a counter's value used to be drawn for 1 km. A counter with **at most 3,000 vehicles a day** now runs each way to the next town or junction with a B road, a motorway slip road or a road with 5,000 vehicles or more, however far, through villages and small junctions (119 counters, 1,000 km). **Busier counters** keep the rule of the first build: the next junction with a numbered road or the next town or village, at most 5 km (180 counters, 469 km). 5 counters could not be extended and keep 1 km.
- **Why two rules:** tested on the L roads of Carinthia and Burgenland, which have several counts each. Of the length added to quiet counters 87% really has at most 3,000 vehicles a day; for busier counters only 31% of the added length was in the right level, mostly because traffic falls away from them. The details give the greatest distance from the counter, up to 36 km. Errors stay possible: on the L 96 west of Klagenfurt the counts rise from 1,664 to 6,666 within 19 km.
- **Across a state border:** where a quiet value reaches the border and the next state has no count on the road, it runs on there under that state's number: 15 stretches, 160 km, for example the Styrian L 502 from Murau to Neumarkt with the count of LR 61 at Laßnitz (Carinthia). The search finds L 502.
- **Missing road pieces, corrected:** where kilometre points are more than about 1.5 km apart, the first build lost the road between them. That brings 7 more counters in Lower Austria and 2 in Vorarlberg, and closes gaps on the L 188, L 198 and L 200.
- **Carinthia, corrected:** L and LR roads can share a number (L 62 and LR 62 are different roads). The first build drew 10 values on the wrong one. The search knows "LR" now.
- **Carinthia** gives a point per value and no section limits. The limit between two values is the numbered junction nearest the middle. Part of the values seem to be carried forward from earlier counts. The details say both.
- **2020 values** are about a tenth lower than today (Covid-19); the details say so. In Upper Austria they replace 461 km of lines that showed a distant counter's value.
- **EU noise mapping** is left only where there is no count: 934 instead of 2,052 km.
- **Checks:** where a new value lies on a road of the noise mapping, the median ratio is 1.01 in Carinthia (185 stretches, 95% within 20%), 0.96 in Vorarlberg, and about 0.8 in Tyrol and Upper Austria, where the noise file often has one value for a long road and the 2020 count is low. No road is drawn twice.
- **Left out:** 13 values, 11 of them on the B 70c in Klagenfurt.
- **Cycling routes:** km on busy roads worked out again for the Austrian routes (Alpe-Adria 9.3 instead of 4.2 km).
- **Download when Austria is switched on:** 4.5 MB instead of 2.6 MB (uncompressed).
- **Reuse terms:** Carinthia, Tyrol and the ministry had not been asked when this version went live; Stefan decided to publish and ask in parallel. See `docs/DATA_SOURCES_AND_LICENSING.md`.

**"Probably not busy" for Austria and Poland (third build, c3), chosen by Stefan.** The switch now covers four countries. Traffic values, ratings and the estimates for Slovakia and Czechia are the same.

- **Austria 11,367 km** of L roads without a count (Lower Austria about 7,200, Upper Austria 2,000, Styria 1,200), **Poland 10,822 km** of county roads (*drogi powiatowe*) in the five regions on the map. Same rule and look as in V29.16.
- **Test, Austria:** the counts of 1,049 L road sections were hidden, in squares of 40 km: 98 to 99% of the marked length was right; 98.8% when a whole state was hidden. None of 104 busy L roads of the EU noise mapping would be marked.
- **Test, Poland:** there is no national count of county roads, so the estimate is trained on the other three countries. 99% right on 488 counts of Kraków county (2025), 98% on 1,048 sections of regional roads in all five regions. The Kraków counts are only a check; they are not in the map or in this repository.
- **Weak points:** Lower Austria has only 44 counted L sections, nearly all busy. Salzburg was 93 to 95% right (8 km are marked there). 2,596 km in Austria and 1,928 km in Poland are more remote than the counted roads, and their details say so.
- **Polish county roads** are the roads that OpenStreetMap classes as "tertiary"; most have no number there, so their details say "County road".
- **Loading:** one more file per country (2.2 and 1.5 MB), downloaded only when the switch and the country are on. The file for Slovakia and Czechia is unchanged. In `data/manifest.json` they are under `estimatesMore`; `estimates` stays as it was, because a browser can run a saved older copy of the program with the new manifest for some minutes (corrected in c4).
- **Class switch:** Austria's estimates follow class II, like the counted L roads; Poland's follow class III.
- **The Ride with GPS extension** shows the new counts and estimates from its version 0.11.0; older versions keep working but miss them.

## What changed in V29.16 (since V29.15)

A new switch below the cycling routes, **Probably not busy**, off by default: roads in Slovakia and Czechia without a count that likely carry less than 3,000 vehicles a day. Traffic values, ratings, colours, road lines and the cycling routes are the same.

- **27,588 km**: 4,182 km in Slovakia and 23,406 km in Czechia, class III roads only.
- **An estimate never looks like a count:** a thin dashed grey line, no rating colour and no number. A tap says "Likely less than 3,000 vehicles a day. Estimate, not counted." They are not in the search or in the totals of "Visible roads".
- **Shown from zoom 12** (first build: from zoom 10), under the counted roads. They follow the switches for country and class III, not "Show roads up to", because the estimate cannot tell a road with 1,000 vehicles from one with 2,900. The slider for the traffic lines fades them too.
- **Test:** the counts of 2,409 class III sections were hidden, in squares of 40 km, and estimated from the rest. 98.0% of the marked length really had at most 3,000 vehicles (likely range 97 to 99%; Slovakia 99.3%, Czechia 97.1%), 92% at most 2,000, 0.04% over 5,000. 48% of the counted length got a mark.
- **Every part of about 1 km needs its own yes**, so that a busy town end does not hide in a long quiet road.
- **Limits:** 8,848 km are more remote than nearly all counted roads. The test cannot prove those, and their details say so. Counts that could not be placed on the map were a second check: two of seven marked roads had a stretch with slightly more, 3,576 and 3,752 vehicles. Both are left out now, but it shows that errors happen. The estimate knows nothing of quarries, detours or summer traffic. Roads without a class III number are not covered.
- **Loading:** `data/estimated_quiet_roads.geojson` (5.0 MB, about 1.3 MB compressed) is downloaded only when the switch is turned on. `est=1` in a link turns it on.
- **Method:** `pipeline/quiet_roads/`. **New test:** `tests/estimates_test.py`.

## What changed in V29.15 (since V29.14)

One more Polish region, Dolnośląskie, chosen by Stefan as the last one for now. Everything else is the same: the 1,200 older Polish sections, the other countries, ratings, colours and texts.

- **423 of 440 counted sections, 2,939 of 3,031 km**: 132 on national roads (DK) and 291 on regional roads (DW). Counts are the official 2025 ones (GDDKiA, GPR 2025), copied unchanged. Motorways and expressways are left out, as in the other regions.
- **Cities have gaps.** GPR does not count roads inside Wrocław, Legnica, Wałbrzych and Jelenia Góra.
- **17 sections are left out**, mostly short town pieces: one was not counted, the others could not be placed with enough certainty. List: `docs/poland_dolnoslaskie_left_out_v29_15.csv`.
- **Placing:** the method of the older regions put some roads in the wrong place here, so regional roads now follow the junctions named in each section's description and the official counting points (`pipeline/place_by_junctions.py`).
- **Checks:** all 423 values compared with the tables again, no difference. Of the 287 regional sections with a counting point, 286 pass within 150 m of it, half of them within 1 m; the other one has its value from a point elsewhere on the road. Half of the regional sections are within 0.2% of their official length, 90% within 1.6%.
- **Road numbers** are those of the count. DW 330 near Piechowice is DW 336 on today's OpenStreetMap.
- No cycling route runs along the new roads, so the routes file is unchanged.

## What changed in V29.14 (since V29.13)

How Hungarian roads are drawn, and a slider for the strength of the traffic lines. Traffic values, ratings, colours and the other countries are the same.

**Slider (second build)**
- Under Map settings, "Strength of the traffic lines" fades them from 100% (the start, the look so far) to 30%, so the names and roads of the map underneath show through. The cycling routes keep their strength.
- The choice is remembered on the device (`strength` in the browser's storage) and is not part of a shared link. The light edge of the lines fades faster than their colour.

**Hungarian roads (first build)**

- **890 of 6,333 Hungarian sections cleaned** on 477 roads. Magyar Közút's own lines had flaws that show in the open style of the Ride with GPS extension: 560 sections were drawn two or three times (once per direction and once as a rough centre line), 360 had places where the line jumps back and forth, 101 had loose dots, 65 cut corners.
- **One line per section now.** The drawn length of these sections falls from 6,108 to 5,158 km; their official length is 5,185 km. 846 lines follow the OpenStreetMap road with the same number, 32 do so in part, 12 only lost their flaws.
- **Three holes closed** (about 5 km), on roads 4, 7 and 38, where the old data had only dots.
- **Left out on purpose:** where the two directions take different streets for a few hundred metres, only one is drawn (about 2.5 km in all, for example road 8 at km 7 and road 1 at km 65).
- **Method:** `pipeline/clean_hungary_lines.py`; every section is listed in `docs/hungary_cleaned_sections_v29_14.csv`.
- **Checks:** all properties of all sections are identical; no neighbouring sections that met before are more than 40 m apart; two sections keep a short double piece (before: 267 sections, 684 km too much); 7 jumps are left (before: 1,299).
- The km on busy roads of the cycling routes were worked out again with the new lines; only the Tisza route Csongrád – Tiszasziget changed (3.5 instead of 3.4 km).

## What changed in V29.13 (since V29.11)

A new switch below the countries, **Cycling routes**, off by default. Traffic values, ratings, bands, colours and road lines are the same (`tests/ratings_test.mjs`).

- **99 routes, 10,953 km of lines**, chosen by Stefan: 57 long-distance routes, 18 quiet connections, 15 shorter separate cycle paths and 9 paved forest or mountain roads. The second build added two of these, Bratislava – Biely kríž – Svätý Jur and Hronec – Kamenistá dolina – Sihla; forestry work can damage the surface of the latter. The third added six roads that cyclists recommend: Kráľova hoľa, Dlouhé stráně, Smrekovica, Tichá dolina, Pilismarót – Szentendre and Szilvásvárad – Olasz-kapu, and the cycle path Krásno nad Kysucou – Nová Bystrica (Žilina – Krásno has no continuous path yet), and BeVlaVa from the Bečva path to Nemšová (about 4 km of it on the busy I/57). The fourth added the Ybbstalradweg, the first route in Austria (107 km, about 2 km of it on busy roads). The fifth added twelve: the Balaton circle, Tisza Tiszafüred – Szolnok, Danube Rajka – Győr, the Ohře path, the Rožnov branch of the Bečva path, the old railway Olesno – Praszka (its rest to Wieluń lies outside the extracts), the Iron Cycle Route, and in Austria the Danube Passau – Vienna (only the right bank, so that it is one line without crossings), Lake Neusiedl, the Iron Curtain Trail Retz – Bratislava, the Traisen valley and the Triesting and Gölsen valleys. The sixth continued the Danube route to Bratislava and from Győr to Budapest, and added Budapest – Balaton, the Ennsradweg, Alpe-Adria, EuroVelo 7 in Austria and the Windradweg. On Alpe-Adria and EuroVelo 7 a train goes through the mountain between Böckstein and Mallnitz, and the route says so. The seventh added 29 from a comparison with all official networks (EuroVelo, the national routes in OpenStreetMap, 767 routes in GIP): 23 in Austria, 4 in Hungary and 2 in Czechia, numbers 54 to 82. The Inn route lacks its Bavarian part between Kufstein and Braunau, and says so. The eighth added seven well-known routes that have too much gravel as a whole (Elbe, Drava, Morava, Via Claudia Augusta, Gail, Vistula in Silesia, Ohře Mostov – Karlovy Vary): since the tenth build they are drawn whole, with the unpaved sections dashed. The ninth leads the Danube route from Rajka over the Monostor bridge to the Slovak side, because Komárom – Esztergom runs about 15 km on the busy roads 1, 10 and 11 (Stefan's choice); it goes on from the Hungarian border near Chľaba through Szob to Budapest. The tenth draws paved stretches as a full line and unpaved sections over 100 m dashed, moves the switch below the countries, and adds nine routes in Austria that the 90% limit or their length had kept out: Isel, Glockner, Lech, Friesach, Rhine valley, Gurk, the Burgenland railway path, Schwarza and Turrach. Number 92 is not used: Stefan removed the Feistritz valley route, because only 66% of it is paved. Five of the roads end at the far end, and the route says so. Smrekovica and the road to Olasz-kapu are not marked as closed to cars in OpenStreetMap, so their share off ordinary roads is low. The list is `pipeline/cycling_routes.json`; nothing is taken over in bulk.
- **On the map:** a thin violet line over a pale band, dashed where the route is unpaved. The band lies under the roads and the line over them, so on a shared road the traffic colour stays visible and a tap opens the traffic of the road. Elsewhere a tap opens the route: length, paved share, share off ordinary roads, km on roads with over 5,000 vehicles a day.
- **Loading:** `data/cycling_routes.geojson` (1.4 MB, about 420 kB compressed) is downloaded only when the switch is turned on. `routes=1` in a link turns it on.
- **Source:** OpenStreetMap extracts of December 2026 (ODbL), for Austria the official road graph GIP.at of April 2026 (CC BY 4.0), built with `pipeline/build_cycling_routes.py`. GIP does not say which roads are closed to cars, so the share off ordinary roads is a minimum there. Where GIP has no surface, it comes from OpenStreetMap extracts of the Austrian states (`pipeline/austria_surface.py`, 135,500 pieces of 50 m); where neither knows it, a stretch counts as paved unless it is a mountain bike track. Where both know it, they agree on 94% of the length, and GIP is used. The route says for how much of it the surface is recorded (at least 89%, on the Roman and Traun routes 82% and 87%). No service is called from the browser.
- **Paved share:** 76 to 100%; 23 well-known or chosen routes are under 92%. It comes from the surface tag, or from the type of way where there is no tag.
- **Limits:** gaps in a route stay gaps (routes 5, 12 and 20). Most small roads have no count, so "no counted road with over 5,000 vehicles" does not mean no traffic. Closures were not checked route by route.
- **Message "No roads match these filters":** it can be closed, and it no longer appears when all countries are switched off. The message about a country that could not be loaded can be closed too.
- **New test:** `tests/routes_test.py`.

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

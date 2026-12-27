# Data processing scripts

One script per country turns the publisher's raw file into the GeoJSON the map loads.
Each script can compare its output with the file currently in use (`--compare`), so a refresh shows exactly what changed.

| Country | Script | Input | Status |
|---|---|---|---|
| Slovakia | `build_slovakia.py` | SSC `shp_su_intenzity.zip` | Verified: rebuilt all 2,608 sections of production with identical values |
| Hungary | `parse_hungary_pdf.py`, `build_hungary.py` | Magyar Közút 2024 PDF + decoded road lines + OSM extract | Verified: all 6,321 production sections rebuilt with identical values; 177 scrambled lines redrawn from OpenStreetMap, 43 that could not be placed are left out (`--drop-unrepaired`). 2025 edition: 6,977 rows read (the 2025 PDF writes accuracy as "15,0%"; 4 rows broken across lines or closed to traffic are reported), 6,333 of 6,344 sections built with `--year 2025` since V29.5: 410 of 421 scrambled lines and 180 doubtful ones redrawn, 11 left out |
| Hungary · weekly pattern | `hungary_weekly_factors.py` | Magyar Közút "A közúti forgalom figyelemmel kísérése 2025" PDF | Prints the workday, Saturday and Sunday factors used in `js/config.js` since V29.8 (200 stations; Saturday derived). Run again with each yearly edition |
| Austria · Lower Austria | `build_lower_austria.py` | JDTV 2025 workbook + GIP extract (AT_NOE_BGLD_BL.gpkg) + EU noise-mapping roads (MajorRoadSource.gpkg) | 128 counters: 110 B-road stretches (1,459 km), 18 L-road counters as 1 km stretches; values copied exactly. Plus 50 busy stretches (115 km) with no counter from the noise file, annual value only |
| Austria · Upper Austria | `build_upper_austria.py` (uses `build_lower_austria.py`) | VERKEHRSZAEHLUNGEN_GEO.zip + STRASSEN.zip (Land Oberösterreich, DORIS, CC BY 4.0) | 134 counters with a full-year count since 2015: 107 B-road stretches (1,299 km), 27 L-road counters as 1 km stretches; 15 counters with older counts left out |
| Austria · Salzburg | `build_salzburg.py` (uses `build_lower_austria.py`, `osm_roads.py`) | Verkehrsstärken 2025 PDF + KM-Tafeln (data.gv.at) + gip_reference_ogd.gpkg + noise file | 247 of 248 counters: 112 B-road stretches (645 km), 135 L-road counters as 1 km stretches (124 km); values copied exactly |
| Austria · Carinthia, Tyrol, Vorarlberg, 2020 sections | `build_austria_west.py` | Carinthia 2024 PDFs, Tyrol 2025 report and hourly files, ministry 2020 table, gip_reference_ogd.gpkg, OSM extract of Austria | Since V29.17 (candidate): 1,361 values and 15 stretches across a state border; also draws the L-road counters of Lower Austria, Upper Austria and Salzburg (up to 3,000 vehicles a day to the next town or busy road, also across a state border; busier ones at most 5 km), and cuts Upper Austria's counter lines where a 2020 section takes over |
| Austria · other states | `build_austria_noise.py` | MajorRoadSource.gpkg (EU noise mapping 2025) + the other Austrian outputs (to skip roads they already draw) | 1,446 features, 2,052 km of busy B/L/P roads (1,559 and 2,371 km before Salzburg's counters); 2,495 town streets without a road number left out |
| Austria · Burgenland | `build_burgenland.py` (uses `osm_roads.py`) | Dauerzaehlstellen_OGD_Liste_2008-2023.xlsx (data.gv.at) + GIP extract + noise file (optional, for anchors) | 263 of 327 official sections placed (1,093 of 1,291 km); latest count per section copied exactly; replaces the 2025 pilot |
| Poland (national + regional roads) | `build_poland.py` (uses `osm_roads.py`) | GPR 2025 tables, official DK section lines, OSM extracts | Traffic values identical to production for all 1,188 shared sections; 1,117 placed by the script, 83 lines carried over from V29.1. Dolnośląskie since V29.15: 423 of 440 sections, its regional roads placed by `place_by_junctions.py` |
| Czechia (4 regions, class I–III) | `build_czechia.py` (uses `osm_roads.py`) | ŘSD CSD 2025 V2 workbook, OSM extracts | Traffic values identical to production for all 2,335 shared sections; 1,963 placed by the script (75%), 438 lines carried over from V29.1, 66 sections new. Nine more regions added in V29.3: 4,064 of 5,423 usable sections placed (75%), using all 13 regional OSM extracts so roads continue across region borders. With `--rsd` (ŘSD census-map section ends): 7,268 of 8,025 placed in all 13 regions (90.6%), traffic values unchanged |
| Czechia · gaps and misplaced lines | `fill_czech_gaps.py` | ŘSD CSD 2025 V2 workbook, ŘSD section lines, the 13 OSM extracts | Run after `build_czechia.py` on the map-ready file (since V29.11): 445 sections added, 99 moved, 4 removed; list in `docs/czech_added_moved_sections_v29_11.csv` |
| Czechia · workday and weekend | `add_czech_day_values.py` | ŘSD CSD 2025 V2 workbook | Adds ŘSD's estimated workday and weekend values to the finished data file since V29.9, for all 7,397 sections. `build_czechia.py` writes the same values in a full rebuild |
| Hungary · clean lines | `clean_hungary_lines.py` (uses `Roads` from `fill_czech_gaps.py`) | OSM extract of Hungary | Run after `build_hungary.py` on the map-ready file (since V29.14): 890 sections with doubled, jumping, rough or broken lines cleaned, traffic values untouched; list in `docs/hungary_cleaned_sections_v29_14.csv`. Then run `prepare_data.py --coverage-only` and rebuild the cycling routes |
| Cycling routes | `build_cycling_routes.py`, `cycling_routes.json`; `austria_surface.py` writes `austria_surface.json` | OSM extracts of Slovakia, Hungary, the Czech regions and southern Poland, gip_reference_ogd.gpkg for Austria, for its surfaces also OSM extracts of the nine states + the finished traffic files | Since V29.13: 99 hand-picked routes, 10,953 km. Run again after a change of the traffic files, because the km on busy roads come from them |
| "Probably not busy" (Slovakia, Czechia) | `quiet_roads/run.sh` | OpenStreetMap extracts, the two traffic data files | An estimate, not counts. Tested on hidden counts: see `quiet_roads/README.md` |

## Slovakia

```
pip install geopandas pyogrio shapely pyproj
python3 pipeline/build_slovakia.py --input shp_su_intenzity.zip --output slovakia_traffic.geojson \
    --compare slovakia_traffic_2022_2023.geojson
```

Keeps road classes I, II and III (plus the 3 local and purpose-road sections, which production also counts as III), merges both directions of each section, and writes properties `r` (road), `u` (section), `c` (class), `s`/`t`/`o`/`m` (counts), `k` and `d` as in production.
Motorways and expressways are left out, as in the map.

## Hungary

```
pip install shapely pyproj networkx osmium   # and poppler-utils for pdftotext
python3 pipeline/parse_hungary_pdf.py --input Az-orszagos-kozutak-2024-evre-vonatkozo-keresztmetszeti-forgalma.pdf --output hu_table.csv
python3 pipeline/build_hungary.py --table hu_table.csv --geometry hungary_teralite_full_geometry.geojson \
    --osm hungary-latest.osm.pbf --output hungary_traffic_2025.geojson --year 2025 --report hu_repair.csv \
    --drop-unrepaired --compare hungary_traffic_2024.geojson
```

The PDF reader pairs the facing pages of the table and checks every row by station code (2024: 6,976 rows, 6,613 stations, no mismatches).
The road lines come from `hungary_full_geometry_package.zip` (decoded from the Magyar Közút TeraLite app data; the decoder itself was not carried over).
Some of those lines are scrambled (zigzagging, or squashed into a stub; same rule as `tools/check_geometry.py` since V29.4); `build_hungary.py` redraws them along OpenStreetMap roads with the same number and writes what it did to the report.
`--self-test 400` redraws roads whose lines are correct, using only their two ends and their junctions with other roads. In V29.5, 384 of 400 sections could be redrawn; their largest distance to the correct line was 8 m (median) and 44 m (95%), and 3 were over 300 m off.

## Poland

```
python3 pipeline/build_poland.py \
    --dk-sdrr 25_dk_KRAJ_20260926__SDRR.xlsx --dk-sdrdr 25_dk_KRAJ_20260926_SDRDR.xlsx --dk-sdrl 25_dk_KRAJ_20260926_SDRL.xlsx \
    --dk-sections 2025_DK_OdcPom_Web.zip \
    --dw-sections Tab01_25_dw_KRAJ_20260622.xlsx --dw-traffic Tab02_25_dw_KRAJ_20260622.xlsx \
    --osm malopolskie.osm.pbf slaskie.osm.pbf opolskie.osm.pbf podkarpackie-free.shp.zip \
    --carry-over poland_traffic_2025.geojson --output poland_traffic_2025.geojson --report pl_report.csv
```

National roads run along OSM between the official GDDKiA section end points. Regional roads are modelled as OSM paths between the official
measurement points (known chainage), plus the junctions named in each section description, and cut by chainage.
Check used to judge placement: do a section's ends meet the roads named in its description? On sections both files share, the rebuilt
file misses by more than 300 m at 60 ends, V29.1 at 143.
`--carry-over` keeps the earlier line for sections the script cannot place, marked `CARRIED_OVER_V29_1` in `geometryMethod`.
`osm_roads.py` is shared: it reads OSM roads by number, bridges short gaps (roundabouts, unnumbered town streets) at a cost, and reports how much of each line is off the numbered road.

**One more region (Dolnośląskie, since V29.15).** `--regions 2 --add-to V29.15-candidate` builds only that voivodeship and adds it to the map-ready
file; the other regions stay as they are. Then run `prepare_data.py --coverage-only`. OSM extracts: dolnoslaskie, opolskie, lubuskie and wielkopolskie from
download.openstreetmap.fr/extracts/europe/poland/. Its regional roads are placed by `place_by_junctions.py`: a section runs through its own
measurement point between the junctions named in its description, and its length must fit. The chainage method above drew several
sections in the wrong place in this region, because it prolongs roads with one measurement point in either direction.

## Czechia

```
pip install openpyxl shapely pyproj networkx scipy osmium
# ŘSD census-map section lines (run on a computer that can reach scitani.rsd.cz; Windows PowerShell):
#   powershell -ExecutionPolicy Bypass -File pipeline/get_rsd_sections.ps1      -> rsd_2020/tile_*.json
python3 pipeline/rsd_sections.py --tiles rsd_2020/ --output rsd_sections_2020.json
python3 pipeline/build_czechia.py --csd V2_CSD_2025_20260826.xlsx \
    --osm <the 13 regional extracts: stredocesky … moravskoslezky>.osm.pbf \
    --rsd rsd_sections_2020.json --output czech_traffic_2025.geojson --report cz_report.csv \
    --carry-over <V29.1 czech_traffic_2025.geojson> --compare czech_traffic_2025.geojson
```

**ŘSD section ends (`--rsd`).** The ŘSD census map (scitani.rsd.cz, 2020 census) draws every section
with its section number. `get_rsd_sections.ps1` asks the map for the whole country in 56 areas (the same
request the browser sends; ~1 minute) and `rsd_sections.py` merges the answers: 9,321 sections, simplified
lines in S-JTSK. 7,834 of the 8,025 sections with a 2025 count have one. Their ends agree with the lines
placed from junctions (median 5 m). A 2020 line is used only if its length fits the 2025 section length
(some sections kept their number but were re-cut); then a section the junction method could not place is
drawn along the OSM road between ŘSD's two ends, accepted if it is 85–120% of the CSD length, stays on the
road number and within 300 m of ŘSD's line. A junction-placed line that strays more than 800 m from ŘSD's
line is replaced the same way when that passes. Credit: ŘSD ČR (census map); reuse terms not stated.

The CSD workbook has no coordinates. Section ends are described in words ("zaús.do 373", "x s 432",
"hr.okr.Blansko - Prostějov"), so the script finds where the named road or district/region/state
border meets the road in OpenStreetMap, keeps only meeting points whose spacing matches the CSD
section lengths, and cuts the sections out between them. A section is left out (or its V29.1 line
kept with `--carry-over`) when it lies beyond the outermost matching point, or when its line ends
more than 400 m from the junction or border the CSD names.

Result on the 2025 V2 workbook (December 2026 OSM): 1,963 of 2,602 sections with counts placed
(I 477/691, II 1,055/1,267, III 431/644), 438 V29.1 lines kept, 66 sections that V29.1 did not have.
Check of section ends against the junction the CSD names: ends more than 300 m off fell from
269 (V29.1) to 228 in the published mix; on the script's own lines it is 81 of 2,924, most of
them where OSM still carries an old road number. Report: `reviews/cz_geometry/cz_build_report.csv`
in the project folder.

Tried and dropped: walking past the last matching point by the CSD length, and placing a run on a
single OSM piece of matching length. Both failed the end check more often than they passed it.

## Austria · Lower Austria

```
pip install openpyxl geopandas pyogrio shapely pyproj networkx
python3 pipeline/build_lower_austria.py --counters JDTV_2025_Niederosterreich.xlsx --gip AT_NOE_BGLD_BL.gpkg \
    --output austria_lower_traffic_2025.geojson --report at_noe_report.csv
```

Counters give a value at one point. On B roads each counter's value is drawn along its road (GIP road
number) to halfway to the next counter on that road, at most 15 km (`--cap-km`), and only inside Lower
Austria. On L roads, which mostly carry no number in GIP, only 500 m each way from the counter is drawn
(`--l-stretch-m`). Weekday columns (Mon–Fri, Mon, Tue–Thu, Fri, Sat, Sun/holiday) are copied for the
map's day selector. Heavy vehicles are LkwÄ: trucks, buses and cars with trailers.

With `--noise MajorRoadSource.gpkg`, busy B and L roads that no counter stretch covers are added from the
EU noise-mapping file (roads above 3 million vehicles a year): only the parts farther than 30 m from any
counter line, if they add up to 500 m. `average` = annual flow / 365; there is no heavy-vehicle or
weekday value and the file does not state the count year, so the details say so. At 78 counters the
noise file agrees with the counter value (median ratio 1.01).

## Austria · Burgenland

```
pip install openpyxl geopandas pyogrio shapely pyproj networkx
python3 pipeline/build_burgenland.py --list Dauerzaehlstellen_OGD_Liste_2008-2023.xlsx --gip AT_NOE_BGLD_BL.gpkg \
    --noise MajorRoadSource.gpkg --output austria_burgenland_traffic_2023.geojson --report at_bgld_report.csv
```

The list gives every counting section of the B and L roads with its km range, end names and yearly
counts (vehicles, heavy vehicles, semi-trailers). The script keeps the latest count per section and
drops a section that a later count re-cut. Section ends are placed on the GIP road of the same number
at the junctions with the roads named in the end text, at border ends of the road, and at the ends of
a noise-file line whose length matches the section. A run of ends whose distances along the road
agree with the km is kept and the sections are cut between them, as for Czechia. Short roads with one
clean GIP line of the right length use that whole line. A section is left out when an end lands more
than 400 m from the junction its name gives, when its line retraces another section, or when the km
cannot be matched. GIP coordinates are rounded to 1 cm so that touching road pieces join.

Checks on the current run: the 52 sections that also appear in the noise file lie a median 18 m from
it; geometry length matches the official km within 0.4% (median) and 3% (90th percentile).

## Austria · Upper Austria

```
pip install geopandas pyogrio shapely pyproj networkx
# https://e-gov.ooe.gv.at/at.gv.ooe.dorisdaten/DORIS_V/VERKEHRSZAEHLUNGEN_GEO.zip and .../DORIS_V/STRASSEN.zip
python3 pipeline/build_upper_austria.py --counters VERKEHRSZAEHLUNGEN_GEO.zip --network STRASSEN.zip \
    --output austria_upper_traffic.geojson --report at_ooe_report.csv
```

The counter file has one point per counter and counting period (month, quarter, year). The script keeps the latest
full-year record of each counter (`1 Jahr(e)`, 2015 or later): all-days and workday vehicles per day with the
published heavy-traffic shares (the heavy counts are share × total, rounded). There is no weekend value. Counters sit
exactly on the Land's own B/L road lines (0 m), which are used instead of GIP; the stretches follow the Lower Austria
rules. The noise file agrees with the counters (median ratio 1.09, 10th–90th percentile 0.75–1.65).

## Austria · Salzburg

```
pip install geopandas pyogrio shapely pyproj networkx scipy
# https://www.salzburg.gv.at/ogd/da54b586-c25d-44b8-a786-c1d31e4b5cb2/KM_Tafeln_Shapefile.zip
pdftotext -layout verkehrsstaerken2025.pdf verkehrsstaerken2025.txt
python3 pipeline/build_salzburg.py --table verkehrsstaerken2025.txt --markers KM_Tafeln_Shapefile.zip \
    --gip gip_reference_ogd.gpkg --noise MajorRoadSource.gpkg --exclude austria_upper_traffic.geojson \
    --output austria_salzburg_traffic_2025.geojson --report at_sbg_report.csv
```

The PDF gives each counter's road and kilometre; the state's own kilometre plates (every 200 m) give the place. Road
lines run from plate to plate on official lines and are accepted only when their length matches the plates. 180 of the 247
counters were read by side radar for one to four weeks and extrapolated to the year by the state; the details say so.
On stretches also in the noise file the values agree (median ratio 1.0, 10th to 90th percentile 0.8 to 1.4).

## Austria · Carinthia, Tyrol, Vorarlberg and the 2020 sections (since V29.17)

```
osmium tags-filter austria-latest.osm.pbf w/highway=motorway,trunk,primary,secondary,tertiary,unclassified,residential,motorway_link,trunk_link,primary_link,secondary_link,tertiary_link -o roads.pbf
python3 pipeline/build_austria_west.py --carinthia B2024.pdf L2024.pdf --tyrol Jahresbericht_Tirol_2025.pdf --tyrol-hours <folder with 12 xlsx> \
    --ece ECE2020_nationalerBericht_Tabellenteil.xlsx --gip gip_reference_ogd.gpkg --osm roads.pbf --places places.json \
    --upper austria_upper_traffic.geojson --extend austria_lower_traffic_2025.geojson austria_salzburg_traffic_2025.geojson \
    --output <out>/austria_west_traffic.geojson --upper-output <out>/austria_upper_traffic.geojson --busy V29.17-candidate/data/austria_*.geojson --report west_report.csv
```

`--busy` are the finished files of the map: they say which L roads have 5,000 vehicles a day or more, where a quiet value has to stop.

`places.json` holds the place nodes of the same extract: `[name, kind, longitude, latitude]`. The rewritten files of the other states
are for the map only; keep the originals as input. Afterwards run `build_austria_noise.py` with the new files under `--exclude`,
`tools/prepare_data.py --only ATN ATO ATS ATR ATM` and `build_cycling_routes.py --refresh-busy`.

The kilometre is the one on the plate (`feature_name`), not `incoming_meter`, which counts from the start of a chain in some states.
Rules for how far a value is drawn: see the top of the script. Checks: where a stretch is also in the noise file, the median ratio is
1.01 in Carinthia (95% within 20%) and 0.96 in Vorarlberg; 68 of 69 Carinthian sections of the 2020 count hold a 2024 value, median 13% higher.
Left out: 13 values, 11 of them on the B 70c in Klagenfurt (no kilometre points with that number). 5 L-road counters of Salzburg could not be extended and keep their 1 km.

## Austria · other states (EU noise mapping)

```
python3 pipeline/build_austria_noise.py --noise MajorRoadSource.gpkg \
    --exclude austria_burgenland_traffic_2023.geojson austria_upper_traffic.geojson austria_salzburg_traffic_2025.geojson \
    --output austria_noise_roads.geojson --report at_noise_report.csv
```

Busy roads of every state except Lower Austria (its build adds them itself) and the federal motorways. Only stretches
whose name carries a B, L or P road number; parts within 30 m of a counter-based line are dropped. Stretches of one road
with the same flow are merged into one feature (Vienna splits roads into blocks and directions). Styria and Tyrol give
one value for long roads (median 8 and 10 km): the details say so when a value covers more than 10 km, and such
stretches are marked lower confidence.

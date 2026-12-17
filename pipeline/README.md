# Data processing scripts

One script per country turns the publisher's raw file into the GeoJSON the map loads.
Each script can compare its output with the file currently in use (`--compare`), so a refresh shows exactly what changed.

| Country | Script | Input | Status |
|---|---|---|---|
| Slovakia | `build_slovakia.py` | SSC `shp_su_intenzity.zip` | Verified: rebuilt all 2,608 sections of production with identical values |
| Hungary | `parse_hungary_pdf.py`, `build_hungary.py` | Magyar Közút 2024 PDF + decoded road lines + OSM extract | Verified: all 6,321 production sections rebuilt with identical values; 177 scrambled lines redrawn from OpenStreetMap, 43 that could not be placed are left out (`--drop-unrepaired`) |
| Austria | — | Burgenland table + GIP | Planned |
| Poland (national + regional roads) | `build_poland.py` (uses `osm_roads.py`) | GPR 2025 tables, official DK section lines, OSM extracts | Traffic values identical to production for all 1,188 shared sections; 1,117 placed by the script, 83 lines carried over from V29.1 |
| Czechia | — | CSD 2025 V2 xlsx | Planned |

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
    --osm hungary-latest.osm.pbf --output hungary_traffic_2024.geojson --report hu_repair.csv \
    --compare hungary_traffic_2024.geojson
```

The PDF reader pairs the facing pages of the table and checks every row by station code (2024: 6,976 rows, 6,613 stations, no mismatches).
The road lines come from `hungary_full_geometry_package.zip` (decoded from the Magyar Közút TeraLite app data; the decoder itself was not carried over).
Some of those lines are scrambled; `build_hungary.py` redraws them along OpenStreetMap roads with the same number and writes what it did to the report.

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

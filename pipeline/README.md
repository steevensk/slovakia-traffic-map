# Data processing scripts

One script per country turns the publisher's raw file into the GeoJSON the map loads.
Each script can compare its output with the file currently in use (`--compare`), so a refresh shows exactly what changed.

| Country | Script | Input | Status |
|---|---|---|---|
| Slovakia | `build_slovakia.py` | SSC `shp_su_intenzity.zip` | Verified: rebuilt all 2,608 sections of production with identical values |
| Hungary | `parse_hungary_pdf.py`, `build_hungary.py` | Magyar Közút 2024 PDF + decoded road lines + OSM extract | Verified: all 6,321 production sections rebuilt with identical values; 177 scrambled lines redrawn from OpenStreetMap, 43 that could not be placed are left out (`--drop-unrepaired`) |
| Austria | — | Burgenland table + GIP | Planned |
| Poland (national roads) | — | GPR xlsx + DK shapefile | Planned |
| Czechia | — | CSD 2025 V2 xlsx | Planned |
| Poland (regional roads) | — | GPR xlsx + OSM matching | Planned |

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

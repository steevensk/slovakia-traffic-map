# Data processing scripts

One script per country turns the publisher's raw file into the GeoJSON the map loads.
Each script can compare its output with the file currently in use (`--compare`), so a refresh shows exactly what changed.

| Country | Script | Input | Status |
|---|---|---|---|
| Slovakia | `build_slovakia.py` | SSC `shp_su_intenzity.zip` | Verified: rebuilt all 2,608 sections of production with identical values |
| Hungary | — | Magyar Közút PDF + geometry package | Planned |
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

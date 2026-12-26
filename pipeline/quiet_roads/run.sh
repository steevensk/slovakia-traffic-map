#!/bin/bash
# "Probably not busy" estimates: from the OpenStreetMap extracts to the map file. See README.md.
# Usage: run.sh <work folder> <folder with the traffic data files> <output .geojson>
# Needs osmium-tool, g++ and python packages numpy, scipy, pandas, shapely, pyproj, osmium, lightgbm, scikit-learn, joblib.
set -euo pipefail
work=$(realpath "$1"); data=$(realpath "$2"); out=$(realpath "$3"); here=$(dirname "$(realpath "$0")")
cd "$work"
for c in slovakia czech_republic; do
  [ -f $c.osm.pbf ] || curl -fsSL -o $c.osm.pbf https://download.openstreetmap.fr/extracts/europe/$c-latest.osm.pbf
done
prepare() {
  c=$1
  osmium tags-filter -O $c.osm.pbf w/highway=motorway,trunk,primary,secondary,tertiary,unclassified,motorway_link,trunk_link,primary_link,secondary_link,tertiary_link,residential,living_street \
    n/place=city,town,village,hamlet,suburb -o $c.roads.pbf
  osmium tags-filter -O $c.osm.pbf w/building -o $c.buildings.pbf
  # one line per building: lon lat type flats
  osmium add-locations-to-ways --ignore-missing-nodes -O $c.buildings.pbf -f opl,add_metadata=false -o - | LC_ALL=C grep -a '^w' |
    perl -ne 'if(/ Nn\d+x([\d.]+)y([\d.]+)/){my($x,$y)=($1,$2);my($b)=/building=([^, ]+)/;my($f)=/building:flats=(\d+)/;print "$x $y ".($b//"")." ".($f//0)."\n"}' > buildings_$c.txt
  osmium tags-filter -O $c.osm.pbf r/admin_level=2 -o $c.border.pbf
  osmium export -O $c.border.pbf --geometry-types=polygon -f geojsonseq -o border_$c.txt
}
prepare slovakia & prepare czech_republic & wait
osmium merge -O slovakia.roads.pbf czech_republic.roads.pbf -o roads.osm.pbf
osmium tags-filter -O roads.osm.pbf n/place -f opl -o places.opl
python3 "$here/network.py" "$work"
g++ -O3 -march=native -fopenmp "$here/trips.cpp" -o trips && ./trips
python3 "$here/clues.py" "$work" "$data"
python3 "$here/estimate.py" "$work" "$data" "$out"

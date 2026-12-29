# "Probably not busy": estimates for class III roads without a count

Marks class III roads in Slovakia and Czechia that likely carry less than 3,000 vehicles a day. The result is a yes or nothing, never a number.

```
./run.sh <work folder> <folder with the traffic data files> <output .geojson>
```

`run.sh` downloads the two OpenStreetMap extracts (1.5 GB) and runs four steps, about 10 minutes with 4 cores. Needs `osmium-tool`, `g++` and the Python packages named in the script. Afterwards enter the file's checksum in `data/manifest.json` under `estimates`.

| Step | What it does |
|---|---|
| `network.py` | Road network, buildings, and settlements with their population |
| `trips.cpp` | Rough model of trips between settlements along the fastest way; people living behind each dead end |
| `clues.py` | Clues for every counted section and uncounted road, whole and in parts of about 1 km |
| `estimate.py` | Test on hidden counts, then the marks |

**Clues:** modelled trips, settlements within 3 and 6 km and their size, distance to towns, homes and businesses beside the road, dead ends, bends, speed, width, and the counts of the class I and II roads nearby. Counts of other class III roads are not used.

**Rule:** two kinds of model (boosted trees, random trees) say how sure they are. The threshold is the lowest at which 98% of the marks are right in the training areas, per km and per road. The whole road and each of its parts must pass.

**Test** (`estimate.py` without `--no-test`): counts are hidden in squares of 40 km, including for the choice of the threshold; three rounds with shifted squares.

| Threshold for | Length right | Likely range | Over 5,000 | Counted length marked |
|---|---|---|---|---|
| 97% | 97.0% | 95.9 to 98.1% | 0.1% | 59% |
| **98% (used)** | **98.0%** | **97.1 to 98.9%** | **0.04%** | **48%** |
| 99% | 98.7% | 97.7 to 99.5% | 0.08% | 26% |

**What the test cannot prove:** counted class III roads are not typical of uncounted ones; they were chosen for the census. 8,848 of the 27,588 km are less like counted roads than 98% of the counted ones are (`m: 1` in the data; the road's details say so). With a limit of 3,000, a model trained only on the most typical counted roads was still right on about 98% of the least typical ones, so remote roads are expected to be calm, but that is an inference.

**Second check:** counted Czech sections that could not be placed on the map (`docs/czech_added_moved_sections_v29_11.csv`). Seven marked roads have such a count; on two it is slightly over 3,000 (3,576 and 3,752). These two roads are left out.

**Left out:** roads beside a counted line, roads with such a count over 3,000, and groups of marked lines under 500 m.

## Austria and Poland (V29.17-c3)

Same clues, models and rule, with these differences:

- **Roads:** Austria's L roads; in Poland the roads that OpenStreetMap classes as "tertiary" (county roads, mostly without a number).
- **Austrian counts:** a value is used only for about 1 km each way from the counter, or for a published section, never for the longer lines on the map.
- **Training:** Austria on its own counts plus Slovakia and Czechia, with the threshold from Austria. Poland on Slovakia, Czechia and Austria, because it has no national count of county roads.

| Test (threshold for 98%) | Length right | Counted length marked |
|---|---|---|
| Austria, hidden 40 km squares (two rounds) | 98.3 and 98.9% | 36 and 35% |
| Austria, one state hidden at a time | 98.8% | 32% |
| Poland, 488 counts of Kraków county | 99.0% | 20% |
| Poland, 1,048 sections of regional roads | 98.2% | 10% |

Adding the Kraków counts to the training did not help: 93 to 97% right in hidden 10 km squares.

**Steps** (a work folder with `skcz/`, `at/` and `pl/`, each made like in `run.sh` up to `trips`; `at/border.txt` and `pl/border_<region>.txt` are the state borders as geojsonseq; `pl/krakow_lines.json` holds the roads with a Kraków county count):

1. `clues_austria_poland.py` for `at` and `pl`
2. `austria_poland_test.py` for the test
3. `austria_poland_estimate.py` for the marks and the map file; then enter the checksum in `data/manifest.json`

The Kraków county counts come from the county's public report (zdpk.krakow.pl). Its reuse terms are not stated, so the numbers are not in this repository. They were used as a check, and to leave out marked roads that have a higher count (none had to be left out).

# "Probably not busy": estimates for class III roads without a count

Marks class III roads in Slovakia and Czechia that likely carry at most 3,000 vehicles a day. The result is a yes or nothing, never a number.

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
| 97% | 97.2% | 96.1 to 98.1% | 0.1% | 59% |
| **98% (used)** | **98.0%** | **97.1 to 98.8%** | **0.04%** | **50%** |
| 99% | 99.0% | 98.1 to 99.7% | 0.04% | 30% |

A second full run gave the same test result (98.0%) and 27,588 km instead of 28,148 km. Runs differ a little: the trips are added up in parallel, and a rounding difference can move the threshold slightly. Roads close to the threshold can therefore appear in one run and not in another.

**What the test cannot prove:** counted class III roads are not typical of uncounted ones; they were chosen for the census. 9,054 of the 28,148 km are less like counted roads than 98% of the counted ones are (`m: 1` in the data; the road's details say so). With a limit of 3,000, a model trained only on the most typical counted roads was still right on about 98% of the least typical ones, so remote roads are expected to be calm, but that is an inference.

**Second check:** counted Czech sections that could not be placed on the map (`docs/czech_added_moved_sections_v29_11.csv`). Seven marked roads have such a count; on two it is slightly over 3,000 (3,576 and 3,752). These two roads are left out.

**Left out:** roads beside a counted line, roads with such a count over 3,000, and groups of marked lines under 500 m.

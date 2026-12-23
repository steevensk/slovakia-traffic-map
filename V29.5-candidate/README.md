# Traffic map for cyclists · V29.5 candidate

Not production. Production is V29.3 in the repository root until this candidate is accepted.
V29.4 plus two data improvements: the wrong Hungarian road lines are redrawn and Salzburg gets its 2025 counters. The approved rating rules are unchanged.

## What changed since V29.4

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

The workflow `.github/workflows/test-map.yml` runs all of them for production and the candidate, and publishes the site only if they pass.

## Adding or replacing a dataset

1. Put the new GeoJSON with the same field names into the source folder and update the file name in `DATASETS` in `tools/prepare_data.py` (label, year, source text).
2. Run `python tools/prepare_data.py --src <source folder> --out data`. It writes the slimmed file, the covered areas and the manifest, and verifies the result.
3. If the new source uses different field names, add or adjust the adapter for that country in `js/data.js`.
4. Run the tests, then review in the browser.

After changing a file in `data/` directly, rebuild the covered areas with `python tools/prepare_data.py --out data --coverage-only`.

## Run locally

`python -m http.server` in this folder, then open http://localhost:8000.

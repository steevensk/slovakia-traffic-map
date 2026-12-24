# Data refresh calendar

Expected release rhythm of each source, so we know when to look for new data.
These cadences are typical patterns, not promises from the publishers. Check the publisher's site when a release is due.

| Country | Source | Typical cadence | Data in map | Next to watch for | Build script |
|---|---|---|---|---|---|
| Slovakia | SSC national census | About every 5 years | 2022/2023 | ~2027/2028 census | `pipeline/build_slovakia.py` (verified) |
| Hungary | Magyar Közút yearly counts | Yearly; the 2025 edition came out in October 2026 | 2025 | 2026 figures during 2027 | `pipeline/parse_hungary_pdf.py` + `build_hungary.py --year` |
| Poland | GDDKiA GPR | About every 5 years | 2025 | ~2030 | planned |
| Czechia | ŘSD CSD | About every 5 years | 2025 (V2, preliminary) | Final 2025 values; then ~2030 | `pipeline/build_czechia.py` |
| Czechia (Prague) | TSK city traffic table | Yearly | 2025 | 2026 figures during 2027 | `pipeline/build_prague.py` |
| Austria (Burgenland) | Counting sections list (data.gv.at) | Yearly | 2023 (some sections older) | List with 2024/2025 counts | `pipeline/build_burgenland.py` |
| Austria (Lower Austria) | Permanent counters (JDTV) | Yearly | 2025 | 2026 figures | `pipeline/build_lower_austria.py` |
| Austria (Salzburg) | ECE road census, Verkehrsstärken (PDF) | 2010, 2015, 2021, 2025 | 2025 | ~2030 census | `pipeline/build_salzburg.py` |
| Austria geometry | GIP.at | About twice a year | — | Each GIP release, only if roads change | planned |

## How a refresh works

1. Download the new source file and keep the original, untouched, with its date and SHA-256.
2. Run the country's build script in `pipeline/`. It writes a new GeoJSON and a comparison report against the file in use.
3. Review the report: number of sections, sections added or removed, biggest changes in traffic.
4. Run `V29.x-candidate/tools/prepare_data.py` to slim the file and update `data/manifest.json` (year, source, checksum).
5. Test the candidate folder (see `RELEASE_PROCESS.md`) and ask Stefan to accept it.

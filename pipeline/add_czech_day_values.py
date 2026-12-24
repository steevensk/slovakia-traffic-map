#!/usr/bin/env python3
"""Add ŘSD's workday and weekend values to a map-ready Czech data file (since V29.9).

The CSD 2025 workbook gives each section, besides the yearly average:
  IPD_SV / IPD_TV   workday average (Mon-Fri), all vehicles / heavy vehicles
  IVD_SV / IVD_TV   weekend average without public holidays, all vehicles / heavy vehicles
They are copied as workday, workday_heavy, weekend and weekend_heavy. ŘSD estimates them: the
four-hour counts are converted with patterns from automatic counters, so the ratio to the yearly
average takes only a few values per vehicle type. The map must call them estimates, not measured.

Lines and all other values stay as they are, so the OSM extracts are not needed. A full rebuild
with build_czechia.py writes the same four values. Stops without writing if a section is missing
in the workbook or its yearly values differ.

Usage: python pipeline/add_czech_day_values.py --csd V2_CSD_2025_20260826.xlsx --data V29.9-candidate
Needs: pip install openpyxl shapely pyproj
"""
import argparse, json, sys
from pathlib import Path

import openpyxl

COLUMNS = {'workday': 'IPD_SV', 'workday_heavy': 'IPD_TV', 'weekend': 'IVD_SV', 'weekend_heavy': 'IVD_TV'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csd', required=True)
    ap.add_argument('--data', required=True, help='folder of the map version (with data/ and tools/)')
    a = ap.parse_args()
    root = Path(a.data).resolve()
    sys.path.insert(0, str(root / 'tools'))
    from prepare_data import file_entry, write_manifest

    it = openpyxl.load_workbook(a.csd, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True)
    next(it)
    header = list(next(it))
    rows = {str(r['ÚSEK']).strip(): r for r in (dict(zip(header, v)) for v in it) if r['ÚSEK']}

    out = root / 'data'
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    entry = next(d for d in manifest['datasets'] if d['id'] == 'CZ')
    path = out / entry['file']
    data = json.loads(path.read_text(encoding='utf-8'))
    for f in data['features']:
        p = f['properties']
        r = rows.get(p['section_id'])
        if r is None or (r['SV'], r['TV']) != (p['average'], p['heavyCount']):
            sys.exit(f"section {p['section_id']}: missing in the workbook or its yearly values differ")
        for name, column in COLUMNS.items():
            p[name] = r[column] if isinstance(r[column], int) else None
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    entry.update(file_entry('CZ', path))
    write_manifest(manifest, out)
    print(f"{len(data['features'])} sections, {sum(f['properties']['weekend'] is not None for f in data['features'])} with weekend values")


if __name__ == '__main__':
    main()

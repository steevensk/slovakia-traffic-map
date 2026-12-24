#!/usr/bin/env python3
"""Check that every road section is drawn about as long as the official table says.

A section fails when its line
  * zigzags: the longest single line is over 1.25 times the official length, or
  * is squashed: the line covers under 60% of the official length on the ground.
The longest single line is used so that dual carriageways (two parallel lines) pass.
Sections up to 500 m are skipped, because rounding matters too much there.

Usage:
  python tools/check_geometry.py                 exit code 1 if a country has more wrong lines than allowed
  python tools/check_geometry.py --hide LIST.csv remove the wrong Hungarian sections from the data file,
                                                 update the manifest and write what was removed to LIST.csv
Needs: pip install shapely pyproj
"""
import argparse, csv, hashlib, json, sys
from pathlib import Path

from pyproj import Transformer
from shapely import transform
from shapely.geometry import shape

DATA = Path(__file__).resolve().parent.parent / 'data'
TO_M = Transformer.from_crs(4326, 3035, always_xy=True).transform
MIN_LENGTH_M = 500

# Official section length in metres, per dataset that publishes one.
OFFICIAL_M = {
    'HU': lambda p: p['end_chainage_m'] - p['start_chainage_m'],
    'PL': lambda p: 1000 * (p.get('officialLengthKm') or 0),
    'CZ': lambda p: 1000 * (p.get('officialLengthKm') or 0),
    'CZP': lambda p: 1000 * (p.get('officialLengthKm') or 0),
}
# Wrong lines that are known and accepted for now. Lower these numbers when lines are fixed, never raise them.
ALLOWED = {'HU': 0, 'PL': 6, 'CZ': 25, 'CZP': 0}


def problem(geometry, official_m):
    """'zigzag', 'squashed' or None, with the drawn length and the length covered on the ground (metres)."""
    g = transform(shape(geometry), TO_M, interleaved=False)
    drawn = max(p.length for p in getattr(g, 'geoms', [g]))
    ground = g.buffer(15, cap_style='flat').area / 30
    why = 'zigzag' if drawn > 1.25 * official_m else 'squashed' if ground < 0.6 * official_m else None
    return why, drawn, ground


def wrong_lines(country, features):
    out = []
    for i, f in enumerate(features):
        official = OFFICIAL_M[country](f['properties'])
        if official > MIN_LENGTH_M and f['geometry']:
            why, drawn, ground = problem(f['geometry'], official)
            if why:
                out.append((i, why, official, drawn, ground))
    return out


def hide_hungarian(manifest, list_path):
    entry = next(d for d in manifest['datasets'] if d['id'] == 'HU')
    path = DATA / entry['file']
    data = json.loads(path.read_text(encoding='utf-8'))
    wrong = wrong_lines('HU', data['features'])
    with open(list_path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['road', 'start_chainage_m', 'end_chainage_m', 'vehicles_per_day', 'problem', 'drawn_m', 'covered_m'])
        for i, why, _, drawn, ground in wrong:
            p = data['features'][i]['properties']
            w.writerow([p['road'], p['start_chainage_m'], p['end_chainage_m'], p['aadt_motor'], why, round(drawn), round(ground)])
    drop = {x[0] for x in wrong}
    data['features'] = [f for i, f in enumerate(data['features']) if i not in drop]
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    entry['features'] = len(data['features'])
    entry['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    (DATA / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Hungary: {len(drop)} wrong sections removed, {entry["features"]} left')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hide', metavar='LIST.csv')
    a = ap.parse_args()
    manifest = json.loads((DATA / 'manifest.json').read_text(encoding='utf-8'))
    if a.hide:
        hide_hungarian(manifest, a.hide)
    failed = False
    for d in manifest['datasets']:
        if d['id'] not in OFFICIAL_M:
            continue
        features = json.loads((DATA / d['file']).read_text(encoding='utf-8'))['features']
        wrong, allowed = wrong_lines(d['id'], features), ALLOWED[d['id']]
        ok = len(wrong) <= allowed
        failed |= not ok
        print(f"{'OK  ' if ok else 'FAIL'} {d['label']}: {len(wrong)} wrong lines (allowed {allowed})")
        if not ok:
            for i, why, official, drawn, ground in wrong[:20]:
                print(f"     {features[i]['properties']['road']}: {why}, official {official:.0f} m, drawn {drawn:.0f} m, covers {ground:.0f} m")
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()

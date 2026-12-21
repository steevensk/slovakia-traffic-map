#!/usr/bin/env python3
"""Build austria_noise_roads.geojson: busy B, L and P roads of every Austrian state from the
EU noise-mapping file, where no counter-based dataset already draws the road.

Input
  --noise     MajorRoadSource.gpkg (Umweltbundesamt / BMIMI, EU Environmental Noise Directive,
              round 2025, data.gv.at, CC BY 4.0): roads with more than about 3 million
              vehicles a year, one line per stretch with its annual traffic flow.
  --exclude   GeoJSON files of the other Austrian datasets (Burgenland sections, Upper
              Austria counters, …). Only the parts of a noise line farther than --gap-m
              from every line in them are kept.
  --skip      State prefixes of roadNationalCode to leave out entirely (default NOE: the
              Lower Austria build already adds its noise stretches; BUND: motorways and
              expressways are never shown).

Traffic (copied): average = annualTrafficFlow / 365, rounded. The file has no heavy-vehicle,
weekday or count-year values. Stretches whose name carries no B, L or P road number (town
streets in Vienna, Klagenfurt, Villach, Dornbirn, …) are left out, as the map shows numbered
roads only.

Usage
  python pipeline/build_austria_noise.py --noise MajorRoadSource.gpkg \\
      --exclude austria_burgenland_traffic_2023.geojson austria_upper_traffic.geojson \\
      --output austria_noise_roads.geojson [--report at_noise_report.csv]
Needs: pip install geopandas pyogrio shapely pyproj
"""
from __future__ import annotations
import argparse, csv, json, re, warnings
from collections import Counter

warnings.filterwarnings('ignore')
import pyogrio
from shapely.geometry import shape, LineString, MultiLineString
from shapely.ops import transform, unary_union, linemerge
from pyproj import Transformer

EPSG = 31287
TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
TO_DEG = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
SOURCE = ('EU Environmental Noise Directive, major roads, round 2025 (Umweltbundesamt / BMIMI, data.gv.at, '
          'CC BY 4.0): annual traffic flow')
STATES = {'BGLD': 'Burgenland', 'KTN': 'Kärnten', 'NOE': 'Niederösterreich', 'OOE': 'Oberösterreich', 'SBG': 'Salzburg',
          'STMK': 'Steiermark', 'TIR': 'Tirol', 'VBG': 'Vorarlberg', 'WIEN': 'Wien'}
NAME = re.compile(r'^LReg[A-Za-z]+-\s*([BLP])\s?(\d+[a-z]?)\b\s*[/-]?\s*(.*)$')


def lines_of(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == 'LineString':
        return [g]
    if g.geom_type in ('MultiLineString', 'GeometryCollection'):
        return [x for p in g.geoms for x in lines_of(p)]
    return []


def to_geojson(parts):
    def r(ln): return [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c[:2]) for c in ln.coords)]
    m = linemerge(MultiLineString(parts)) if len(parts) > 1 else parts[0]
    ls = lines_of(m)
    if len(ls) == 1:
        return {'type': 'LineString', 'coordinates': r(ls[0])}
    return {'type': 'MultiLineString', 'coordinates': [r(l) for l in ls]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--noise', required=True)
    ap.add_argument('--exclude', nargs='*', default=[])
    ap.add_argument('--skip', nargs='*', default=['NOE', 'BUND'])
    ap.add_argument('--output', required=True)
    ap.add_argument('--report')
    ap.add_argument('--gap-m', type=float, default=30.0)
    ap.add_argument('--min-piece-m', type=float, default=200.0)
    ap.add_argument('--long-km', type=float, default=10.0, help='note stretches longer than this: one value for all of it')
    a = ap.parse_args()
    ex = []
    for path in a.exclude:
        for f in json.load(open(path, encoding='utf-8'))['features']:
            if f.get('geometry'):
                ex.append(transform(TO_M, shape(f['geometry'])))
    covered = unary_union(ex).buffer(a.gap_m) if ex else None
    g = pyogrio.read_dataframe(a.noise, layer='MajorRoadSource').to_crs(EPSG)
    feats, report, kept_by_state, groups = [], [], Counter(), {}
    for code, name, flow, geom in zip(g['roadNationalCode'], g['roadName_localName'], g['annualTrafficFlow'], g.geometry):
        code, name = str(code), str(name)
        pre = re.match(r'[A-Z]+', code).group(0)
        if pre in a.skip:
            continue
        m = NAME.match(name)
        if not m:
            report.append((code, name, 'no B, L or P road number in the name (town street)', 'left out')); continue
        if geom is None or not flow or flow <= 0:
            report.append((code, name, 'no line or no traffic flow', 'left out')); continue
        full = [LineString([c[:2] for c in l.coords]) for l in lines_of(geom)]
        full = [l for l in full if l.length >= 10] or full      # drop slivers of a few metres
        whole = sum(l.length for l in full)
        parts = full
        if covered is not None and covered.intersects(geom):
            rest = MultiLineString(full).difference(covered)
            parts = [p for p in lines_of(rest) if p.length >= a.min_piece_m]
            if not parts:
                report.append((code, name, f'already drawn by a counter dataset (within {a.gap_m:g} m)', 'left out')); continue
        net, num, rest_name = m.group(1), m.group(2), m.group(3).strip(' /-')
        # Stretches of one road with the same flow (Vienna splits roads into blocks and
        # directions) become one feature: they would show the same details anyway.
        k = (pre, net, num, int(flow))
        if k not in groups:
            groups[k] = dict(parts=[], whole=0.0, names=[], ids=[])
        grp = groups[k]
        grp['parts'] += parts; grp['whole'] += whole; grp['ids'].append(code)
        if rest_name and rest_name not in grp['names']:
            grp['names'].append(rest_name)
    for (pre, net, num, flow), grp in groups.items():
        parts, whole = grp['parts'], grp['whole']
        L = sum(p.length for p in parts)
        notes = ['Annual traffic from EU noise mapping; the count year is not stated.']
        if whole / 1000 > a.long_km and len(grp['ids']) == 1:
            notes.append(f'The source gives one value for {whole / 1000:.0f} km of this road.')
        if flow % 100000 == 0:
            notes.append('The source gives a rounded value.')
        names = grp['names']
        p = {'country': 'AT', 'region': STATES.get(pre, pre), 'kind': 'noise', 'road': f'{net} {num}', 'roadDisplay': f'{net} {num}',
             'network': net, 'name': ' · '.join(names[:3]) + (f' (+{len(names) - 3} more)' if len(names) > 3 else ''),
             'noiseId': grp['ids'][0] + (f' (+{len(grp["ids"]) - 1} more)' if len(grp['ids']) > 1 else ''),
             'annualTrafficFlow': flow, 'average': round(flow / 365),
             'heavyCount': None, 'source': SOURCE, 'geometrySource': 'EU noise-mapping road line',
             'geometryMethod': 'Noise-mapping line' + (f', parts farther than {a.gap_m:g} m from counter-based lines' if L < whole - 1 else ''),
             'stretchKm': round(L / 1000, 2), 'noiseLineKm': round(whole / 1000, 2),
             'confidence': 'low' if whole / 1000 > a.long_km and len(grp['ids']) == 1 else 'medium', 'note': ' '.join(notes), '__country': 'AT'}
        feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
        kept_by_state[p['region']] += L / 1000
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'stretches {len(feats)}, {sum(kept_by_state.values()):.0f} km; by state (km): ' +
          ', '.join(f'{k} {v:.0f}' for k, v in sorted(kept_by_state.items())))
    why = Counter(r[2] for r in report)
    print('left out:', dict(why))
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['noiseId', 'name', 'problem', 'outcome']); w.writerows(report)


if __name__ == '__main__':
    main()

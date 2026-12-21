#!/usr/bin/env python3
"""Build austria_upper_traffic.geojson from the Upper Austria permanent counters.

Inputs (both Land Oberösterreich / DORIS, CC BY 4.0, data.gv.at)
  --counters  VERKEHRSZAEHLUNGEN_GEO.zip or its .shp ("Punktuelle Verkehrszählungsdaten"):
              one point per counter and counting period (month, quarter, year) with
              DTV_WERK / SV_WERK (workday vehicles per day, heavy-vehicle share in %) and
              DTV_GESAMT / SV_GESAMT (all days).
  --network   STRASSEN.zip or its .shp ("Landesstraßen L + B Oberösterreich"): one line per
              road number (STRASSE = 'B1', 'L1220', …; ramps and roundabouts carry a suffix
              and are not used).

Traffic (copied, never estimated): for each counter the latest full-year record
('1 Jahr(e)'), if that year is --min-year or later.
  average   = DTV_GESAMT (all days)          heavyCount = DTV_GESAMT × SV_GESAMT / 100
  workday   = DTV_WERK (Mon–Fri workdays)    workday_heavy = DTV_WERK × SV_WERK / 100
  The heavy counts are the published share applied to the published total, rounded.
  There is no weekend value in the file, so the map falls back to the annual value there.

Geometry: as for Lower Austria (build_lower_austria.py, whose helpers are reused).
  * B roads: each counter owns the stretch of its road that is closer to it than to any
    other counter on that road, at most --cap-km from it.
  * L roads: --l-stretch-m each way from the counter.

Usage
  python pipeline/build_upper_austria.py --counters VERKEHRSZAEHLUNGEN_GEO.zip --network STRASSEN.zip \\
      --output austria_upper_traffic.geojson [--report at_ooe_report.csv]
Needs: pip install geopandas pyogrio shapely pyproj networkx
"""
from __future__ import annotations
import argparse, csv, json, os, sys, warnings
from collections import defaultdict

warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geopandas as gpd
from shapely.geometry import LineString
from shapely.ops import linemerge
from build_lower_austria import EPSG, b_stretches, l_stretch, Index, to_geojson

SOURCE = 'Land Oberösterreich, Punktuelle Verkehrszählungsdaten (Dauerzählstellen), CC BY 4.0 (data.gv.at)'


def read(path):
    p = f'zip://{path}' if path.endswith('.zip') else path
    return gpd.read_file(p)


def read_counters(path, min_year):
    g = read(path).to_crs(EPSG)
    y = g[g['ZAEHLDSTR'].astype(str).str.startswith('1 Jahr')].copy()
    y['year'] = y['ZAEHLUNGVO'].str[-4:].astype(int)
    y = y.sort_values(['year', 'ZAEHLUNGBI']).groupby('DZNR').tail(1)
    out, report = [], []
    for _, r in y.iterrows():
        typ = str(r['STRASSENKA']).strip()
        if typ not in ('B', 'L'):
            continue
        if r['year'] < min_year:
            report.append((r['DZNR'], r['STRASSENNR'], f"latest full-year count is {r['year']}", 'left out')); continue
        if not r['DTV_GESAMT'] or r['DTV_GESAMT'] <= 0:
            report.append((r['DZNR'], r['STRASSENNR'], 'no traffic value', 'left out')); continue
        heavy = lambda total, pct: None if pct is None or pct != pct else round(total * pct / 100)
        out.append(dict(
            station=str(r['DZNR']), name=str(r['DZNAME']).strip(), type=typ, road=str(r['STRASSENNR']).strip(),
            display=f"{typ} {str(r['STRASSENNR']).strip()[1:]}", km=str(r['KMSTRING']), municipality=str(r['GEMEINDE']),
            countType=str(r['ZAEHLTYP']).split(':', 1)[-1].strip(), year=int(r['year']),
            average=int(r['DTV_GESAMT']), heavy=heavy(r['DTV_GESAMT'], r['SV_GESAMT']),
            heavyPct=float(round(r['SV_GESAMT'], 1)) if r['SV_GESAMT'] == r['SV_GESAMT'] else None,
            workday=int(r['DTV_WERK']) if r['DTV_WERK'] else None,
            workday_heavy=heavy(r['DTV_WERK'], r['SV_WERK']) if r['DTV_WERK'] else None,
            pt=r.geometry))
    return out, report


def read_network(path):
    """Edges in the shape build_lower_austria expects: u/v node ids from rounded end points."""
    n = read(path)
    n = n[n['KATEGORIE'].isin(['B', 'L'])].to_crs(EPSG)
    edges = []
    key = lambda c: (round(c[0], 0), round(c[1], 0))
    for road, geom in zip(n['STRASSE'], n.geometry):
        if geom is None or geom.is_empty:
            continue
        road = str(road).strip()
        main = road.split('_')[0]
        parts = [geom] if geom.geom_type == 'LineString' else list(linemerge(geom).geoms) if linemerge(geom).geom_type != 'LineString' else [linemerge(geom)]
        for g in parts:
            g = LineString([(x, y) for x, y, *_ in g.coords])
            if g.length < 0.5:
                continue
            cs = list(g.coords)
            edges.append(dict(id=f'{road}:{len(edges)}', u=key(cs[0]), v=key(cs[-1]), cat=None, geom=g,
                              nums={main} if road == main else set(), ramp=road != main))
    return edges


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--counters', required=True)
    ap.add_argument('--network', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--report')
    ap.add_argument('--min-year', type=int, default=2015)
    ap.add_argument('--cap-km', type=float, default=15.0)
    ap.add_argument('--l-stretch-m', type=float, default=500.0)
    a = ap.parse_args()
    counters, report = read_counters(a.counters, a.min_year)
    edges = read_network(a.network)
    main_edges = [e for e in edges if not e['ramp']]
    index = Index(main_edges)
    by_num = defaultdict(list)
    for ed in main_edges:
        for n in ed['nums']:
            by_num[n].append(ed)
    lines, snap = {}, {}
    for road in sorted({c['road'] for c in counters if c['type'] == 'B'}):
        cs = [c for c in counters if c['road'] == road]
        got, placed = b_stretches(by_num.get(road, []), cs, a.cap_km * 1000)
        for c in cs:
            if c['station'] in got:
                lines[c['station']] = got[c['station']]; snap[c['station']] = placed[c['station']]
    for c in counters:
        if c['type'] == 'L':
            parts, d = l_stretch(main_edges, index, c, a.l_stretch_m)
            if parts:
                lines[c['station']] = parts; snap[c['station']] = d
    feats = []
    for c in counters:
        z = c['station']
        if z not in lines:
            report.append((z, c['display'], f"no road line {c['display']} within 150 m of the counter", 'left out')); continue
        parts = lines[z]
        isb = c['type'] == 'B'
        p = {'country': 'AT', 'region': 'Oberösterreich', 'road': c['road'], 'roadDisplay': c['display'], 'network': c['type'],
             'station': z, 'stationName': c['name'], 'stationKm': c['km'], 'municipality': c['municipality'],
             'countType': c['countType'], 'trafficYear': c['year'],
             'average': c['average'], 'heavyCount': c['heavy'], 'heavyPct': c['heavyPct'],
             'workday': c['workday'], 'workday_heavy': c['workday_heavy'],
             'source': SOURCE, 'geometrySource': 'Land Oberösterreich, Landesstraßen L + B (CC BY 4.0)',
             'geometryMethod': (f"Counter value drawn along {c['display']} to halfway to the next counter, at most {a.cap_km:g} km" if isb
                                else f"Short stretch of {2 * a.l_stretch_m / 1000:g} km at the counter"),
             'stretchKm': round(sum(x.length for x in parts) / 1000, 2), 'counterSnapM': round(snap[z], 1),
             'confidence': 'medium' if isb else 'high', '__country': 'AT'}
        feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    nb = sum(1 for f in feats if f['properties']['network'] == 'B')
    kb = sum(f['properties']['stretchKm'] for f in feats if f['properties']['network'] == 'B')
    years = defaultdict(int)
    for f in feats:
        years[f['properties']['trafficYear']] += 1
    print(f'counters {len(counters)}; drawn {len(feats)} (B {nb}, {kb:.0f} km; L {len(feats) - nb}); left out {len(report)}; '
          f'years {dict(sorted(years.items()))}')
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['station', 'road', 'problem', 'outcome']); w.writerows(report)
    for r in report:
        print('  ', r)


if __name__ == '__main__':
    main()

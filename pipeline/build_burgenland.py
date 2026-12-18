#!/usr/bin/env python3
"""Build austria_burgenland_traffic.geojson from the Land Burgenland counter list and the GIP road graph.

Inputs
  --list    Dauerzaehlstellen_OGD_Liste_2008-2023.xlsx (Land Burgenland, data.gv.at, CC BY 4.0):
            one row per road section and year: road, km from–to, section name ("Parndorf B50 -
            Gattendorf B50"), counter, count type (permanent or short-term), KFZ, LKW, SLZ
  --gip     GIP extract with layers 'edge' and 'Link' (AT_NOE_BGLD_BL.gpkg)
  --noise   optional: EU noise-mapping main roads 2025 (MajorRoadSource.gpkg); its Burgenland
            pieces carry the same section names and give exact section ends for busy roads

Traffic (copied, never estimated): the latest year of each section. average = KFZ,
heavyCount = LKW (SLZ, semi-trailers, are part of LKW). Short-term counts were scaled to a year
by Land Burgenland using the permanent counter named in 'zug_Dauer'.

Geometry
  The list has road km but no coordinates. Section ends are named by the road that meets there
  ("Eisenstadt B50"), by the state or national border ("Landesgrenze", "Staatsgrenze"), and,
  for busy roads, by the noise file's lines. For each road:
  1. collect candidate points for every section end: junctions with the named road, ends of the
     road inside Burgenland for borders, and noise-file line ends for that section;
  2. keep the largest set of points whose distances along the road agree with the km
     (15% + 150 m, as for Czechia), and cut each section between them;
  3. end check: where candidates exist for a section end, the line must end within 400 m of one.
  Sections that fail are left out and listed in the report.

Usage
  python pipeline/build_burgenland.py --list Dauerzaehlstellen_OGD_Liste_2008-2023.xlsx \\
      --gip AT_NOE_BGLD_BL.gpkg --noise MajorRoadSource.gpkg --output austria_burgenland_traffic.geojson \\
      [--report bgld_report.csv]
Needs: pip install openpyxl geopandas pyogrio shapely pyproj networkx scipy
"""
from __future__ import annotations
import argparse, csv, json, math, os, re, sys, warnings
from collections import defaultdict

warnings.filterwarnings('ignore')
import openpyxl
import pyogrio
from shapely.geometry import LineString, MultiLineString, shape
from shapely.ops import linemerge, substring, transform
import networkx as nx
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(__file__))
from osm_roads import RoadNetwork, LinearRoad
from build_czechia import consistent_anchors

EPSG = 31287
TO_DEG = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
SOURCE = 'Land Burgenland, Verkehrszählung – Dauerzählstellen (CC BY 4.0)'
END_TOL_M = 400
BORDER = re.compile(r'Landesgrenze|Staatsgrenze', re.I)


def norm_road(r):
    return re.sub(r'\s+', '', str(r or ''))


def read_list(path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    h = rows[0]
    latest, years = {}, defaultdict(list)
    for r in rows[1:]:
        if not r[0]:
            continue
        d = dict(zip(h, r))
        years[d['Abschnitt']].append(d['Zeit'])
        if d['Abschnitt'] not in latest or d['Zeit'] > latest[d['Abschnitt']]['Zeit']:
            latest[d['Abschnitt']] = d
    for k, d in latest.items():
        d['years'] = sorted(set(years[k]))
    return list(latest.values())


def read_gip(path):
    """Numbered B/L road lines in Burgenland: {road: [coords]} and all lines as connectors."""
    g = pyogrio.read_dataframe(path, layer='Link', columns=['short_name_hr', 'regional_code'])
    g = g[g['regional_code'].astype(str).str.startswith('AT1')].to_crs(EPSG)
    ways, conn = defaultdict(list), []
    for name, geom in zip(g['short_name_hr'], g.geometry):
        if geom is None or geom.is_empty:
            continue
        for ln in ([geom] if geom.geom_type == 'LineString' else list(geom.geoms)):
            cs = [(round(x, 2), round(y, 2)) for x, y, *_ in ln.coords]
            if len(cs) < 2:
                continue
            conn.append(cs)
            if isinstance(name, str) and name.strip():
                ways[norm_road(name)].append(cs)
    return ways, conn


def read_noise(path):
    """Burgenland pieces of the noise file: {(road, normalised section name): LineString}."""
    if not path:
        return {}
    g = pyogrio.read_dataframe(path, layer='MajorRoadSource')
    g = g[g['roadNationalCode'].astype(str).str.startswith('BGLD')].to_crs(EPSG)
    out = {}
    for name, geom in zip(g['roadName_localName'], g.geometry):
        m = re.match(r'LRegBgld-([BL]\s*\d+\w?)\s*/\s*(.+)', str(name))
        if m and geom is not None:
            out[(norm_road(m.group(1)), key(m.group(2)))] = linemerge(geom) if geom.geom_type != 'LineString' else geom
    return out


def key(name):
    return re.sub(r'[^a-z0-9]', '', str(name).lower())


def ends_of(name):
    parts = [p.strip() for p in re.split(r'\s+-\s+', str(name or '')) if p.strip()]
    return (parts[0], parts[-1]) if parts else ('', '')


def named_roads(text, own):
    out = []
    for m in re.finditer(r'\b([BL])\s?(\d{1,4}[a-z]?)\b', str(text)):
        r = m.group(1) + m.group(2)
        if r != own and r not in out:
            out.append(r)
    return out


def road_ends(net, road):
    G = net.ref_graph(road)
    return [n for n in G.nodes if G.degree(n) == 1]


def whole_road(net, road, ss):
    """Roads with no usable km anchors: if the GIP numbered road is one simple chain whose
    length matches the listed road length (within 5% or 50 m), use it as the km line. km 0
    is the chain end at the road named at the start of the first section. Returns a cut
    function (c0, c1) -> LineString, or None."""
    H = net.ref_graph(road)
    H = H.subgraph([n for n in H if H.degree(n) > 0])
    if H.number_of_nodes() == 0 or nx.number_connected_components(H) != 1:
        return None
    ends = [n for n in H if H.degree(n) == 1]
    if len(ends) != 2 or any(d > 2 for _, d in H.degree()):
        return None
    total = max(s['bis_km'] for s in ss) * 1000
    path = nx.shortest_path(H, ends[0], ends[1], weight='len')
    line = LineString(path)
    if abs(line.length - total) > max(0.05 * total, 50):
        return None
    first = ss[0]
    starts = set()
    for other in named_roads(ends_of(first['Abschn_Name'])[0], road):
        starts.update(net.junctions(road, other) or net.crossings(road, other))
    if not starts:
        return None
    d0 = min(math.dist(path[0], n) for n in starts)
    d1 = min(math.dist(path[-1], n) for n in starts)
    if min(d0, d1) > END_TOL_M or abs(d0 - d1) < 100:
        return None
    if d1 < d0:
        line = LineString(path[::-1])
    k = line.length / total
    return lambda c0, c1: substring(line, c0 * k, c1 * k)


def to_geojson(parts):
    def r(cs): return [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c) for c in cs)]
    m = linemerge(MultiLineString(parts)) if len(parts) > 1 else parts[0]
    lines = [m] if m.geom_type == 'LineString' else list(m.geoms)
    if len(lines) == 1:
        return {'type': 'LineString', 'coordinates': r(lines[0].coords)}
    return {'type': 'MultiLineString', 'coordinates': [r(l.coords) for l in lines]}


def feature(s, road, want, L, parts, tier, qa, method):
    yr = s['Zeit']
    net_cls = road[0]
    p = {'country': 'AT', 'region': 'Burgenland', 'section_id': s['Abschnitt'], 'road': road,
         'roadDisplay': f'{road[0]} {road[1:]}', 'network': net_cls, 'name': s['Abschn_Name'],
         'officialLengthKm': round(want / 1000, 3), 'geometryLengthKm': round(L / 1000, 3),
         'kmFrom': s['von_km'], 'kmTo': s['bis_km'],
         'average': int(s['KFZ']), 'heavyCount': int(s['LKW']) if s['LKW'] is not None else None,
         'heavyPct': round(100 * s['LKW'] / s['KFZ'], 1) if s['LKW'] is not None and s['KFZ'] else None,
         'semiTrailers': int(s['SLZ']) if s['SLZ'] is not None else None,
         'trafficYear': yr, 'countedYears': ', '.join(map(str, s['years'])),
         'countType': 'permanent counter' if s['Art'] == 'Dauerzaehlstelle' else 'short-term count scaled to a year',
         'station': s['Zaehlstelle_Nr'], 'stationName': s['Zaehlstelle_Name'], 'stationKm': s['KM'],
         'scaledWithCounter': s['zug_Dauer'] if s['Art'] != 'Dauerzaehlstelle' else None,
         'source': SOURCE, 'geometrySource': 'GIP (Graphenintegrations-Plattform)',
         'geometryMethod': method,
         'confidenceTier': tier, 'geometryQA': f'{qa}; length error {100 * (L - want) / want:+.1f}%',
         '__country': 'AT'}
    if yr < 2020:
        p['note'] = f'Last counted in {yr}.'
    return {'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', required=True)
    ap.add_argument('--gip', required=True)
    ap.add_argument('--noise')
    ap.add_argument('--output', required=True)
    ap.add_argument('--report')
    a = ap.parse_args()
    secs = read_list(a.list)
    ways, conn = read_gip(a.gip)
    net = RoadNetwork(ways, conn)
    noise = read_noise(a.noise)
    by_road = defaultdict(list)
    for s in secs:
        by_road[norm_road(s['Strasse'])].append(s)
    feats, report, used_noise = [], [], 0
    for road, ss in sorted(by_road.items()):
        ss.sort(key=lambda s: s['von_km'])
        # Re-cut sections: an older section whose km range is mostly covered by a section
        # counted later is superseded (e.g. L 332 km 0-4.7 from 2015 vs km 0-1.2 and 1.2-6.0 from 2023).
        keep = []
        for s in ss:
            newer = [o for o in ss if o is not s and o['Zeit'] > s['Zeit']
                     and min(o['bis_km'], s['bis_km']) - max(o['von_km'], s['von_km']) > 0.5 * (s['bis_km'] - s['von_km'])]
            if newer:
                report.append((s['Abschnitt'], road, f"superseded by section {newer[0]['Abschnitt']} counted in {newer[0]['Zeit']}", 'left out'))
            else:
                keep.append(s)
        ss = keep
        if road not in ways:
            for s in ss:
                report.append((s['Abschnitt'], road, f'no GIP road {road} in Burgenland', 'left out'))
            continue
        G, nodes, tree = net.graph(road)
        cand = defaultdict(set)                     # chainage (m) -> candidate nodes
        named = defaultdict(set)                    # only junctions/borders named in the list
        ends = None
        for s in ss:
            c0, c1 = s['von_km'] * 1000, s['bis_km'] * 1000
            t0, t1 = ends_of(s['Abschn_Name'])
            for c, t in ((c0, t0), (c1, t1)):
                for other in named_roads(t, road):
                    found = net.junctions(road, other) or net.crossings(road, other)
                    cand[c].update(found); named[c].update(found)
                if BORDER.search(t):
                    ends = road_ends(net, road) if ends is None else ends
                    cand[c].update(ends); named[c].update(ends)
            ln = noise.get((road, key(s['Abschn_Name'])))
            # The noise file only maps stretches above 3 million vehicles a year, so its line
            # may cover part of a section: use its ends only when its length matches the km.
            if ln is not None and abs(ln.length - (c1 - c0)) <= max(0.03 * (c1 - c0), 50):
                used_noise += 1
                pieces = [ln] if ln.geom_type == 'LineString' else list(ln.geoms)
                for p in [q for pc in pieces for q in (pc.coords[0], pc.coords[-1])]:
                    n, d = net.snap(road, p, 50)
                    if n is not None:
                        cand[c0].add(n); cand[c1].add(n)
        bounds = sorted((c, sorted(ns)) for c, ns in cand.items() if ns)
        kept = consistent_anchors(net, road, bounds)
        model = LinearRoad(net, road, kept, snap_m=5) if kept else None
        whole = whole_road(net, road, ss) if model is None else None
        for s in ss:
            c0, c1 = s['von_km'] * 1000, s['bis_km'] * 1000
            want = c1 - c0
            if s['KFZ'] is None:
                report.append((s['Abschnitt'], road, 'no count', 'left out')); continue
            if want <= 0:
                report.append((s['Abschnitt'], road, 'no length', 'left out')); continue
            if model is None and whole is not None:
                part = whole(c0, c1)
                L = part.length
                if part.geom_type != 'LineString' or L < 1:
                    report.append((s['Abschnitt'], road, 'whole-road fallback gave no line', 'left out')); continue
                feats.append(feature(s, road, want, L, [part], 'A', 'whole road',
                                     f'GIP road {road} is one chain matching the listed road length; km scaled along it'))
                continue
            if model is None:
                report.append((s['Abschnitt'], road, 'fewer than two section ends found that agree with the km', 'left out')); continue
            parts, cov, methods, off = model.cut(c0, c1)
            L = sum(p.length for p in parts)
            miss = None
            for c, pt in ((c0, parts[0].coords[0] if parts else None), (c1, parts[-1].coords[-1] if parts else None)):
                check = named.get(c) or cand.get(c)
                if pt is not None and check:
                    d = min(math.dist(pt, n) for n in check)
                    if d > END_TOL_M:
                        miss = f'section end {d:.0f} m from the junction or border named in the list'
            err = abs(L - want * cov) / (want * cov) if cov else 1
            short = want < 500
            if miss:
                report.append((s['Abschnitt'], road, miss, 'left out')); continue
            if cov >= 0.98 and (err <= 0.2 or (short and abs(L - want) <= 100)) and off <= 0.05:
                tier = 'A'
            elif cov >= 0.8 and (err <= 0.35 or (short and abs(L - want * cov) <= 150)) and off <= 0.2:
                tier = 'B'
            else:
                report.append((s['Abschnitt'], road, f'covered {cov:.0%}, length {L:.0f}/{want:.0f} m', 'left out')); continue
            feats.append(feature(s, road, want, L, parts, tier, f'coverage {cov:.0%}',
                                 f'Section km placed along GIP road {road} between junctions/borders named in the list'))
    # A section line that retraces another section of the same road (km ranges apart) means
    # the anchors doubled back, e.g. on a dual carriageway: drop both.
    drop = set()
    by_feat = defaultdict(list)
    for i, f in enumerate(feats):
        by_feat[f['properties']['road']].append(i)
    for road, idx in by_feat.items():
        geoms = {i: transform(TO_M, shape(feats[i]['geometry'])) for i in idx}
        for x in idx:
            for y in idx:
                if x < y and geoms[x].buffer(20).intersection(geoms[y]).length > 0.3 * min(geoms[x].length, geoms[y].length):
                    drop.update((x, y))
    for i in sorted(drop):
        p = feats[i]['properties']
        report.append((p['section_id'], p['road'], 'line retraces another section of the same road', 'left out'))
    feats = [f for i, f in enumerate(feats) if i not in drop]
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    km = sum(f['properties']['officialLengthKm'] for f in feats)
    print(f'sections {len(secs)}; placed {len(feats)} ({km:.0f} km); left out {len(report)}; noise-file lines used {used_noise}')
    print('tiers', {t: sum(1 for f in feats if f['properties']['confidenceTier'] == t) for t in 'AB'})
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['section', 'road', 'problem', 'outcome']); w.writerows(report)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Build austria_salzburg_traffic_2025.geojson from the Salzburg counting stations.

Inputs
  --table     "Verkehrsstärken 2025" (Land Salzburg, PDF) turned into text with
              `pdftotext -layout`: one page per station with vehicles per day by vehicle
              class and by kind of day (JDTV)
  --markers   KM_Tafeln_Shapefile.zip or its .shp (Land Salzburg, "KM-Tafeln Landesstraßen",
              data.gv.at): the kilometre plates of all B and L roads with coordinates
  --gip       gip_reference_ogd.gpkg (GIP.at, data.gv.at, CC BY 4.0). Its BIKE_INFO and
              MAX_SPEED layers carry the official road lines; no other field is used.
  --noise     MajorRoadSource.gpkg (EU noise mapping 2025, CC BY 4.0), used only as a second source of road lines

Traffic (copied, never estimated)
  average = Mo–So (all days)   workday = Mo–Fr (working days)   weekend = Sa+So (with public holidays)
  heavy   = "Lkw-ähnliche Fahrzeuge" of the same column (trucks over 3.5 t, buses, and cars
            with trailers), the same kind of definition as in Lower Austria

Position and geometry
  * A station is given as road + kilometre plate + metres ("2,4+100m"), so its place is the
    plate moved along the road by that distance.
  * The road line is the shortest path on the official GIP lines from plate to plate (plates
    stand every 200 m). A piece is used only if it is about as long as the distance between
    the plates. Where GIP has no line, the noise-mapping line of --noise is tried, and then a
    straight line between the two plates if the road there is straight (at least 97% as long
    as the road). In bends a smooth curve through the neighbouring plates is used when its
    length fits; otherwise the piece stays empty.
  * Stretches follow the other Austrian builds: a B-road counter owns the road to halfway to
    the next counter, at most --cap-km; an L-road counter --l-stretch-m each way.

Usage
  pdftotext -layout verkehrsstaerken2025.pdf verkehrsstaerken2025.txt
  python pipeline/build_salzburg.py --table verkehrsstaerken2025.txt --markers KM_Tafeln_Shapefile.zip \\
      --gip gip_reference_ogd.gpkg --noise MajorRoadSource.gpkg \\
      --exclude austria_upper_traffic.geojson --output austria_salzburg_traffic_2025.geojson [--report at_sbg_report.csv]
Needs: pip install geopandas pyogrio shapely pyproj networkx scipy
"""
from __future__ import annotations
import argparse, csv, json, math, os, re, sys, warnings, zipfile
from collections import Counter, defaultdict

warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import networkx as nx
import pyogrio
from scipy.spatial import cKDTree
from pyproj import Transformer
from shapely.geometry import LineString, shape
from shapely.ops import transform as shapely_transform, unary_union
from build_lower_austria import EPSG, to_geojson
from osm_roads import substring

TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
BBOX = (12.0, 46.9, 14.1, 48.1)
SOURCE = 'Land Salzburg, Verkehrsstärken 2025 (Straßenverkehrszählung)'
COLUMNS = ['average', 'workday', 'weekend']      # first columns of a row (Mo-So, Mo-Fr, Sa+So), without the share in %
COUNT_TYPE = {'AUT': 'Permanent counter (AUT)', 'SDR': 'Side radar (SDR)'}


# ---------------------------------------------------------------- table
def read_table(path):
    out, cur = {}, None
    for l in open(path, encoding='utf-8'):
        l = l.rstrip()
        m = re.match(r'\s+([BL]\d+[a-z]?)\.(\d+)\s+(\S+)\s+(AUT|SDR|HAND)\s+(\S.*)', l)
        if m and not re.search(r'\s\d+$', l):                # a line ending in a number is the index of stations
            cur = out.setdefault(f'{m[1]}.{m[2]}', dict(station=f'{m[1]}.{m[2]}', road=m[1], km=m[3], type=m[4], name=m[5].strip()))
            continue
        if re.match(r'\s+[AS]\s?\d+\.\d{4}\s', l):           # motorways and expressways are not shown
            cur = None
        for label, key in (('Gesamtverkehr', 'all'), ('Lkw-ähnliche Fahrzeuge', 'heavy')):
            m = re.match(rf'\s+{label}\s+(\d.*)', l)
            if cur is not None and m and key not in cur:
                nums = [v for v in m[1].split() if v.isdigit()]
                cur[key] = {c: int(v) for c, v in zip(COLUMNS, nums)}
    return list(out.values())


# ---------------------------------------------------------------- road axis
class Axis:
    """One road as a line from plate to plate: at(prefix, km, offset) and cut(from, to) in rolled metres."""

    def __init__(self, plates, nets):
        self.plates = plates                                  # [(rolled m, plate text, x, y)]
        self.pieces, self.gaps, self.methods = [], [], Counter()
        for i, ((m0, _, *a), (m1, _, *b)) in enumerate(zip(plates, plates[1:])):
            d, chord = m1 - m0, math.dist(a, b)
            if d < 1 or chord < 1:
                continue
            line = how = None
            for how, (tree, G, nodes) in nets.items():
                line = self._path(tree, G, nodes, a, b, d)
                if line:
                    break
            if not line and 0.97 * d - 2 <= chord <= 1.1 * d + 20 and d <= 1000:
                line, how = LineString([a, b]), 'straight'
            if not line and 0.8 * d <= chord <= 1.02 * d and d <= 500:
                before = plates[i - 1][2:] if i and m0 - plates[i - 1][0] <= 500 else a
                after = plates[i + 2][2:] if i + 2 < len(plates) and plates[i + 2][0] - m1 <= 500 else b
                line, how = self._curve(before, a, b, after), 'curve'
                if not 0.93 * d - 5 <= line.length <= 1.07 * d + 5:
                    line = None
            if line:
                self.pieces.append((m0, m1, line)); self.methods[how] += d / 1000
            else:
                self.gaps.append((m0, m1, 'no road line between the plates'))

    @classmethod
    def _path(cls, tree, G, nodes, a, b, d):
        (da, ia), (db, ib) = tree.query(a), tree.query(b)
        if max(da, db) > 40 or ia == ib:
            return None
        u, v = nodes[ia], nodes[ib]
        try:
            line = LineString(nx.bidirectional_dijkstra(cls._near(G, u, v, d), u, v, weight='len')[1])
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None
        return line if 0.95 * d - 10 <= line.length <= 1.05 * d + 10 else None

    @staticmethod
    def _curve(p0, p1, p2, p3):
        """Smooth curve from p1 to p2 that continues the direction of the plates before and after (Catmull-Rom)."""
        out = []
        for k in range(11):
            t = k / 10
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
        return LineString(out)

    @staticmethod
    def _near(G, a, b, dist):
        r = max(dist, math.dist(a, b)) * 0.75 + 100
        cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        return nx.subgraph_view(G, filter_node=lambda n: abs(n[0] - cx) < r and abs(n[1] - cy) < r)

    def cut(self, a, b):
        out = []
        for m0, m1, line in self.pieces:
            lo, hi = max(a, m0), min(b, m1)
            if hi > lo:
                k = line.length / (m1 - m0)
                out.append(substring(line, (lo - m0) * k, (hi - m0) * k))
        return out

    def reach(self, m, cap):
        """How far the drawn road runs from m without a gap over 450 m: (from, to), at most cap each way."""
        lo = hi = m
        for m0, m1, _ in self.pieces:
            if m0 <= hi + 450 and m1 > hi: hi = m1
        for m0, m1, _ in reversed(self.pieces):
            if m1 >= lo - 450 and m0 < lo: lo = m0
        return max(lo, m - cap), min(hi, m + cap)


def read_axes(markers, gip, noise, roads):
    if markers.endswith('.zip'):
        with zipfile.ZipFile(markers) as z:
            markers = f'zip://{markers}!' + next(n for n in z.namelist() if n.endswith('.shp'))
    k = pyogrio.read_dataframe(markers).to_crs(EPSG)
    k = k[k['STR_FACH_I'].isin(roads) & k['TYP'].isin(['KM', 'SA', 'SE'])]
    return k, {'GIP': network(g for layer in ('MAX_SPEED', 'BIKE_INFO')
                              for g in pyogrio.read_dataframe(gip, layer=layer, bbox=BBOX, columns=[]).to_crs(EPSG).geometry),
               'noise': network(noise_lines(noise))}


def noise_lines(path):
    g = pyogrio.read_dataframe(path, layer='MajorRoadSource').to_crs(EPSG)
    return g.geometry[g['roadNationalCode'].astype(str).str.startswith('SBG')]


def network(geoms):
    """(tree of nodes, graph, nodes) with a node at every line point; ends within 1 m are joined."""
    G = nx.Graph()
    for geom in geoms:
        for line in getattr(geom, 'geoms', [geom]):
            cs = [(round(c[0], 2), round(c[1], 2)) for c in line.coords]
            for p, q in zip(cs, cs[1:]):
                if p != q:
                    G.add_edge(p, q, len=math.dist(p, q))
    nodes = list(G.nodes)
    tree = cKDTree(nodes)
    for i, j in tree.query_pairs(1.0):
        if not G.has_edge(nodes[i], nodes[j]):
            G.add_edge(nodes[i], nodes[j], len=math.dist(nodes[i], nodes[j]))
    return tree, G, nodes


def plates_of(k, road):
    rows = k[k['STR_FACH_I'] == road]
    ps = [(1000 * float(str(r).replace(',', '.')), str(t), g.x, g.y) for r, t, g in zip(rows['ROLL_KM'], rows['BP_FACH_ID'], rows.geometry)]
    return sorted(ps)


def station_m(plates, km):
    """Rolled metres of "2,4+100m", or None. D/F/number prefixes name a second plate with the same kilometre."""
    m = re.fullmatch(r'([A-Z]*|\d/)(\d+)(?:[,.](\d+))?(?:([+-])([\d.]+)m?)?', km.replace(' ', ''))
    if not m:
        return None
    pre, whole, dec = m[1], m[2], m[3] or '0'
    off = float(m[5].replace('.', '') if m[5] and re.fullmatch(r'\d\.\d{3}', m[5]) else m[5] or 0) * (-1 if m[4] == '-' else 1)
    hit = [p for p in plates if p[1] == f'{pre}{whole},{dec}'] or [p for p in plates if not pre and re.fullmatch(rf'(?:\d/)?{whole},{dec}', p[1])]
    if hit:
        return hit[0][0] + off
    km = float(f'{whole}.{dec}')                              # plate missing: measure from the nearest one
    near = [(abs(float(p[1].replace(',', '.')) - km), float(p[1].replace(',', '.')), p[0]) for p in plates if re.fullmatch(r'\d+,\d+', p[1])]
    if near and min(near)[0] <= 0.6:
        _, there, rolled = min(near)
        return rolled + 1000 * (km - there) + off
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--table', required=True)
    ap.add_argument('--markers', required=True)
    ap.add_argument('--gip', required=True)
    ap.add_argument('--noise', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--report')
    ap.add_argument('--exclude', nargs='*', default=[], help='GeoJSON of neighbouring states; road parts they already draw are left out')
    ap.add_argument('--cap-km', type=float, default=15.0)
    ap.add_argument('--l-stretch-m', type=float, default=500.0)
    a = ap.parse_args()
    stations = read_table(a.table)
    report, by_road = [], defaultdict(list)
    for s in stations:
        if 'all' not in s:
            report.append((s['station'], s['name'], 'no traffic value in the table', 'left out'))
        else:
            by_road[s['road']].append(s)
    drawn = [shapely_transform(TO_M, shape(f['geometry'])) for path in a.exclude for f in json.load(open(path, encoding='utf-8'))['features']]
    drawn = unary_union(drawn).buffer(25) if drawn else None
    k, nets = read_axes(a.markers, a.gip, a.noise, set(by_road))
    feats, km_drawn, methods = [], defaultdict(float), Counter()
    for road, ss in sorted(by_road.items(), key=lambda x: (x[0][0], int(re.sub(r'\D', '', x[0])))):
        plates = plates_of(k, road)
        axis = Axis(plates, nets)
        for s in ss:
            s['m'] = station_m(plates, s['km'])
            if s['m'] is None:
                report.append((s['station'], s['name'], f"no kilometre plate for {s['km']}", 'left out'))
        ss = sorted((s for s in ss if s['m'] is not None), key=lambda s: s['m'])
        isb = road[0] == 'B'
        for i, s in enumerate(ss):
            cap = a.cap_km * 1000 if isb else a.l_stretch_m
            lo, hi = axis.reach(s['m'], cap)
            if i: lo = max(lo, (ss[i - 1]['m'] + s['m']) / 2)
            if i < len(ss) - 1: hi = min(hi, (ss[i + 1]['m'] + s['m']) / 2)
            parts = axis.cut(lo, hi)
            if drawn is not None:
                parts = [q for p in parts for r in [p.difference(drawn)] for q in getattr(r, 'geoms', [r]) if q.length > 1]
            L = sum(p.length for p in parts)
            if L < 100:
                report.append((s['station'], s['name'], 'no official road line at the station', 'left out')); continue
            v, h = s['all'], s.get('heavy') or {}
            disp = f'{road[0]} {road[1:]}'
            p = {'country': 'AT', 'region': 'Salzburg', 'road': road, 'roadDisplay': disp, 'network': road[0],
                 'station': s['station'], 'stationName': s['name'], 'stationKm': s['km'], 'countType': COUNT_TYPE.get(s['type'], s['type']),
                 'trafficYear': 2025, 'average': v['average'], 'heavyCount': h.get('average'),
                 'workday': v.get('workday'), 'workday_heavy': h.get('workday'),
                 'weekend': v.get('weekend'), 'weekend_heavy': h.get('weekend'),
                 'source': SOURCE, 'geometrySource': 'GIP.at road lines (CC BY 4.0) and Land Salzburg kilometre plates (data.gv.at)',
                 'geometryMethod': (f'Counter value drawn along {disp} to halfway to the next counter, at most {a.cap_km:g} km' if isb else
                                    f'Counter value drawn {a.l_stretch_m:g} m each way along {disp}'),
                 'stretchKm': round(L / 1000, 2), 'confidence': 'medium' if isb else 'high', '__country': 'AT'}
            feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
            km_drawn[road[0]] += L / 1000
        methods.update(axis.methods)
        report += [(road, f'{g[0] / 1000:.1f}-{g[1] / 1000:.1f} km', g[2], 'gap in the road line') for g in axis.gaps]
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'stations in the table {len(stations)}, drawn {len(feats)}: ' + ', '.join(f'{t} roads {sum(f["properties"]["network"] == t for f in feats)} stations, {km_drawn[t]:.0f} km' for t in 'BL'))
    print('km between plates by line source:', {k: round(v) for k, v in methods.items()})
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['station', 'name', 'problem', 'outcome']); w.writerows(report)


if __name__ == '__main__':
    main()

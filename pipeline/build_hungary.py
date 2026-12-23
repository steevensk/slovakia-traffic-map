#!/usr/bin/env python3
"""Build hungary_traffic_<year>.geojson (2024 and 2025 editions tested) from the Magyar Közút table and road geometry.

Inputs
  --table     CSV from parse_hungary_pdf.py (Magyar Közút yearly cross-section table)
  --geometry  hungary_teralite_full_geometry.geojson: Magyar Közút road lines decoded
              from the TeraLite app data, one line per road part with start/end chainage
  --osm       optional Hungary OpenStreetMap extract (.osm.pbf), used only to repair
              sections whose decoded line is scrambled (see below)

Processing (reproduces production V29.1, plus the line repair)
  * keep national roads except motorways (autópálya) and expressways (autóút);
  * rows of one counting station that run on across a county border are joined
    into one section (county shown as "A vármegye / B vármegye");
  * rows whose start chainage is not before the end are dropped;
  * each section's line is cut from the decoded road lines by chainage
    (all carriageways of the road, proportional along each line);
  * truck_share_pct = trucks / motor vehicles; values are copied, never estimated.

Line repair
  For some roads the decoded lines are scrambled: the points are out of order,
  so a 3 km section can be drawn with hundreds of km of zig-zag. A section is
  treated as scrambled when its drawn length is more than 3x its chainage
  length + 300 m. With --osm, the section is redrawn along the OpenStreetMap
  ways tagged with the same road number (ref), between two anchors with known
  chainage: points on correctly decoded lines, junction points (OKA codes from
  the table located on other roads), or the road's end. The repaired line is
  accepted only if its length is 85-120% of the chainage length. Sections
  that cannot be repaired are reported and, with --drop-unrepaired, left out.

Usage
  python pipeline/parse_hungary_pdf.py --input <PDF> --output hu_table.csv
  python pipeline/build_hungary.py --table hu_table.csv --geometry hungary_teralite_full_geometry.geojson \
      --osm hungary-latest.osm.pbf --output hungary_traffic_2025.geojson --year 2025 [--compare <previous file>] [--report repair.csv]
Needs: pip install shapely pyproj networkx osmium
"""
import argparse, csv, json, math, statistics, sys
from collections import Counter

from shapely.geometry import shape, mapping, LineString, MultiLineString, Point
from shapely.ops import substring, transform
from pyproj import Transformer

TO_M = Transformer.from_crs(4326, 23700, always_xy=True).transform     # EOV metres
TO_DEG = Transformer.from_crs(23700, 4326, always_xy=True).transform
EXCLUDED = {'autópálya', 'autóút'}
INT = ['mof', 'capacity', 'capacity_util_pct', 'aadt_total', 'aadt_total_pcu', 'aadt_motor', 'aadt_motor_pcu',
       'aadt_heavy_motor', 'aadt_heavy_motor_pcu', 'anet', 'aadt_trucks', 'cars_light', 'bus_single',
       'bus_articulated', 'truck_solo', 'truck_trailer', 'truck_artic_special', 'motorcycle', 'bicycle']


# ---------------------------------------------------------------- table
def load_sections(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    out = []
    for r in rows:
        if r['category'] in EXCLUDED or r['start_chainage_m'] == '' or r['end_chainage_m'] == '':
            continue
        r = dict(r)
        r['start_chainage_m'], r['end_chainage_m'] = int(r['start_chainage_m']), int(r['end_chainage_m'])
        prev = out[-1] if out else None
        if prev and prev['road'] == r['road'] and prev['station'] == r['station'] \
                and prev['end_chainage_m'] == r['start_chainage_m']:
            prev['end_chainage_m'] = r['end_chainage_m']
            if r['county'] not in prev['_counties']:
                prev['_counties'].append(r['county'])
            prev['oka_end'] = r['oka_end']
            continue
        r['_counties'] = [r['county']]
        out.append(r)
    return rows, [r for r in out if r['start_chainage_m'] < r['end_chainage_m']]


def properties(r, coverage, year):
    p = {'road': r['road'], 'category': r['category'], 'county': r['county'],
         'station_chainage_m': int(r['station_chainage_m']) if r['station_chainage_m'] else None,
         'start_chainage_m': r['start_chainage_m'], 'end_chainage_m': r['end_chainage_m'],
         'profile': r['profile'], 'data_source': r['data_source'], 'last_count_year': r['last_count_year'],
         'accuracy_pct': float(r['accuracy_pct']) if r['accuracy_pct'] else None, 'station': r['station']}
    p.update({k: int(r[k]) for k in INT})
    p['truck_share_pct'] = round(100 * p['aadt_trucks'] / p['aadt_motor'], 1) if p['aadt_motor'] else 0.0
    p['source_year'] = year
    p['geometry_coverage_pct'] = coverage
    p['road_display'] = r['road']
    p['category_display'] = r['category']
    p['county_display'] = ' / '.join(r['_counties'])
    return p


# ---------------------------------------------------------------- decoded geometry
def load_geometry(path):
    segs = {}
    for f in json.load(open(path, encoding='utf-8'))['features']:
        p = f['properties']
        s, e = p['start_chainage_m'], p['end_chainage_m']
        if e <= s:
            continue
        line = transform(TO_M, shape(f['geometry']))
        good = 0.8 * (e - s) <= line.length <= 1.3 * (e - s)
        segs.setdefault(p['road'], []).append((s, e, line, good))
    return segs


def cut(segs, road, a, b):
    parts, covered = [], []
    for s, e, line, _ in segs.get(road, []):
        lo, hi = max(a, s), min(b, e)
        if hi <= lo:
            continue
        L = line.length
        piece = substring(line, (lo - s) / (e - s) * L, (hi - s) / (e - s) * L)
        if piece.geom_type == 'LineString' and piece.length > 0:
            parts.append(piece); covered.append((lo, hi))
    covered.sort(); tot, cur = 0, None
    for lo, hi in covered:                       # length of the union of covered chainage
        if cur is None or lo > cur[1]:
            if cur: tot += cur[1] - cur[0]
            cur = [lo, hi]
        else:
            cur[1] = max(cur[1], hi)
    if cur: tot += cur[1] - cur[0]
    return parts, round(100 * tot / (b - a), 1)


def scrambled(parts, a, b):
    official = b - a
    if official <= 500:                          # too short for a reliable ratio
        return sum(p.length for p in parts) > 3 * official + 300
    longest = max(p.length for p in parts)       # one line, so that dual carriageways are not flagged
    ground = MultiLineString(parts).buffer(15, cap_style='flat').area / 30
    return longest > 1.25 * official or ground < 0.6 * official      # same rule as tools/check_geometry.py


# ---------------------------------------------------------------- OSM repair
class Repairer:
    def __init__(self, osm_path, segs, rows):
        import networkx as nx, osmium
        self.nx, self.segs, self.rows = nx, segs, rows
        ways = {}

        class H(osmium.SimpleHandler):
            def way(s, w):
                hw, ref = w.tags.get('highway'), w.tags.get('ref')
                if not hw or not ref or hw in ('motorway', 'motorway_link', 'footway', 'cycleway', 'path', 'track', 'service'):
                    return
                try:
                    cs = [TO_M(n.lon, n.lat) for n in w.nodes]
                except osmium.InvalidLocationError:
                    return
                for r in ref.replace(',', ';').split(';'):
                    ways.setdefault(r.strip(), []).append(cs)
        H().apply_file(osm_path, locations=True)
        self.ways, self.graphs, self.extra = ways, {}, {}
        # junction points: OKA codes located on correctly decoded lines
        pts = {}
        for r in rows:
            for code, c in ((r['oka_start'], r['start_chainage_m']), (r['oka_end'], r['end_chainage_m'])):
                if code and c != '':
                    pt = self.point_at(r['road'], int(c))
                    if pt: pts.setdefault(code, []).append(pt)
        self.junction = {}
        for code, ps in pts.items():
            mx, my = statistics.median(p.x for p in ps), statistics.median(p.y for p in ps)
            if all(math.dist((p.x, p.y), (mx, my)) < 250 for p in ps):
                self.junction[code] = Point(mx, my)

    def point_at(self, road, c):
        for s, e, line, good in self.segs.get(road, []):
            if good and s <= c <= e:
                return line.interpolate((c - s) / (e - s), normalized=True)

    def anchors(self, road):
        out = list(self.extra.get(road, []))
        for s, e, line, good in self.segs.get(road, []):
            if good:
                n = max(1, int((e - s) / 500))
                out += [(s + (e - s) * i / n, line.interpolate(i / n, normalized=True)) for i in range(n + 1)]
        for r in self.rows:
            if r['road'] == road:
                for code, c in ((r['oka_start'], r['start_chainage_m']), (r['oka_end'], r['end_chainage_m'])):
                    if code in self.junction and c != '':
                        out.append((int(c), self.junction[code]))
        return sorted(out, key=lambda x: x[0])

    def graph(self, road):
        if road not in self.graphs:
            G = self.nx.Graph()
            for cs in self.ways.get(road, []):
                for p, q in zip(cs, cs[1:]):
                    G.add_edge(p, q, weight=math.dist(p, q))
            self.graphs[road] = G
        return self.graphs[road]

    @staticmethod
    def nearest(G, pt, maxd=300):
        n = min(G.nodes, key=lambda n: (n[0] - pt.x) ** 2 + (n[1] - pt.y) ** 2)
        return n if math.dist(n, (pt.x, pt.y)) <= maxd else None

    def far(self, G, n):
        d = self.nx.single_source_dijkstra_path_length(G, n, weight='weight')
        return max(d, key=d.get)

    def repair(self, road, a, b, rmin, rmax):
        G = self.graph(road)
        if not G.number_of_nodes():
            return None, 'no OpenStreetMap ways with this road number'
        anc = self.anchors(road)
        na = nb = None
        for ca, pa in reversed([x for x in anc if x[0] <= a + 1][-6:]):
            na = self.nearest(G, pa)
            if na: break
        for cb, pb in [x for x in anc if x[0] >= b - 1][:6]:
            nb = self.nearest(G, pb)
            if nb: break
        if na is None and nb is None:
            if a <= rmin + 50 and b >= rmax - 50:      # one section is the whole road: direction does not matter
                na = self.far(G, next(iter(G.nodes))); nb = self.far(G, na); ca, cb = a, b
            else:
                return None, 'no point of known chainage on this road'
        elif na is None:
            if b - rmin > 30000: return None, 'road start too far from a known point'
            na, ca = self.far(G, nb), rmin
        elif nb is None:
            if rmax - a > 30000: return None, 'road end too far from a known point'
            nb, cb = self.far(G, na), rmax
        if cb <= ca:
            return None, 'known points out of order'
        try:
            path = self.nx.shortest_path(G, na, nb, weight='weight')
        except self.nx.NetworkXNoPath:
            return None, 'OpenStreetMap road not connected'
        line = LineString(path); P = line.length
        if not (0.85 * (cb - ca) <= P <= 1.2 * (cb - ca) + 150):
            return None, f'OpenStreetMap path {P:.0f} m for {cb - ca:.0f} m of chainage'
        return substring(line, (a - ca) / (cb - ca) * P, (b - ca) / (cb - ca) * P), 'repaired'


# ---------------------------------------------------------------- output
def to_geojson_geom(parts):
    def r(cs): return [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c) for c in cs)]
    if len(parts) == 1:
        return {'type': 'LineString', 'coordinates': r(parts[0].coords)}
    return {'type': 'MultiLineString', 'coordinates': [r(p.coords) for p in parts]}


def compare(built, ref_path):
    ref = json.load(open(ref_path, encoding='utf-8'))['features']
    key = lambda p: (p['road'], p['start_chainage_m'], p['end_chainage_m'])
    bk = {key(f['properties']): f for f in built}
    rk = {key(f['properties']): f for f in ref}
    common = set(bk) & set(rk)
    diff = Counter()
    for k in common:
        for name, v in rk[k]['properties'].items():
            if name == 'geometry_coverage_pct':
                continue
            if bk[k]['properties'].get(name) != v:
                diff[name] += 1
    d = []
    for k in common:
        if bk[k]['properties'].get('_repaired'):
            continue
        a = transform(TO_M, shape(bk[k]['geometry'])); b = transform(TO_M, shape(rk[k]['geometry']))
        d.append(a.hausdorff_distance(b))
    d.sort()
    print(f'reference {len(rk)} sections, built {len(bk)}; missing {len(set(rk) - set(bk))}, extra {len(set(bk) - set(rk))}')
    print(f'property differences: {dict(diff) or 0} (geometry_coverage_pct not compared)')
    if d:
        print(f'geometry difference (not repaired): median {d[len(d)//2]:.1f} m, 95% {d[int(.95*len(d))]:.1f} m')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--table', required=True)
    ap.add_argument('--geometry', required=True)
    ap.add_argument('--osm')
    ap.add_argument('--output', required=True)
    ap.add_argument('--compare')
    ap.add_argument('--report')
    ap.add_argument('--drop-unrepaired', action='store_true')
    ap.add_argument('--year', type=int, default=2024, help='data year of the table (source_year)')
    a = ap.parse_args()
    rows, sections = load_sections(a.table)
    segs = load_geometry(a.geometry)
    rep = Repairer(a.osm, segs, rows) if a.osm else None
    ranges = {}
    for r in rows:
        if r['start_chainage_m'] != '':
            lo, hi = ranges.get(r['road'], (10**9, -1))
            ranges[r['road']] = (min(lo, int(r['start_chainage_m'])), max(hi, int(r['end_chainage_m'])))
    feats, pending, report = [], [], []
    for r in sections:
        a_, b_ = r['start_chainage_m'], r['end_chainage_m']
        parts, cov = cut(segs, r['road'], a_, b_)
        if not parts:
            report.append((r['road'], a_, b_, 'no road line for this section', 'left out')); continue
        f = {'type': 'Feature', 'properties': properties(r, cov, a.year), 'geometry': None, '_parts': parts}
        feats.append(f)
        if scrambled(parts, a_, b_):
            pending.append(f)
    # repair scrambled lines; repaired ends become anchors for neighbours, so repeat while it helps
    left = pending
    while rep and left:
        nxt = []
        for f in left:
            p = f['properties']
            g, why = rep.repair(p['road'], p['start_chainage_m'], p['end_chainage_m'], *ranges[p['road']])
            if g is None:
                f['_why'] = why; nxt.append(f); continue
            f['_parts'] = [g]; f['properties']['_repaired'] = True
            rep.extra.setdefault(p['road'], []).extend([(p['start_chainage_m'], Point(g.coords[0])), (p['end_chainage_m'], Point(g.coords[-1]))])
        if len(nxt) == len(left):
            break
        left = nxt
    out = []
    for f in feats:
        p = f['properties']
        if f in pending:
            report.append((p['road'], p['start_chainage_m'], p['end_chainage_m'],
                           'scrambled line', 'repaired from OpenStreetMap' if p.get('_repaired') else
                           ('left out: ' if a.drop_unrepaired else 'kept as is: ') + f.get('_why', 'no OpenStreetMap file given')))
            if not p.get('_repaired') and a.drop_unrepaired:
                continue
        f['geometry'] = to_geojson_geom(f.pop('_parts'))
        f.pop('_why', None)
        out.append(f)
    fc = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {k: v for k, v in f['properties'].items() if not k.startswith('_')},
         'geometry': f['geometry']} for f in out]}
    json.dump(fc, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    n_rep = sum(1 for f in out if f['properties'].get('_repaired'))
    print(f'wrote {len(out)} sections to {a.output}; scrambled lines found {len(pending)}, repaired {n_rep}')
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['road', 'start_chainage_m', 'end_chainage_m', 'problem', 'outcome']); w.writerows(report)
    if a.compare:
        compare(out, a.compare)


if __name__ == '__main__':
    main()

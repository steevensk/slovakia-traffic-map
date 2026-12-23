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
  scrambled when it fails the rule of tools/check_geometry.py. With --osm, the
  section is redrawn along the OpenStreetMap ways with the same road number,
  between points of known chainage. Those points come from
    1. correctly decoded lines outside the scrambled sections, and the first and
       last point of scrambled lines (these two are in the right place: 57 of 66
       starts matched, the others were roads whose direction was not known),
    2. junctions: the table gives both roads of a junction the same OKA code,
       so the place where the two roads meet in OpenStreetMap has a known chainage,
    3. the two ends of the road, when the OpenStreetMap road is as long as the
       official road (within 5%) and the direction is clear.
  Points that disagree with the distances along the road are ignored (see
  chain()). A redrawn line is accepted only if its length is 82-122% of the
  official length. Sections that cannot be redrawn are reported and, with
  --drop-unrepaired, left out. Sections cut from a line whose total length is
  more than 10% off the official one are redrawn too when that is possible, and
  otherwise keep their line. --self-test N redraws about N sections of roads
  whose decoded lines are correct, using only the line ends and junctions, and
  reports the distance between the two.

Usage
  python pipeline/parse_hungary_pdf.py --input <PDF> --output hu_table.csv
  python pipeline/build_hungary.py --table hu_table.csv --geometry hungary_teralite_full_geometry.geojson \
      --osm hungary-latest.osm.pbf --output hungary_traffic_2025.geojson --year 2025 [--compare <previous file>] [--report repair.csv]
Needs: pip install shapely pyproj networkx osmium
"""
import argparse, csv, json, math, random, statistics, sys
from collections import Counter, defaultdict

from shapely.geometry import shape, mapping, LineString, MultiLineString, Point
from shapely.ops import transform
from pyproj import Transformer

from osm_roads import LinearRoad, RoadNetwork, load_ref_ways, substring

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
        good = 0.9 * (e - s) - 30 <= line.length <= 1.1 * (e - s) + 30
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
    if max(p.length for p in parts) > 1.25 * official:      # one line, so that dual carriageways are not flagged
        return True
    return MultiLineString(parts).buffer(15, cap_style='flat').area / 30 < 0.6 * official    # same rule as tools/check_geometry.py


# ---------------------------------------------------------------- OSM repair
def chainages(rows):
    """(junction code, chainage) of every section end in rows."""
    for r in rows:
        for code, c in ((r['oka_start'], r['start_chainage_m']), (r['oka_end'], r['end_chainage_m'])):
            if code and c != '':
                yield code, int(c)


class Repairer:
    SNAP_M = 150

    def __init__(self, osm_path, segs, rows, sections):
        connectors = []
        ways = load_ref_ways([osm_path], 23700, connectors=connectors)
        self.net, self.segs = RoadNetwork(ways, connectors), segs
        self.rows, self.sections, self.codes = defaultdict(list), defaultdict(list), defaultdict(set)
        for r in rows:
            self.rows[r['road']].append(r)
        for r in sections:
            self.sections[r['road']].append((r['start_chainage_m'], r['end_chainage_m']))
        pts = defaultdict(list)
        for road, rs in self.rows.items():
            for code, c in chainages(rs):
                self.codes[code].add(road)
                pt = self.point_at(road, c)
                if pt:
                    pts[code].append((pt.x, pt.y))
        self.junction = {}          # OKA codes located on correctly decoded lines
        for code, ps in pts.items():
            m = statistics.median(p[0] for p in ps), statistics.median(p[1] for p in ps)
            if all(math.dist(p, m) < 250 for p in ps):
                self.junction[code] = m

    def point_at(self, road, c):
        for s, e, line, good in self.segs.get(road, []):
            if good and s <= c <= e:
                return line.interpolate((c - s) / (e - s), normalized=True)

    def range(self, road):
        cs = [int(r[k]) for r in self.rows[road] for k in ('start_chainage_m', 'end_chainage_m') if r[k] != '']
        return min(cs), max(cs)

    def line_points(self, road):
        out = []
        for s, e, line, good in self.segs.get(road, []):
            if good:
                n = max(1, int((e - s) / 500))
                for i in range(n + 1):
                    p = line.interpolate(i / n, normalized=True)
                    out.append((s + (e - s) * i / n, (p.x, p.y)))
        return out

    def line_ends(self, road, blind=False):
        return [(c, line.coords[i][:2]) for s, e, line, good in self.segs.get(road, []) if blind or not good
                for c, i in ((s, 0), (e, -1))]

    def junction_points(self, road, blind=False):
        out = self.line_ends(road, blind)
        for code, c in chainages(self.rows[road]):
            if code in self.junction and not blind:
                out.append((c, self.junction[code]))
            for other in self.codes[code] - {road}:
                pts = self.net.junctions(road, other) or self.net.crossings(road, other)
                if pts and all(math.dist(p, pts[0]) < 200 for p in pts):       # the two roads meet in one place only
                    out.append((c, pts[0]))
        return out

    def chain(self, road, anchors, jumps=False):
        """The run of points whose spacing along the OSM road agrees best with their chainage:
        each point adds up to 1, less when the distance to the one before it is off. With jumps,
        the run may skip over places where the road splits and rejoins and the distances from
        its end change suddenly."""
        snapped = {(c, self.net.snap(road, p, self.SNAP_M)[0]) for c, p in anchors}
        snapped = sorted(x for x in snapped if x[1] is not None)
        if len(snapped) < 2:
            return snapped
        d = self.net.along(road, snapped[0][1])
        d = self.net.along(road, max(d, key=d.get))
        best, top = [], 0
        for sign in (1, -1):
            pts = [(c, n, sign * d[n]) for c, n in snapped if n in d]
            score, prev = [1.0] * len(pts), [-1] * len(pts)
            for j in range(len(pts)):
                for i in range(max(0, j - 120), j):
                    dc, ds = pts[j][0] - pts[i][0], pts[j][2] - pts[i][2]
                    if dc >= 1 and 0.82 * dc - 60 <= ds <= 1.22 * dc + 60:
                        gain = score[i] + max(0.05, 1 - 6 * max(0, abs(ds - dc) - 30) / max(dc, 300))
                    elif jumps and dc > 200 and 0.4 * dc <= math.dist(pts[i][1], pts[j][1]) <= dc + 60:
                        gain = score[i] - 2
                    else:
                        continue
                    if gain > score[j]:
                        score[j], prev[j] = gain, i
            j, run = max(range(len(pts)), key=score.__getitem__, default=-1), []
            while j >= 0:
                run.append(pts[j][:2]); j = prev[j]
            if len(run) and max(score) > top:
                best, top = run[::-1], max(score)
        return best

    def ends(self, road, known):
        """[(first chainage, node), (last chainage, node)] when the OSM road is as long as the official one."""
        G, nodes, _ = self.net.graph(road)
        if not nodes:
            return None
        far = lambda n: max((d[m], m) for m in nodes if m in d) if (d := self.net.along(road, n)) else None
        u = far(nodes[0])[1]
        length, v = far(u)
        lo, hi = self.range(road)
        if abs(length - (hi - lo)) <= 0.05 * (hi - lo) + 100 and known:
            miss = []
            for end in (u, v):
                d = self.net.along(road, end)
                miss.append(statistics.median_high(abs(d.get(n, 9e9) - (c - lo)) for c, n in known))
            tol = 0.05 * (hi - lo) + 200
            if min(miss) < tol and max(miss) > 3 * tol:
                return [(lo, u), (hi, v)] if miss[0] < miss[1] else [(lo, v), (hi, u)]
        if len(set(self.sections[road])) == 1 and 0.9 * (hi - lo) <= length <= 1.1 * (hi - lo) + 100:
            return [(lo, u), (hi, v)]       # one section is the whole road: direction does not matter
        return None

    def with_road_ends(self, road, known):
        """Add the first or last point of the OSM road when it lies about where the official road starts or ends."""
        if len(known) < 2:
            return known            # direction unknown
        lo, hi = self.range(road)
        out = list(known)
        for (c, n), other, end_c in ((known[0], known[-1][1], lo), (known[-1], known[0][1], hi)):
            rest = abs(end_c - c)
            d, back = self.net.along(road, n), self.net.along(road, other)
            beyond = [m for m in self.net.graph(road)[1] if m in d and m in back and back[m] >= back[n] + 0.95 * d[m]]
            if beyond and rest > 1:
                m = max(beyond, key=d.get)
                if 0.82 * rest - 60 <= d[m] <= 1.22 * rest + 60:
                    out.append((end_c, m))
        return sorted(out, key=lambda x: x[0])

    def meets(self, road, a, b, parts, blind):
        """False when the new line ends over 500 m from where correctly decoded neighbours start.
        Only lines up to 20 km are asked, because longer ones can drift in the middle."""
        if blind:
            return True
        def off(c, end):
            pts = [line.interpolate((c - s) / (e - s), normalized=True) for s, e, line, good in self.segs.get(road, [])
                   if good and s <= c <= e <= s + 20000]
            return min((math.dist((p.x, p.y), end) for p in pts), default=0) > 500
        first, last = parts[0].coords[0], parts[-1].coords[-1]
        if len(set(self.sections[road])) == 1 and not (off(a, last) or off(b, first)):
            return True             # one section is the whole road: direction does not matter
        return not (off(a, first) or off(b, last))

    def repair(self, road, wanted, blind=False):
        """{(a, b): [lines]} for the scrambled sections `wanted` of one road.
        blind: do not use any decoded line of this road (for the self-test)."""
        lo, hi = self.range(road)
        lines, junctions = [] if blind else self.line_points(road), self.junction_points(road, blind)
        clean = [(c, p) for c, p in lines if not any(a < c < b for a, b in wanted)]
        done = {}

        def draw(anchors):
            directed = len(anchors) > 1         # with one point only, the way to extend the road would be a guess
            lr = LinearRoad(self.net, road, anchors, snap_m=self.SNAP_M,
                            start_m=lo if directed else None, end_m=hi if directed else None)
            for a, b in wanted:
                if (a, b) in done:
                    continue
                parts, covered, _, _ = lr.cut(a, b)
                L = sum(p.length for p in parts)
                if covered > 0.95 and 0.82 * (b - a) - 60 <= L <= 1.22 * (b - a) + 100 \
                        and not scrambled(parts, a, b) and self.meets(road, a, b, parts, blind):
                    done[a, b] = parts
            return len(done) == len(wanted)

        for points in (clean + junctions, lines + junctions):
            for jumps in (False, True):
                known = self.chain(road, points, jumps)
                if draw(self.with_road_ends(road, known)):
                    return done
        ends = self.ends(road, known)
        if ends and (draw(self.chain(road, ends + known)) or draw(ends)):
            return done
        for a, b in wanted:                     # last try: only the points around the section
            if (a, b) not in done:
                draw(self.chain(road, [(c, p) for c, p in lines + junctions if a - 4000 <= c <= b + 4000]))
        return done


def self_test(rep, n, skip):
    """Redraw whole roads whose decoded line is correct, using only junctions and road ends, and compare."""
    roads = [r for r in sorted(rep.sections) if r not in skip and r in rep.segs]
    dist, failed = [], 0
    for road in random.Random(1).sample(roads, len(roads)):
        ss = [s for s in rep.sections[road] if s[1] - s[0] > 500]
        got = rep.repair(road, ss, blind=True)
        for s in ss:
            if s not in got:
                failed += 1; continue
            old = MultiLineString(cut(rep.segs, road, *s)[0])
            dist.append(max(old.distance(p.interpolate(t / 10, normalized=True)) for p in got[s] for t in range(11)))
        if len(dist) + failed >= n:
            break
    dist.sort()
    print(f'self-test: {len(dist)} redrawn, {failed} not possible; largest distance to the known line: '
          f'median {dist[len(dist) // 2]:.0f} m, 90% {dist[int(.9 * len(dist))]:.0f} m, 95% {dist[int(.95 * len(dist))]:.0f} m, '
          f'over 300 m: {sum(d > 300 for d in dist)}')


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
    ap.add_argument('--self-test', type=int, default=0, metavar='N')
    ap.add_argument('--year', type=int, default=2024, help='data year of the table (source_year)')
    a = ap.parse_args()
    rows, sections = load_sections(a.table)
    segs = load_geometry(a.geometry)
    rep = Repairer(a.osm, segs, rows, sections) if a.osm else None
    feats, pending, report = [], [], []
    for r in sections:
        a_, b_ = r['start_chainage_m'], r['end_chainage_m']
        parts, cov = cut(segs, r['road'], a_, b_)
        if not parts:
            report.append((r['road'], a_, b_, 'no road line for this section', 'left out')); continue
        f = {'type': 'Feature', 'properties': properties(r, cov, a.year), 'geometry': None, '_parts': parts}
        feats.append(f)
        f['_scrambled'] = scrambled(parts, a_, b_)
        if f['_scrambled'] or any(not good and s < b_ and e > a_ for s, e, _, good in segs[r['road']]):
            pending.append(f)
    by_road = defaultdict(list)
    for f in pending:
        by_road[f['properties']['road']].append(f)
    for road, fs in by_road.items() if rep else ():
        key = lambda f: (f['properties']['start_chainage_m'], f['properties']['end_chainage_m'])
        done = rep.repair(road, [key(f) for f in fs])
        for f in fs:
            if key(f) in done:
                f['_parts'], f['properties']['_repaired'] = done[key(f)], True
            else:
                f['_why'] = 'too few points of known chainage' if rep.net.ways.get(road) else 'no OpenStreetMap ways with this road number'
    # neighbours must meet: where they are over 500 m apart, the redrawn one is not trusted
    ends_at = {}
    for f in feats:
        p = f['properties']
        ends_at.setdefault((p['road'], p['start_chainage_m']), f)
    apart = []
    for f in feats:
        nxt = ends_at.get((f['properties']['road'], f['properties']['end_chainage_m']))
        if nxt and MultiLineString(f['_parts']).distance(MultiLineString(nxt['_parts'])) > 500:
            apart += [x for x in (f, nxt) if x['properties'].get('_repaired')]
    for f in apart:
        p = f['properties']
        p.pop('_repaired', None)
        f['_parts'] = cut(segs, p['road'], p['start_chainage_m'], p['end_chainage_m'])[0]
        f['_why'] = 'the redrawn line does not meet the next section'
    if rep and a.self_test:
        self_test(rep, a.self_test, set(by_road))
    out = []
    for f in feats:
        p = f['properties']
        if p.get('_repaired') or f['_scrambled']:
            left_out = a.drop_unrepaired and not p.get('_repaired')
            report.append((p['road'], p['start_chainage_m'], p['end_chainage_m'],
                           'scrambled line' if f['_scrambled'] else 'line length more than 10% off',
                           'repaired from OpenStreetMap' if p.get('_repaired') else
                           ('left out: ' if left_out else 'kept as is: ') + f.get('_why', 'no OpenStreetMap file given')))
            if left_out:
                continue
        f['geometry'] = to_geojson_geom(f.pop('_parts'))
        f.pop('_why', None)
        out.append(f)
    fc = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {k: v for k, v in f['properties'].items() if not k.startswith('_')},
         'geometry': f['geometry']} for f in out]}
    json.dump(fc, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    n_rep = sum(1 for f in out if f['properties'].get('_repaired'))
    n_bad = sum(f['_scrambled'] for f in feats)
    print(f'wrote {len(out)} sections to {a.output}; scrambled lines found {n_bad}, sections redrawn {n_rep}')
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['road', 'start_chainage_m', 'end_chainage_m', 'problem', 'outcome']); w.writerows(report)
    if a.compare:
        compare(out, a.compare)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Build prague_traffic_2025.geojson from the city's traffic table and OpenStreetMap (new in V29.12).

Input: TSK Praha, "Intenzity automobilové dopravy na sledované síti, rok 2025" (xlsx). One row per street
section, both directions together: two junction numbers, street, the names at both ends, length and
vehicles on an average workday. There are no coordinates.

Values
  workday         as published: "Vozidel celkem" (all vehicles including city buses, without trams)
  workday_heavy   "Pomalá vozidla" (trucks and other buses) + "Bus PID" (city buses)
  average, weekend and their heavy vehicles are ESTIMATES, rounded to 100 (total) and 10 (heavy):
  * all vehicles: yearly average 86% of a workday (TSK yearbook 2024: 7.3 bn vehicle-km a year and
    23.3 M on a workday), weekend 63% (same yearbook, weekly variation: Saturday 65%, Sunday 61%);
  * trucks: 78% and 25%, the pattern of heavy vehicles in ŘSD's census (workday 1.29, weekend 0.32 of
    the yearly average), because TSK publishes none; city buses are taken to follow all vehicles.

Lines
  A junction belongs to several rows, so the table names most of its streets. For each section the script
  looks where its street meets the other streets named at that junction, tries the pairs of such points
  and keeps the one whose distance along the street is closest to the published length. Junctions
  found this way help to place their other sections; then streets that pass within 200 m (interchanges)
  and ends named after a public transport stop (Ohrada, Výtoň) or the city border are tried.
  A line is kept if it is within 15% (or 60 m) of the published length and at least 70% on its street.
  Where the sections of one junction end more than 200 m apart, those away from the majority are left out,
  Where two sections run along the same stretch, their common junction is moved until they no longer do;
  if no place fits both lengths, both are left out.
  Tier A: both ends are street crossings or confirmed by a second section, length within 10% or 40 m.
  Left out by scope: motorways, the city ring road, expressways (OSM motorroad=yes), tunnels and ramps,
  and sections with more than half of their length in the inner districts Praha 1 to 10 (Stefan, 24 Dec 2026).

Usage
  python pipeline/build_prague.py --table prague_tsk_intensities_2025.xlsx --osm stredocesky.osm.pbf \
      --output prague_traffic_2025.geojson --report prague_report.csv
Needs: pip install openpyxl shapely pyproj networkx scipy osmium
"""
import argparse, csv, json, math, re
from collections import Counter, defaultdict
from itertools import combinations
from multiprocessing import Pool

import networkx as nx
import numpy as np
import openpyxl
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import LineString

from build_czechia import TO_DEG, TO_M, fold
from osm_roads import CONNECTOR_HIGHWAY

BBOX = (14.20, 49.92, 14.75, 50.20)
YEARLY, WEEKEND = 0.86, 0.63
TRUCKS_YEARLY, TRUCKS_WEEKEND = 0.78, 0.25
NAME_TAGS = ('name', 'alt_name', 'old_name', 'official_name', 'short_name', 'bridge:name', 'tunnel:name')
OFF_STREET = 6          # cost of leaving the street
CROSS_M, CROSS_WIDE_M, INTERCHANGE_M, STOP_M, KNOWN_M, AGREE_M = 35, 80, 200, 250, 150, 200
SKIP_STREET = re.compile(r'RAMP|TUN|^DÁLNICE|^PRAŽ\.OKRUH|^PŘÍP\.')


def read_table(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = next(w for w in wb if w.title.startswith('Úseky - po profilech - dle uzlů'))
    title = str(ws['A1'].value)
    if '2025' not in title or 'pracovní den' not in title:
        raise SystemExit(f'unexpected table: {title}')
    rows = []
    for r in ws.iter_rows(min_row=8, max_col=12, values_only=True):
        if isinstance(r[0], int):
            rows.append(dict(zip(('u', 'v', 'street', 'start', 'end', 'length', 'cars', 'slow', 'no_pid', 'bus', 'total'), r)))
    return rows


def read_osm(path):
    """Ways (names, highway, tunnel, xy), stops {name: [xy]}, the city border as a line and the inner districts as an area."""
    import osmium
    inside = lambda lon, lat: BBOX[0] < lon < BBOX[2] and BBOX[1] < lat < BBOX[3]
    ways, stops, parts, inner_ways = [], defaultdict(list), [], {}
    for r in osmium.FileProcessor(path, osmium.osm.RELATION).with_filter(osmium.filter.KeyFilter('boundary')):
        if r.tags.get('admin_level') == '5' and re.fullmatch(r'obvod Praha \d+', r.tags.get('name', '')):
            parts += [m.ref for m in r.members if m.type == 'w']
        if r.tags.get('admin_level') == '9' and re.fullmatch(r'Praha ([1-9]|10)', r.tags.get('name', '')):
            inner_ways[r.id] = [m.ref for m in r.members if m.type == 'w']
    outer = {i for i, n in Counter(parts).items() if n == 1}     # an edge of one district only is the city border
    border, inner, inner_ids = [], {}, {i for ids in inner_ways.values() for i in ids}
    for o in (osmium.FileProcessor(path, osmium.osm.NODE | osmium.osm.WAY).with_locations()
              .with_filter(osmium.filter.KeyFilter('highway', 'public_transport', 'railway', 'boundary'))):
        if o.is_node():
            if o.tags.get('name') and (o.tags.get('public_transport') or o.tags.get('highway') == 'bus_stop' or o.tags.get('railway') == 'tram_stop') and inside(o.lon, o.lat):
                stops[o.tags['name']].append(TO_M(o.lon, o.lat))
            continue
        hw = o.tags.get('highway')
        wanted = hw in CONNECTOR_HIGHWAY or hw in ('motorway', 'motorway_link')
        if not wanted and o.id not in outer and o.id not in inner_ids:
            continue
        ll = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if len(ll) < 2 or not any(inside(*p) for p in ll):
            continue
        x, y = TO_M(*np.array(ll).T)
        xy = [(round(a, 1), round(b, 1)) for a, b in zip(x, y)]
        if o.id in outer:
            border.append(LineString(xy))
        if o.id in inner_ids:
            inner[o.id] = LineString(xy)
        if wanted:
            names = {n.strip() for t in NAME_TAGS for n in o.tags.get(t, '').split(';') if n.strip()}
            ways.append((names, 'motorway' if o.tags.get('motorroad') == 'yes' else hw, o.tags.get('tunnel') not in (None, 'no'), xy))
    area = shapely.unary_union([shapely.polygonize([inner[i] for i in ids if i in inner]) for ids in inner_ways.values()])
    return ways, dict(stops), shapely.unary_union(border), area


def words(name):
    return [w for w in re.split(r'[\s.\-/]+', fold(name)) if w]


def match(short, names):
    """OSM names for a table name, where words ending in a full stop are cut: 'ČERNOKOSTEL.' -> Černokostelecká.
    The words must appear in the same order; the names with the fewest extra words win."""
    tokens = [(fold(w).strip(), dot) for w, dot in re.findall(r'([^\s.\-]+)(\.?)', short)]
    found = defaultdict(set)
    for name, ws in names.items():
        i = 0
        for w, dot in tokens:
            while i < len(ws) and not (ws[i].startswith(w) if dot else ws[i] == w):
                i += 1
            if i == len(ws):
                break
            i += 1
        else:
            found[len(ws) - len(tokens)].add(name)
    return found[min(found)] if found else set()


class City:
    def __init__(self, rows, ways, stops, border, inner):
        self.G, self.points = nx.Graph(), defaultdict(set)
        for names, hw, tunnel, xy in ways:
            pts = []
            for p, q in zip(xy, xy[1:]):
                n = max(1, int(math.dist(p, q) // 30))
                pts += [p] + [(round(p[0] + (q[0] - p[0]) * k / n, 1), round(p[1] + (q[1] - p[1]) * k / n, 1)) for k in range(1, n)]
            pts.append(xy[-1])
            for p, q in zip(pts, pts[1:]):
                if p != q:
                    self.G.add_edge(p, q, len=math.dist(p, q), names=names, highway=hw, tunnel=tunnel)
            for n in names:
                self.points[n].update(pts)
        table = {r[k] for r in rows for k in ('street', 'start', 'end')}
        street_words, stop_words = {n: words(n) for n in self.points}, {n: words(n) for n in stops}
        self.osm = {t: match(t, street_words) for t in table}
        self.stop = {t: [p for n in match(t, stop_words) for p in stops[n]] for t in table}
        self.border, self.inner = border, inner
        self.at = defaultdict(set)             # junction number -> table names of its streets
        for r in rows:
            self.at[r['u']] |= {r['street'], r['start']}
            self.at[r['v']] |= {r['street'], r['end']}
        self.pts = {t: np.array(sorted({p for n in self.osm[t] for p in self.points[n]}) or np.empty((0, 2))) for t in table}
        self.known = {}
        self.fixed = {}

    def thin(self, pts):
        out = []
        for p in pts:
            if all(math.dist(p, q) > 25 for q in out):
                out.append(tuple(p))
        return out

    def ends(self, junction, street, named, step):
        """Possible places of a section end on its street, and whether they are street crossings."""
        mine = self.pts[street]
        if junction in self.fixed:
            return self.fixed[junction], True
        if junction in self.known:
            d = np.hypot(*(mine - self.known[junction]).T)
            return self.thin(mine[np.argsort(d)][:np.sum(d <= KNOWN_M)])[:12], True
        others = [self.pts[t] for t in sorted(self.at[junction] - {street}) if len(self.pts[t])]
        near = lambda pts, d: mine[cKDTree(pts).query(mine)[0] <= d]
        for reach in (CROSS_M, CROSS_WIDE_M, INTERCHANGE_M)[:step + 1][-2:]:
            hits = [p for o in others for p in near(o, reach)]
            if hits:
                return self.thin(hits)[:60], reach == CROSS_M
        if step < 2:
            return [], False
        if named == 'HRAN. MĚSTA':
            return self.thin(mine[shapely.distance(shapely.points(mine), self.border) <= 40])[:20], False
        return (self.thin(near(self.stop[named], STOP_M))[:60] if self.stop[named] else []), False

    def place(self, a):
        """(path, exact ends, None) or (None, None, reason)."""
        r, step = a
        street, want = r['street'], r['length']
        if not self.osm[street]:
            return None, None, 'street name not found in OSM'
        first, exact1 = self.ends(r['u'], street, r['start'], step)
        last, exact2 = self.ends(r['v'], street, r['end'], step)
        if not first or not last:
            return None, None, 'an end was not found on the street'
        mine = self.osm[street]
        weight = lambda p, q, e: e['len'] * (1 if e['names'] & mine else OFF_STREET)
        best = None
        for s in first:
            _, paths = nx.single_source_dijkstra(self.G, s, cutoff=2.4 * want + 300, weight=weight)
            for t in last:
                if t in paths and t != s:
                    edges = [self.G.edges[e] for e in zip(paths[t], paths[t][1:])]
                    length = sum(e['len'] for e in edges)
                    on = sum(e['len'] for e in edges if e['names'] & mine) / length
                    miss = abs(length - want) + (1 - on) * want
                    if best is None or miss < best[0]:
                        best = (miss, length, on, paths[t])
        if not best:
            return None, None, 'ends not connected along the street'
        _, length, on, path = best
        if on < 0.7:
            return None, None, 'line leaves the street'
        if abs(length - want) > max(60, 0.15 * want):
            return None, None, f'line {length:.0f} m for {want} m'
        return path, exact1 and exact2, None


CITY = None


def job(a):
    return CITY.place(a)


def junction_points(rows, placed):
    at = defaultdict(list)
    for i, (path, _, _) in placed.items():
        at[rows[i]['u']].append((path[0], i)); at[rows[i]['v']].append((path[-1], i))
    return at


def centre(points):
    """The end that most sections of a junction agree on, and how many do."""
    return max(((p, sum(math.dist(p, q) <= AGREE_M for q, _ in points)) for p, _ in points), key=lambda x: (x[1], -sum(math.dist(x[0], q) for q, _ in points)))


def path_length(path):
    return sum(CITY.G.edges[e]['len'] for e in zip(path, path[1:]))


def overlaps(placed):
    """{(i, j): metres} of road that two sections have in common."""
    users = defaultdict(list)
    for i, (path, _, _) in placed.items():
        for e in zip(path, path[1:]):
            users[frozenset(e)].append(i)
    shared = Counter()
    for e, on in users.items():
        for pair in combinations(sorted(on), 2):
            shared[pair] += CITY.G.edges[tuple(e)]['len']
    return shared


def separate(rows, placed, why):
    """Move the common junction of two sections that overlap, or leave both out."""
    allowed = lambda a, b: max(30, 0.1 * min(path_length(a), path_length(b)))
    moved = set()
    for last_round in (False, False, True):
        for i, j in sorted(overlaps(placed)):
            if i not in placed or j not in placed:
                continue
            a, b = placed[i], placed[j]
            if overlaps({i: a, j: b})[i, j] <= allowed(a[0], b[0]):
                continue
            common = {rows[i]['u'], rows[i]['v']} & {rows[j]['u'], rows[j]['v']}
            best = None
            if len(common) == 1:
                c = common.pop()
                end = lambda k, path: path[0] if rows[k]['u'] == c else path[-1]
                other = lambda k, path: (rows[k]['v'], path[-1]) if rows[k]['u'] == c else (rows[k]['u'], path[0])
                (ja, pa), (jb, pb) = other(i, a[0]), other(j, b[0])
                near = [p for p in a[0] + b[0] if min(math.dist(p, end(i, a[0])), math.dist(p, end(j, b[0]))) <= AGREE_M]
                for p in CITY.thin(near):
                    CITY.fixed = {c: [p], ja: [pa], jb: [pb]}
                    na, nb = CITY.place((rows[i], 0)), CITY.place((rows[j], 0))
                    if na[0] and nb[0] and overlaps({i: na, j: nb})[i, j] <= allowed(na[0], nb[0]):
                        miss = sum(abs(path_length(n[0]) - rows[k]['length']) for n, k in ((na, i), (nb, j)))
                        if best is None or miss < best[0]:
                            best = (miss, na, nb)
                CITY.fixed = {}
            if best:
                placed[i], placed[j] = (best[1][0], a[1], None), (best[2][0], b[1], None)
                moved |= {i, j}
            elif last_round:
                for k in (i, j):
                    del placed[k]; why[k] = 'lies on the same road as another section'
    print(f'{len(moved)} sections had an end moved because they overlapped another')


def main():
    global CITY
    ap = argparse.ArgumentParser()
    ap.add_argument('--table', required=True); ap.add_argument('--osm', required=True)
    ap.add_argument('--output', required=True); ap.add_argument('--report', required=True)
    a = ap.parse_args()
    rows = read_table(a.table)
    CITY = City(rows, *read_osm(a.osm))
    why, placed = {}, {}
    for i, r in enumerate(rows):
        if SKIP_STREET.search(r['street']):
            why[i] = 'motorway, expressway, tunnel or ramp'
    for step in (0, 1, 1, 2, 2, 2):
        todo = [i for i in range(len(rows)) if i not in placed and not (i in why and why[i].startswith('motorway'))]
        with Pool(4) as pool:
            for i, res in zip(todo, pool.map(job, [(rows[i], step) for i in todo], chunksize=8)):
                if res[0]:
                    placed[i] = res; why.pop(i, None)
                else:
                    why[i] = res[2]
        at = junction_points(rows, placed)
        dropped = set()
        for j, pts in at.items():
            c, n = centre(pts)
            if n < len(pts):
                dropped |= {i for p, i in pts if n * 2 <= len(pts) or math.dist(p, c) > AGREE_M}
        if step == 0:
            shared = [p for p in at.values() if len(p) > 1]
            print(f'first round: {len(placed)} sections; at {sum(centre(p)[1] == len(p) for p in shared)} of {len(shared)} shared junctions all ends lie within {AGREE_M} m')
        for i in dropped:
            del placed[i]; why[i] = 'its end disagrees with the other sections of the junction'
        CITY.known = {j: centre(p)[0] for j, p in junction_points(rows, placed).items()}
        print(f'step {step}: {len(placed)} placed, {len(dropped)} dropped')

    separate(rows, placed, why)

    feats, tiers = [], Counter()
    ends = junction_points(rows, placed)
    for i, (path, exact, _) in sorted(placed.items()):
        r, edges = rows[i], [CITY.G.edges[e] for e in zip(path, path[1:])]
        length = sum(e['len'] for e in edges)
        kinds = Counter()
        for e in edges:
            kinds['tunnel' if e['tunnel'] else e['highway'].replace('_link', '')] += e['len']
        kind = kinds.most_common(1)[0][0]
        if kind in ('motorway', 'tunnel') or not r['total']:
            why[i] = 'motorway, expressway, tunnel or ramp' if r['total'] else 'closed to traffic'; continue
        line = LineString(path)
        if line.intersection(CITY.inner).length >= 0.5 * line.length:
            why[i] = 'in the inner districts Praha 1-10'; continue
        names = Counter()
        for e in edges:
            for n in e['names'] & CITY.osm[r['street']]:
                names[n] += e['len']
        sure = exact or all(len(ends[j]) > 1 for j in (r['u'], r['v']))
        tier = 'A' if sure and abs(length - r['length']) <= max(40, 0.1 * r['length']) else 'B'
        tiers[tier] += 1
        heavy = r['slow'] + r['bus']
        ten = lambda v: int(round(v, -1))
        hundred = lambda v: int(round(v, -2))
        feats.append({'type': 'Feature', 'properties': {
            'road': names.most_common(1)[0][0], 'name': f"{r['start']} – {r['end']}", 'section_id': f"{r['u']}-{r['v']}",
            'network': 'I' if kind in ('trunk', 'primary') else 'II' if kind == 'secondary' else 'III',
            'average': hundred(r['total'] * YEARLY), 'heavyCount': ten(r['slow'] * TRUCKS_YEARLY + r['bus'] * YEARLY),
            'workday': r['total'], 'workday_heavy': heavy,
            'weekend': hundred(r['total'] * WEEKEND), 'weekend_heavy': ten(r['slow'] * TRUCKS_WEEKEND + r['bus'] * WEEKEND),
            'confidenceTier': tier, 'officialLengthKm': r['length'] / 1000},
            'geometry': {'type': 'LineString', 'coordinates': [[round(c, 6) for c in TO_DEG(*p)] for p in path]}})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    with open(a.report, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['junctions', 'street', 'from', 'to', 'length_m', 'vehicles_workday', 'result'])
        for i, r in enumerate(rows):
            w.writerow([f"{r['u']}-{r['v']}", r['street'], r['start'], r['end'], r['length'], r['total'], why.get(i, 'placed')])
    km = lambda idx: sum(rows[i]['length'] for i in idx) / 1000
    print(f"{len(feats)} of {len(rows)} sections written, {sum(f['properties']['officialLengthKm'] for f in feats):.0f} of {km(range(len(rows))):.0f} km; tiers {dict(tiers)}")
    left = Counter(re.sub(r'\d+', 'N', w) for w in why.values()); print(dict(left))
    scope = [i for i, w in why.items() if w.startswith('motorway')]
    print(f'out of scope: {len(scope)} sections, {km(scope):.0f} km')


if __name__ == '__main__':
    main()

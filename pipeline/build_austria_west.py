#!/usr/bin/env python3
"""Build austria_west_traffic.geojson: Carinthia, Tyrol, Vorarlberg, and the 2020 sections of Upper Austria and Styria.

Inputs
  --carinthia   Verkehrsdaten 2024, Landesstraßen B and "L und LR" (Land Kärnten, two PDFs)
  --tyrol       Automatische Straßenverkehrszählung, Jahresbericht Tirol 2025 (Land Tirol, PDF)
  --tyrol-hours folder with the 12 files YYYY_MM_Stundendaten_KFZ_Verkehr.xlsx, October 2025 to September 2026 (Land Tirol)
  --ece         ECE2020_nationalerBericht_Tabellenteil.xlsx (BMIMI, national count 2020)
  --gip         gip_reference_ogd.gpkg (GIP.at, CC BY 4.0): layer REFERENCE_POINT, the kilometre points of the state roads
  --osm         Austria extract reduced to roads (osmium tags-filter ... w/highway=...), ODbL: road lines and junctions
  --upper       austria_upper_traffic.geojson of build_upper_austria.py. Sections of the 2020 count that hold one of its
                counters are not used, and its lines are cut where a 2020 section takes over (--upper-output).

Traffic (copied, never estimated)
  Carinthia    all days and share of heavy vehicles (LkwÄ). One value per official section.
  Tyrol        "Gesamt" 2025: Mo.-So., Mo.-Fr., and heavy vehicles (LkwÄ). weekend = (Sams. + So.+F.) / 2, as in Lower Austria.
               Counters without a 2025 value in the report: mean of the published hourly counts of 12 months, days with all
               24 hours only, at least 270 days. Their place comes from PLACED below, not from a kilometre in the source.
  Vorarlberg   2020 value per counter, all days.
  2020 count   Upper Austria and Styria: one value per section with its kilometres from and to.

Position
  Every value has a road and a kilometre. The kilometre points of GIP give the place, the line between two neighbouring points
  is the shortest way on the OpenStreetMap roads with that number. Where a state's points carry no road number, a chain of
  points gets the number of the OpenStreetMap road it lies on.

How far a value is drawn
  Carinthia    the whole road, as the official sections cover it. The source gives no section limits, so the limit between
               two counts is the junction with another numbered road nearest to the middle between them, or the middle.
  Tyrol, Vorarlberg   main roads to halfway to the next counter, at most --cap-km. Main roads are the B roads, in Vorarlberg
               the former B roads (L 188 to L 205). Other L roads, between two counters always halfway at most:
               counters up to --quiet vehicles a day: each way to the next town or junction with a B road, a motorway slip road or
               a road with 5,000 vehicles or more (--busy), however far, through villages and small junctions;
               busier counters: to the next junction with a numbered road or the next town or village, at most --l-cap-km.
               (Tested on the L roads of Carinthia and Burgenland, which have several counts each: of the length the first rule adds,
               87% really has at most 3,000 vehicles. For busier counters most of it would be wrong, because traffic falls.)
               The L counters of Lower Austria, Upper Austria and Salzburg get the same stretch (--extend).
  State border a quiet value that reaches the end of its road at a state border runs on along the other state's L road by the
               same rule, up to the first part that has a count of its own (drawn: 'border', road number of the other state).
  2020 count   exactly the published kilometres.

Usage: see pipeline/README.md. Needs: pip install osmium openpyxl networkx scipy shapely pyproj, and pdftotext
"""
from __future__ import annotations
import argparse, bisect, collections, csv, datetime, glob, json, math, os, re, sqlite3, statistics, struct, subprocess, sys
from concurrent.futures import ProcessPoolExecutor

import networkx as nx
import numpy as np
from scipy.spatial import cKDTree
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import LineString, Point, shape
from shapely.ops import transform, unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_lower_austria import EPSG, TO_DEG, to_geojson
from osm_roads import substring

TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
OTHERS = {'Niederösterreich': 2, 'Salzburg': 6}
NO_KM = {'4079': 2.38, '4048': 4.05, '4089': 32.9}    # ministry counters in Upper Austria listed without km: B141a Tumeltsham, B151 Lenzing, B156 Moosdorf
SKIP = {'B317-02'}                                      # its km (2.9-10.4) contradict the three neighbouring sections of the table
OWNER = {'Kärnten': 7, 'Tirol': 8, 'Vorarlberg': 13, 'Oberösterreich': 9, 'Steiermark': 101}   # owner code of the kilometre points
MAIN_VBG = range(188, 206)
HOLIDAYS = {(1, 1), (1, 6), (5, 1), (8, 15), (10, 26), (11, 1), (12, 8), (12, 25), (12, 26)}
EASTER_HOLIDAYS_2026 = {(4, 6), (5, 14), (5, 25), (6, 4)}
# Tyrolean counters whose 2025 is missing in the report: road, and a kilometre (2020 count) or the village the counter is named after.
PLACED = {'8137': ('B100', 95.4), '8029': ('B100', 'Leisach'), '8138': ('B111', 'Obertilliach'), '8219': ('B111', 'Kartitsch'),
          '8234': ('B197', 'St. Anton am Arlberg'), '8153': ('L38', 'Patsch'), '8297': ('L391', 'Biberwier'),
          '8324': ('L69', 'Musau'), '8190': ('L266', 'Boden')}
SOURCES = {'Kärnten': 'Land Kärnten, Verkehrsdaten 2024', 'Tirol': 'Land Tirol, Automatische Straßenverkehrszählung 2025',
           'TirolHours': 'Land Tirol, Stundendaten der automatischen Verkehrszählstellen', 'ECE': 'BMIMI, Straßenverkehrszählung 2020', 'Niederösterreich': 'Land Niederösterreich, CC BY 4.0',
           'Oberösterreich': 'Land Oberösterreich, CC BY 4.0', 'Salzburg': 'Land Salzburg, Verkehrsstärken 2025'}


# ---------------------------------------------------------------- tables
def pdf_lines(path):
    return subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, text=True, check=True).stdout.split('\n')


def number(s):
    return int(s.replace('.', ''))


def read_carinthia(paths):
    out = []
    for path in paths:
        road = None
        for l in pdf_lines(path):
            m = re.match(r'\s*((?:B|LR|L)\s?\d+\s?[a-z]?)\s+\D', l)
            if m and not re.search(r'\d,\d', l):
                road = re.sub(r'\s', '', m[1]); continue
            m = re.match(r'\s*(\S.*?)\s{2,}(?:(\w+)\s+)?(-?\d+,\d+)\s+([\d.]+)\s+(\d+(?:,\d+)?)\s*$', l)
            if not m:
                if re.search(r'\d,\d', l) and 'Zählstelle' not in l: print('not read:', path[-24:], l.strip())
                continue
            total, share = number(m[4]), float(m[5].replace(',', '.'))
            out.append(dict(state='Kärnten', road=road, km=float(m[3].replace(',', '.')), name=m[1].strip(), station=f'{road}/{m[2] or m[3]}',
                            average=total, heavyCount=round(total * share / 100), trafficYear=2024, countType='section', source=SOURCES['Kärnten']))
    return out


def read_tyrol(path):
    found, cur = {}, None
    for l in pdf_lines(path):
        m = re.match(r'\s?(\d{3,4})\s{3,}', l)
        if m and 'Kfz' in l:
            cur = dict(id=m[1], rows=collections.defaultdict(list), road=None, km=None, name=None, part=0)
            found.setdefault(m[1], cur)
        if cur is None: continue
        head = l[:19].strip()
        if head and not cur['name'] and not head[0].isdigit(): cur['name'] = re.sub(r'\s*(LkwÄ|PAB|SLz).*', '', head)
        m = re.match(r'\s?([BL]) ?(\d+[a-z]?)\s', l)
        if m and not cur['road']: cur['road'] = m[1] + m[2]
        m = re.match(r'\s?km ([\d,]+)', l)
        if m and not cur['km']: cur['km'] = float(m[1].replace(',', '.'))
        for kind in ('Kfz', 'LkwÄ'):
            m = re.search(rf'\b{kind}\s+(\S.*)', l)
            if m: cur['rows'][kind].append([int(x.strip('()')) if x.strip('()').isdigit() else None for x in m[1].split()[:4]])
    out = []
    for c in found.values():                                   # rows: direction 1, direction 2, both
        if not c['road'] or c['km'] is None or len(c['rows']['Kfz']) < 3: continue
        day, heavy = c['rows']['Kfz'][2], (c['rows']['LkwÄ'] + [[None] * 4] * 3)[2]
        if day[0] is None: continue
        half = lambda v: None if v[2] is None or v[3] is None else round((v[2] + v[3]) / 2)
        out.append(dict(state='Tirol', road=c['road'], km=c['km'], name=c['name'], station=c['id'], average=day[0], heavyCount=heavy[0],
                        workday=day[1], workday_heavy=heavy[1], weekend=half(day), weekend_heavy=half(heavy), trafficYear=2025,
                        countType='permanent counter', source=SOURCES['Tirol']))
    return out


def _month(path):
    import openpyxl
    rows = openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True)
    names, kinds, _ = next(rows), next(rows), next(rows)
    days = {}
    use = [i for i, n in enumerate(names) if n and i and str(n).split(' ')[0] in PLACED and kinds[i] in ('KFZ', 'LKWAE')]
    for r in rows:
        if not r[0]: continue
        for i in use:
            c = days.setdefault((names[i], str(r[0])[:10]), {}).setdefault(kinds[i], [0, 0])
            if str(r[i]).strip() not in ('None', '', '-'): c[0] += float(r[i]); c[1] += 1
    return days


def read_tyrol_hours(folder, known):
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    with ProcessPoolExecutor(4) as pool:
        for days in pool.map(_month, sorted(glob.glob(os.path.join(folder, '*_KFZ*.xlsx')) or glob.glob(os.path.join(folder, '202*.xlsx')))):
            for (name, day), kinds in days.items():
                d = datetime.date(int(day[6:]), int(day[3:5]), int(day[:2]))
                free = d.weekday() > 4 or (d.month, d.day) in HOLIDAYS | EASTER_HOLIDAYS_2026
                for kind, (total, hours) in kinds.items():
                    if hours == 48:                             # 24 hours in both directions
                        for g in ('average', 'weekend' if free else 'workday'): groups[name][g, kind].append(total)
    out = []
    for name, g in groups.items():
        sid, label = name.split(' - ', 1)
        if sid in known or len(g['average', 'KFZ']) < 270: continue
        mean = lambda k, kind: round(statistics.mean(g[k, kind])) if len(g[k, kind]) >= 50 else None
        road, where = PLACED[sid]
        out.append(dict(state='Tirol', road=road, km=where if isinstance(where, float) else None, place=where, name=label, station=sid,
                        trafficYear='10/2025–09/2026', countType='permanent counter', kind='hours', source=SOURCES['TirolHours'], days=len(g['average', 'KFZ']),
                        average=mean('average', 'KFZ'), heavyCount=mean('average', 'LKWAE'), workday=mean('workday', 'KFZ'),
                        workday_heavy=mean('workday', 'LKWAE'), weekend=mean('weekend', 'KFZ'), weekend_heavy=mean('weekend', 'LKWAE')))
    return out


def km_of(v):
    if isinstance(v, (int, float)): return float(v)
    m = re.match(r'\s*(\d+(?:[.,]\d+)?)\s*(?:\+\s*(\d+))?', str(v or ''))
    return float(m[1].replace(',', '.')) + float(m[2] or 0) / 1000 if m else None


def read_ece(path):
    import openpyxl
    wb, out = openpyxl.load_workbook(path, data_only=True), []
    for sheet in ('Vorarlberg', 'Oberösterreich', 'Steiermark'):
        for r in list(wb[sheet].iter_rows(values_only=True))[4:]:
            if not r[0] or not isinstance(r[7], (int, float)) or r[7] <= 0: continue
            if str(r[0]).strip() in SKIP: continue
            code = str(r[1]).strip()
            road = re.sub(r'\s', '', code if code not in ('B', 'L') else re.sub(r'^([BL])0+', r'\1', str(r[0]).split('-')[0]))
            if not re.fullmatch(r'[BL]\d+[a-z]?', road): continue
            heavy = r[9] if isinstance(r[9], (int, float)) else None
            e = dict(state=sheet, road=road, km=km_of(r[5]), name=str(r[6] or '').strip(), station=str(r[0]).strip(' -/'), average=round(r[7]),
                     heavyCount=None if heavy is None else round(heavy), trafficYear=2020, source=SOURCES['ECE'])
            if sheet == 'Vorarlberg':
                e['countType'] = 'counter'
            else:
                a, b = km_of(r[2]), km_of(r[3])
                if a is None or b is None or abs(b - a) > 60: continue
                e.update(countType='section', lo=min(a, b), hi=max(a, b))
                if e['km'] is None: e['km'] = (a + b) / 2
            out.append(e)
    return out


# ---------------------------------------------------------------- roads
def refs_of(ref):
    return {re.sub(r'\s', '', x) for x in ref.split(';')}


def read_osm(path):
    """[(numbers, highway, points in metres)] of every road, and the villages of the extract are read separately."""
    import osmium
    ways = []
    fp = osmium.FileProcessor(path, osmium.osm.NODE | osmium.osm.WAY).with_locations('flex_mem').with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
    for w in fp:
        h = w.tags.get('highway')
        if not h: continue
        pts = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
        if len(pts) > 1: ways.append((frozenset(refs_of(w.tags.get('ref', ''))) - {''}, h, pts))
    flat = np.concatenate([np.array(p) for _, _, p in ways])
    flat = np.round(np.column_stack(TO_M(flat[:, 0], flat[:, 1])), 2)
    out, i = [], 0
    for r, h, p in ways:
        out.append((r, h, LineString(flat[i:i + len(p)]))); i += len(p)
    return out


def read_points(gip):
    """owner -> chain -> [(km, x, y, road number or None, main carriageway?)]. The kilometre is the one on the plate (feature_name):
    incoming_meter counts from the start of the chain in some states."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    q = 'select geom, owner, way_part_id, edge_sequence_id, feature_name from REFERENCE_POINT where owner in (%s)' % ','.join(map(str, {*OWNER.values(), *OTHERS.values()}))
    for g, o, wp, es, name in sqlite3.connect(gip).execute(q):
        plate = re.match(r'\s*(?:km\s*)?(D?)\s?(\d+(?:[.,]\d+)?)\s*(?:km\b|$)', name or '')
        if not g or not plate: continue
        off = 8 + (0, 32, 48, 48, 64)[(g[3] >> 1) & 7]
        x, y = struct.unpack('<dd', g[off + 5:off + 21])
        road = re.search(r'km, ((?:B|LR|L)\s?\d+[a-z]?)\b', name or '')
        out[o][wp or es].append((float(plate[2].replace(',', '.')), *TO_M(x, y), re.sub(r'\s', '', road[1]) if road else None,
                                 not road or 'Hauptfahrbahn' in name, plate[1]))
    for chains in [out[OWNER['Steiermark']]]:                                 # B 317 in Styria: the plates D 0 to D 20 come before 0, the 2020 count means them
        for k, pts in chains.items():
            if sum(p[5] == 'D' for p in pts) > 5: chains[k] = [p for p in pts if p[5] == 'D']
    return out


def chains_by_road(chains, tree, ways, wanted):
    """road number -> its kilometre points [(m, x, y)], longest chain first where two chains share a kilometre."""
    named = collections.defaultdict(list)
    for pts in chains.values():
        if pts[0][3]:
            for r in {p[3] for p in pts}: named[r].append([p for p in pts if p[3] == r])
            continue
        votes = collections.Counter()
        for p in pts[::max(1, len(pts) // 12)]:
            near = {r for i in tree.query(Point(p[1], p[2]), 'dwithin', 25) if not ways[i][1].endswith('_link') for r in ways[i][0]}
            votes.update(near)
        best = [r for r, n in votes.most_common(3) if n >= 0.6 * len(pts[::max(1, len(pts) // 12)])]
        for r in best[:1]: named[r].append(pts)
    out = {}
    for r in wanted:
        taken = {}
        for pts in sorted(named.get(r) or named.get(r + 'a', []), key=lambda q: (not q[0][4], -len(q))):
            for km, x, y, *_ in pts: taken.setdefault(round(km * 1000), (x, y))
        if taken: out[r] = [(m, *xy) for m, xy in sorted(taken.items())]
    return out


class Axis:
    """A road as pieces between its kilometre points; cut(from, to) in metres of the official kilometrage."""

    def __init__(self, road, points, lines):
        """lines: [(numbers, highway, line)] near the road."""
        self.pieces, self.junctions, self.major = [], [], []       # major: junctions with B roads, slip roads and roads with much traffic
        names = {road, re.sub(r'^LR', 'L', road)}               # OpenStreetMap writes L for Carinthia's LR roads
        own = self.own = self.net([l for r, h, l, _ in lines if names & r])
        every = self.net([l for _, h, l, _ in lines])
        last = None
        for p in points:
            if last is not None and p[0] - last[0] >= 1:
                d, chord = p[0] - last[0], math.dist(p[1:], last[1:])
                line = None
                if chord >= 1 and d <= 3000:
                    line = self.path(own, last[1:], p[1:], d, .7, 1.45) or self.path(every, last[1:], p[1:], d, .93, 1.08)
                    if not line and .96 * d <= chord <= 1.05 * d and d <= 600: line = LineString([last[1:], p[1:]])
                elif chord >= 1 and d <= 6000: line = self.path(own, last[1:], p[1:], d, .93, 1.08)
                if line: self.pieces.append((last[0], p[0], line))
            last = p
        nodes = {}
        for r, h, l, busy in lines:
            if not names & r and (r or h.endswith('_link')):
                for c in l.coords: nodes[c] = busy or nodes.get(c, False)
        if nodes:
            for m0, m1, line in self.pieces:
                for c in line.coords:
                    if c not in nodes: continue
                    m = m0 + line.project(Point(c)) * (m1 - m0) / line.length
                    self.junctions.append(m)
                    if nodes[c]: self.major.append(m)
            self.junctions.sort()

    @staticmethod
    def net(lines):
        G = nx.Graph()
        for l in lines:
            for p, q in zip(l.coords, l.coords[1:]):
                if p != q: G.add_edge(p, q, len=math.dist(p, q))
        nodes = list(G.nodes)
        return (cKDTree(nodes), G, nodes) if nodes else None

    @staticmethod
    def path(net, a, b, d, low, high):
        if not net: return None
        tree, G, nodes = net
        ends = []
        for p in (a, b):                                        # nearest place on a road line, not only its corner points
            dist, near = tree.query(p, k=min(8, len(nodes)))
            best = (1e9, None, None)
            for i in np.atleast_1d(near):
                for j in G[nodes[i]]:
                    s = LineString([nodes[i], j]); e = s.distance(Point(p))
                    if e < best[0]: best = (e, nodes[i], j, s.interpolate(s.project(Point(p))).coords[0])
            if best[0] > 40: return None
            ends.append(best)
        (_, a0, a1, pa), (_, b0, b1, pb) = ends
        if {a0, a1} == {b0, b1}: line = LineString([pa, pb]) if pa != pb else None
        else:
            r, cx, cy = max(d, math.dist(a, b)) + 200, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            H = nx.subgraph_view(G, filter_node=lambda n: abs(n[0] - cx) < r and abs(n[1] - cy) < r)
            best = None
            try: dist, way = nx.single_source_dijkstra(H, a0, weight='len', cutoff=1.6 * d + 400)
            except nx.NodeNotFound: return None
            if b0 not in way and b1 not in way: return None
            for s in (b0, b1):
                if s not in way: continue
                w = list(way[s])
                if len(w) > 1 and w[1] == a1: w = w[1:]
                if len(w) > 1 and w[-2] == (b1 if s == b0 else b0): w = w[:-1]
                l = LineString([pa, *w, pb])
                if best is None or l.length < best.length: best = l
            line = best
        return line if line is not None and low * d - 60 <= line.length <= high * d + 60 and line.length > .5 else None

    def cut(self, a, b):
        out = []
        for m0, m1, line in self.pieces:
            lo, hi = max(a, m0), min(b, m1)
            if hi - lo > .5:
                k = line.length / (m1 - m0)
                out.append(substring(line, (lo - m0) * k, (hi - m0) * k))
        return [p for p in out if p.length > .5]

    def reach(self, m, cap):
        lo = hi = m
        for m0, m1, _ in self.pieces:
            if m0 <= hi + 450 and m1 > hi: hi = m1
        for m0, m1, _ in reversed(self.pieces):
            if m1 >= lo - 450 and m0 < lo: lo = m0
        return max(lo, m - cap), min(hi, m + cap)

    def ends(self):
        return (self.pieces[0][0], self.pieces[-1][1]) if self.pieces else (0, 0)

    def limit(self, a, b):
        """Limit between two counts at a and b, and whether it is a junction."""
        mid, margin = (a + b) / 2, min(100, (b - a) / 4)
        js = [j for j in self.junctions if a + margin <= j <= b - margin]
        return (min(js, key=lambda j: abs(j - mid)), True) if js else (mid, False)

    def at(self, m):
        for m0, m1, line in self.pieces:
            if m0 <= m <= m1: return line.interpolate((m - m0) / (m1 - m0) * line.length)

    def stretch(self, m, cap, centres, quiet):
        """From a counter on an L road to the next stop on each side; what stops a value depends on how quiet the counter is."""
        lo, hi = self.reach(m, 1e9 if quiet else cap)
        junctions, places = (self.major, [v for v, town in centres if town]) if quiet else (self.junctions, [v for v, _ in centres])
        lo = max([s for s in junctions if lo < s < m - 50] + [v for v in places if lo < v < m - 500] + [lo])
        hi = min([s for s in junctions if m + 50 < s < hi] + [v for v in places if m + 500 < v < hi] + [hi])
        return lo, hi

    def villages(self, places):
        """[(kilometrage, is town)] of the town and village centres [(x, y, is town)] that the road passes within 500 m (towns 1,000 m)."""
        out = []
        for x, y, town in places:
            m, d = self.nearest_m(Point(x, y))
            if d < (1000 if town else 500): out.append((m, town))
        return out

    def nearest_m(self, pt):
        m0, m1, line = min(self.pieces, key=lambda p: p[2].distance(pt))
        return m0 + line.project(pt) * (m1 - m0) / line.length, line.distance(pt)


def draw(state, road, counts, axis, places, cap_m, l_cap_m, quiet, report):
    """[(count, main road?, parts)] for the counts on one road."""
    ok = []
    first, last = axis.ends()
    for c in counts:
        m = c['m'] = None if c['km'] is None else c['km'] * 1000
        gap = min((max(p[0] - m, m - p[1], 0) for p in axis.pieces), default=1e9) if m is not None else 1e9
        if gap > 500: report.append((state, c['station'], c['name'], f'no road line at {road} km {c["km"]}', 'left out')); continue
        at = axis.at(m); c['xy'] = (at.x, at.y) if at else None
        ok.append(c)
    ok.sort(key=lambda c: c['m'])
    main = road[0] == 'B' or state == 'Vorarlberg' and int(re.sub(r'\D', '', road)) in MAIN_VBG
    centres = axis.villages(places) if not main and axis.pieces else []
    out = []
    for i, c in enumerate(ok):
        before, after = ok[i - 1] if i else None, ok[i + 1] if i + 1 < len(ok) else None
        if 'lo' in c: lo, hi = c['lo'] * 1000, c['hi'] * 1000
        elif state == 'Kärnten':
            lo = axis.limit(before['m'], c['m'])[0] if before else first
            hi = axis.limit(c['m'], after['m'])[0] if after else last
        else:
            lo, hi = axis.reach(c['m'], cap_m) if main else axis.stretch(c['m'], l_cap_m, centres, c['average'] <= quiet)
            if before: lo = max(lo, (before['m'] + c['m']) / 2)
            if after: hi = min(hi, (after['m'] + c['m']) / 2)
        parts = axis.cut(lo, hi)
        if 'lo' in c and sum(q.length for q in parts) < (hi - lo) / 2:
            report.append((state, c['station'], c['name'], f"road line for less than half of km {c['lo']:.1f} to {c['hi']:.1f}", 'left out')); continue
        if sum(p.length for p in parts) < 50: report.append((state, c['station'], c['name'], f'no road line at {road} km {c["km"]}', 'left out')); continue
        c['far'] = max(c['m'] - lo, hi - c['m'])
        if not main and c['average'] <= quiet and 'lo' not in c:   # ends of the road that the value reaches: it may go on in the next state
            stops = axis.major + [v for v, town in centres if town]
            c['tips'] = [(abs(e - c['m']), q.coords[k]) for e, reached, q, k in ((first, lo <= first + 1, parts[0], 0), (last, hi >= last - 1, parts[-1], -1))
                         if reached and not any(abs(v - e) < 100 for v in stops)]
        out.append((c, main, parts))
    return out


def beyond_border(tip, axis, centres, drawn):
    """How a quiet value goes on from the end `tip` of its road along the next state's road `axis`: (parts, metres) or None.
    drawn: STRtree of the lines that have a value already, widened by 25 m; the road stops there."""
    def taken(line):
        return unary_union([drawn.geometries[i] for i in drawn.query(line)]).intersection(line).length > .5 * line.length
    pieces = [(*p, taken(p[2])) for p in axis.pieces]
    free = [p for p in pieces if not p[3]]
    if not free: return None
    m0, m1, line, _ = min(free, key=lambda p: p[2].distance(Point(tip)))
    if line.distance(Point(tip)) > 600: return None
    m = m0 + line.project(Point(tip)) * (m1 - m0) / line.length
    stops = axis.major + [v for v, town in centres if town]
    if any(abs(s - m) < 100 for s in stops): return None
    lo, hi = axis.reach(m, 1e9)
    lo = max([s for s in stops if s < m] + [p[1] for p in pieces if p[3] and p[1] <= m + 1] + [lo])
    hi = min([s for s in stops if s > m] + [p[0] for p in pieces if p[3] and p[0] >= m - 1] + [hi])
    sides = [(a, b) for a, b in ((lo, m), (m, hi)) if b - a > 300]
    if len(sides) != 1: return None                             # the tip meets the other road in its middle: a junction, not the same road going on
    parts = axis.cut(*sides[0])
    if parts:                                                   # the road between the tip and the first kilometre point beyond the border
        q = min((parts[0].coords[0], parts[-1].coords[-1]), key=lambda c: math.dist(c, tip))
        gap = math.dist(q, tip)
        link = Axis.path(axis.own, tip, q, gap, .7, 1.45) if gap > 20 else None
        if link: parts = [link, *parts] if q == parts[0].coords[0] else [*parts, link]
    return (parts, sum(q.length for q in parts)) if parts else None


def _road(job):
    state, road, counts, points, lines, places, cap_m, l_cap_m, quiet = job
    axis, report = Axis(road, points, lines), []
    for c in counts:
        if c['km'] is None and c.get('place_xy'):
            m, d = axis.nearest_m(Point(c['place_xy'])) if axis.pieces else (None, 1e9)
            c['km'] = m / 1000 if d < c.get('within', 1500) else None
    drawn = draw(state, road, counts, axis, places, cap_m, l_cap_m, quiet, report)
    whole = sum(m1 - m0 for m0, m1, _ in axis.pieces)
    return state, road, drawn, report, whole, (points[-1][0] - points[0][0]) if points else 0


def cut_by(features, over, which):
    """Take the roads under the lines `over` away from the features that `which` picks; returns the metres removed. Nothing left: geometry None."""
    cover = unary_union([transform(TO_M, shape(f['geometry'])).buffer(25, cap_style='flat') for f in over])
    gone = 0
    for f in features:
        if not which(f['properties']): continue
        g = transform(TO_M, shape(f['geometry']))
        if not cover.intersects(g): continue
        rest = g.difference(cover)
        parts = [q for q in getattr(rest, 'geoms', [rest]) if q.geom_type == 'LineString' and q.length > 60]
        cut = g.length - sum(q.length for q in parts)
        if cut > 60: f['geometry'] = to_geojson(parts) if parts else None; gone += cut
    return gone


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--carinthia', nargs=2, required=True)
    for k in ('tyrol', 'tyrol-hours', 'ece', 'gip', 'osm', 'places', 'upper', 'output', 'upper-output'): ap.add_argument('--' + k, required=True)
    ap.add_argument('--report')
    ap.add_argument('--cap-km', type=float, default=15.0)
    ap.add_argument('--l-cap-km', type=float, default=5.0)
    ap.add_argument('--quiet', type=int, default=3000, help='L road counters up to this value run on to the next town or busy road, however far')
    ap.add_argument('--busy', nargs='+', required=True, help='Austrian traffic files of the map (all states and the noise roads): where L roads with 5,000 vehicles or more are')
    ap.add_argument('--extend', nargs='*', default=[], help='GeoJSON of other states whose L road counters get the new stretch, written to the folder of --output')
    a = ap.parse_args()
    counts = read_carinthia(a.carinthia)
    tyrol = read_tyrol(a.tyrol)
    counts += tyrol + read_tyrol_hours(a.tyrol_hours, {c['station'] for c in tyrol})
    upper = json.load(open(a.upper, encoding='utf-8'))
    held = [(f['properties']['road'], NO_KM.get(str(f['properties']['station'])) or km_of(f['properties']['stationKm'])) for f in upper['features']]
    ece = read_ece(a.ece)
    used = [e for e in ece if e['state'] != 'Oberösterreich' or not any(r == e['road'] and k is not None and e['lo'] <= k <= e['hi'] for r, k in held)]
    counts += used
    print('values read:', dict(collections.Counter(c['state'] for c in counts)), '| Upper Austrian 2020 sections with a newer counter:', len(ece) - len(used))
    villages = collections.defaultdict(list)
    centres = []
    for name, kind, lon, lat in json.load(open(a.places, encoding='utf-8')):
        xy = TO_M(lon, lat); villages[name].append(xy)
        if kind in ('village', 'town', 'city'): centres.append((*xy, kind != 'village'))
    centre_tree = cKDTree([c[:2] for c in centres])
    extend = {a.upper: upper, **{path: json.load(open(path, encoding='utf-8')) for path in a.extend}}
    for path, d in extend.items():
        state = next(v for k, v in {'lower': 'Niederösterreich', 'upper': 'Oberösterreich', 'salzburg': 'Salzburg'}.items() if k in os.path.basename(path))
        for i, f in enumerate(d['features']):
            p = f['properties']
            if p['network'] != 'L' or p.get('kind') == 'noise': continue
            g = transform(TO_M, shape(f['geometry']))
            g = max(g.geoms, key=lambda q: q.length) if g.geom_type != 'LineString' else g
            mid = g.interpolate(.5, normalized=True)              # the counter: its old stretch ran 500 m each way
            counts.append(dict(state=state, road=p['road'], km=None, place_xy=(mid.x, mid.y), within=60, name=p['stationName'], station=str(p['station']), average=p['average'], old=(path, i)))

    ways = read_osm(a.osm)
    plain_l = lambda road: re.sub(r'^LR', 'L', re.sub(r'\s', '', road))
    busy = [(plain_l(f['properties']['road']), transform(TO_M, shape(f['geometry']))) for path in a.busy
            for f in json.load(open(path, encoding='utf-8'))['features'] if f['properties']['average'] >= 5000]
    busy_tree = STRtree([g for _, g in busy])
    is_busy = lambda r, h, l: h == 'motorway_link' or any(x[0] in 'BP' for x in r) or bool(r) and any(
        busy[i][0] in r for i in busy_tree.query(l.interpolate(.5, normalized=True), 'dwithin', 150))
    ways = [(r, h, l, is_busy(r, h, l)) for r, h, l in ways]
    tree = STRtree([w[2] for w in ways])
    points = read_points(a.gip)
    by_road = collections.defaultdict(list)
    # Carinthia has L and LR roads with the same number (L 62 and LR 62 are different roads). A few LR roads of the count
    # are plain L roads in GIP (LR 61 Laßnitzer Straße): then the number whose kilometres hold the count is taken.
    reach = {}
    for pts in points[OWNER['Kärnten']].values():
        for p in pts:
            if p[3]: reach[p[3]] = (min(p[0], reach.get(p[3], (p[0], 0))[0]), max(p[0], reach.get(p[3], (0, p[0]))[1]))
    holds = lambda road, c: road in reach and reach[road][0] - .3 <= c['km'] <= reach[road][1] + .3
    for c in counts:
        plain = re.sub(r'^LR', 'L', c['road'])
        by_road[c['state'], plain if plain != c['road'] and not holds(c['road'], c) and holds(plain, c) else c['road']].append(c)
    jobs, report = [], []

    def surroundings(pts):
        spots, reach_m = [Point(p[1:]) for p in pts], [400.0] * len(pts)
        for p, q in zip(pts, pts[1:]):                          # where the points are far apart (Lower Austria), also the road between them
            if 700 < math.dist(p[1:], q[1:]) <= 1.1 * (q[0] - p[0]) <= 7000: spots.append(LineString([p[1:], q[1:]])); reach_m.append(max(400, .3 * spots[-1].length))
        near = sorted(set(tree.query(spots, 'dwithin', reach_m)[1].tolist()))
        by = sorted({i for hit in centre_tree.query_ball_point([c for g in spots for c in g.segmentize(1000).coords], 1500) for i in hit})
        return [ways[i] for i in near], [centres[i] for i in by]
    for state, owner in {**OWNER, **OTHERS}.items():
        found = chains_by_road(points[owner], tree, ways, [r for s, r in by_road if s == state])
        for (s, road), cs in sorted(by_road.items()):
            if s != state: continue
            pts = found.get(road)
            if not pts:
                report += [(state, c['station'], c['name'], f'no kilometre points for {road}', 'left out') for c in cs]; continue
            for c in cs:
                if isinstance(c.get('place'), str) and villages.get(c['place']):
                    c['place_xy'] = min(villages[c['place']], key=lambda v: min(math.dist(v, p[1:]) for p in pts))
            jobs.append((state, road, cs, pts, *surroundings(pts), a.cap_km * 1000, a.l_cap_km * 1000, a.quiet))
    feats, km, longer, tips = [], collections.Counter(), collections.defaultdict(list), []
    with ProcessPoolExecutor(4) as pool:
        for state, road, drawn, rep, whole, official in pool.map(_road, jobs, chunksize=4):
            report += rep
            if official and whole < .97 * official: report.append((state, road, '', f'road line for {whole / 1000:.1f} of {official / 1000:.1f} km', 'gaps'))
            for c, main_road, parts in drawn:
                L = sum(p.length for p in parts)
                far = round(c['far'] / 1000, 1)
                tips += [(c, state, *tip) for tip in c.get('tips', [])]
                if 'old' in c:
                    f = extend[c['old'][0]]['features'][c['old'][1]]; f['geometry'] = to_geojson(parts); f['properties'].update(drawn='junction', stretchKm=round(L / 1000, 2), farKm=far); longer[state].append(L / 1000); continue
                net = c['road'][0]
                at = Point(c['xy']) if c.get('xy') else None
                p = {k: c.get(k) for k in ('road', 'station', 'countType', 'trafficYear', 'average', 'heavyCount', 'workday', 'workday_heavy', 'weekend', 'weekend_heavy', 'kind', 'source')}
                p.update(country='AT', region=state, roadDisplay=re.sub(r'^(\D+)', r'\1 ', c['road']), network=net, stationName=c['name'], stationKm=round(c['m'] / 1000, 3),
                         drawn='section' if 'lo' in c else 'carinthia' if state == 'Kärnten' else 'half' if main_road else 'junction',
                         sectionKm=f"{c['lo']:.1f}–{c['hi']:.1f}" if 'lo' in c else None, stretchKm=round(L / 1000, 2), at=[round(v, 5) for v in TO_DEG(at.x, at.y)] if at else None)
                if p['drawn'] == 'junction': p['farKm'] = far
                feats.append({'type': 'Feature', 'properties': {k: v for k, v in p.items() if v is not None}, 'geometry': to_geojson(parts)})
                km[state, net] += L / 1000

    # Quiet values that go on in the next state
    lines_drawn = [f for path in a.busy for f in json.load(open(path, encoding='utf-8'))['features']] + feats + [f for d in extend.values() for f in d['features']]
    widened = [transform(TO_M, shape(f['geometry'])).buffer(25) for f in lines_drawn]
    chain_of = [(owner, k, p) for owner in {**OWNER, **OTHERS}.values() for k, pts in points[owner].items() for p in pts]
    chain_tree, state_of = cKDTree([p[1:3] for _, _, p in chain_of]), {o: s for s, o in {**OWNER, **OTHERS}.items()}
    crossed = []
    for c, state, gone, tip in sorted(tips, key=lambda t: t[2]):
        own = {**OWNER, **OTHERS}[state]
        found, options = {(chain_of[i][0], chain_of[i][1]) for i in chain_tree.query_ball_point(tip, 700) if chain_of[i][0] != own}, []
        for owner in {o for o, _ in found}:
            numbers = {x for i in tree.query(Point(tip), 'dwithin', 700) for x in ways[i][0] if x[0] == 'L'}
            for road, pts in chains_by_road(points[owner], tree, ways, numbers).items():
                if min(math.dist(tip, p[1:]) for p in pts) > 700: continue
                near, places = surroundings(pts)
                axis = Axis(road, pts, near)
                go = beyond_border(tip, axis, axis.villages(places), STRtree(widened)) if axis.pieces else None
                if go: options.append((min(q.distance(Point(tip)) for q in go[0]), state_of[owner], road, *go))
        if not options: continue
        _, other, road, parts, L = min(options, key=lambda o: o[:3])
        widened += [q.buffer(25) for q in parts]
        crossed.append((c['station'], c['name'], c['average'], state, other, road, round(L / 1000, 1), round((gone + L) / 1000, 1)))
        km[other + ' from ' + state, 'L'] += L / 1000
        old = extend[c['old'][0]]['features'][c['old'][1]]['properties'] if 'old' in c else c
        year = old.get('trafficYear') or 2025                    # the files of Lower Austria and Salzburg name no year: both are 2025
        p = {k: old.get(k) for k in ('station', 'countType', 'average', 'heavyCount', 'workday', 'workday_heavy', 'weekend', 'weekend_heavy', 'kind')}
        p.update(road=road, trafficYear=year, source=c.get('source') or SOURCES[state], country='AT', region=other, roadDisplay=re.sub(r'^(\D+)', r'\1 ', road), network='L',
                 stationName=c['name'], drawn='border', fromRegion=state, fromRoad=re.sub(r'^(\D+)', r'\1 ', c['road']), stretchKm=round(L / 1000, 2), farKm=round((gone + L) / 1000, 1))
        feats.append({'type': 'Feature', 'properties': {k: v for k, v in p.items() if v is not None}, 'geometry': to_geojson(parts)})
    print('across a state border:', len(crossed)); [print('  ', x) for x in crossed]
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('drawn:', {f'{s} {n}': round(v) for (s, n), v in km.items()}, dict(collections.Counter(f['properties']['region'] for f in feats)), '| left out:', sum(r[4] == 'left out' for r in report))

    print('L road counters of other states, km drawn:', {s: (len(v), round(sum(v)), f'median {statistics.median(v):.1f}') for s, v in longer.items()})
    for path, d in extend.items():
        if path == a.upper: continue
        # a noise-mapping stretch ends where a counter line now covers the road
        gone = cut_by(d['features'], [f for f in d['features'] if f['properties'].get('drawn') == 'junction'], lambda p: p.get('kind') == 'noise')
        d['features'] = [f for f in d['features'] if f.get('geometry')]
        print(f'{os.path.basename(path)}: {gone / 1000:.1f} km of noise-mapping lines replaced by counters')
        json.dump(d, open(os.path.join(os.path.dirname(a.output), os.path.basename(path)), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    gone = cut_by(upper['features'], [f for f in feats if f['properties']['region'] == 'Oberösterreich'], lambda p: p.get('network') == 'B')
    lost = [f['properties']['stationName'] for f in upper['features'] if not f.get('geometry')]
    if lost: raise SystemExit(f'counters without any road left: {lost}')
    json.dump(upper, open(a.upper_output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'Upper Austria: {gone / 1000:.0f} km of counter lines now show a 2020 section instead')
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['state', 'station', 'name', 'problem', 'outcome']); w.writerows(report)


if __name__ == '__main__':
    main()

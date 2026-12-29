"""Clues for Austria (L roads) and Poland (county roads): clues.py with other sources. See README.md, "Austria and Poland".

Usage: clues_austria_poland.py <work folder of the country> <folder with the map's data files> at|pl <extra>
<extra>  at: the folder with the counts before prepare_data.py (V29.16's data/ and west/austria_west_traffic.geojson of
         build_austria_west.py, which keeps the position of each counter)
         pl: the counts of Krakow county as JSON rows [lon, lat, vehicles a day, ...]; not in this repository
"""
import json, multiprocessing, os, pickle, re, sys
from collections import defaultdict

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.spatial import cKDTree

work, data, MODE, EXTRA = sys.argv[1:5]
LIVE, WEST = EXTRA, os.path.join(EXTRA, 'west', 'austria_west_traffic.geojson')
PART = 1000  # metres
to_metres = Transformer.from_crs(4326, 3035, always_xy=True).transform
at = lambda name: os.path.join(work, name)

G = pickle.load(open(at('graph.pkl'), 'rb'))
E, XY, NODES, UV = G['E'], G['xy'], G['nodes'], G['uv']
LENGTH, CLASS = E[:, 2], E[:, 5].astype(int)
raw = np.fromfile(at('flow.bin')); m = len(E)
TRIPS, BEHIND = raw[:3 * m].reshape(m, 3), raw[3 * m:]
tag = lambda e, k: G['tags'][G['way'][e]][k]
plain = lambda r: re.sub(r'^0+', '', re.sub(r'\W|^(III|II|I)/', '', str(r))).upper()
REFS = [{plain(x) for x in re.split('[;,]', tag(e, 1) or '') if x} for e in range(m)]


def lines_of(g):
    return [np.c_[to_metres(*np.array(c)[:, :2].T)] for c in ([g['coordinates']] if g['type'] == 'LineString' else g['coordinates']) if len(c) > 1]


def features(path): return json.load(open(path, encoding='utf8'))['features']


def clip(lines, p, reach=1000):
    c = shapely.Point(p).buffer(1); out = []
    best = min(lines, key=lambda l: shapely.LineString(l).distance(shapely.Point(p))); l = shapely.LineString(best); s = l.project(shapely.Point(p))
    from shapely.ops import substring
    g = substring(l, max(0, s - reach), min(l.length, s + reach)); return [np.array(g.coords)] if g.length > 30 else lines


def read_sections():
    if MODE == 'pl':
        for f in features(os.path.join(data, 'poland_traffic_2025.geojson')):
            p = f['properties']; yield 'PL', 'II', p['road'], p['average'], p['heavyCount'], p['gpr_id'], lines_of(f['geometry'])
        return
    # main roads: every B road of the map (counts and noise map)
    for n in ('burgenland_traffic_2023', 'lower_traffic_2025', 'salzburg_traffic_2025', 'upper_traffic', 'west_traffic', 'noise_roads'):
        for f in features(os.path.join(data, f'austria_{n}.geojson')):
            p = f['properties']
            if p['network'] != 'L': yield 'AT', 'II', p['road'], p['average'], p['heavyCount'], n, lines_of(f['geometry'])
    # L roads: the true section, or about 1 km each way from the counter
    for n in ('burgenland_traffic_2023', 'lower_traffic_2025', 'salzburg_traffic_2025', 'upper_traffic'):
        for k, f in enumerate(features(os.path.join(LIVE, f'austria_{n}.geojson'))):
            p = f['properties']
            if p['network'] == 'L': yield 'AT', 'III', p['road'], p['average'], p['heavyCount'], f'{n}{k}', lines_of(f['geometry'])
    for k, f in enumerate(features(WEST)):
        p = f['properties']
        if p['network'] != 'L' or p['drawn'] == 'border': continue
        l = lines_of(f['geometry']); yield 'AT', 'III', p['road'], p['average'], p['heavyCount'], f"{p['region']}{k}", clip(l, to_metres(*p['at'])) if 'at' in p else l


def map_lines():
    """Everything the map already shows on small roads."""
    if MODE == 'at':
        for n in ('burgenland_traffic_2023', 'lower_traffic_2025', 'salzburg_traffic_2025', 'upper_traffic', 'west_traffic', 'noise_roads'):
            for f in features(os.path.join(data, f'austria_{n}.geojson')): yield f['properties']['road'], lines_of(f['geometry'])


def points_along(line, spacing, least=1):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]; n = max(least, int(d[-1] // spacing))
    t = (np.arange(n) + .5) * d[-1] / n
    return np.c_[np.interp(t, d, line[:, 0]), np.interp(t, d, line[:, 1])]


# ---------------- counted sections on the road network
sampled = [points_along(XY[n], 40) for n in NODES]
piece_at = np.repeat(np.arange(m), [len(s) for s in sampled]); near_piece = cKDTree(np.concatenate(sampled))
covered = np.zeros(m, bool)
units = []  # country, class, road, count, heavy, id, points, road piece per point, counted
for country, cls, road, count, heavy, sid, lines in read_sections():
    q = np.concatenate([points_along(l, 60, 3) for l in lines]); es, keep = [], []
    for k, (D, I) in enumerate(zip(*near_piece.query(q, k=12, distance_upper_bound=60))):
        close = [(d, piece_at[i]) for d, i in zip(D, I) if np.isfinite(d)]
        same = [c for c in close if plain(road) in REFS[c[1]]]
        if not close: continue
        es.append((same or close)[0][1]); keep.append(k); covered[es[-1]] = True
        for d, e in same:
            if d < 25: covered[e] = True
    if es: units.append((country, cls, str(road), count, heavy, sid, q[keep], np.array(es), True))

for road, lines in map_lines():
    q = np.concatenate([points_along(l, 60, 3) for l in lines])
    for D, I in zip(*near_piece.query(q, k=12, distance_upper_bound=30)):
        for d, i in zip(D, I):
            if np.isfinite(d) and plain(road) in REFS[piece_at[i]]: covered[piece_at[i]] = True

# ---------------- uncounted class III links
if MODE == 'at':
    third = np.array([any(re.fullmatch(r'LR?\d+[A-Z]?', r) for r in rs) and 2 <= c <= 6 for rs, c in zip(REFS, CLASS)])
    joins = np.array([bool(r) for r in REFS])
else:
    county = np.array([any(re.fullmatch(r'\d{4}[A-Z]', r) for r in rs) for rs in REFS]); link = E[:, 8] > 0
    big = np.array([any(re.fullmatch(r'[AS]?\d{1,3}[A-Z]?', r) for r in rs) for rs in REFS])
    third = ((CLASS == 4) | county) & ~big & ~link; joins = third | big | (CLASS <= 3)
    REFS = [frozenset() if t else r for t, r in zip(third, REFS)]
print('third km', LENGTH[third].sum() / 1000, 'covered', LENGTH[third & covered].sum() / 1000)
numbered = defaultdict(list)
for e in np.where(joins)[0]:
    numbered[UV[e, 0]].append(e); numbered[UV[e, 1]].append(e)
seen = np.zeros(m, bool); chains = []
for first in np.where(third)[0]:
    if seen[first]: continue
    seen[first] = True; chain = [first]
    for side in (0, 1):
        e, v = first, UV[first, side]
        while True:
            onward = [x for x in numbered[v] if x != e]
            if len(onward) != 1 or seen[onward[0]] or not third[onward[0]] or REFS[onward[0]] != REFS[first]: break
            e = onward[0]; seen[e] = True; chain = chain + [e] if side else [e] + chain
            v = UV[e, 1] if UV[e, 0] == v else UV[e, 0]
    chain = np.array(chain)
    if MODE == 'pl': chains.append(chain)
    if covered[chain] @ LENGTH[chain] > .4 * LENGTH[chain].sum(): continue
    pts = [points_along(XY[NODES[e]], 60) for e in chain]
    units.append(('', 'III', min(REFS[first], default=''), np.nan, np.nan, f'link{len(units)}', np.concatenate(pts), np.repeat(chain, [len(p) for p in pts]), False))


if MODE == 'pl':  # Krakow county: counted points, about 1 km each way on their own road
    sys.setrecursionlimit(10000); chain_of = {}
    for i, c in enumerate(chains):
        for e in c: chain_of[e] = i
    out = defaultdict(int); tp = np.concatenate([sampled[e] for e in np.where(third)[0]]); te = np.repeat(np.where(third)[0], [len(sampled[e]) for e in np.where(third)[0]]); T3 = cKDTree(tp)
    ord_ = {e: k for k, e in enumerate(piece_at)}
    for k, r in enumerate(json.load(open(EXTRA))):
        p = np.array(to_metres(r[0], r[1])); d, i = T3.query(p); d2, i2 = near_piece.query(p); e2 = piece_at[i2]
        out['no'] += r[2] is None
        if r[2] is None: continue
        if d > 60:
            out['far from tertiary, nearest class', int(CLASS[e2])] += 1
            if d2 > 60: continue
            chain = [e2]  # a county road that OpenStreetMap shows as a smaller street
        else: chain = chains[chain_of[te[i]]]; out['tertiary'] += 1
        P = []; PE = []
        for e in chain:
            l = XY[NODES[e]]
            if P and np.hypot(*(P[-1][-1] - l[0])) > np.hypot(*(P[-1][-1] - l[-1])): l = l[::-1]
            elif not P and len(chain) > 1:
                n = XY[NODES[chain[1]]]
                if min(np.hypot(*(l[0] - n[0])), np.hypot(*(l[0] - n[-1]))) < min(np.hypot(*(l[-1] - n[0])), np.hypot(*(l[-1] - n[-1]))): l = l[::-1]
            x = points_along(l, 60); P.append(x); PE += [e] * len(x)
        P = np.concatenate(P); PE = np.array(PE); c = np.argmin(np.hypot(*(P - p).T)); sl = slice(max(0, c - 16), c + 17)
        units.append(('PL', 'III', 'KR', r[2], r[6] + r[7], f'kr{k}', P[sl], PE[sl], True))
    print(dict(out))

# ---------------- parts
def parts(points, pieces):
    """Splits a unit into runs of about 1 km that never cut a road piece in two."""
    metres = np.arange(len(points)) * 60
    n = int(metres[-1] // PART)
    if n < 2: return []
    which = np.minimum((metres / (metres[-1] / n)).astype(int), n - 1)
    for e in np.unique(pieces): which[pieces == e] = which[np.argmax(pieces == e)]
    return [np.where(which == k)[0] for k in np.unique(which)]


jobs = []  # unit, points, road pieces, whole?
for k, u in enumerate(units):
    jobs.append((k, u[6], u[7], True))
    if u[1] == 'III': jobs += [(k, u[6][i], u[7][i], False) for i in parts(u[6], u[7])]

# ---------------- clues
Z = np.load(at('zones.npz')); zones, people = cKDTree(Z['xy']), Z['pop']
towns = [cKDTree(Z['xy'][Z['place'] > size]) for size in (10000, 50000, 100000)]
H = np.load(at('buildings.npz')); homes, home_size, business = cKDTree(H['xy'][H['w'] > 0]), H['w'][H['w'] > 0], cKDTree(H['xy'][H['i'] > 0])


def clues(k, q, es, whole):
    country, cls, road, count, heavy, uid, _, _, counted = units[k]
    middle = q[len(q) // 2]; km = max(len(q) * .06, .3); some = q[::max(1, len(q) // 12)]; mid = es[len(es) // 2]
    d, i = zones.query(middle, k=60); p = people[i]; f = TRIPS[es]
    near = np.unique(np.concatenate([np.array(x, int) for x in homes.query_ball_point(some, 150)]))
    shops = len(set().union(*map(set, business.query_ball_point(some, 300))))
    limits = E[es, 9][E[es, 9] > 0]; surface = tag(mid, 3); number = lambda v: pd.to_numeric(v, errors='coerce')
    return dict(
        unit=k, whole=whole, country=country, cls=cls, road=road, count=count, heavy=heavy, uid=uid, counted=counted, x=middle[0], y=middle[1], km=len(q) * .06,
        # modelled trips: short, medium, and drawn to big towns
        f0=np.log1p(np.median(f[:, 0])), f1=np.log1p(np.median(f[:, 1])), f2=np.log1p(np.median(f[:, 2])),
        f0max=np.log1p(f[:, 0].max()), f1max=np.log1p(f[:, 1].max()), f1min=np.log1p(f[:, 1].min()),
        # dead end: people behind it
        behind=np.log1p(np.median(BEHIND[es])), bridge=(BEHIND[es] < 1e8).mean(),
        # the road
        hw=np.median(CLASS[es]), urban=E[es, 6].mean(), bends=E[es, 7].mean(), speed=(LENGTH[es] / E[es, 3] * .06).mean(), limit=limits.max() if len(limits) else np.nan,
        lanes=number(tag(mid, 4)), width=number(tag(mid, 5)), asphalt=np.nan if not surface else float(surface == 'asphalt'),
        # what is around it
        homes_km=len(near) / km, homes=np.log1p(home_size[near].sum()), business_km=shops / km,
        p3=np.log1p(p[d < 3000].sum()), p6=np.log1p(p[d < 6000].sum()), pull=np.log1p((p / (1 + d / 1000) ** 1.5).sum()), biggest=np.log1p(p[:12].max()), nearest=np.log1p(p[0]),
        d10=towns[0].query(middle)[0], d50=towns[1].query(middle)[0], d100=towns[2].query(middle)[0])


def clues_of(i): return clues(*jobs[i])


# Forked processes share the road network instead of each getting a copy.
with multiprocessing.get_context('fork').Pool() as pool:
    D = pd.DataFrame(pool.map(clues_of, range(len(jobs)), chunksize=200))

# ---------------- clues from the counts of class I and II roads
main = [u for u in units if u[1] != 'III']; counts = np.log1p(np.array([u[3] for u in main], float))
owner = np.repeat(np.arange(len(main)), [len(u[6]) for u in main]); main_points = cKDTree(np.concatenate([u[6] for u in main]))
rows_main = D[D.cls != 'III']; ratio = counts - rows_main.f1.values; centres = cKDTree(rows_main[['x', 'y']].values)
D = D[D.cls == 'III'].copy(); jobs = [j for j in jobs if units[j[0]][1] == 'III']


def main_road_clues(q, x, y):
    touch = np.unique(owner[np.unique(np.concatenate([np.array(p, int) for p in main_points.query_ball_point(q[::max(1, len(q) // 40)], 120)])).astype(int)])
    d, i = main_points.query(q[[0, -1]]); end = counts[owner[i]]; near = centres.query((x, y), k=9)[1]
    return dict(touch_max=counts[touch].max() if len(touch) else np.nan, touch_min=counts[touch].min() if len(touch) else np.nan,
                end_max=end.max(), end_min=end.min(), end_far=d.max(), end_near=d.min(), ratio=np.median(ratio[near]), near_mean=counts[near].mean(), near_min=counts[near].min())


D = pd.concat([D.reset_index(drop=True), pd.DataFrame([main_road_clues(j[1], x, y) for j, x, y in zip(jobs, D.x, D.y)])], axis=1)
D['modelled'] = D.f1 + D.ratio
pickle.dump(dict(rows=D, pieces=[np.unique(j[2]) for j in jobs], covered=covered), open(at('clues.pkl'), 'wb'), -1)
print(D[D.whole].groupby('counted').agg(roads=('km', 'size'), km=('km', 'sum')), len(D), 'rows')

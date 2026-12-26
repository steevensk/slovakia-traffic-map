"""Step 3 of the "Probably not busy" estimates (see README.md): the clues for every class III road.

Counted class III sections and uncounted class III links (between junctions with numbered roads) get the same
clues. Both are also cut into parts of about 1 km, so that a busy town end does not hide in a long quiet road.
Counts of class I and II roads are used as clues, because those roads are counted everywhere. Counts of other
class III roads are never used: the test would then be easier than the real task.
Writes clues.pkl: one row per section or link ("whole") and per part, with the road pieces each one covers.
"""
import json, multiprocessing, os, pickle, re, sys
from collections import defaultdict

import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from scipy.spatial import cKDTree

work, data = sys.argv[1], sys.argv[2]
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


def read_sections():
    for name, country, keys in (('slovakia_traffic_2022_2023', 'SK', 'crstu'), ('czech_traffic_2025', 'CZ', ('network', 'road', 'average', 'heavyCount', 'section_id'))):
        for f in json.load(open(os.path.join(data, name + '.geojson'), encoding='utf8'))['features']:
            p = f['properties']; yield (country, *[p[k] for k in keys], lines_of(f['geometry']))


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

# ---------------- uncounted class III links
third = np.array([any(re.fullmatch(r'\d{4,6}[A-Z]?', r) for r in rs) and 3 <= c <= 6 for rs, c in zip(REFS, CLASS)])
numbered = defaultdict(list)
for e in np.where([bool(r) for r in REFS])[0]:
    numbered[UV[e, 0]].append(e); numbered[UV[e, 1]].append(e)
seen = np.zeros(m, bool)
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
    if covered[chain] @ LENGTH[chain] > .4 * LENGTH[chain].sum(): continue
    pts = [points_along(XY[NODES[e]], 60) for e in chain]
    units.append(('', 'III', min(REFS[first]), np.nan, np.nan, f'link{len(units)}', np.concatenate(pts), np.repeat(chain, [len(p) for p in pts]), False))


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

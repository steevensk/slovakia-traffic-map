"""Step 4 of the "Probably not busy" estimates (see README.md): test on hidden counts, then mark uncounted roads.

A road is marked when a model trained on the counted class III sections is sure enough that it carries at most
LIMIT vehicles a day. "Sure enough" is a threshold found inside the training areas, so that TARGET of the marks are
right there. The test hides the counts of whole 40 km squares and repeats all of this without them.
Every part of about 1 km needs its own yes, besides the yes for the whole road.
Usage: estimate.py <work folder> <traffic data folder> <output .geojson>     (add --no-test to skip the test)
"""
import json, os, pickle, re, sys

import lightgbm as lgb
import numpy as np
import pandas as pd
import shapely
from joblib import Parallel, delayed
from pyproj import Transformer
from shapely.geometry import shape
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import GroupKFold

LIMIT, TARGET, SQUARE, CRUMB = 3000, .98, 40000, 500
work, data, out = sys.argv[1:4]
saved = pickle.load(open(os.path.join(work, 'clues.pkl'), 'rb'))
D, PIECES = saved['rows'], saved['pieces']
D['cz'] = np.where(D.country == '', np.nan, D.country == 'CZ')
CLUES = [c for c in D if c not in ('unit', 'whole', 'country', 'cls', 'road', 'count', 'heavy', 'uid', 'counted', 'x', 'y', 'km')]


def squares(d, seed=0):
    shift = np.random.RandomState(seed).rand(2) * SQUARE
    return (((d.x + shift[0]) // SQUARE) * 100000 + (d.y + shift[1]) // SQUARE).astype(int).values


def sureness(train, rows):
    """How sure two kinds of model are, on average, that each row is at most LIMIT."""
    A, B, y = train[CLUES].astype(float), rows[CLUES].astype(float), (train['count'] <= LIMIT).astype(int)
    boost = [lgb.LGBMClassifier(n_estimators=250, learning_rate=.03, num_leaves=12, min_child_samples=25, subsample=.7, subsample_freq=1,
                                colsample_bytree=.4, reg_lambda=5, verbose=-1, n_jobs=1, random_state=s).fit(A, y).predict_proba(B)[:, 1] for s in (0, 1)]
    mid = A.median()
    trees = ExtraTreesClassifier(400, min_samples_leaf=4, max_features=.4, n_jobs=1, random_state=0).fit(A.fillna(mid), y).predict_proba(B.fillna(mid))[:, 1]
    return (np.mean(boost, 0) + trees) / 2


def score(train, rows):
    """Per part: the lower of the part's and the whole road's sureness."""
    p = pd.Series(sureness(train, rows), rows.index)
    whole = p[rows.whole.values].groupby(rows.unit[rows.whole.values]).first()
    return np.minimum(p.values, rows.unit.map(whole).values)


# The parts of a road; a road under 2 km is its own only part.
def parts_only(d): return d[~d.whole | ~d.unit.isin(d.unit[~d.whole])]


def threshold(parts, s, target):
    """Lowest threshold with `target` right, both per km and per road with any mark."""
    order = np.argsort(-s); ok = (parts['count'].values <= LIMIT)[order]; km = parts.km.values[order]
    per_km = np.cumsum(ok * km) / np.cumsum(km)
    first = ~pd.Series(parts.unit.values[order]).duplicated().values
    per_road = np.cumsum(ok & first) / np.cumsum(first)
    good = np.where((np.minimum(per_km, per_road) >= target) & (np.cumsum(first) >= 40))[0]
    return s[order][good[-1]] if len(good) else 2.


def learn(rows, target):
    """Threshold from five rounds of hiding squares within `rows`."""
    s = pd.Series(0., rows.index); g = squares(rows[rows.whole])
    group = rows.unit.map(dict(zip(rows.unit[rows.whole], g)))  # parts go with their road
    for a, b in GroupKFold(5).split(rows, groups=group):
        tr, te = rows.iloc[a], rows.iloc[b]; s.iloc[b] = score(tr[tr.whole], te)
    p = parts_only(rows); return threshold(p, s[p.index].values, target)


def hidden(rows, group, a, b, targets):
    tr, te = rows.iloc[a], rows.iloc[b]; s = pd.Series(score(tr[tr.whole], te), te.index); p = parts_only(te)
    return pd.DataFrame({t: s[p.index] >= learn(tr, t) for t in targets}, index=p.index)


def test(rows, targets=(.97, TARGET, .99), rounds=3):
    jobs = []
    for seed in range(rounds):
        whole = rows[rows.whole]; group = rows.unit.map(dict(zip(whole.unit, squares(whole, seed))))
        jobs += [delayed(hidden)(rows, group, a, b, targets) for a, b in GroupKFold(8, shuffle=True, random_state=seed).split(rows, groups=group)]
    done = Parallel(-1)(jobs)
    return [pd.concat(done[8 * i:8 * i + 8]).sort_index() for i in range(rounds)]


def report(rows, results):
    p = parts_only(rows); right = p['count'] <= LIMIT; block = pd.Series(squares(p), p.index); rng = np.random.RandomState(0)
    members = [np.where(block == b)[0] for b in block.unique()]
    for t in results[0]:
        line = {}
        for name, sel in (('all', p.index), ('SK', p.index[p.country == 'SK']), ('CZ', p.index[p.country == 'CZ'])):
            m = [sel[r.loc[sel, t]] for r in results]
            line[name + ' km right'] = np.mean([p.km[i][right[i]].sum() / p.km[i].sum() for i in m])
            line[name + ' roads right'] = np.mean([right[i].groupby(p.unit[i]).first().mean() for i in m])
        km, ok, on = p.km.values, right.values, [r[t].values for r in results]
        boot = [np.mean([(km[j] * ok[j] * o[j]).sum() / (km[j] * o[j]).sum() for o in on]) for j in (np.concatenate([members[k] for k in rng.randint(0, len(members), len(members))]) for _ in range(1000))]
        i = [p.index[o] for o in on]
        line |= {'range': np.percentile(boot, [2.5, 97.5]).round(3).tolist(), 'up to 2000': np.mean([p.km[x][p['count'][x] <= 2000].sum() / p.km[x].sum() for x in i]),
                 'over 5000': np.mean([p.km[x][p['count'][x] > 5000].sum() / p.km[x].sum() for x in i]), 'km marked': np.mean([p.km[x].sum() for x in i]) / p.km.sum()}
        print(t, {k: v if isinstance(v, list) else round(float(v), 4) for k, v in line.items()})


def main_estimate(counted, uncounted):
    al = pd.concat([counted[counted.whole], uncounted[uncounted.whole]]); share = pd.Series(0., al.index)
    def fold(a, b): return al.index[b], lgb.LGBMClassifier(n_estimators=250, learning_rate=.05, num_leaves=15, min_child_samples=40, subsample=.7, subsample_freq=1, colsample_bytree=.5, verbose=-1, n_jobs=1, random_state=0).fit(al.iloc[a][LIKENESS].astype(float), al.counted.iloc[a].astype(int)).predict_proba(al.iloc[b][LIKENESS].astype(float))[:, 1]
    for i, p in Parallel(-1)(delayed(fold)(a, b) for a, b in GroupKFold(4).split(al, groups=squares(al))): share[i] = p
    # Remote: hardly any counted road is this unlike the counted ones.
    limit = share[counted[counted.whole].index].quantile(.02)
    remote = (share[uncounted[uncounted.whole].index] < limit).groupby(uncounted[uncounted.whole].unit).first()
    s = pd.Series(score(counted[counted.whole], uncounted), uncounted.index); p = parts_only(uncounted)
    marked = p[s[p.index] >= learn(counted, TARGET)].copy(); marked['remote'] = marked.unit.map(remote)
    return marked


LIKENESS = [c for c in CLUES if c != 'cz']


def borders():
    to = Transformer.from_crs(4326, 3035, always_xy=True).transform; area = {}
    for c, f in (('SK', 'slovakia'), ('CZ', 'czech_republic')):
        for l in open(os.path.join(work, f'border_{f}.txt'), encoding='utf8'):
            x = json.loads(l.strip('\x1e\n')); q = x['properties']
            if q.get('admin_level') == '2' and q.get('boundary') == 'administrative': area[c] = shapely.transform(shape(x['geometry']), to, interleaved=False)
    return area


def known_busy():
    """Czech roads with a count over LIMIT that is not on the map, because its section could not be placed."""
    c = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../docs/czech_added_moved_sections_v29_11.csv'), dtype=str)
    c = c[(c.group == 'missing') & (c.result != 'added') & (c.vehicles_per_day.astype(float) > LIMIT)]
    return {('CZ', r.upper()) for r in c.road}


def write(marked):
    G = pickle.load(open(os.path.join(work, 'graph.pkl'), 'rb')); back = Transformer.from_crs(3035, 4326, always_xy=True).transform; to = Transformer.from_crs(4326, 3035, always_xy=True).transform
    counted_lines = []; busy = known_busy()
    for f in ('slovakia_traffic_2022_2023', 'czech_traffic_2025'):
        counted_lines += [shapely.transform(shape(x['geometry']), to, interleaved=False) for x in json.load(open(os.path.join(data, f + '.geojson'), encoding='utf8'))['features']]
    tree = shapely.STRtree(counted_lines); roads = {}; seen = set()
    for r, i in zip(marked.itertuples(), marked.index):
        if (r.country, r.road) in busy: continue
        for e in PIECES[i]:
            if e in seen or saved['covered'][e]: continue
            line = shapely.LineString(G['xy'][G['nodes'][e]]); beside = tree.query(line, 'dwithin', 25)
            # A piece beside a counted line is the counted road itself, or its other carriageway.
            if len(beside) and line.intersection(shapely.union_all([shapely.buffer(counted_lines[k], 25) for k in beside])).length > .5 * line.length: continue
            seen.add(e); roads.setdefault((r.country, r.road, bool(r.remote)), []).append(line)
    # Crumbs: marked lines that together with their neighbours make less than CRUMB metres.
    loose = [l for v in roads.values() for l in v]; near = shapely.STRtree(loose).query(loose, 'dwithin', 30)
    group = connected_components(coo_matrix((np.ones(near.shape[1]), near), (len(loose), len(loose))), directed=False)[1]
    metres = np.bincount(group, [l.length for l in loose]); small = {id(l) for l, g in zip(loose, group) if metres[g] < CRUMB}
    features = []; total = {}
    for (country, road, remote), lines in sorted(roads.items()):
        merged = shapely.line_merge(shapely.union_all([l for l in lines if id(l) not in small])); merged = [l for l in shapely.get_parts(merged) if l.length >= 30]
        if not merged: continue
        km = sum(l.length for l in merged) / 1000; total[country, remote] = total.get((country, remote), 0) + km
        coords = [[[round(x, 5), round(y, 5)] for x, y in zip(*back(*shapely.get_coordinates(shapely.simplify(l, 6)).T))] for l in merged]
        features.append(dict(type='Feature', properties=dict(c=country, r=road, **({'m': 1} if remote else {})), geometry=dict(type='MultiLineString', coordinates=coords)))
    json.dump(dict(type='FeatureCollection', features=features), open(out, 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
    print('km drawn', {k: round(v) for k, v in total.items()}, 'roads', len(features), 'MB', round(os.path.getsize(out) / 1e6, 1))


if __name__ == '__main__':
    counted, uncounted = D[D.counted], D[~D.counted].copy()
    # Country by the border; what lies across it stays out.
    area = borders(); pts = shapely.points(uncounted.x, uncounted.y)
    for c, a in area.items(): shapely.prepare(a); uncounted.loc[shapely.contains(a, pts), 'country'] = c
    uncounted = uncounted[uncounted.country != '']; uncounted['cz'] = (uncounted.country == 'CZ').astype(float)
    if '--no-test' not in sys.argv: report(counted, test(counted))
    print('uncounted km', parts_only(uncounted).km.sum().round())
    write(main_estimate(counted, uncounted))

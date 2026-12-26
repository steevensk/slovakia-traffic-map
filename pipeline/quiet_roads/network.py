"""Step 1 of the "Probably not busy" estimates (see README.md): road network, buildings and settlements.

Reads from the work folder: roads.osm.pbf, places.opl, buildings_*.txt (made by run.sh).
Writes: graph.pkl (road pieces between junctions), buildings.npz, zones.npz (settlements), g.bin (input of trips.cpp).
"""
import os, pickle, re, sys

import numpy as np
import osmium
from pyproj import Transformer
from scipy.spatial import cKDTree

os.chdir(sys.argv[1])
TAGS = ['highway', 'ref', 'maxspeed', 'surface', 'lanes', 'width', 'oneway', 'junction', 'access']
CLASSES = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street']
SPEED = dict(zip(CLASSES, [125, 95, 78, 70, 58, 42, 25, 10]))
UNPAVED = ('unpaved', 'gravel', 'ground', 'dirt', 'compacted', 'fine_gravel', 'grass')
PLACES = ['city', 'town', 'village', 'hamlet', 'suburb']
HOMES = {'house': 1, 'detached': 1, 'residential': 1, 'apartments': 12, 'yes': .6, 'semidetached_house': 1, 'terrace': 1, 'bungalow': 1, 'farm': 1}
BUSINESS = {'industrial', 'warehouse', 'retail', 'commercial', 'supermarket', 'office', 'mall', 'hospital', 'factory'}
to_metres = Transformer.from_crs(4326, 3035, always_xy=True).transform


def read_roads():
    ways, ids, lonlat = [], [], []
    for o in osmium.FileProcessor('roads.osm.pbf'):
        if o.is_node():
            ids.append(o.id); lonlat.append((o.lon, o.lat))
        elif o.is_way() and 'highway' in o.tags and len(o.nodes) > 1 and o.tags.get('access') not in ('private', 'no'):
            ways.append(([o.tags.get(k) for k in TAGS], [n.ref for n in o.nodes]))
    order = np.argsort(ids)
    lonlat = np.array(lonlat)[order]
    return ways, np.array(ids)[order], np.c_[to_metres(lonlat[:, 0], lonlat[:, 1])]


def read_buildings():
    rows = []
    for name in sorted(os.listdir('.')):
        if not re.match(r'buildings_.*\.txt$', name): continue
        for line in open(name, encoding='utf8', errors='replace'):
            p = line.split(' ')
            if len(p) < 4: continue
            flats = int(p[-1]) if p[-1].strip().isdigit() else 0
            rows.append((float(p[0]), float(p[1]), min(flats, 300) if flats else HOMES.get(p[2], 0), p[2] in BUSINESS))
    a = np.array(rows, float)
    a = a[np.unique(a[:, :2].round(6), axis=0, return_index=True)[1]]  # border buildings are in both extracts
    return np.c_[to_metres(a[:, 0], a[:, 1])], a[:, 2], a[:, 3]


def homes_nearby(homes, points):
    """Homes in the 300 m x 300 m around each point."""
    key = lambda p: (p[:, 0] // 100).astype(np.int64) * 100000 + (p[:, 1] // 100).astype(np.int64)
    cells, count = np.unique(key(homes), return_counts=True)
    total = np.zeros(len(points))
    for dx in (-100, 0, 100):
        for dy in (-100, 0, 100):
            k = key(points + np.array([dx, dy])); i = np.minimum(np.searchsorted(cells, k), len(cells) - 1)
            total += np.where(cells[i] == k, count[i], 0)
    return total


def cut_at_junctions(ways, ids, xy, homes):
    refs = np.concatenate([w[1] for w in ways]); starts = np.r_[0, np.cumsum([len(w[1]) for w in ways])]
    pos = np.minimum(np.searchsorted(ids, refs), len(ids) - 1); known = ids[pos] == refs
    junction = np.bincount(pos[known], minlength=len(ids)) > 1
    junction[pos[starts[:-1]]] = junction[pos[starts[1:] - 1]] = True
    dense = homes_nearby(homes, xy)
    E, way_of, nodes_of = [], [], []
    for wi, (tags, _) in enumerate(ways):
        s = slice(starts[wi], starts[wi + 1]); P = pos[s][known[s]]
        if len(P) < 2: continue
        link = tags[0].endswith('_link'); cls = tags[0].replace('_link', '')
        limit = re.match(r'(\d+)$', tags[2] or ''); limit = int(limit[1]) if limit else 0
        v0 = SPEED[cls] * (.6 if link else 1); v0 = min(v0, limit) if limit else v0
        oneway = -1 if tags[6] == '-1' else int((tags[6] in ('yes', '1', 'true') or tags[7] == 'roundabout' or cls == 'motorway') and tags[6] != 'no')
        cuts = [0] + [i for i in range(1, len(P) - 1) if junction[P[i]]] + [len(P) - 1]
        for a, b in zip(cuts, cuts[1:]):
            piece = P[a:b + 1]; step = np.diff(xy[piece], axis=0); length = np.hypot(*step.T).sum()
            if P[a] == P[b] and length < 1: continue
            built_up = (dense[piece] >= 8).mean()
            bends = np.abs(np.diff(np.unwrap(np.arctan2(step[:, 1], step[:, 0])))).sum() / max(length, 50) * 1000
            v = v0
            if cls not in ('motorway', 'trunk'):
                v = (v * (1 - built_up) + min(v, 42) * built_up) / (1 + min(bends, 15) * .03)
            if tags[3] in UNPAVED: v = min(v, 20)
            E.append((P[a], P[b], length, length / v * .06, oneway, CLASSES.index(cls), built_up, bends, link, limit))
            way_of.append(wi); nodes_of.append(piece)
    return np.array(E, float), np.array(way_of), nodes_of


def settlements(homes, weight):
    """People per settlement. A town's people are spread over its suburbs by their homes."""
    P = []
    for line in open('places.opl', encoding='utf8'):
        tags = dict(x.split('=', 1) for x in re.search(r' T(\S*)', line)[1].split(',') if '=' in x)
        at = re.search(r' x([\d.]+) y([\d.]+)', line)
        if at and tags.get('place') in PLACES:
            P.append((float(at[1]), float(at[2]), PLACES.index(tags['place']), int(re.sub(r'\D', '', tags.get('population', '')) or 0)))
    P = np.array(P, float); xy = np.c_[to_metres(P[:, 0], P[:, 1])]; kind = P[:, 2].astype(int); stated = P[:, 3]
    d, i = cKDTree(xy).query(homes, distance_upper_bound=4000, workers=-1); near = np.isfinite(d)
    lived = np.bincount(i[near], weight[near], minlength=len(P))
    towns = np.where((kind <= 1) & (stated > 5000))[0]
    dist, nearest = cKDTree(xy[towns]).query(xy, k=5)
    owner = np.arange(len(P))
    for k in np.where(kind == 4)[0]:
        for D, j in zip(dist[k], nearest[k]):
            if D < 25 * np.sqrt(stated[towns[j]]) + 500: owner[k] = towns[j]; break
    people = np.where(stated > 0, stated, lived * 2.5)
    for town in towns:
        parts = np.where(owner == town)[0]
        if len(parts) > 1: people[parts] = stated[town] * (lived[parts] + 1) / (lived[parts] + 1).sum()
    alone = (kind == 4) & (owner == np.arange(len(P)))
    people[alone] = np.minimum(people[alone], lived[alone] * 2.5)
    return xy, people, stated


ways, ids, xy = read_roads()
bxy, weight, business = read_buildings()
np.savez('buildings.npz', xy=bxy, w=weight, i=business)
E, way_of, nodes_of = cut_at_junctions(ways, ids, xy, bxy[weight > 0])
nodes, uv = np.unique(E[:, :2].astype(np.int64), return_inverse=True); uv = uv.reshape(-1, 2)
pickle.dump(dict(E=E, way=way_of, nodes=nodes_of, uv=uv, xy=xy, tags=[w[0] for w in ways]), open('graph.pkl', 'wb'), -1)
zxy, people, stated = settlements(bxy[weight > 0], weight[weight > 0])
start = np.unique(uv[(E[:, 5] >= 2) & (E[:, 5] <= 6)])  # trips start on ordinary roads
d, j = cKDTree(xy[nodes[start]]).query(zxy); good = (people > 5) & (d < 1500)
np.savez('zones.npz', xy=zxy[good], pop=people[good], place=stated[good])
with open('g.bin', 'wb') as f:
    np.array([len(nodes), len(E), good.sum()], np.int64).tofile(f)
    uv.astype(np.int32).tofile(f); E[:, 3].tofile(f); E[:, 4].astype(np.int32).tofile(f); E[:, 2].tofile(f)
    start[j[good]].astype(np.int32).tofile(f); people[good].astype(float).tofile(f)
print(f'{len(E)} road pieces, {good.sum()} settlements with {people[good].sum() / 1e6:.1f} million people')

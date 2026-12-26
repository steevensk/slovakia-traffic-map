#!/usr/bin/env python3
"""Write pipeline/austria_surface.json: what OpenStreetMap records about the surface of the Austrian cycling routes.

pip install osmium shapely pyproj numpy
python3 pipeline/austria_surface.py --osm-dir <folder with the nine Austrian states, *.osm.pbf> --gip gip_reference_ogd.gpkg

GIP.at has the lines of the routes, but not the surface of every road. For each piece of a route (see read_gip) this looks for
the OpenStreetMap way it runs on: the nearest one within 15 m, measured at two points, where a cycle path in GIP prefers a path
and a road prefers a road. One letter per piece: p paved, g unpaved, - not recorded. build_cycling_routes.py uses it only where
GIP does not know the surface. Extracts: https://download.openstreetmap.fr/extracts/europe/austria/ (December 2026, ODbL).
Takes about 3 minutes and 6 GB of memory. Run it again when a route in cycling_routes.json gets a new stage.
"""
import argparse, json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import osmium
from shapely import distance
from shapely.geometry import LineString
from shapely.strtree import STRtree

from build_cycling_routes import ORDINARY, PAVED, read_gip, to_m

NEAR_M, CELL_M = 15, 300
NOT_FOR_BICYCLES = ('motorway', 'motorway_link', 'steps', 'construction', 'proposed', 'platform', 'raceway')
TAGS = ('highway', 'surface', 'tracktype', 'bicycle')
cell_id = lambda i, j: i * 1000003 + j


def ways_near(job):
    """The ways of one extract that have a node in one of the cells: [(tags, points in metres)]."""
    file, cells = job
    tags, lines = [], []
    fp = osmium.FileProcessor(str(file), osmium.osm.NODE | osmium.osm.WAY).with_locations('flex_mem')
    for w in fp.with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.KeyFilter('highway')):
        line = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
        if len(line) > 1 and w.tags['highway'] not in NOT_FOR_BICYCLES:
            tags.append({k: w.tags[k] for k in TAGS if k in w.tags}); lines.append(line)
    points = np.concatenate([np.array(line) for line in lines])
    points = np.column_stack(to_m.transform(points[:, 0], points[:, 1]))
    inside = np.isin(cell_id(*np.floor(points / CELL_M).astype(int).T), cells)
    ends = np.cumsum([0] + [len(line) for line in lines])
    return [(tags[k], points[a:b]) for k, (a, b) in enumerate(zip(ends, ends[1:])) if inside[a:b].any()]


def recorded(tags):
    surface = tags.get('surface', '').split(';')[0]
    if surface: return 'p' if surface in PAVED else 'g'
    return {None: '-', 'grade1': 'p'}.get(tags.get('tracktype'), 'g')


def mismatch(tags, on_path):
    """Metres added to the distance of a way that is less likely to be the one meant."""
    kind, bicycle = tags['highway'], tags.get('bicycle')
    return (5 * (on_path and kind in ORDINARY) + 4 * (not on_path and kind in ('cycleway', 'footway', 'path', 'bridleway'))
            + 5 * (kind in ('footway', 'path') and bicycle not in ('yes', 'designated')) + 8 * (bicycle == 'no'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--osm-dir', required=True, type=Path)
    ap.add_argument('--gip', required=True, type=Path)
    here = Path(__file__).parent
    a = ap.parse_args()
    stages = sorted({s for r in json.loads((here / 'cycling_routes.json').read_text(encoding='utf-8')) for s in r.get('gip', [])})
    with Pool() as pool: found = pool.starmap(read_gip, [(a.gip, s) for s in stages], chunksize=1)
    pieces = [(k, on_path, piece) for k, (_, all_pieces) in enumerate(found) for _, _, on_path, piece, _ in all_pieces]

    ends = np.floor(np.array([p[2].coords[i][:2] for p in pieces for i in (0, -1)]) / CELL_M).astype(int)
    cells = np.unique([cell_id(ends[:, 0] + i, ends[:, 1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    files = sorted(a.osm_dir.glob('*.osm.pbf'), key=lambda f: -f.stat().st_size)
    with Pool(3) as pool: ways = [w for part in pool.imap_unordered(ways_near, [(f, cells) for f in files]) for w in part]

    lines = np.array([LineString(points) for _, points in ways], dtype=object)
    first, second = (np.array([p[2].interpolate(q, normalized=True) for p in pieces]) for q in (.3, .7))
    piece, way = STRtree(lines).query(first, predicate='dwithin', distance=NEAR_M)
    off = np.maximum(distance(first[piece], lines[way]), distance(second[piece], lines[way]))
    best = {}
    for p, w, metres in zip(piece, way, off):
        score = (metres + mismatch(ways[w][0], pieces[p][1]), recorded(ways[w][0]))
        if metres <= NEAR_M and (p not in best or score < best[p]): best[p] = score
    out = {s: '' for s in stages}
    for p, (k, _, _) in enumerate(pieces): out[stages[k]] += best.get(p, (0, '-'))[1]
    (here / 'austria_surface.json').write_text(json.dumps(out, indent=0) + '\n', encoding='utf-8')
    letters = ''.join(out.values())
    print(f"{len(letters)} pieces: " + ', '.join(f"{name} {100 * letters.count(x) / len(letters):.0f}%" for x, name in (('p', 'paved'), ('g', 'unpaved'), ('-', 'not recorded'))))


if __name__ == '__main__':
    main()

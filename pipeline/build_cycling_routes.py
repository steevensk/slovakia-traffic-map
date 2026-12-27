#!/usr/bin/env python3
"""Build data/cycling_routes.geojson: the hand-picked cycling routes shown by "Long-distance cycling routes".

pip install osmium shapely pyproj numpy
python3 pipeline/build_cycling_routes.py --osm-dir <folder with *.osm.pbf> --gip gip_reference_ogd.gpkg --data V29.14-candidate/data

The routes are listed in pipeline/cycling_routes.json, chosen by Stefan on 25 December 2026. A route is an
OpenStreetMap route relation, or, for shorter paths without one of their own, a list of ways; "without" lists ways of the relation that are left out. Austrian routes ("gip": a list
of external_id in the BIKE_ROUTE layer, or of object_id where a stage has none) come from the official road graph GIP.at instead. Nothing else is added.
- A stretch used by several routes is written once, with all its routes in "r", so its line is drawn once.
- Paved forest roads count like any other when there is good evidence for the surface (Stefan, 25 December 2026).
- Gaps in a route stay gaps.
- The names in the three languages go into the result, so that a browser never shows new routes with an older list of names.
- Unpaved sections over 100 m are written as features of their own ("g": 1), which the map draws dashed; shorter ones count as part of the line.
- Paved share: from the surface tag, otherwise from tracktype, smoothness and road type. GIP: from the surface of the piece of
  BIKE_INFO under the route, where it is unknown from OpenStreetMap (austria_surface.json, made by austria_surface.py);
  a surface that neither knows counts as paved on roads and cycle paths, not on mountain bike tracks.
- "Apart" share: not on an ordinary road, or on one closed to motor traffic. GIP: only on cycle paths and lanes of their own,
  because it does not say which roads are closed; the true share can be higher.
- Busy km: ways on ordinary roads within 18 m of a counted road of the map with over 5,000 vehicles a day.
--refresh-busy works out only the busy km of the Austrian routes again, after a change of the Austrian traffic files. It needs --gip, no OSM extracts.
The file and its entry in manifest.json are written to --data. The result is a derived database under ODbL;
the Austrian lines are from GIP.at, CC BY 4.0.
"""
import argparse, hashlib, json, sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np
import osmium
from pyproj import Geod, Transformer
from shapely import from_wkb, transform
from shapely.geometry import LineString, shape
from shapely.ops import linemerge, substring
from shapely.strtree import STRtree

SIMPLIFY_M = 8      # largest shift of a line
ON_ROAD_M = 18      # a way this close to a counted road is taken to be on it
BUSY = 5000         # vehicles a day, both directions
PAVED = {'asphalt', 'paved', 'concrete', 'paving_stones', 'concrete:plates', 'concrete:lanes', 'sett', 'chipseal', 'bricks', 'metal',
         'wood', 'cobblestone', 'unhewn_cobblestone', 'cobblestone:flattened', 'rubber', 'tartan', 'acrylic'}
LINKS = ('trunk', 'primary', 'secondary', 'tertiary')
ORDINARY = {'motorway', 'unclassified', 'residential', *LINKS, *(x + '_link' for x in LINKS)}
CLOSED = {'no', 'forestry', 'agricultural', 'private'}  # motor_vehicle values that keep through traffic out
PAVED_BY_TYPE = ORDINARY | {'living_street', 'service', 'pedestrian', 'road', 'cycleway'}
to_m, to_deg = Transformer.from_crs(4326, 3035, always_xy=True), Transformer.from_crs(3035, 4326, always_xy=True)
metres = lambda g: transform(g, lambda a: np.column_stack(to_m.transform(a[:, 0], a[:, 1])))
GEOD = Geod(ellps='WGS84')
GRAVEL_KM = .1  # an unpaved section this long is drawn dashed
GIP_PIECE_M, GIP_MATCH_M = 50, 3
GIP_PAVED, GIP_UNKNOWN = {4, 6}, {-1, None}  # LUT_SURFACE in the export: 3 unpaved, 4 paved, 6 setts, 8 terrain
GIP_PATHS = {'RW', 'RWO', 'GRW_M', 'GRW_T', 'GRW_MO', 'GRW_TO', 'GRW_MOV', 'GRW_MV'}  # cycle paths, also shared with walkers


def read_osm(files, routes):
    """The members of every wanted relation (relations inside relations too) and the ways they consist of."""
    relations, ways = {}, {}
    for f in files:
        for o in osmium.FileProcessor(str(f), osmium.osm.RELATION).with_filter(osmium.filter.KeyFilter('route', 'superroute')):
            members = [(m.type, m.ref) for m in o.members]
            if len(members) >= len(relations.get(o.id, ())):  # an extract cuts what lies outside its region
                relations[o.id] = members

    def ways_of(rel, seen):
        if rel in seen: return set()
        seen.add(rel)
        out = set()
        for kind, ref in relations.get(rel, ()):
            out |= {ref} if kind == 'w' else ways_of(ref, seen) if kind == 'r' else set()
        return out
    members = {r['id']: set(r.get('ways', [])).union(*(ways_of(x, set()) for x in r.get('relations', []))) - set(r.get('without', [])) for r in routes}
    wanted = set().union(*members.values())
    for f in files:
        fp = osmium.FileProcessor(str(f), osmium.osm.NODE | osmium.osm.WAY).with_locations('flex_mem')
        for w in fp.with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.IdFilter(wanted)):
            line = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
            if len(line) > 1 and len(line) >= len(ways.get(w.id, (0, ()))[1]): ways[w.id] = (dict(w.tags), line)
    return {k: v & ways.keys() for k, v in members.items()}, ways


def read_gip(path, stage):
    """One stage of an Austrian route: its lines in degrees with the piece under each segment, and, for every piece of it, (metres, paved, on a cycle path, line, surface known)."""
    db = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    line_of = lambda blob: from_wkb(blob[8 + (0, 32, 48, 48, 64)[blob[3] >> 1 & 7]:])  # GeoPackage header, then WKB
    found = db.execute('select geom from BIKE_ROUTE where ? in (external_id, object_id) and history_status = 1', (stage,)).fetchall()
    if len(found) != 1: raise SystemExit(f'GIP route {stage}: found {len(found)} times')
    route = line_of(found[0][0])
    x0, y0, x1, y1 = route.bounds
    info = [(metres(line_of(g)), feature, surface) for g, feature, surface in db.execute(
        'select i.geom, coalesce(nullif(bike_feature_tow, \'\'), bike_feature_bkw), surface from BIKE_INFO i join rtree_BIKE_INFO_geom r on r.id = i.fid '
        'where r.maxx >= ? and r.minx <= ? and r.maxy >= ? and r.miny <= ?', (x0, x1, y0, y1))]
    tree = STRtree([i[0] for i in info])
    pieces, lines = [], []
    for line in getattr(route, 'geoms', [route]):
        degrees = [p[:2] for p in line.coords]
        length, line = GEOD.line_length(*zip(*degrees)), metres(line)
        n = max(1, round(line.length / GIP_PIECE_M))
        steps = np.hypot(*np.diff(np.asarray(line.coords)[:, :2], axis=0).T)
        lines.append((degrees, [len(pieces) + min(n - 1, int(x / line.length * n)) for x in np.cumsum(steps) - steps / 2]))
        for k in range(n):
            piece = substring(line, k / n, (k + 1) / n, normalized=True)
            ends = [piece.interpolate(q, normalized=True) for q in (.3, .7)]  # two points, so that a crossing road is not taken
            off, best = min(((max(info[i][0].distance(e) for e in ends), i) for i in tree.query(piece.buffer(GIP_MATCH_M))), default=(9e9, None))
            feature, surface = info[best][1:] if off <= GIP_MATCH_M else (None, None)
            pieces.append((length / n, surface in GIP_PAVED or (surface in GIP_UNKNOWN and feature != 'MTB'), feature in GIP_PATHS, piece, surface not in GIP_UNKNOWN))
    return lines, pieces


def unpaved_sections(units):
    """The units, {key: (points, km, paved)}, that belong to an unpaved section over GRAVEL_KM long."""
    at, seen, out = defaultdict(list), set(), set()
    keys = [k for k, u in units.items() if not u[2]]
    for k in keys:
        for p in units[k][0]: at[p].append(k)
    for k in keys:
        if k in seen: continue
        section, todo = [], [k]; seen.add(k)
        while todo:
            x = todo.pop(); section.append(x)
            for p in units[x][0]:
                for y in at.pop(p, ()):
                    if y not in seen: seen.add(y); todo.append(y)
        if sum(units[x][1] for x in section) > GRAVEL_KM: out.update(section)
    return out


def is_paved(tags):
    surface, highway = tags.get('surface', '').split(';')[0], tags.get('highway')
    if surface: return surface in PAVED
    if tags.get('tracktype'): return tags['tracktype'] == 'grade1'
    return tags.get('smoothness') in ('excellent', 'good') or highway in PAVED_BY_TYPE


class Counts:
    """The traffic data already on the map."""
    def __init__(self, data):
        self.lines, self.roads = [], []
        for d in json.loads((data / 'manifest.json').read_text(encoding='utf-8'))['datasets']:
            for f in json.loads((data / d['file']).read_text(encoding='utf-8'))['features']:
                p = f['properties']
                value = next((p[k] for k in ('average', 'aadt_motor', 's') if p.get(k) is not None), None)
                if value is None: continue
                name = str(p.get('roadDisplay') or p.get('road_display') or p.get('r') or '').lstrip('0')
                g = metres(shape(f['geometry']))
                for line in getattr(g, 'geoms', [g]): self.lines.append(line); self.roads.append((float(value), name))
        self.tree = STRtree(self.lines)

    def on(self, line):
        """(vehicles a day, road) of the counted road a way runs on, else None."""
        near = [self.tree.nearest(line.interpolate(q, normalized=True)) for q in (.2, .5, .8)]
        hits = sorted(self.roads[i] for i, q in zip(near, (.2, .5, .8)) if self.lines[i].distance(line.interpolate(q, normalized=True)) < ON_ROAD_M)
        return hits[len(hits) // 2] if len(hits) >= 2 else None


def busy_facts(busy):
    return {'busy': round(sum(busy.values()), 1), 'roads': [n for n, x in sorted(busy.items(), key=lambda x: -x[1]) if x >= .5][:3]}


def refresh_busy(a, routes):
    """Only the km on busy roads of the GIP routes, in the existing file."""
    counts, out, path = Counts(a.data), a.data / 'cycling_routes.geojson', a.data / 'manifest.json'
    d = json.loads(out.read_text(encoding='utf-8'))
    facts = {f['id']: f for f in d['routes']}
    for r in routes:
        if 'gip' not in r or r.get('relations'): continue
        busy = defaultdict(float)
        for stage in r['gip']:
            for m, _, is_path, piece, _ in read_gip(a.gip, stage)[1]:
                road = None if is_path else counts.on(piece)
                if road and road[0] > BUSY: busy[road[1]] += m / 1000
        f, new = facts[r['id']], busy_facts(busy)
        if any(f[k] != new[k] for k in new): print(f"{r['id']:>2} {r['names']['en'][:46]:46} {f['busy']} km {f['roads']} -> {new['busy']} km {new['roads']}")
        f.update(new)
    out.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    raw, manifest = out.read_bytes(), json.loads(path.read_text(encoding='utf-8'))
    manifest['cycling'].update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--osm-dir', type=Path)
    ap.add_argument('--refresh-busy', action='store_true', help='only the busy km of the Austrian routes')
    ap.add_argument('--gip', type=Path, help='gip_reference_ogd.gpkg (GIP.at), needed for the Austrian routes')
    ap.add_argument('--data', required=True, type=Path)
    ap.add_argument('--routes', type=Path, default=Path(__file__).with_name('cycling_routes.json'))
    a = ap.parse_args()
    routes = json.loads(a.routes.read_text(encoding='utf-8'))
    if a.refresh_busy: return refresh_busy(a, routes)
    if not a.osm_dir: ap.error('--osm-dir is needed')
    files = sorted(a.osm_dir.glob('*.osm.pbf'))
    members, ways = read_osm(files, routes)
    counts = Counts(a.data)
    km = {w: GEOD.line_length(*zip(*line)) / 1000 for w, (_, line) in ways.items()}

    if not a.gip and any('gip' in r for r in routes): ap.error('--gip is needed for the Austrian routes')
    unpaved = unpaved_sections({w: (line, km[w], is_paved(tags)) for w, (tags, line) in ways.items()})  # ids of ways, later also GIP segments
    surface = json.loads(Path(__file__).with_name('austria_surface.json').read_text(encoding='utf-8'))
    facts, used_by, austrian = [], defaultdict(list), defaultdict(set)  # austrian: a segment of GIP, which routes share, and its routes
    for r in routes:
        total = paved = apart = known = 0
        busy = defaultdict(float)
        for w in members[r['id']]:
            tags, line = ways[w]
            used_by[w].append(r['id'])
            total += km[w]; paved += km[w] * is_paved(tags)
            if tags.get('highway') not in ORDINARY or tags.get('motor_vehicle', tags.get('vehicle')) in CLOSED: apart += km[w]; continue
            road = counts.on(metres(LineString(line)))
            if road and road[0] > BUSY: busy[road[1]] += km[w]
        if 'gip' in r:
            stages = [read_gip(a.gip, stage) for stage in r['gip']]
            for stage, (_, pieces) in zip(r['gip'], stages):
                if len(surface.get(stage, '')) != len(pieces): raise SystemExit(f'GIP route {stage}: run austria_surface.py again')
                for k, (m, _, is_path, piece, is_known) in enumerate(pieces):
                    if not is_known and surface[stage][k] != '-': pieces[k] = (m, surface[stage][k] == 'p', is_path, piece, True)
            ends = lambda g: [tuple(np.round(g.coords[i][:2])) for i in (0, -1)]
            rough = unpaved_sections({(i, k): (ends(p[3]), p[0] / 1000, p[1]) for i, (_, pieces) in enumerate(stages) for k, p in enumerate(pieces)})
            for i, (lines, pieces) in enumerate(stages):
                for line, under in lines:
                    for p, q, k in zip(line, line[1:], under):
                        austrian[frozenset((p, q))].add(r['id'])
                        if (i, k) in rough: unpaved.add(frozenset((p, q)))
                for m, is_hard, is_path, piece, is_known in pieces:
                    total += m / 1000; paved += m / 1000 * is_hard; apart += m / 1000 * is_path; known += m / 1000 * is_known
                    road = None if is_path else counts.on(piece)
                    if road and road[0] > BUSY: busy[road[1]] += m / 1000
        if not total: raise SystemExit(f"route {r['id']}: nothing found in the sources")
        facts.append({'id': r['id'], 'names': r['names'], 'kind': r['kind'], 'km': round(total), 'paved': round(100 * paved / total), 'apart': round(100 * apart / total),
                      **busy_facts(busy), **({'note': r['note']} if 'note' in r else {}), 'osm': r.get('relations', []), **({'src': 'gip', 'known': round(100 * known / total)} if 'gip' in r else {})})
        print(f"{r['id']:>2} {r['names']['en'][:46]:46} {total:6.1f} km  paved {facts[-1]['paved']:3}%  apart {facts[-1]['apart']:3}%  busy {facts[-1]['busy']:4} km {facts[-1]['roads']}")

    stretches = defaultdict(list)
    for w, ids in used_by.items(): stretches[tuple(sorted(ids)), w in unpaved].append(metres(LineString(ways[w][1])))
    for ends, ids in austrian.items():
        if len(ends) == 2: stretches[tuple(sorted(ids)), ends in unpaved].append(metres(LineString(sorted(ends))))
    features = []
    for (ids, rough), lines in sorted(stretches.items()):
        g = linemerge(lines) if len(lines) > 1 else lines[0]
        g = transform(g.simplify(SIMPLIFY_M), lambda p: np.round(np.column_stack(to_deg.transform(p[:, 0], p[:, 1])), 5))
        parts = sorted([[round(x, 5), round(y, 5)] for x, y in line.coords] for line in getattr(g, 'geoms', [g]))
        features.append({'type': 'Feature', 'properties': {'r': list(ids), **({'g': 1} if rough else {})}, 'geometry': {'type': 'MultiLineString', 'coordinates': parts}})

    out = a.data / 'cycling_routes.geojson'
    out.write_text(json.dumps({'type': 'FeatureCollection', 'routes': facts, 'features': features}, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    raw = out.read_bytes()
    path = a.data / 'manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    manifest['cycling'] = {'file': out.name, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'routes': len(facts),
                           'source': 'OpenStreetMap contributors (ODbL), regional extracts ' + ', '.join(f.name.removesuffix('.osm.pbf') for f in files) + ('; GIP.at (CC BY 4.0), surface partly from OpenStreetMap extracts of the Austrian states' if austrian else '')}
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f"{len(facts)} routes, {sum(km[w] for w in used_by) + sum(GEOD.line_length(*zip(*e)) for e in austrian) / 1000:.0f} km of lines in {len(features)} features, {len(raw) / 1000:.0f} kB")


if __name__ == '__main__':
    main()

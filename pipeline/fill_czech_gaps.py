#!/usr/bin/env python3
"""Add missing Czech sections to a map-ready data file and move misplaced ones (since V29.11).

build_czechia.py follows the road number in OpenStreetMap. It fails where a road was renumbered
(I/3 is now II/603 beside the D3 motorway) and, on straight roads with few OSM points, where ŘSD's
section end is not within 100 m of a point. A few lines it placed, or took over from V29.1, are in a
different place than ŘSD's census map shows.

For those sections this script draws the line along any OSM road that follows ŘSD's 2020 section line
between its two ends. ŘSD's line decides the place, OSM the exact shape; the road number is only a
preference. A line is accepted when
  * ŘSD's 2020 line has about the 2025 length (rsd_fits in build_czechia.py),
  * its length is 85-120% of the official length (sections under 500 m: within 100 m),
  * it stays within 300 m of ŘSD's line,
  * at most 20% of it is motorway (roads that became a motorway are left out),
  * it does not mostly lie on a section that is already on the map.
Tier A: one road number on 80% of the line (the census number, or today's where it changed), length within 10%, within 150 m of ŘSD's line. Else B.

Misplaced = the map's line passes more than 300 m from the middle of ŘSD's line. Such a section is
redrawn, or removed if it cannot be. A section that covers the place of another one, and has room
between ŘSD's ends for both, is redrawn as well. All traffic values are copied from the workbook; other sections
are not touched.

Usage
  python pipeline/fill_czech_gaps.py --csd V2_CSD_2025_20260826.xlsx --rsd rsd_sections_2020.json \
      --osm <the 13 regional extracts>.osm.pbf --data V29.11-candidate --report cz_gaps.csv [--self-test 1000]
Then: python tools/prepare_data.py --out data --coverage-only   (in the folder of the map version)
Needs: pip install openpyxl shapely pyproj networkx scipy osmium
"""
import argparse, csv, json, math, random, re, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import networkx as nx
import numpy as np
import shapely
from shapely.geometry import LineString, shape
from shapely.ops import transform
from shapely.strtree import STRtree

from build_czechia import DAY_COLUMNS, REGIONS, SOURCE, TO_DEG, TO_M, load_rsd, read_csd, road_class, rsd_fits
from osm_roads import CONNECTOR_HIGHWAY, split_refs

HIGHWAY_COST = {'motorway': 1, 'trunk': 1, 'primary': 1, 'secondary': 1, 'tertiary': 1.1, 'unclassified': 1.6, 'residential': 2, 'living_street': 3, 'road': 2}
STEP_M = 40            # points added on long straight pieces, so a section can end there
END_M = 100            # a section end may be this far from the OSM road
MAX_DEV_M = 300
MISPLACED_M = 300
MAX_MOTORWAY = 0.2
MAX_OVERLAP = 0.4


def read_ways(path, to_m=TO_M):
    """Drivable ways of one extract: [(way id, highway, ref, [node ids], xy)] in metres (S-JTSK unless to_m says otherwise)."""
    import osmium
    fp = (osmium.FileProcessor(path, osmium.osm.NODE | osmium.osm.WAY).with_locations()
          .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.KeyFilter('highway')))
    meta, ids, lon, lat = [], [], [], []
    for w in fp:
        hw = w.tags.get('highway')
        if hw not in CONNECTOR_HIGHWAY and hw not in ('motorway', 'motorway_link'):
            continue
        first = len(ids)
        for n in w.nodes:
            if n.location.valid():
                ids.append(n.ref); lon.append(n.lon); lat.append(n.lat)
        if len(ids) - first >= 2:
            meta.append((w.id, hw, w.tags.get('ref') or '', first, len(ids)))
    xy = np.column_stack(to_m(np.array(lon), np.array(lat)))
    return [(i, hw, ref, ids[a:b], xy[a:b]) for i, hw, ref, a, b in meta]


class Roads:
    def __init__(self, extracts, ways=None):
        if ways is None:
            with Pool(4) as pool:
                ways = [w for part in pool.imap_unordered(read_ways, extracts, chunksize=1) for w in part]
        ways = {w[0]: w for w in ways}
        self.ways = [ways[i][1:] for i in sorted(ways)]
        self.tree = STRtree([LineString(w[3]) for w in self.ways])

    def graph(self, guide, road):
        """Roads near the guide line; distance from it and (with `road`) another number cost extra."""
        G, added = nx.Graph(), 0
        digits = re.match(r'\d+', road or '')
        base = digits.group() if digits else road
        for i in sorted(self.tree.query(guide.buffer(400))):
            hw, ref, ids, xy = self.ways[i]
            same = bool(road) and bool({road, base} & set(split_refs(ref)))
            nodes, pts = [ids[0]], [tuple(xy[0])]
            for k in range(len(ids) - 1):
                n = int(math.dist(xy[k], xy[k + 1]) // STEP_M) + 1
                for j in range(1, n):
                    added += 1
                    nodes.append(-added); pts.append(tuple(xy[k] + (xy[k + 1] - xy[k]) * j / n))
                nodes.append(ids[k + 1]); pts.append(tuple(xy[k + 1]))
            off = shapely.distance(shapely.points(pts), guide)
            cost = HIGHWAY_COST[hw.replace('_link', '')] * (1.3 if hw.endswith('_link') else 1) * (1.5 if road and not same else 1)
            for k, (u, v) in enumerate(zip(nodes, nodes[1:])):
                length = math.dist(pts[k], pts[k + 1])
                w = length * cost * (1 + ((off[k] + off[k + 1]) / 120) ** 2)
                if u != v and (not G.has_edge(u, v) or G.edges[u, v]['weight'] > w):
                    G.add_edge(u, v, weight=w, len=length, same=same, motorway=hw.startswith('motorway'), ref=ref)
            for n, p in zip(nodes, pts):
                if n in G:
                    G.nodes[n]['xy'] = p
        return G

    def place(self, guide, road, want, max_dev=MAX_DEV_M):
        """(line, facts, None) or (None, None, reason). road=None ignores road numbers (self-test)."""
        G = self.graph(guide, road)
        if not G:
            return None, None, 'no OSM road near the ŘSD line'
        nodes = list(G)
        xy = np.array([G.nodes[n]['xy'] for n in nodes])
        for name, pt in (('from', guide.coords[0]), ('to', guide.coords[-1])):
            d = np.hypot(*(xy - pt).T)
            near = [k for k in np.argsort(d)[:25] if d[k] <= END_M]
            if not near:
                return None, None, 'no OSM road near a section end'
            for k in near:
                G.add_edge(name, nodes[k], weight=20 * d[k] + 1)
        try:
            path = nx.shortest_path(G, 'from', 'to', weight='weight')[1:-1]
        except nx.NetworkXNoPath:
            return None, None, 'ends not connected in OSM'
        if len(path) < 2 or {'from', 'to'} & set(path):
            return None, None, 'both ends at one point'
        edges = [G.edges[e] for e in zip(path, path[1:])]
        line = LineString([G.nodes[n]['xy'] for n in path])
        refs = Counter()
        for e in edges:
            refs[e['ref']] += e['len']
        share = lambda key: sum(e['len'] for e in edges if e[key]) / line.length
        dev = line.hausdorff_distance(guide)
        ratio = line.length / want
        if not (0.85 <= ratio <= 1.2 or (want < 500 and abs(line.length - want) <= 100)):
            return None, None, f'line {line.length:.0f} m for {want:.0f} m'
        if dev > max_dev:
            return None, None, f'line strays {dev:.0f} m from the ŘSD line'
        if share('motorway') > MAX_MOTORWAY:
            return None, None, 'now a motorway'
        ref, length = refs.most_common(1)[0]
        return line, dict(dev=dev, ratio=ratio, same=share('same'), ref=ref if length >= 0.8 * line.length else ''), None


def number_now(road, facts):
    """Today's number if OSM gives this road another one: 3 -> 603. Letters are ignored (37H, 37J)."""
    m = re.fullmatch(r'(\d+)[A-Za-z]?', facts['ref'])
    return m.group(1) if m and facts['same'] < 0.2 and m.group(1) != re.match(r'\d+', road).group() else None


ROADS = RSD = None


def job(a):
    sid, road, want = a
    return sid, ROADS.place(RSD[sid], road, want)


def overlap(line, others):
    """Share of the line lying within 12 m of the other line."""
    return line.intersection(others.buffer(12)).length / line.length


def main():
    global ROADS, RSD
    ap = argparse.ArgumentParser()
    ap.add_argument('--csd', required=True); ap.add_argument('--rsd', required=True)
    ap.add_argument('--osm', nargs='+', required=True)
    ap.add_argument('--data', required=True, help='folder of the map version (with data/ and tools/)')
    ap.add_argument('--report', required=True)
    ap.add_argument('--self-test', type=int, metavar='N', help='only redraw N well-placed sections without using road numbers and compare')
    a = ap.parse_args()
    root = Path(a.data).resolve()
    sys.path.insert(0, str(root / 'tools'))
    from prepare_data import file_entry, kept_properties, slim_geometry, write_manifest

    out = root / 'data'
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    entry = next(d for d in manifest['datasets'] if d['id'] == 'CZ')
    path = out / entry['file']
    data = json.loads(path.read_text(encoding='utf-8'))
    rows = {r['section_id']: r for r in read_csd(a.csd, REGIONS) if r['sv'] is not None}
    want = {s: 1000 * (r['length_km'] or 0) for s, r in rows.items()}
    RSD = {s: g for s, g in load_rsd(a.rsd).items() if s in rows and want[s] and rsd_fits(g, want[s])}
    on_map = {f['properties']['section_id']: transform(TO_M, shape(f['geometry'])) for f in data['features']}
    off = {s: g.distance(RSD[s].interpolate(0.5, normalized=True)) for s, g in on_map.items() if s in RSD}
    misplaced = {s for s, d in off.items() if d > MISPLACED_M}
    ROADS = Roads(a.osm)

    if a.self_test:
        random.seed(4)
        good = sorted(f['properties']['section_id'] for f in data['features'] if f['properties']['confidenceTier'] == 'A' and off.get(f['properties']['section_id'], 1e9) <= 1e6)
        todo = random.sample(good, a.self_test)
        with Pool(4) as pool:
            got = [(s, r[0]) for s, r in pool.map(job, [(s, None, want[s]) for s in todo], chunksize=20) if r[0]]
        same = [overlap(line, on_map[s].buffer(28)) for s, line in got]
        print(f'self-test: {len(got)} of {len(todo)} drawn; {sum(x > .9 for x in same)} on the same road for over 90% of their length, '
              f'{sum(x > .7 for x in same)} for over 70%, {sum(x < .3 for x in same)} for under 30%')
        return

    missing = sorted(set(rows) - set(on_map))
    report, new = [], {}
    note = lambda s, group, result, detail='': report.append((group, s, rows[s]['road'], rows[s]['start'], rows[s]['end'], rows[s]['length_km'], rows[s]['sv'], result, detail))
    todo = [s for s in missing if s in RSD] + sorted(misplaced)
    with Pool(4) as pool:
        results = dict(pool.map(job, [(s, rows[s]['road'], want[s]) for s in todo], chunksize=10))
    for s in missing:
        if s not in RSD:
            note(s, 'missing', 'left out', 'no ŘSD line of about the 2025 length')
    # redrawn sections first, so that new ones are compared with corrected neighbours
    placed = {s: g for s, g in on_map.items() if s not in misplaced}
    queue = sorted(misplaced) + [s for s in missing if s in RSD]
    neighbours = set()         # sections less than 300 m off that cover the place of another one
    for s in queue:
        group = 'neighbour' if s in neighbours else 'misplaced' if s in misplaced else 'missing'
        line, facts, why = results[s]
        if line is not None:
            tree_ids = [k for k, g in placed.items() if g.intersects(line.envelope)]
            twin = next((k for k in tree_ids if overlap(line, placed[k]) > MAX_OVERLAP), None)
            if twin in RSD and twin in on_map and twin not in misplaced:
                alt = job((twin, rows[twin]['road'], want[twin]))[1]
                if alt[0] is not None and overlap(line, alt[0]) <= MAX_OVERLAP and overlap(alt[0], line) <= MAX_OVERLAP:
                    results[twin] = alt; neighbours.add(twin); misplaced.add(twin); queue.append(twin)
                    del placed[twin]
                    twin = None
            if twin:
                line, why = None, f"lies on section {twin} (road {rows[twin]['road']})"
        if line is None:
            note(s, group, 'removed' if s in misplaced else 'left out', why); continue
        placed[s] = line
        r = rows[s]
        now = number_now(r['road'], facts)
        tier = 'A' if (now or facts['same'] >= 0.8) and 0.9 <= facts['ratio'] <= 1.1 and facts['dev'] <= 150 else 'B'
        cls = road_class(r['road'])
        p = {'road': r['road'], 'roadDisplay': f"{cls}/{r['road']}", 'name': f"{r['start']} – {r['end']}", 'region': r['region'],
             'network': cls, 'section_id': s, 'average': int(r['sv']), 'heavyCount': int(r['tv']) if r['tv'] is not None else None,
             **{k: int(r['days'][k]) if r['days'][k] is not None else None for k in DAY_COLUMNS},
             'confidenceTier': tier, 'source': SOURCE, 'officialLengthKm': round(want[s] / 1000, 3)}
        if now:
            p['roadNow'] = f'{road_class(now)}/{now}'
        if r['takes_from']:
            p['note'] = f"Not counted in 2025; ŘSD uses the value of section {r['takes_from']}."
        coords = [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c) for c in line.coords)]
        geometry = slim_geometry({'type': 'LineString', 'coordinates': coords}, 1.5, 5)
        new[s] = {'type': 'Feature', 'properties': kept_properties('CZ', p), 'geometry': geometry}
        note(s, group, 'moved' if s in misplaced else 'added', f"tier {tier}" + (f"; now {p['roadNow']}" if now else '') + (f'; was {off[s]:.0f} m away' if s in misplaced else ''))

    data['features'] = [new.pop(f['properties']['section_id'], None) if f['properties']['section_id'] in misplaced else f for f in data['features']]
    data['features'] = [f for f in data['features'] if f] + list(new.values())
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    entry['features'] = len(data['features'])
    entry.update(file_entry('CZ', path))
    write_manifest(manifest, out)
    with open(a.report, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['group', 'section_id', 'road', 'start', 'end', 'length_km', 'vehicles_per_day', 'result', 'detail'])
        w.writerows(report)
    print(len(data['features']), 'sections on the map')
    for k, n in sorted(Counter((r[0], r[7]) for r in report).items()):
        print(*k, n, f'{sum(r[5] or 0 for r in report if (r[0], r[7]) == k):.0f} km')


if __name__ == '__main__':
    main()

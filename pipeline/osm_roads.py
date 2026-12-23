"""Shared helper: place official road sections on OpenStreetMap roads with the same road number.

Used by the Polish and Czech builds (and the idea behind the Hungarian line repair).

How it works
  * load_ref_ways() reads OSM ways that carry a road number (`ref`) from .osm.pbf extracts
    (pyosmium) or Geofabrik "free" shapefile zips (roads layer), in a metric CRS;
  * RoadNetwork builds one graph per road number and snaps points to it;
  * place_section() draws a section between two anchors of known chainage (km posts,
    official end points or measurement points) along the shortest path on that road's
    graph, and cuts it in proportion to chainage. When an anchor is missing on one side,
    the line is extended from the nearest anchor along the road by the chainage distance.
Nothing is invented: every output vertex is an OSM vertex or a point on an OSM segment.
"""
from __future__ import annotations
import math, re, zipfile
from collections import defaultdict

import networkx as nx
from scipy.spatial import cKDTree
from shapely.geometry import LineString
import numpy as np
import shapely
from pyproj import Transformer

SKIP_HIGHWAY = {'footway', 'cycleway', 'path', 'track', 'service', 'steps', 'pedestrian', 'bridleway', 'construction', 'proposed'}
# roads that may bridge short gaps in a numbered road (roundabouts, junctions, untagged town streets)
CONNECTOR_HIGHWAY = {'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
                     'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road'}


def substring(line, start, end, normalized=False):
    """Same result as shapely.ops.substring, but fast on lines with many points."""
    c = shapely.get_coordinates(line)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    total = d[-1]
    if normalized:
        start, end = start * total, end * total
    a, b = (min(max(0, total + t if t < 0 else t), total) for t in (start, end))
    lo, hi = min(a, b), max(a, b)
    at = lambda t: (np.interp(t, d, c[:, 0]), np.interp(t, d, c[:, 1]))
    if lo == hi:
        return shapely.Point(at(lo))
    pts = np.vstack([at(lo), c[(d > lo) & (d < hi)], at(hi)])
    return LineString(pts if a <= b else pts[::-1])


def split_refs(ref: str) -> list[str]:
    return [r.strip() for r in re.split(r'[;,]', ref or '') if r.strip()]


def load_ref_ways(sources, epsg: int, normalise=lambda r: r, connectors=None):
    """Return {road number: [list of (x, y) coordinate lists]} from .osm.pbf files or Geofabrik shp zips.

    If `connectors` is a list, every drivable way (CONNECTOR_HIGHWAY) is also appended to it.
    """
    tf = Transformer.from_crs(4326, epsg, always_xy=True).transform
    ways = defaultdict(list)
    for src in sources:
        if src.endswith('.pbf'):
            import osmium
            found, lon, lat = [], [], []
            fp = (osmium.FileProcessor(src, osmium.osm.NODE | osmium.osm.WAY).with_locations()
                  .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
                  .with_filter(osmium.filter.KeyFilter('highway')))
            for w in fp:
                hw, ref = w.tags.get('highway'), w.tags.get('ref')
                conn = connectors is not None and hw in CONNECTOR_HIGHWAY
                if hw in SKIP_HIGHWAY or not (ref or conn) or not all(n.location.valid() for n in w.nodes):
                    continue
                first = len(lon)
                for n in w.nodes:
                    lon.append(n.lon); lat.append(n.lat)
                if len(lon) - first >= 2:
                    found.append((ref, conn, first, len(lon)))
            x, y = tf(np.array(lon), np.array(lat))
            for ref, conn, i, j in found:
                cs = list(zip(x[i:j].tolist(), y[i:j].tolist()))
                for r in split_refs(ref):
                    ways[normalise(r)].append(cs)
                if conn:
                    connectors.append(cs)
        elif src.endswith('.zip'):
            import geopandas as gpd
            with zipfile.ZipFile(src) as z:
                inner = next(n for n in z.namelist() if n.endswith('gis_osm_roads_free_1.shp'))
            g = gpd.read_file(f'zip://{src}!{inner}', columns=['ref', 'fclass'])
            keep = g['ref'].notna() | (g['fclass'].isin(CONNECTOR_HIGHWAY) if connectors is not None else False)
            g = g[keep & ~g['fclass'].isin(SKIP_HIGHWAY)].to_crs(epsg)
            for ref, fc, geom in zip(g['ref'], g['fclass'], g.geometry):
                lines = [geom] if geom.geom_type == 'LineString' else list(getattr(geom, 'geoms', []))
                for ln in lines:
                    cs = [(x, y) for x, y, *_ in ln.coords]
                    if len(cs) >= 2:
                        for r in split_refs(ref if isinstance(ref, str) else ''):
                            ways[normalise(r)].append(cs)
                        if connectors is not None and fc in CONNECTOR_HIGHWAY:
                            connectors.append(cs)
        else:
            raise ValueError(f'unsupported OSM source {src}')
    return ways


def _tree(H, G, start, w):
    """Shortest-path tree from start on H by weight w: (weighted dist, metres along the path, predecessor)."""
    pred, wdist = nx.dijkstra_predecessor_and_distance(H, start, weight=w)
    glen = {start: 0.0}
    for n in sorted(wdist, key=wdist.get):
        if n != start:
            q = pred[n][0]
            glen[n] = glen[q] + G.edges[q, n]['len']
    return wdist, glen, pred


def _path_to(pred, start, n):
    out = [n]
    while out[-1] != start:
        out.append(pred[out[-1]][0])
    return out[::-1]


class RoadNetwork:
    """Graph per road number. With connectors, nearby drivable roads are added at a cost
    penalty, so short gaps in the numbered road (roundabouts, junctions, town streets
    without the number) can be bridged; path_share() reports how much of a path is off the
    numbered road."""

    def __init__(self, ways, connectors=None, penalty=8.0, corridor=120.0, cell=1000.0):
        self.ways, self.penalty, self.corridor, self.cell = ways, penalty, corridor, cell
        self._g = {}
        self.grid = defaultdict(list)
        self.connectors = connectors or []
        for i, cs in enumerate(self.connectors):
            for key in {(int(x // cell), int(y // cell)) for x, y in cs}:
                self.grid[key].append(i)

    def graph(self, road):
        if road not in self._g:
            G = nx.Graph()
            ref_pts = []
            for cs in self.ways.get(road, []):
                ref_pts += cs
                for p, q in zip(cs, cs[1:]):
                    if p != q:
                        L = math.dist(p, q)
                        G.add_edge(p, q, weight=L, len=L, ref=True)
            if self.connectors and ref_pts:
                tree = cKDTree(ref_pts)
                cand = set()
                for key in {(int(x // self.cell), int(y // self.cell)) for x, y in ref_pts}:
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            cand.update(self.grid.get((key[0] + dx, key[1] + dy), ()))
                for i in cand:
                    cs = self.connectors[i]
                    d, _ = tree.query(cs)
                    if min(d) > self.corridor:
                        continue
                    for p, q in zip(cs, cs[1:]):
                        if p != q and not G.has_edge(p, q):
                            L = math.dist(p, q)
                            G.add_edge(p, q, weight=L * self.penalty, len=L, ref=False)
            nodes = [n for n in G.nodes if any(G.edges[n, m]['ref'] for m in G.neighbors(n))]
            self._g[road] = (G, nodes, cKDTree(nodes) if nodes else None)
        return self._g[road]

    def off_ref_share(self, road, path):
        G = self.graph(road)[0]
        tot = off = 0.0
        for p, q in zip(path, path[1:]):
            L = math.dist(p, q); tot += L
            if not G.edges[p, q]['ref']:
                off += L
        return off / tot if tot else 0.0

    def snap(self, road, pt, maxd):
        """Nearest graph node to pt (x, y) within maxd metres, or None."""
        G, nodes, tree = self.graph(road)
        if tree is None:
            return None, None
        d, i = tree.query(pt)
        return (nodes[i], d) if d <= maxd else (None, d)

    def path(self, road, a, b):
        G = self.graph(road)[0]
        try:
            return nx.shortest_path(G, a, b, weight='weight')
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return None

    def ref_graph(self, road):
        G = self.graph(road)[0]
        return nx.subgraph_view(G, filter_edge=lambda u, v: G.edges[u, v]['ref'])

    def extend(self, road, start, away_from, length):
        """Walk about `length` metres along the numbered road from node `start`, heading away
        from node `away_from` (any direction if None). Falls back to bridging gaps with
        connector roads if the numbered road alone is too short."""
        G = self.graph(road)[0]
        for H, w in ((self.ref_graph(road), 'len'), (G, 'weight')):
            if start not in H:
                continue
            wdist, glen, pred = _tree(H, G, start, w)
            if away_from is not None and away_from in H:
                back = nx.single_source_dijkstra_path_length(H, away_from, weight=w)
                base = back.get(start)
                if base is None:
                    cand = list(glen)
                else:
                    cand = [n for n in glen if n in back and back[n] >= base + wdist[n] * 0.9]
            else:
                cand = list(glen)
            if not cand:
                continue
            far = [n for n in cand if glen[n] >= length]
            if not far and max(glen[n] for n in cand) < 0.8 * length and H is not G:
                continue                    # numbered road too short here: try with connectors
            target = min(far, key=lambda n: glen[n]) if far else max(cand, key=lambda n: glen[n])
            p = _path_to(pred, start, target)
            if len(p) >= 2:
                return p
        return None

    def junctions(self, road, other, maxd=25.0):
        """Points where `road` meets road `other` (nodes of road within maxd of other's vertices)."""
        G, nodes, tree = self.graph(road)
        pts = [pt for cs in self.ways.get(other, []) for pt in cs]
        if not pts or tree is None:
            return []
        d, i = tree.query(pts)
        return sorted({nodes[j] for dd, j in zip(d, i) if dd <= maxd})

    def crossings(self, road, other, maxd=60.0):
        """Points where `road` crosses road `other` without a shared junction (e.g. a bridge):
        geometric intersections of the two roads, moved to the nearest node of `road`."""
        from shapely.geometry import MultiLineString
        from shapely.strtree import STRtree
        G, nodes, tree = self.graph(road)
        mine = [LineString(cs) for cs in self.ways.get(road, []) if len(cs) >= 2]
        theirs = [LineString(cs) for cs in self.ways.get(other, []) if len(cs) >= 2]
        if not mine or not theirs or tree is None:
            return []
        idx = STRtree(theirs)
        out = set()
        for ln in mine:
            for j in idx.query(ln):
                x = ln.intersection(theirs[j])
                pts = [x] if x.geom_type == 'Point' else [g for g in getattr(x, 'geoms', []) if g.geom_type == 'Point']
                for pt in pts:
                    d, i = tree.query((pt.x, pt.y))
                    if d <= maxd:
                        out.add(nodes[i])
        return sorted(out)

    def along(self, road, start):
        """Metres along the numbered road (bridging gaps if needed) from node `start` to every reachable node."""
        G = self.graph(road)[0]
        return _tree(G, G, start, 'weight')[1]


class LinearRoad:
    """One road number as a chain of OSM paths between anchors of known chainage.

    anchors: [(chainage_m, (x, y))]. Consecutive snapped anchors are joined by the shortest
    path on the road's graph; a piece is kept only if its length fits the chainage
    difference (min_ratio..max_ratio). Before the first and after the last anchor the road
    is extended along OSM by the chainage distance. cut(a, b) returns the line for [a, b].
    """

    def __init__(self, net: RoadNetwork, road, anchors, snap_m=250, min_ratio=0.8, max_ratio=1.25,
                 start_m=None, end_m=None, max_off_ref=0.2):
        self.road, self.pieces, self.problems = road, [], []
        snapped, seen = [], set()
        for c, pt in sorted(anchors, key=lambda x: x[0]):
            n, d = net.snap(road, pt, snap_m)
            if n is None:
                self.problems.append((c, f'anchor {d:.0f} m from the OSM road' if d is not None else 'no OSM road'))
                continue
            if snapped and (abs(c - snapped[-1][0]) < 1 or n == snapped[-1][1]):
                continue
            snapped.append((c, n, d))
        self.snapped = snapped

        def piece(i, j):
            (c0, n0, _), (c1, n1, _) = snapped[i], snapped[j]
            p = net.path(road, n0, n1)
            if not p or len(p) < 2:
                return None, 'OSM road not connected'
            line = LineString(p)
            if not (min_ratio * (c1 - c0) - 100 <= line.length <= max_ratio * (c1 - c0) + 150):
                return None, f'OSM path {line.length:.0f} m for {c1 - c0:.0f} m of chainage'
            off = net.off_ref_share(road, p)
            if off > max_off_ref:
                return None, f'{off:.0%} of the OSM path is off road {road}'
            return (c0, c1, line, 'between anchors', off), None

        i = 0
        while i < len(snapped) - 1:
            got, why = piece(i, i + 1)
            if got:
                self.pieces.append(got); i += 1; continue
            # the next anchor may be the odd one out (misplaced point): try skipping it
            got2, _ = piece(i, i + 2) if i + 2 < len(snapped) else (None, None)
            if got2:
                self.problems.append((snapped[i + 1][0], f'anchor at {snapped[i + 1][0]:.0f} m skipped: {why}'))
                self.pieces.append(got2); i += 2; continue
            self.problems.append((snapped[i][0], why)); i += 1
        if snapped:
            if start_m is not None and start_m < snapped[0][0]:
                away = snapped[1][1] if len(snapped) > 1 else None
                L = snapped[0][0] - start_m
                p = net.extend(road, snapped[0][1], away, L * 1.3 + 200)
                if p and LineString(p).length >= L * min_ratio and net.off_ref_share(road, p) <= max_off_ref:
                    line = LineString(p)
                    head = substring(line, 0, min(L, line.length))
                    self.pieces.insert(0, (snapped[0][0] - head.length, snapped[0][0],
                                           LineString(list(head.coords)[::-1]), 'extended', net.off_ref_share(road, p)))
            if end_m is not None and end_m > snapped[-1][0]:
                away = snapped[-2][1] if len(snapped) > 1 else None
                L = end_m - snapped[-1][0]
                p = net.extend(road, snapped[-1][1], away, L * 1.3 + 200)
                if p and LineString(p).length >= L * min_ratio and net.off_ref_share(road, p) <= max_off_ref:
                    line = LineString(p)
                    tail = substring(line, 0, min(L, line.length))
                    self.pieces.append((snapped[-1][0], snapped[-1][0] + tail.length, tail, 'extended', net.off_ref_share(road, p)))

    def cut(self, a, b):
        """(list of LineStrings, share of [a, b] covered, methods used, largest off-road share)."""
        parts, covered, methods, offmax = [], 0.0, set(), 0.0
        for c0, c1, line, how, off in self.pieces:
            lo, hi = max(a, c0), min(b, c1)
            if hi <= lo:
                continue
            L = line.length
            if how == 'extended':      # metres along the walked road
                piece = substring(line, lo - c0, hi - c0)
            else:                      # proportional between anchors
                piece = substring(line, (lo - c0) / (c1 - c0) * L, (hi - c0) / (c1 - c0) * L)
            if piece.geom_type == 'LineString' and piece.length > 0:
                parts.append(piece); covered += hi - lo; methods.add(how); offmax = max(offmax, off)
        return parts, covered / (b - a) if b > a else 0.0, methods, offmax

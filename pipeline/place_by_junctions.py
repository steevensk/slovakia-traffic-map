"""Place road sections by the junctions named in their descriptions (Dolnośląskie, since V29.15).

osm_roads.LinearRoad trusts the chainage of the measurement points and prolongs a road from its last
point in either direction. In Dolnośląskie that is not enough: some chainages are outdated, roads were
renumbered since the count was planned, and roads with a single measurement point were prolonged the
wrong way. Here a chain of adjoining sections is placed as a whole:

  * every section must run through its own measurement point (GPS position from the GPR table);
  * a section end whose description names another road ('KACZORÓW /DK3/') may lie only where the road
    meets that one; of several places, the set with the best fitting section lengths is taken;
  * an end that names no road (a street, a town or state border) is cut by the official length;
  * where two roads share a stretch that the kilometres leave out, the road goes on at its other end;
  * the way between is the cheapest one along OSM roads, where a road with another number, or none,
    costs more than the section's own road.

A placed line is accepted only when its length fits and it passes its measurement point (grade()).
"""
import math

import numpy as np
import shapely
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, MultiPoint, Point
from shapely.strtree import STRtree

from osm_roads import split_refs, substring

STEP_M = 40              # points added on long straight pieces, so an end can lie there
MEET_M = 25              # roads this close to each other meet (or cross on a bridge)
POINT_M = 150            # a section passes its measurement point within this distance
COST = {'motorway': 20, 'trunk': 2, 'primary': 2, 'secondary': 2, 'tertiary': 2.5}
OTHER_COST = 4           # small roads
SKIP_M = 800             # price, in metres of misfit, of not finding a named end where it fits
OPEN_M = 500             # price of an end that is only cut by length
LEFT_OUT_M = 3000        # price of not placing a section
SHARED_M = 6000          # longest stretch shared with another road
MAX_RUN = 8              # most sections between two found junctions


def misfit_limit(official):
    return max(200, 0.2 * official)


class Roads:
    def __init__(self, ways):
        """ways: [(way id, highway, ref, [node ids], xy)], see fill_czech_gaps.read_ways."""
        self.ways = [w[1:] for w in {w[0]: w for w in ways}.values()]
        self.refs = [set(split_refs(w[1])) for w in self.ways]
        self.lines = np.array([LineString(w[3]) for w in self.ways])
        self.tree = STRtree(self.lines)

    def area(self, road, zone):
        return Area(self, road, sorted(self.tree.query(zone, predicate='intersects')))


class Area:
    """The OSM roads of one zone as a graph, priced for one road number."""

    def __init__(self, roads, road, way_ids):
        self.roads, self.road, self.way_ids = roads, road, way_ids
        index, xy, us, vs, ws, own = {}, [], [], [], [], set()
        for i in way_ids:
            hw, _, ids, pts = roads.ways[i]
            same = road in roads.refs[i]
            nodes = []
            for k, n in enumerate(ids):
                if k:
                    steps = int(math.dist(pts[k - 1], pts[k]) // STEP_M) + 1
                    for j in range(1, steps):
                        nodes.append(len(xy)); xy.append(pts[k - 1] + (pts[k] - pts[k - 1]) * j / steps)
                if n not in index:
                    index[n] = len(xy); xy.append(pts[k])
                nodes.append(index[n])
            price = 1 if same else COST.get(hw.replace('_link', ''), OTHER_COST)
            for u, v in zip(nodes, nodes[1:]):
                if u != v:
                    us.append(u); vs.append(v); ws.append(price * max(0.01, math.dist(xy[u], xy[v])))
            if same:
                own.update(nodes)
        self.xy = np.array(xy)
        self.own = np.array(sorted(own), dtype=int)
        n = len(xy)
        # parallel edges between two nodes: keep the cheapest (csr_matrix would add them up)
        a, b, w = np.minimum(us, vs), np.maximum(us, vs), np.array(ws)
        order = np.lexsort((w, b, a)); a, b, w = a[order], b[order], w[order]
        keep = np.r_[True, (a[1:] != a[:-1]) | (b[1:] != b[:-1])]
        self.graph = csr_matrix((w[keep], (a[keep], b[keep])), shape=(n, n))
        self._trees = {}

    def tree(self, start, limit=np.inf):
        if start not in self._trees:
            d, pred = dijkstra(self.graph, directed=False, indices=start, return_predecessors=True, limit=limit)
            self._trees[start] = d, pred
        return self._trees[start]

    def way(self, start, end):
        """Nodes from start to end, or None."""
        d, pred = self.tree(start)
        if not np.isfinite(d[end]):
            return None
        out = [end]
        while out[-1] != start:
            out.append(int(pred[out[-1]]))
        return out[::-1]

    def length(self, nodes):
        return float(np.hypot(*np.diff(self.xy[nodes], axis=0).T).sum()) if len(nodes) > 1 else 0.0

    def snap(self, pt):
        """Node for a measurement point: on the road itself if it is near, else on any road."""
        for nodes, reach in ((self.own, POINT_M), (np.arange(len(self.xy)), POINT_M)):
            if len(nodes):
                d = np.hypot(*(self.xy[nodes] - pt).T)
                if d.min() <= reach:
                    return int(nodes[d.argmin()])
        return None

    def meets(self, numbers, points):
        """[(node, price)] where the road meets a road with one of these numbers."""
        lines = [self.roads.lines[i] for i in self.way_ids if self.roads.refs[i] & numbers]
        if not lines:
            return []
        near = shapely.union_all(lines).buffer(MEET_M)
        shapely.prepare(near)
        out = []
        for n in self.own[shapely.contains_xy(near, self.xy[self.own])] if len(self.own) else []:
            if all(math.dist(self.xy[n], self.xy[m]) > 100 for m, _ in out):
                out.append((int(n), 0))
        # the number may be missing in OSM near this end: also where the ways from the points first touch the other road
        there = shapely.contains_xy(near, self.xy)
        nodes = np.flatnonzero(there)
        for p in points:
            cost, pred = self.tree(p)
            touch = [n for n in nodes[np.argsort(cost[nodes])] if np.isfinite(cost[n]) and (n == p or not there[pred[n]])]
            for n in touch[:40]:
                if all(math.dist(self.xy[n], self.xy[m]) > 100 for m, _ in out):
                    out.append((int(n), 100))
        return out

    def own_share(self, nodes):
        """Share of the way on the numbered road, and its commonest other number with its share."""
        if not hasattr(self, '_edge_way'):
            self._edge_way = STRtree(self.roads.lines[self.way_ids])
        total, count = 0.0, {}
        for u, v in zip(nodes, nodes[1:]):
            mid = Point((self.xy[u] + self.xy[v]) / 2); step = math.dist(self.xy[u], self.xy[v]); total += step
            refs = set()
            for k in self._edge_way.query(mid.buffer(0.5)):
                if self.roads.lines[self.way_ids[k]].distance(mid) < 0.5:
                    refs |= self.roads.refs[self.way_ids[k]]
            for r in refs or {''}:
                count[r] = count.get(r, 0) + step
        own = count.pop(self.road, 0) / total if total else 0
        other = max(count, key=count.get) if count else ''
        return own, other, (count[other] / total if count else 0)


def no_spurs(nodes):
    """Remove places where a way runs out and back along the same points."""
    out = []
    for n in nodes:
        if out and n == out[-1]:
            continue
        if len(out) > 1 and out[-2] == n:
            out.pop()
        else:
            out.append(n)
    return out


def inside(s, margin):
    """Does the measurement point lie in the section's kilometres, at least `margin` metres from its ends?"""
    return s['mp'] is not None and s['pkStart'] + margin / 1000 <= s['mp'] <= s['pkEnd'] - margin / 1000


def place_chain(roads, road, secs, ends, to_m):
    """Place adjoining sections. ends[i] = road numbers named at the end between section i-1 and i.

    Returns {gpr_id: (LineString, info)} for the sections that could be placed; info has 'fixed' (how
    many of its two ends lie at a named junction), 'exact' (the run between two such junctions has the
    official length), 'own', 'other', 'other_share' and 'renumbered' (today's number in OSM).
    """
    pts = [to_m(s['lon'], s['lat']) if s['lat'] is not None and s['lon'] is not None else None for s in secs]
    if not any(pts):
        return {}
    size = [1000 * (s['pkEnd'] - s['pkStart']) for s in secs]
    # the zone: around the measurement points, wider where a section reaches far beyond its point
    reach = max(3000.0, *[0.9 * L for L in size])
    area = roads.area(road, MultiPoint([p for p in pts if p]).convex_hull.buffer(reach))
    if not len(area.xy):
        return {}
    renumbered = None
    if not any(p and len(area.own) and np.hypot(*(area.xy[area.own] - p).T).min() <= POINT_M for p in pts):
        # the number is not at any measurement point: is there one other number at all of them?
        at_points = [set().union(*(roads.refs[i] for i in roads.tree.query(Point(p), predicate='dwithin', distance=30))) for p in pts if p]
        common = {r for r in set.intersection(*at_points) if r.isdigit()} - set().union(*ends)
        if len(common) == 1:
            renumbered = common.pop()
            area = roads.area(renumbered, MultiPoint([p for p in pts if p]).convex_hull.buffer(reach))
    # a value can be taken over from a point on another section of the road; that point says nothing about the place
    pts = [None if s['mp'] is not None and not inside(s, -1000) and any(t['pkStart'] <= s['mp'] <= t['pkEnd'] for t in secs)
           else p for s, p in zip(secs, pts)]
    points = [area.snap(p) if p else None for p in pts]
    n = len(secs)
    options = []
    for i in range(n + 1):
        around = [points[k] for k in (i - 1, i) if 0 <= k < n and points[k] is not None]
        options.append(area.meets(ends[i], around) if ends[i] else [])

    def route(u, i, j, v):
        """Way from u through the measurement points of sections i..j-1 to v (u or v may be None)."""
        stops = [x for x in [u, *points[i:j], v] if x is not None]
        nodes = stops[:1]
        for a, b in zip(stops, stops[1:]):
            # trees are kept for measurement points only, so search from one of the two if possible
            leg = area.way(a, b) if a in points or b not in points else (area.way(b, a) or [None])[::-1]
            if not leg or leg[0] is None:
                return None
            nodes += leg[1:]
        nodes = no_spurs(nodes)
        # a way that only touches a point and turns back does not run through that section
        if len(nodes) > 1:
            line = LineString(area.xy[nodes])
            if any(points[k] is not None and line.distance(Point(area.xy[points[k]])) > (POINT_M if inside(secs[k], 50) else 500) for k in range(i, j)):
                return None
        return nodes

    def legs(u, i, j, v):
        """(from, to) pairs along the measurement points, each starting at a point whose tree is kept."""
        stops = [x for x in [u, *points[i:j], v] if x is not None]
        return [(b, a) if a == u and b in points else (a, b) for a, b in zip(stops, stops[1:])]

    def end_misfit(k, node, first):
        """How badly the distance from the measurement point of section k to its first or last end fits the kilometres."""
        s = secs[k]
        if node is None or points[k] is None or not inside(s, 0):
            return 0
        want = 1000 * (s['mp'] - s['pkStart'] if first else s['pkEnd'] - s['mp'])
        got = area.length(area.way(points[k], node) or [])
        off = abs(got - want)
        return np.inf if off > max(1000, 0.3 * size[k]) else min(600, 0.5 * max(0, off - 100))

    # best[(end, node)] = (misfit, how it was reached); node None = an open end, cut by length
    best = {(0, None): (0, None)}
    best.update({(0, v): (price, None) for v, price in options[0]})
    for j in range(1, n + 1):
        before = {k: x for k, x in best.items() if j - MAX_RUN <= k[0] < j}
        for v, price in options[j] + [(None, OPEN_M + (SKIP_M if ends[j] else 0))]:
            top = None
            for (i, u), (cost, _) in before.items():
                if u is None and v is None:
                    continue
                if (u is None or v is None) and any(points[k] is None for k in range(i, j)):
                    continue
                skipped = SKIP_M * sum(bool(ends[k]) for k in range(i + 1, j))
                total = cost + price + skipped + end_misfit(i, u, True) + end_misfit(j - 1, v, False) + (OPEN_M + (SKIP_M if ends[i] else 0) if u is None else 0)
                if u == v or (top and total >= top[0]):
                    continue
                nodes = route(u, i, j, v)
                if not nodes:
                    continue
                want, got = sum(size[i:j]), area.length(nodes)
                miss = max(0, got - want) if u is None or v is None else abs(got - want)
                if miss > misfit_limit(want):
                    continue
                # A way past a named end may have left its own road there; other roads show in its price.
                if skipped:
                    miss += min(2000, 0.6 * max(0, sum(area.tree(p)[0][q] for p, q in legs(u, i, j, v)) - got))
                if top is None or total + miss < top[0]:
                    top = (total + miss, ('run', i, u))
            # or leave this section out, so that one bad entry does not spoil the whole road
            last = min((k for k in best if k[0] == j - 1), key=lambda k: best[k][0])
            cost = best[last][0]
            if top is None or cost + price + LEFT_OUT_M < top[0]:
                top = (cost + price + LEFT_OUT_M, ('left out', *last))
            best[(j, v)] = top
        # Two roads can share a stretch that this road's kilometres leave out: go on from another
        # place on the named road.
        here = {v: best[(j, v)][0] for v, _ in options[j]}
        # onwards only: farther from the point before and nearer to the point after
        onwards = lambda w, v: all(p is None or sign * (area.tree(p)[0][v] - area.tree(p)[0][w]) > 0 for p, sign in (
            (points[j - 1], 1), (points[j] if j < n else None, -1)))
        for v in here:
            for w in here:
                far = math.dist(area.xy[v], area.xy[w])
                if v != w and far <= SHARED_M and here[w] + 60 + 0.02 * far < best[(j, v)][0] and onwards(w, v):
                    best[(j, v)] = (here[w] + 60 + 0.02 * far, ('shared', j, w))
    out = {}
    state = min((k for k in best if k[0] == n), key=lambda k: best[k][0])
    while best[state][1] is not None:
        how, i, u = best[state][1]
        if how == 'run':
            for sid, (line, info) in cut_run(area, secs, points, size, route, u, i, *state).items():
                out[sid] = line, dict(info, renumbered=renumbered)
        state = (i, u)
    return out


def prolong(area, nodes, metres):
    """Walk on from the last node, away from the way so far, first of all along the same road."""
    start = nodes[-1]
    d, pred = dijkstra(area.graph, directed=False, indices=start, return_predecessors=True, limit=OTHER_COST * metres)
    if len(nodes) > 1:
        back = nodes[max(0, len(nodes) - 1 - max(1, int(300 / STEP_M)))]
        base = area.tree(back)[0]
        ahead = np.isfinite(d) & (base >= base[start] + 0.95 * d)
    else:
        ahead = np.isfinite(d)
    own = np.zeros(len(d), bool); own[area.own] = True
    for kind in (own, np.ones(len(d), bool)):
        cand = np.flatnonzero(ahead & kind)
        if not len(cand):
            continue
        # the cheapest place that is far enough, else the farthest one
        beyond = cand[d[cand] >= metres]
        for far in [*beyond[np.argsort(d[beyond])][::10][:60], cand[np.argmax(d[cand])]]:
            way = [int(far)]
            while way[-1] != start:
                way.append(int(pred[way[-1]]))
            if set(way[:-1]) & set(nodes):
                continue
            if area.length(way) >= metres:
                return nodes + way[::-1][1:]
        if area.length(way) >= 0.8 * metres and not set(way[:-1]) & set(nodes):
            return nodes + way[::-1][1:]
    return None


def cut_run(area, secs, points, size, route, u, i, j, v):
    """Sections i..j-1 between the ends u and v (None = open), as {gpr_id: (line, info)}."""
    nodes = route(u, i, j, v)
    want = sum(size[i:j])
    if u is not None and v is not None:
        straight = no_spurs(area.way(u, v))
        line = LineString(area.xy[straight]) if len(straight) > 1 else None
        # without detours to the points (they may lie on the other carriageway), if it still passes them
        if line and abs(line.length - want) <= abs(area.length(nodes) - want) + 100 and all(
                p is None or line.distance(Point(area.xy[p])) <= 40 for p in points[i:j]):
            nodes = straight
    elif area.length(nodes) < want:
        rest = want - area.length(nodes)
        if u is None and v is None:
            return {}
        longer = prolong(area, nodes if v is None else nodes[::-1], rest)
        if longer is None:
            return {}
        nodes = longer if v is None else longer[::-1]
    if len(nodes) < 2:
        return {}
    line = LineString(area.xy[nodes])
    if u is None or v is None:
        line = substring(line, 0, min(want, line.length)) if v is None else substring(line, max(0, line.length - want), line.length)
    # inner ends by length, but never beyond the measurement point of the section on either side
    at = [line.project(Point(area.xy[p])) if p is not None else None for p in points[i:j]]
    cuts, run = [0.0], 0.0
    for k in range(j - i - 1):
        run += size[i + k]
        x = run / want * line.length
        if at[k] is not None:
            x = max(x, at[k])
        if at[k + 1] is not None:
            x = min(x, at[k + 1])
        cuts.append(max(x, cuts[-1]))
    cuts.append(line.length)
    out, exact = {}, u is not None and v is not None and abs(line.length - want) <= max(100, 0.05 * want)
    for k in range(j - i):
        if cuts[k + 1] - cuts[k] < 20:
            continue
        piece = substring(line, cuts[k], cuts[k + 1])
        fixed = (k == 0 and u is not None) + (k == j - i - 1 and v is not None)
        d = shapely.get_coordinates(piece)
        own, other, share = area_share(area, d)
        out[secs[i + k]['gpr_id']] = (piece, dict(fixed=fixed, own=own, other=other, other_share=share, exact=exact))
    return out


def area_share(area, coords):
    """own_share for a piece given by its points."""
    keep = area.xy
    try:
        area.xy = coords
        return area.own_share(list(range(len(coords))))
    finally:
        area.xy = keep


def grade(line, info, s, to_m):
    """('A' | 'B' | None, reason): is the placed line good enough for the map?"""
    official = 1000 * (s['pkEnd'] - s['pkStart'])
    err = abs(line.length - official) / official
    if err > 0.25 and abs(line.length - official) > 150:
        return None, f'line {line.length:.0f} m for {official:.0f} m'
    if s['lat'] is not None:
        gap = line.distance(Point(to_m(s['lon'], s['lat'])))
        # some values were taken from a point outside the section; then both ends must be certain
        if gap > (POINT_M if inside(s, 50) else 500) and (inside(s, 0) or info['fixed'] < 2 or err > 0.1):
            return None, f'line passes {gap:.0f} m from its measurement point'
    if info['own'] < 0.8:
        # the number is missing in OSM: only on a run between two named junctions with the right length
        if not info['exact']:
            return None, f"{1 - info['own']:.0%} of the line is off the numbered road"
        return 'B', ''
    certain = err <= 0.1 and info['own'] >= 0.95 and (info['fixed'] or info['exact']) and not info['renumbered']
    return ('A' if certain else 'B'), ''

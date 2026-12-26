#!/usr/bin/env python3
"""Clean Hungarian road lines in a map-ready data file (since V29.14). Traffic values are not touched.

The lines come from Magyar Közút's TeraLite app data. Four flaws show once a road is drawn with an open middle:
  * doubled: a section is drawn two or three times, once per direction and once as a rough centre line,
  * jumps: a line runs back and forth for some metres,
  * dots: leftover pieces of a few metres,
  * rough: a line cuts corners, so it lies beside the road.
What the script does with such a section, and only with those:
  1. of pieces that lie on each other (70% within OVERLAP_M of a longer piece) the best one stays; pieces that follow
     one another all stay,
  2. points where the line turns back on itself are taken out,
  3. the piece is redrawn along the OpenStreetMap road that follows it, preferring the same road number
     (Roads.place in fill_czech_gaps.py). A redrawn line must be 88-114% as long as the piece, within MAX_OFF_M of it,
     and 80% of it must carry the road number; up to MAX_BEND_M off when all of it does and the length fits closely. Otherwise the piece keeps the line from step 2,
  4. when one piece is as long as the whole section, the others go; when a part of the section is still missing, the road
     is followed from the section before to the section after, with the same checks against the official length.
Sections that met before must still meet: of two directions the one that fits the neighbours stays, and a gap over JOIN_M
is closed along the road. A section of which under 60% would be left keeps its old line.

Usage
  python pipeline/clean_hungary_lines.py --osm hungary-261216.osm.pbf --data V29.14-candidate/data --report docs/hungary_cleaned_sections_v29_14.csv
Then: python tools/prepare_data.py --out data --coverage-only   (in the folder of the map version)
Needs: pip install shapely pyproj networkx scipy osmium openpyxl
"""
import argparse, csv, hashlib, json, math
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString, MultiLineString, Point, shape
from shapely.ops import substring, transform

from fill_czech_gaps import Roads, read_ways

TO_M = Transformer.from_crs(4326, 23700, always_xy=True).transform
TO_DEG = Transformer.from_crs(23700, 4326, always_xy=True).transform
OVERLAP_M, TURN_DEG, ROUGH_M, MAX_OFF_M, MAX_BEND_M, JOIN_M = 80, 150, 12, 150, 400, 40
DOT_M = 20             # pieces this short are leftovers that show as dots, unless the section has nothing else
SHORT_M = 100          # shorter pieces are not redrawn: too short to tell roads apart


def turn(a, b, c):
    u, v = b - a, c - b
    return abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u @ v)))


def without_jumps(line):
    """The line without points where it turns back on itself, and how many there were."""
    pts, n = [np.array(p[:2]) for p in line.coords], 0
    i = 1
    while i < len(pts) - 1:
        if np.array_equal(pts[i], pts[i + 1]) or turn(pts[i - 1], pts[i], pts[i + 1]) > TURN_DEG:
            n += not np.array_equal(pts[i], pts[i + 1])
            del pts[i]; i = max(1, i - 1)
        else:
            i += 1
    return (LineString(pts) if len(pts) > 1 and any(not np.array_equal(p, pts[0]) for p in pts) else line), n


def groups(pieces):
    """Pieces that lie on each other, longest first in every group."""
    out = []
    for p in sorted(pieces, key=lambda p: -p.length):
        home = next((g for g in out if g[0].buffer(OVERLAP_M).intersection(p).length > .7 * p.length), None)
        home.append(p) if home else out.append([p])
    return out


def off_road(pieces, new):
    pts = [p.interpolate(t, normalized=True) for p in pieces for t in np.linspace(0, 1, max(2, int(p.length / 50)))]
    return float(np.percentile([new.distance(q) for q in pts], 90))


def end_points(line):
    return [np.array(c[:2]) for p in getattr(line, 'geoms', [line]) for c in (p.coords[0], p.coords[-1])]


def chain(pieces, before, after):
    """One rough line through all pieces, from the end of the section before to the start of the section after."""
    left = sorted([p for p in pieces if p.length >= SHORT_M] or pieces, key=lambda p: -p.length)
    pts = [np.array(c[:2]) for c in left.pop(0).coords]
    far = lambda a, b: float(np.hypot(*(a - b)))
    while left:
        at_end, flip, k = min(((e, f, k) for k, p in enumerate(left) for e in (0, 1) for f in (0, 1)),
                              key=lambda o: far(pts[-o[0]], np.array(left[o[2]].coords[-o[1]][:2])))
        more = [np.array(c[:2]) for c in left.pop(k).coords]
        more = more[::-1] if flip else more
        pts = pts + more if at_end else more[::-1] + pts
    near = [min(end_points(n), key=lambda q: min(far(q, pts[0]), far(q, pts[-1]))) if n is not None else None for n in (before, after)]
    cost = lambda a, b: sum(far(n, q) for n, q in zip(near, (a, b)) if n is not None)
    if cost(pts[-1], pts[0]) < cost(pts[0], pts[-1]):
        pts = pts[::-1]
    return LineString([n for n in near[:1] if n is not None] + pts + [n for n in near[1:] if n is not None])


def trusted(new, facts):
    if new is None:
        return False
    if facts['dev'] > MAX_OFF_M:                      # a rough line that cuts a bend: only when all of it is the same road
        return facts['same'] > .98 and .95 <= facts['ratio'] <= 1.1
    return facts['same'] >= .8 and .88 <= facts['ratio'] <= 1.14


def clean(i):
    """(index, reasons, cleaned pieces, redrawn pieces, how far the old line was off) or None when the section is fine."""
    road, geometry, official, before, after = SECTIONS[i]
    old = list(getattr(geometry, 'geoms', [geometry]))
    reasons, plain, redrawn, off = set(), [], [], 0.0
    kept = [p for p in old if p.length >= DOT_M] or old
    if len(kept) < len(old):
        reasons.add('dots')
    found = groups([p for p in kept if p.length > 0])
    if any(sum(p.length for p in g[1:]) > SHORT_M or (len(g) > 1 and g[0].length < SHORT_M) for g in found):
        reasons.add('doubled')
    for g in found:
        cleaned = [without_jumps(p) for p in g]
        if any(n for _, n in cleaned):
            reasons.add('jumps')
        best = None
        for line, _ in cleaned:
            if line.length < SHORT_M or line.length < .8 * cleaned[0][0].length:
                continue
            new, facts, _ = ROADS.place(line, road, line.length, MAX_BEND_M)
            if not trusted(new, facts):
                continue
            score = facts['dev'] / 50 + 10 * abs(facts['ratio'] - 1) + 1 - facts['same']
            if best is None or score < best[0]:
                best = score, new, line
        plain.append(best[2] if best else cleaned[0][0])
        redrawn.append(best[1] if best else plain[-1])
        if best:
            off = max(off, off_road([best[2]], best[1]))
    if off > ROUGH_M:
        reasons.add('rough')
    if not reasons:
        return None
    if len(found) < len(kept) and 'doubled' not in reasons:
        reasons.add('doubled')
    # A piece as long as the whole section: whatever else is drawn repeats a part of it.
    whole = [k for k, p in enumerate(redrawn) if .85 * official <= p.length <= 1.15 * official]
    choices = []
    if len(redrawn) > 1 and whole and sum(p.length for p in redrawn) > 1.15 * official:
        whole.sort(key=lambda k: (redrawn[k] is plain[k], abs(redrawn[k].length - official)))
        on_road = [k for k in whole if redrawn[k] is not plain[k]]
        choices = [([plain[k]], [redrawn[k]]) for k in on_road or whole]
        plain, redrawn = choices[0]
        reasons.add('doubled')
    # A part of the section is missing: look for it between the pieces and the neighbouring sections.
    if sum(p.length for p in redrawn) < .88 * official:
        ends = [SECTIONS[n][1] if n is not None else None for n in (before, after)]
        guide = chain(plain, *ends)
        for want in (official, guide.length):
            new, facts, _ = ROADS.place(guide, road, want, MAX_BEND_M)
            if trusted(new, facts) and off_road(plain, new) <= MAX_OFF_M and sum(p.length for p in plain) < new.length < 1.14 * official:
                redrawn = [new]
                reasons.add('gap')
                break
    # Two directions that start at different places: the end that only one of them covers.
    for other in kept if len(kept) > len(redrawn) else []:
        rest = other.difference(MultiLineString(redrawn).buffer(OVERLAP_M))
        for part in getattr(rest, 'geoms', [rest]):
            room = 1.05 * official - sum(p.length for p in redrawn)
            if part.length < SHORT_M or part.length > room:
                continue
            tip = Point(min((c for c in (part.coords[0], part.coords[-1])), key=lambda c: MultiLineString(redrawn).distance(Point(c))))
            near = min((Point(q) for q in end_points(MultiLineString(redrawn))), key=tip.distance)
            if tip.distance(near) > 2 * OVERLAP_M:
                continue                              # it leaves in the middle: another way round, not a missing end
            pts = list(part.coords) if tip.equals(Point(part.coords[0])) else list(part.coords)[::-1]
            guide = LineString([near.coords[0], *pts])
            new, facts, _ = ROADS.place(guide, road, guide.length)
            if trusted(new, facts) and facts['same'] > .98 and facts['dev'] < OVERLAP_M and new.length <= room:
                redrawn, choices = redrawn + [new], []
                reasons.add('gap')
    if sum(p.length for p in redrawn) < .6 * official:
        return None                                   # little would be left: better the old line than half a road
    return i, sorted(reasons), plain, redrawn, choices, off


def connect(job):
    """(index, line) that closes the gap between two sections which met before, along a line the map already had."""
    i, j, a, b = job
    road, best = SECTIONS[i][0], None
    for p in [p for k in (i, j) for p in getattr(SECTIONS[k][1], 'geoms', [SECTIONS[k][1]])]:
        s, e = p.project(Point(a)), p.project(Point(b))
        cost = p.interpolate(s).distance(Point(a)) + p.interpolate(e).distance(Point(b))
        if abs(e - s) > 1 and cost < 2 * JOIN_M and (best is None or cost < best[0]):
            best = cost, substring(p, s, e)
    if best:
        middle = list(best[1].coords)
    else:                                             # nothing but dots in between: they show where the road runs
        straight = LineString([a, b])
        dots = [p.coords[0] for k in (i, j) for p in getattr(SECTIONS[k][1], 'geoms', [SECTIONS[k][1]]) if p.length < DOT_M]
        dots = sorted((straight.project(Point(d)), d) for d in dots)
        middle = [d for at, d in dots if 0 < at < straight.length]
    guide = LineString([a, *middle, b])
    new, facts, _ = ROADS.place(guide, road, guide.length, MAX_BEND_M)
    if trusted(new, facts):
        return i, new
    return i, guide if best or guide.length < MAX_OFF_M else None


def start(ways, sections):
    global ROADS, SECTIONS
    ROADS, SECTIONS = Roads([], ways), sections


def to_geojson(pieces):
    lines = []
    for p in pieces:
        cs = []
        for x, y in p.simplify(1.5, preserve_topology=False).coords:
            q = [round(v, 5) for v in TO_DEG(x, y)]
            if not cs or cs[-1] != q:
                cs.append(q)
        if len(cs) > 1:
            lines.append(cs)
    return {'type': 'LineString', 'coordinates': lines[0]} if len(lines) == 1 else {'type': 'MultiLineString', 'coordinates': lines}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--osm', required=True)
    ap.add_argument('--data', required=True)
    ap.add_argument('--report', required=True)
    a = ap.parse_args()
    manifest_path = Path(a.data) / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    entry = next(d for d in manifest['datasets'] if d['id'] == 'HU')
    path = Path(a.data) / entry['file']
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    begins, stops = {}, {}
    for i, f in enumerate(features):
        p = f['properties']
        begins[p['road'], p['start_chainage_m']] = stops[p['road'], p['end_chainage_m']] = i
    sections = [(p['road'], transform(TO_M, shape(f['geometry'])), p['end_chainage_m'] - p['start_chainage_m'],
                 stops.get((p['road'], p['start_chainage_m'])), begins.get((p['road'], p['end_chainage_m'])))
                for f in features for p in [f['properties']]]
    with Pool(4, start, (read_ways(a.osm, TO_M), sections)) as pool:
        done = {r[0]: list(r[1:]) for r in pool.imap_unordered(clean, range(len(features)), chunksize=20) if r}

        # Neighbours that met before must still meet. Where either direction could stay, take the one that fits.
        pairs = [(before, i) for i, s in enumerate(sections) for before in [s[3]] if before is not None]
        beside = defaultdict(list)
        for i, j in pairs:
            beside[i].append(j); beside[j].append(i)
        line = lambda i: MultiLineString(done[i][2]) if i in done else sections[i][1]
        for order in (sorted(done), sorted(done, reverse=True)) * 2:
            for i in order:
                if done[i][3]:
                    now = {n: line(n) for n in beside[i]}
                    done[i][1], done[i][2] = min(done[i][3], key=lambda c: sum(c[1][0].distance(g) for g in now.values()))
        apart = [(i, j) for i, j in pairs if (i in done or j in done)
                 and line(i).distance(line(j)) > max(JOIN_M, sections[i][1].distance(sections[j][1]) + 10)]
        jobs = []
        for i, j in apart:
            far = lambda ends: math.dist(*ends)
            jobs.append((i, j, *min(((tuple(p), tuple(q)) for p in end_points(line(i)) for q in end_points(line(j))), key=far)))
        for i, link in pool.imap(connect, jobs):
            if link is None:
                continue
            if i not in done:
                own = list(getattr(sections[i][1], 'geoms', [sections[i][1]]))
                done[i] = [['gap'], own, own, [], 0.0]
            done[i][2] = done[i][2] + [link]
    rows, count = [], Counter()
    for i, (reasons, plain, new, _, off) in sorted(done.items()):
        same = sum(any(n is p for p in plain) for n in new)
        how = 'redrawn' if not same else 'cleaned only' if same == len(new) else 'partly redrawn'
        features[i]['geometry'] = to_geojson(new)
        count.update(reasons); count[how] += 1
        p, was = features[i]['properties'], sections[i][1]
        rows.append([p['road'], p['start_chainage_m'], p['end_chainage_m'], ' + '.join(reasons), how, len(getattr(was, 'geoms', [was])), len(new),
                     round(was.length), round(sum(x.length for x in new)), round(off)])
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    entry['bytes'], entry['sha256'] = path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    with open(a.report, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['road', 'start_chainage_m', 'end_chainage_m', 'problem', 'outcome', 'lines_before', 'lines_after', 'drawn_before_m', 'drawn_after_m', 'line_was_off_m'])
        w.writerows(rows)
    print(f'{len(done)} of {len(features)} sections cleaned: {dict(count)}; {len(apart)} joints to close')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Build czech_traffic_2025.geojson from the ŘSD CSD 2025 workbook and OpenStreetMap roads.

Scope: class I, II and III roads (no motorways D, no local roads MK) in the regions given
with --regions (default: all 13 regions in the workbook; Prague has none).

Inputs
  --csd    ŘSD CSD 2025 workbook (V2_CSD_2025_20260826.xlsx): one row per counting section,
           with road number, start/end described in words, length (DÉLKA, km),
           all vehicles (SV) and heavy vehicles (TV)
  --osm    OSM extracts covering the regions (.osm.pbf)

Traffic: average = SV, heavyCount = TV, heavyPct = TV / SV (copied, never estimated).
Workday and weekend values (IPD_*, IVD_*) are copied too; ŘSD estimates them from patterns.

Geometry (CZ_PIPELINE_SPEC rules: right road first, boundary error tolerated)
  CSD gives no coordinates. Sections of one road are listed in order, each ending where the
  next starts, so their lengths give a chainage along the road. Section ends are described
  by the roads that meet there ("zaús.362" = road 362 joins, "vyús.376" = road 376 leaves,
  "x s 408" = crossing with 408, "mimoúr.x s D1" = bridge over/under D1).
  1. For every section end, find where the named road meets this road in OSM; for district,
     region and state borders ("hr.okr.Blansko - Prostějov", "hr.kr.", "st.hr.") find where the
     road crosses that OSM administrative border (admin_level 5, 4, 2).
  2. Of all meeting points, keep the largest set that is consistent with the CSD lengths
     (distance along the road between two kept points within 15% + 150 m of the chainage
     difference). A road that meets this one several times cannot fool this.
  3. Join kept points along OSM ways carrying the road number (short gaps such as
     roundabouts may be bridged; see osm_roads.py) and cut every section out by its chainage.
     Sections beyond the first/last kept point are not placed: walking on along OSM by the CSD
     length, and placing a run on a single OSM piece of matching length, were both tried and
     failed the end check below more often than they passed it.
  End check: where OSM has meeting points for a section end's junction or border, the line must
  end within 400 m of one of them, or the section is left out.
  Tier A: length within 20% of the CSD length (short sections: within 100 m), under 5% of the
  line on roads without the number. Tier B: length within 35% (150 m), under 20% off the road.
  Anything else is left out and listed in the report (with --carry-over, the earlier published line is kept instead).

Usage
  python pipeline/build_czechia.py --csd V2_CSD_2025_20260826.xlsx --osm jihomoravsky.osm.pbf zlinsky.osm.pbf \
      moravskoslezsky.osm.pbf olomoucky.osm.pbf [vysocina.osm.pbf] --output czech_traffic_2025.geojson \
      [--report cz_report.csv] [--compare <V29.1 file>] [--carry-over <V29.1 file>]
Needs: pip install openpyxl shapely pyproj networkx scipy osmium
"""
from __future__ import annotations
import argparse, csv, json, math, re, sys, os, unicodedata, warnings
from collections import Counter, defaultdict

warnings.filterwarnings('ignore')
import openpyxl
from shapely.geometry import shape, LineString, MultiLineString
from shapely.ops import transform, linemerge
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(__file__))
from osm_roads import load_ref_ways, RoadNetwork, LinearRoad

EPSG = 5514                                    # S-JTSK / Krovak East North, metres
TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
TO_DEG = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
REGIONS = {'CZ064': 'Jihomoravský', 'CZ072': 'Zlínský', 'CZ080': 'Moravskoslezský', 'CZ081': 'Moravskoslezský', 'CZ071': 'Olomoucký',
           'CZ020': 'Středočeský', 'CZ031': 'Jihočeský', 'CZ032': 'Plzeňský', 'CZ041': 'Karlovarský', 'CZ042': 'Ústecký',
           'CZ051': 'Liberecký', 'CZ052': 'Královéhradecký', 'CZ053': 'Pardubický', 'CZ063': 'Vysočina'}
# Prague (CZ010) has no rows: its roads are city roads, outside the CSD workbook.
SOURCE = 'ŘSD CSD 2025 V2'
# ŘSD's estimates for workdays (Mon-Fri) and weekends without public holidays, all and heavy vehicles
DAY_COLUMNS = {'workday': 'IPD_SV', 'workday_heavy': 'IPD_TV', 'weekend': 'IVD_SV', 'weekend_heavy': 'IVD_TV'}
END_TOL_M = 400                                # a section end may be this far from its named junction


def road_class(sil):
    m = re.match(r'(\d+)', sil)
    if not m:
        return None
    n = int(m.group(1))
    return 'I' if n < 100 else 'II' if n < 1000 else 'III'


def clean(t):
    """Workbook text without Excel line-break escapes and doubled spaces."""
    return re.sub(r'\s+', ' ', str(t or '').replace('_x000D_', ' ')).strip()


def norm(t):
    return clean(t).lower()


def fold(t):
    """Lower case without accents, hyphens as spaces: 'Brno-město' -> 'brno mesto'."""
    t = unicodedata.normalize('NFKD', clean(t).lower().replace('-', ' '))
    return ''.join(ch for ch in t if not unicodedata.combining(ch))


def read_csd(path, regions):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    it = ws.iter_rows(values_only=True)
    next(it); hdr = list(next(it))
    col = {h: i for i, h in enumerate(hdr) if h}
    out = []
    for r in it:
        if not r or r[col['KK']] not in regions:
            continue
        sil = str(r[col['SIL']]).strip()
        if sil.startswith('D') or sil.startswith('MK') or road_class(sil) is None:
            continue
        sv, tv = r[col['SV']], r[col['TV']]
        out.append(dict(order=r[col['PČ']], region=regions[r[col['KK']]], road=sil, section_id=str(r[col['ÚSEK']]).strip(),
                        takes_from=r[col['ÚSEK_N']], start=clean(r[col['ZAČÁTEK ÚSEKU']]),
                        end=clean(r[col['KONEC ÚSEKU']]), length_km=r[col['DÉLKA']],
                        sv=sv if isinstance(sv, (int, float)) else None, tv=tv if isinstance(tv, (int, float)) else None,
                        days={k: r[col[c]] if isinstance(r[col[c]], (int, float)) else None for k, c in DAY_COLUMNS.items()}))
    return out


def named_roads(text, own):
    """Road numbers named at a section end: 'zaús.do 362 od Olešnice' -> ['362'], 'mimoúr.x s D1' -> ['D1'],
    'MÚK s 56' -> ['56'], 'x s 43215 a 43339' -> ['43215', '43339']."""
    t = str(text or '')
    out = []
    num = r'(D?\d{1,5}(?:[A-Z]\b)?)(?!\d)'
    for m in re.finditer(r'\b(?i:zaús|zaus|vyús|vyus|zústění|MÚK|OK|okruž\.\s*x|x|křiž|odb)\.?\s*(?i:do|ze|z|se|s)?\s*(?i:s?sil\.?)?\s*'
                         + num + r'((?:\s*(?:a|,)\s*D?\d{1,5}(?:[A-Z]\b)?(?!\d))*)', t):
        for r in [m.group(1)] + re.findall(r'D?\d{1,5}(?:[A-Z]\b)?', m.group(2)):
            if r != own and r not in out:
                out.append(r)
    return out


BORDER_LEVELS = {'st.hr': {'2'}, 'hr.kr': {'2', '4'}, 'hr.okr': {'2', '4', '5'}}   # OSM admin_level in Czechia


def load_borders(sources, tf):
    """Administrative border lines (state 2, region 4, district 5) as [(coords, level, {name keys})].
    A name key is the first five letters of the unit's name: 'okres Brno-venkov' -> 'brno '."""
    import osmium
    member = defaultdict(set)

    class R(osmium.SimpleHandler):
        def relation(s, r):
            lv = r.tags.get('admin_level')
            if r.tags.get('boundary') == 'administrative' and lv in ('2', '4', '5'):
                key = fold(re.sub(r'^(okres|kraj)\s+|\s+kraj$', '', r.tags.get('name', '')))[:5]
                for m in r.members:
                    if m.type == 'w':
                        member[m.ref].add((lv, key))
    lines, seen = [], set()

    class W(osmium.SimpleHandler):
        def way(s, w):
            if w.id in member and w.id not in seen:
                try:
                    cs = [tf(n.lon, n.lat) for n in w.nodes]
                except osmium.InvalidLocationError:
                    return
                seen.add(w.id)
                levels = {lv for lv, _ in member[w.id]}
                lines.append((cs, min(levels, key=int), {k for _, k in member[w.id]}))
    for src in sources:
        R().apply_file(src)
    for src in sources:
        W().apply_file(src, locations=True)
    return lines


class Borders:
    def __init__(self, lines):
        from shapely.strtree import STRtree
        self.lines = lines
        self.geoms = [LineString(cs) for cs, _, _ in lines]
        self.tree = STRtree(self.geoms)

    def points(self, net, road, text):
        """Nodes of `road` where it crosses the border named in `text` ('hr.okr.Blansko - Prostějov').
        Borders where two of the units' names appear in the text are preferred; if none match (abbreviations
        such as 'OV - FM'), any border of the right level is used and the chainage check decides."""
        t = fold(text).replace(' ', '')
        kind = 'st.hr' if 'st.hr' in t else 'hr.okr' if 'hr.okr' in t or 'hr.o.' in t else 'hr.kr' if 'hr.kr' in t else None
        if kind is None:
            return []
        G, nodes, tree = net.graph(road)
        mine = [LineString(cs) for cs in net.ways.get(road, []) if len(cs) >= 2]
        if tree is None or not mine:
            return []
        named, anyb = set(), set()
        for ln in mine:
            for j in self.tree.query(ln):
                cs, lv, keys = self.lines[j]
                if lv not in BORDER_LEVELS[kind]:
                    continue
                x = ln.intersection(self.geoms[j])
                pts = [x] if x.geom_type == 'Point' else [g for g in getattr(x, 'geoms', []) if g.geom_type == 'Point']
                for pt in pts:
                    d, i = tree.query((pt.x, pt.y))
                    if d > 60:
                        continue
                    anyb.add(nodes[i])
                    if sum(k.replace(' ', '') in t for k in keys) >= 2:
                        named.add(nodes[i])
        return sorted(named or anyb)


def chains_of(rows):
    """Split each road's rows into runs where one section ends where the next starts."""
    by_road = defaultdict(list)
    for r in rows:
        by_road[(r['region'], r['road'])].append(r)
    chains = []
    for key, rs in by_road.items():
        rs.sort(key=lambda r: r['order'])
        cur = []
        for r in rs:
            if cur and norm(cur[-1]['end']) != norm(r['start']):
                chains.append(cur); cur = []
            cur.append(r)
        chains.append(cur)
    return chains


def consistent_anchors(net, road, bounds, tol_rel=0.15, tol_abs=150):
    """bounds: [(chainage_m, [candidate nodes])]. Keep the largest set of (chainage, node) whose
    distances along the road agree with the chainage differences."""
    cands = [(c, n) for c, ns in bounds for n in ns]
    if not cands:
        return []
    along = {}

    def dist(a, b):
        if a not in along:
            along[a] = net.along(road, a)
        return along[a].get(b)
    cands.sort(key=lambda x: x[0])
    best, prev = [1] * len(cands), [None] * len(cands)
    for i in range(len(cands)):
        ci, ni = cands[i]
        for j in range(i):
            cj, nj = cands[j]
            if ci - cj < 50 or nj == ni:
                continue
            d = dist(nj, ni)
            if d is None:
                continue
            if abs(d - (ci - cj)) <= tol_rel * (ci - cj) + tol_abs and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    i = max(range(len(cands)), key=lambda k: best[k])
    if best[i] < 2:
        return []        # a single meeting point cannot be checked against anything
    out = []
    while i is not None:
        out.append(cands[i]); i = prev[i]
    return out[::-1]


def to_geojson(parts):
    def r(cs): return [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c) for c in cs)]
    merged = linemerge(MultiLineString(parts)) if len(parts) > 1 else parts[0]
    lines = [merged] if merged.geom_type == 'LineString' else list(merged.geoms)
    if len(lines) == 1:
        return {'type': 'LineString', 'coordinates': r(lines[0].coords)}
    return {'type': 'MultiLineString', 'coordinates': [r(l.coords) for l in lines]}


def load_rsd(path):
    """ŘSD census map section lines (S-JTSK, as fetched by pipeline/get_rsd_sections.ps1 and merged
    to {section id: [[x, y], ...] parts}): returns {section id: LineString}. The lines are from
    the 2020 census and simplified for the map scale."""
    d = json.load(open(path, encoding='utf-8'))
    out = {}
    for k, parts in d.items():
        pts = [tuple(p) for part in parts for p in part]
        if len(pts) >= 2:
            out[k] = LineString(pts)
    return out


def rsd_fits(rl, want):
    """A 2020 ŘSD line describes the 2025 section only if its length fits the 2025 CSD length
    (some sections kept their number but were re-cut). Simplified lines run a little short."""
    return 0.75 * want <= rl.length <= 1.1 * want or abs(rl.length - want) <= 150


def rsd_place(net, road, rl, want, snap_m=100, lo=0.85, hi=1.2, max_off=0.1, max_dev=300):
    """Line along OSM road `road` between ŘSD's two section ends. Accepted only if both ends lie
    within snap_m of the road, the path is lo..hi times the CSD length and stays on the road
    number for all but max_off of its length, and keeps within max_dev of ŘSD's (simplified) line.
    Returns ((parts, L, tier, method, qa), None) or (None, why)."""
    ends = (rl.coords[0], rl.coords[-1])
    a, da = net.snap(road, ends[0], snap_m)
    b, db = net.snap(road, ends[1], snap_m)
    if a is None or b is None:
        return None, 'an end is not near the OSM road'
    if a == b:
        return None, 'both ends snap to one point'
    path = net.path(road, a, b)
    if not path:
        return None, 'no path between the ends'
    line = LineString(path)
    L = line.length
    off = net.off_ref_share(road, path)
    if not (lo * want <= L <= hi * want) and not (want < 500 and abs(L - want) <= 100):
        return None, f'path {L:.0f} m for {want:.0f} m'
    if off > max_off:
        return None, f'path {off:.0%} off road {road}'
    dev = line.hausdorff_distance(rl)
    if dev > max_dev:
        return None, f'path strays {dev:.0f} m from the ŘSD line'
    return ([line], L, 'A', f'ŘSD census-map section ends joined along OSM road {road}',
            f'ends snapped {da:.0f}/{db:.0f} m; off road {road}: {off:.1%}'), None


def build(a):
    connectors = []
    ways = load_ref_ways(a.osm, EPSG, connectors=connectors)
    net = RoadNetwork(ways, connectors)
    regions = {k: v for k, v in REGIONS.items() if v in a.regions}
    rows = read_csd(a.csd, regions)
    borders = Borders(load_borders(a.osm, TO_M)) if a.osm else None
    rsd = load_rsd(a.rsd) if getattr(a, 'rsd', None) else {}
    feats, report = [], []
    for chain in chains_of(rows):
        road = chain[0]['road']
        # chainage of every section boundary along this run
        cum = [0.0]
        for r in chain:
            cum.append(cum[-1] + float(r['length_km'] or 0) * 1000)
        bounds = []
        texts = [chain[0]['start']] + [r['end'] for r in chain]
        for c, t in zip(cum, texts):
            ns = []
            for other in named_roads(t, road):
                ns += net.junctions(road, other) or net.crossings(road, other)
            if borders is not None:
                ns += borders.points(net, road, t)
            if ns:
                bounds.append((c, sorted(set(ns))))
        kept = consistent_anchors(net, road, bounds)
        bmap = {round(c, 1): ns for c, ns in bounds}
        how = 'CSD junctions + section lengths along OSM road ' + road
        model = LinearRoad(net, road, [(c, n) for c, n in kept], snap_m=5) if kept else None   # no extension past the outer points: checked against the end test, it was wrong more often than right
        for r, c0, c1 in zip(chain, cum, cum[1:]):
            if r['sv'] is None:
                report.append((r['section_id'], road, 'no count (SV)', 'left out')); continue
            if c1 <= c0:
                report.append((r['section_id'], road, 'no length', 'left out')); continue
            want = c1 - c0
            placed, fail = None, None
            if model is None:
                fail = 'fewer than two junctions found that agree with the CSD lengths'
            else:
                parts, cov, methods, off = model.cut(c0, c1)
                L = sum(p.length for p in parts)
                # end check: where the CSD names a junction or border at a section end and OSM has
                # such meeting points, the line must end near one of them
                for c, pt in ((c0, parts[0].coords[0] if parts else None), (c1, parts[-1].coords[-1] if parts else None)):
                    cand = bmap.get(round(c, 1))
                    if pt is not None and cand:
                        d = min(math.dist(pt, n) for n in cand)
                        if d > END_TOL_M:
                            fail = f'section end {d:.0f} m from the junction or border named in the CSD'
                if not fail:
                    err = abs(L - want * cov) / (want * cov) if cov else 1
                    short = want < 500
                    if cov >= 0.98 and methods <= {'between anchors'} and (err <= 0.2 or (short and abs(L - want) <= 100)) and off <= 0.05:
                        tier = 'A'
                    elif cov >= 0.8 and (err <= 0.35 or (short and abs(L - want * cov) <= 150)) and off <= 0.2:
                        tier = 'B'
                    else:
                        why = '; '.join(sorted({w for c, w in model.problems if c0 - 5000 <= c <= c1})) or 'could not place'
                        fail = f'covered {cov:.0%}, length {L:.0f}/{want:.0f} m: {why}'[:200]
                if not fail:
                    placed = (parts, L, tier, how, f'coverage {cov:.0%}; off road {road}: {off:.1%}')
            # ŘSD's own section ends (census map): place a section the junction method could not,
            # and replace a placed line whose ends are both far from ŘSD's ends
            rl = rsd.get(r['section_id']) if rsd else None
            if rl is not None and not rsd_fits(rl, want):
                rl = None
            if rl is not None and placed:
                dev = MultiLineString(placed[0]).hausdorff_distance(rl)
                if dev > 2 * END_TOL_M:
                    alt = rsd_place(net, road, rl, want)
                    if alt[0]:
                        placed = alt[0]; report.append((r['section_id'], road, f'junction line strayed {dev:.0f} m from the ŘSD line', 'replaced by the line between the ŘSD ends'))
            if rl is not None and not placed:
                alt, why2 = rsd_place(net, road, rl, want)
                if alt:
                    placed = alt
                else:
                    fail = f'{fail}; ŘSD ends: {why2}'
            if not placed:
                report.append((r['section_id'], road, fail, 'left out')); continue
            parts, L, tier, method, qa = placed
            cls = road_class(road)
            p = {'country': 'CZ', 'region': r['region'], 'section_id': r['section_id'], 'road': road,
                 'roadDisplay': f'{cls}/{road}', 'network': cls, 'officialLengthKm': round(want / 1000, 3),
                 'geometryLengthKm': round(L / 1000, 3), 'lengthErrorPct': round(100 * (L - want) / want, 1),
                 'name': f"{r['start']} – {r['end']}", 'start': r['start'], 'end': r['end'],
                 'average': int(r['sv']), 'heavyCount': int(r['tv']) if r['tv'] is not None else None,
                 'heavyPct': round(100 * r['tv'] / r['sv'], 1) if r['tv'] is not None and r['sv'] else None,
                 **{k: int(v) if v is not None else None for k, v in r['days'].items()},
                 'source': SOURCE, 'geometrySource': 'OpenStreetMap',
                 'geometryMethod': method,
                 'confidenceTier': tier, 'geometryQA': qa, '__country': 'CZ'}
            if r['takes_from']:
                p['note'] = f"Not counted in 2025; ŘSD uses the value of section {r['takes_from']}."
            feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
    return feats, report, rows


def compare(feats, ref_path):
    ref = {str(f['properties']['section_id']): f for f in json.load(open(ref_path, encoding='utf-8'))['features']}
    mine = {str(f['properties']['section_id']): f for f in feats}
    common = set(ref) & set(mine)
    diff = Counter()
    for k in common:
        for name in ('average', 'heavyCount'):
            if ref[k]['properties'].get(name) != mine[k]['properties'].get(name):
                diff[name] += 1
    d = sorted(transform(TO_M, shape(mine[k]['geometry'])).hausdorff_distance(transform(TO_M, shape(ref[k]['geometry']))) for k in common)
    print(f'reference {len(ref)} sections, built {len(mine)}; in both {len(common)}; only in reference {len(set(ref) - set(mine))}, only built {len(set(mine) - set(ref))}')
    print(f'traffic value differences: {dict(diff) or 0}')
    if d:
        print(f'geometry difference: median {d[len(d)//2]:.0f} m, 90% {d[int(.9*len(d))]:.0f} m; within 50 m: {sum(x <= 50 for x in d)}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csd', required=True)
    ap.add_argument('--osm', nargs='+', required=True)
    ap.add_argument('--regions', nargs='+', default=sorted(set(REGIONS.values())))
    ap.add_argument('--output', required=True)
    ap.add_argument('--report'); ap.add_argument('--compare'); ap.add_argument('--carry-over')
    ap.add_argument('--rsd', help='ŘSD census-map section lines (json from pipeline/rsd_sections.py) used as section ends')
    a = ap.parse_args()
    feats, report, rows = build(a)
    usable = [r for r in rows if r['sv'] is not None]
    placed = {f['properties']['section_id'] for f in feats}
    if a.carry_over:
        n = 0
        for f in json.load(open(a.carry_over, encoding='utf-8'))['features']:
            p = dict(f['properties'])
            if str(p.get('section_id')) in placed:
                continue
            p['geometryMethod'] = 'CARRIED_OVER_V29_1:' + str(p.get('geometryMethod', ''))
            p['geometryQA'] = 'Line kept from V29.1: this build could not place the section. ' + str(p.get('geometryQA', ''))
            feats.append({'type': 'Feature', 'properties': p, 'geometry': f['geometry']}); n += 1
            report.append((p.get('section_id'), p.get('road'), 'not placed by this build', 'line kept from V29.1'))
        print(f'carried over {n} sections from {a.carry_over}')
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    by_cls = Counter(road_class(r['road']) for r in usable)
    got = Counter(f['properties']['network'] for f in feats if f['properties']['section_id'] in placed)
    print(f'usable sections {len(usable)}; placed by this build {len(placed)} ({100 * len(placed) / max(1, len(usable)):.1f}%); '
          + ', '.join(f'{k} {got[k]}/{by_cls[k]}' for k in ('I', 'II', 'III')))
    print('tiers', dict(Counter(f['properties']['confidenceTier'] for f in feats if f['properties']['section_id'] in placed)))
    for reg in sorted(set(a.regions)):
        u = sum(1 for r in usable if r['region'] == reg); g = sum(1 for f in feats if f['properties']['region'] == reg and f['properties']['section_id'] in placed)
        print(f'  {reg}: {g}/{u} = {100 * g / max(1, u):.1f}%')
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['section_id', 'road', 'problem', 'outcome']); w.writerows(report)
    if a.compare:
        compare(feats, a.compare)


if __name__ == '__main__':
    main()

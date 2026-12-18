#!/usr/bin/env python3
"""Build austria_lower_traffic_2025.geojson from the Lower Austria permanent counters and the GIP road graph.

Inputs
  --counters  JDTV_2025_Niederosterreich.xlsx (Amt der NÖ Landesregierung): sheet 'Zähldaten'
              (2025 daily averages per counter, direction and vehicle group) and sheet
              'Koordinaten' (counter position, current road number, km, direction names)
  --gip       GIP extract with layers 'edge' and 'Link' (AT_NOE_BGLD_BL.gpkg): B and L roads
              of Lower Austria and Burgenland

Traffic (copied, never estimated): both directions together ('Gesamt').
  average = Kfz DTV Mon–Sun, heavyCount = LkwÄ DTV Mon–Sun (trucks, buses and cars with
  trailers), plus measured Mon–Fri, Mon, Tue–Thu, Fri, Sat and Sun/holiday averages.

Geometry
  Counters give a value at one point, so the line drawn for a counter is an estimate of how far
  that value holds:
  * B roads: each counter owns the stretch of its B road (GIP road number) that is closer to it
    than to any other counter on that road, along the road, and at most --cap-km from it.
    Stretches stop at the Lower Austria border. B roads without a counter are not drawn.
  * L roads: a short stretch, --l-stretch-m each way from the counter, following the straightest
    continuation at each junction. It marks where the counter is; nothing is extrapolated.
  The counter's road number and position come from sheet 'Koordinaten' (current numbering; three
  former B roads are now L roads there).

Usage
  python pipeline/build_lower_austria.py --counters JDTV_2025_Niederosterreich.xlsx \\
      --gip AT_NOE_BGLD_BL.gpkg --output austria_lower_traffic_2025.geojson [--report at_noe_report.csv]
Needs: pip install openpyxl geopandas pyogrio shapely pyproj networkx
"""
from __future__ import annotations
import argparse, csv, json, math, re, warnings
from collections import defaultdict

warnings.filterwarnings('ignore')
import openpyxl
import networkx as nx
import pyogrio
from shapely.geometry import Point, LineString, MultiLineString
from shapely.ops import substring, linemerge, transform, unary_union
from pyproj import Transformer

EPSG = 31287                                   # MGI / Austria Lambert, metres
TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
TO_DEG = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
SOURCE = 'Land Niederösterreich, automatische Dauerzählstellen 2025 (CC BY 4.0)'
NOISE_SOURCE = ('EU Environmental Noise Directive, major roads of Lower Austria (Umweltbundesamt / '
                'BMK, data.gv.at, CC BY 4.0): annual traffic flow')
DAYCOLS = {'average': 'DTVMS', 'workday': 'DTVMF', 'mon': 'DTVMO', 'tuethu': 'DTVDD', 'fri': 'DTVFR', 'sat': 'DTVSA', 'sunhol': 'DTVSF'}


def read_counters(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb['Zähldaten'].iter_rows(values_only=True))
    h = rows[0]
    vals = defaultdict(dict)
    for r in rows[1:]:
        if not r[0]:
            continue
        d = dict(zip(h, r))
        if d['RINAME'] != 'Gesamt':
            continue
        grp = 'all' if d['FZTYP'] == 'Kfz' else 'heavy'
        vals[d['ZNR']][grp] = d
    rows = list(wb['Koordinaten'].iter_rows(values_only=True))
    h = rows[0]
    out = []
    for r in rows[1:]:
        if not r[0]:
            continue
        k = dict(zip(h, r))
        z = k['Zst_NR']
        if z not in vals or 'all' not in vals[z]:
            continue
        a, hv = vals[z]['all'], vals[z].get('heavy', {})
        typ, nr, suf = str(k['Zst_Str-Typ']).strip(), str(k['Zst_Str-Nr']).strip(), str(k['Zst_Str-Zus'] or '').strip()
        c = dict(station=z, name=k['Zst_Ortsbezeichnung'], type=typ, road=f'{typ}{nr}{suf}', display=f'{typ} {nr}{suf}',
                 km=k['Zst_Str-km'], dir1=k['Zst_Bez-Ri1-fern'], dir2=k['Zst_Bez-Ri2-fern'], district=k['Zst_Bezirk'],
                 municipality=k['Zst_Gemeinde'], lon=k['Zst_WGS84_1'], lat=k['Zst_WGS84_2'],
                 days=(a.get('GTMS') or 0, a.get('ETMS') or 0),
                 old_road=f"{a['STRTYP']}{a['STRNR']}{a['KZABC'] or ''}")
        for key, col in DAYCOLS.items():
            c[key] = a.get(col)
            c[key + '_heavy'] = hv.get(col)
        out.append(c)
    return out


def read_gip(path):
    e = pyogrio.read_dataframe(path, layer='edge', columns=['object_id', 'node_from_id', 'node_to_id', 'edge_category', 'regional_code'])
    e = e[e['regional_code'].astype(str).str.startswith('AT3')].to_crs(EPSG)          # Lower Austria
    links = pyogrio.read_dataframe(path, layer='Link', read_geometry=False, columns=['edge_id', 'short_name_hr'])
    nums = links.dropna(subset=['short_name_hr']).groupby('edge_id')['short_name_hr'].agg(lambda s: set(map(str, s)))
    edges = []
    for oid, nf, nt, cat, geom in zip(e['object_id'], e['node_from_id'], e['node_to_id'], e['edge_category'], e.geometry):
        if geom is None or geom.is_empty:
            continue
        g = geom if geom.geom_type == 'LineString' else linemerge(geom)
        if g.geom_type != 'LineString':
            g = max(g.geoms, key=lambda x: x.length)
        edges.append(dict(id=oid, u=nf, v=nt, cat=cat, geom=g, nums=nums.get(oid, set())))
    return edges


class Road:
    """Graph of all GIP edges that carry one road number."""

    def __init__(self, edges):
        self.edges = edges
        self.G = nx.MultiGraph()
        for i, ed in enumerate(edges):
            self.G.add_edge(ed['u'], ed['v'], key=i, len=ed['geom'].length)

    def nearest(self, pt, maxd):
        best = min(range(len(self.edges)), key=lambda i: self.edges[i]['geom'].distance(pt), default=None)
        if best is None or self.edges[best]['geom'].distance(pt) > maxd:
            return None, None
        return best, self.edges[best]['geom'].project(pt)


def b_stretches(road_edges, counters, cap_m):
    """{station: [LineString]} for the counters on one B road (see module docstring)."""
    R = Road(road_edges)
    geoms = {}                                   # (node a, node b) -> [(length, piece from a to b)]
    placed = {}
    on_edge = defaultdict(list)
    for c in counters:
        i, t = R.nearest(c['pt'], 150)
        if i is None:
            continue
        on_edge[i].append((t, ('C', c['station'])))
        placed[c['station']] = R.edges[i]['geom'].distance(c['pt'])
    for i, ed in enumerate(R.edges):
        g, L = ed['geom'], ed['geom'].length
        cuts = sorted(on_edge.get(i, []))
        pts = [(0.0, ed['u'])] + cuts + [(L, ed['v'])]
        for (t0, a), (t1, b) in zip(pts, pts[1:]):
            if t1 - t0 >= 0.01:
                geoms.setdefault((a, b), []).append((t1 - t0, substring(g, t0, t1)))
    H = nx.MultiGraph()
    for (a, b), lst in geoms.items():
        for L, piece in lst:
            H.add_edge(a, b, len=L, geom=piece, a=a)
    sources = [('C', s) for s in placed]
    if not sources:
        return {}, placed
    dist, paths = nx.multi_source_dijkstra(H, sources, weight='len', cutoff=cap_m)
    owner = {n: p[0][1] for n, p in paths.items()}
    out = defaultdict(list)
    for a, b, d in H.edges(data=True):
        L, g = d['len'], d['geom']
        if d['a'] != a:                          # networkx may hand the edge back the other way round
            a, b = b, a
        if L <= 0:
            continue
        da, db = dist.get(a), dist.get(b)
        oa, ob = owner.get(a), owner.get(b)
        parts = []
        if oa is not None and oa == ob:
            x0, x1 = min(L, cap_m - da), max(0, L - (cap_m - db))      # reachable from a: [0, x0]; from b: [x1, L]
            parts += [(0, L, oa)] if x1 <= x0 else [(0, x0, oa), (x1, L, ob)]
        else:
            s = L if db is None else 0 if da is None else min(L, max(0, (db + L - da) / 2))
            if oa is not None:
                parts.append((0, min(s, cap_m - da), oa))
            if ob is not None:
                parts.append((max(s, L - (cap_m - db)), L, ob))
        for t0, t1, who in parts:
            if t1 - t0 > 1:
                out[who].append(substring(g, t0, t1))
    return out, placed


def l_stretch(edges, index, c, half_m):
    """Line of about 2 × half_m through the counter, straightest continuation at each node."""
    pt = c['pt']
    cand = index.get(c['pt'], 60)
    if not cand:
        return None, None
    i = min(cand, key=lambda j: edges[j]['geom'].distance(pt))
    d0 = edges[i]['geom'].distance(pt)
    by_node = defaultdict(list)
    for j in index.near(edges[i]['geom'].buffer(half_m * 1.5)):
        by_node[edges[j]['u']].append(j); by_node[edges[j]['v']].append(j)
    g, t = edges[i]['geom'], edges[i]['geom'].project(pt)
    pieces = []
    for forward in (True, False):
        need, cur, node = half_m, i, (edges[i]['v'] if forward else edges[i]['u'])
        seg = substring(g, t, g.length) if forward else LineString(list(substring(g, 0, t).coords)[::-1])
        nums = edges[i]['nums']
        while True:
            if seg.length >= need:
                pieces.append(substring(seg, 0, need)); break
            pieces.append(seg); need -= seg.length
            cs = list(seg.coords)
            if len(cs) < 2:
                break
            hx, hy = cs[-1][0] - cs[-2][0], cs[-1][1] - cs[-2][1]
            best, bang = None, 60.0
            for j in by_node.get(node, []):
                if j == cur:
                    continue
                gj = edges[j]['geom']
                nxt = gj if edges[j]['u'] == node else LineString(list(gj.coords)[::-1])
                q = list(nxt.coords)
                ang = abs(math.degrees(math.atan2(hx * (q[1][1] - q[0][1]) - hy * (q[1][0] - q[0][0]),
                                                  hx * (q[1][0] - q[0][0]) + hy * (q[1][1] - q[0][1]))))
                if nums and edges[j]['nums'] and not (nums & edges[j]['nums']):
                    ang += 45                   # prefer staying on the same road number
                if ang < bang:
                    best, bang, bseg = j, ang, nxt
            if best is None:
                break
            cur, seg = best, bseg
            node = edges[best]['v'] if edges[best]['u'] == node else edges[best]['u']
    parts = [p for p in pieces if p.length > 0]
    return parts, d0


class Index:
    def __init__(self, edges):
        from shapely.strtree import STRtree
        self.tree = STRtree([e['geom'] for e in edges])

    def get(self, pt, d):
        return list(self.tree.query(pt.buffer(d)))

    def near(self, geom):
        return list(self.tree.query(geom))


def to_geojson(parts):
    def r(ln): return [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c) for c in ln.coords)]
    m = linemerge(MultiLineString(parts)) if len(parts) > 1 else parts[0]
    lines = [m] if m.geom_type == 'LineString' else list(m.geoms)
    if len(lines) == 1:
        return {'type': 'LineString', 'coordinates': r(lines[0])}
    return {'type': 'MultiLineString', 'coordinates': [r(l) for l in lines]}


def noise_stretches(path, counter_lines, gap_m, min_m, report):
    """Busy B/L roads from the EU noise-mapping file (roads with more than 3 million vehicles a
    year) that no counter stretch covers. Only the parts farther than gap_m from every counter
    line are kept, and only if they add up to min_m. average = annual flow / 365; the file has
    no heavy-vehicle or weekday values and does not state the count year."""
    g = pyogrio.read_dataframe(path, layer='MajorRoadSource')
    g = g[g['roadNationalCode'].astype(str).str.startswith('NOE')].to_crs(EPSG)
    covered = unary_union(counter_lines).buffer(gap_m)
    out = []
    for code, name, flow, geom in zip(g['roadNationalCode'], g['roadName_localName'], g['annualTrafficFlow'], g.geometry):
        m = re.match(r'LRegNoe-([BL])\s*(\d+\w?)\s*/\s*(.+)', str(name))
        if not m or geom is None or not flow:
            report.append((code, str(name), 'name is not a plain B or L road number (branch or ramp), or no traffic flow', 'left out')); continue
        rest = geom.difference(covered)
        parts = [p for p in (getattr(rest, 'geoms', None) or [rest]) if p.geom_type == 'LineString' and p.length >= 200]
        L = sum(p.length for p in parts)
        if L < min_m:
            continue
        net_cls, num = m.group(1), m.group(2)
        km = m.group(3).strip()
        p = {'country': 'AT', 'region': 'Niederösterreich', 'kind': 'noise', 'road': f'{net_cls} {num}', 'roadDisplay': f'{net_cls} {num}',
             'network': net_cls, 'name': km, 'noiseId': code, 'annualTrafficFlow': int(flow), 'average': round(flow / 365),
             'heavyCount': None, 'source': NOISE_SOURCE, 'geometrySource': 'EU noise-mapping road line (not GIP)',
             'geometryMethod': f'Part of the noise-mapping line farther than {gap_m:g} m from any counter stretch',
             'stretchKm': round(L / 1000, 2), 'noiseLineKm': round(geom.length / 1000, 2), 'confidence': 'medium',
             'note': 'Annual traffic from EU noise mapping; the count year is not stated.', '__country': 'AT'}
        out.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--counters', required=True)
    ap.add_argument('--gip', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--report')
    ap.add_argument('--cap-km', type=float, default=15.0)
    ap.add_argument('--l-stretch-m', type=float, default=500.0)
    ap.add_argument('--noise', help='MajorRoadSource.gpkg: add busy B/L road stretches not covered by a counter')
    ap.add_argument('--noise-gap-m', type=float, default=30.0)
    ap.add_argument('--noise-min-m', type=float, default=500.0)
    a = ap.parse_args()
    counters = read_counters(a.counters)
    for c in counters:
        c['pt'] = Point(TO_M(c['lon'], c['lat']))
    edges = read_gip(a.gip)
    index = Index(edges)
    by_num = defaultdict(list)
    for ed in edges:
        for n in {n.replace(' ', '') for n in ed['nums']}:
            by_num[n].append(ed)
    feats, report = [], []
    lines, snap = {}, {}
    for road in sorted({c['road'] for c in counters if c['type'] == 'B'}):
        cs = [c for c in counters if c['road'] == road]
        got, placed = b_stretches(by_num.get(road, []), cs, a.cap_km * 1000)
        for c in cs:
            if c['station'] in got:
                lines[c['station']] = got[c['station']]; snap[c['station']] = placed[c['station']]
    for c in counters:
        if c['type'] == 'L':
            parts, d = l_stretch(edges, index, c, a.l_stretch_m)
            if parts:
                lines[c['station']] = parts; snap[c['station']] = d
    for c in counters:
        z = c['station']
        if c['average'] is None:
            report.append((z, c['display'], 'no 2025 value', 'left out')); continue
        if z not in lines:
            report.append((z, c['display'], f"no GIP road {c['display']} within 150 m of the counter", 'left out')); continue
        parts = lines[z]
        L = sum(p.length for p in parts)
        isb = c['type'] == 'B'
        heavy = c['average_heavy']
        p = {'country': 'AT', 'region': 'Niederösterreich', 'road': c['road'], 'roadDisplay': c['display'], 'network': c['type'],
             'station': z, 'stationName': c['name'], 'stationKm': c['km'], 'district': c['district'], 'municipality': c['municipality'],
             'directions': f"{c['dir1']} – {c['dir2']}",
             'average': int(c['average']), 'heavyCount': int(heavy) if heavy is not None else None,
             'heavyPct': round(100 * heavy / c['average'], 1) if heavy is not None and c['average'] else None,
             **{k: (int(c[k]) if c[k] is not None else None) for k in DAYCOLS if k != 'average'},
             **{k + '_heavy': (int(c[k + '_heavy']) if c[k + '_heavy'] is not None else None) for k in DAYCOLS if k != 'average'},
             'countDays': f'{c["days"][0]} + {c["days"][1]}',
             'trafficYear': 2025, 'source': SOURCE, 'geometrySource': 'GIP (Graphenintegrations-Plattform)',
             'geometryMethod': (f"Counter value drawn along {c['display']} to halfway to the next counter, at most {a.cap_km:g} km" if isb
                                else f"Short stretch of {2 * a.l_stretch_m / 1000:g} km at the counter"),
             'stretchKm': round(L / 1000, 2), 'counterSnapM': round(snap[z], 1),
             'confidence': 'medium' if isb else 'high', '__country': 'AT'}
        if c['old_road'] != c['road'].replace(' ', ''):
            p['note'] = f"Counted as {c['old_road'].replace('B', 'B ')} in the data sheet; now {c['display']}."
        if sum(c['days']) < 300:
            p['note'] = (p.get('note', '') + f" Values from {sum(c['days'])} counting days.").strip()
        feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
    if a.noise:
        feats += noise_stretches(a.noise, [p for parts in lines.values() for p in parts], a.noise_gap_m, a.noise_min_m, report)
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    cf = [f for f in feats if f['properties'].get('kind') != 'noise']
    nb = sum(1 for f in cf if f['properties']['network'] == 'B'); nl = len(cf) - nb
    kb = sum(f['properties']['stretchKm'] for f in cf if f['properties']['network'] == 'B')
    nf = [f for f in feats if f['properties'].get('kind') == 'noise']
    print(f'counters {len(counters)}; drawn {len(cf)} (B {nb}, {kb:.0f} km; L {nl}); left out {len(report)}; '
          f'noise-file stretches {len(nf)} ({sum(f["properties"]["stretchKm"] for f in nf):.0f} km)')
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['station', 'road', 'problem', 'outcome']); w.writerows(report)
        for r in report:
            print('  ', r)


if __name__ == '__main__':
    main()

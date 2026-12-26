#!/usr/bin/env python3
"""Build poland_traffic_2025.geojson from the GDDKiA GPR 2025 tables and OpenStreetMap roads.

Scope: national roads (DK, without motorways A and expressways S) and voivodeship roads (DW)
in Podkarpackie, Małopolskie, Śląskie, Opolskie and (since V29.15) Dolnośląskie. --regions builds
only some of them, for example --regions 2 for Dolnośląskie.

Inputs
  --dk-sdrr / --dk-sdrdr / --dk-sdrl   GPR 2025 national-road tables: annual, workday, summer
  --dk-sections                        2025_DK_OdcPom_Web.zip: official national-road section lines
                                       (generalised; used only for each section's two end points)
  --dw-sections / --dw-traffic         GPR 2025 voivodeship-road tables: Tab01 (sections and
                                       measurement points) and Tab02 (annual traffic)
  --osm                                OSM extracts covering the four voivodeships
                                       (.osm.pbf, or Geofabrik *-free.shp.zip)

Traffic values are copied from the tables. Heavy vehicles = trucks without trailer +
trucks with trailer + buses (GPR columns), as in production V29.1.

Geometry (every vertex comes from OSM; nothing is drawn freehand)
  * DK: shortest path along OSM ways with the same road number between the section's
    official end points (from the GDDKiA section file); accepted if its length is
    80-125% of the official section length.
  * DW: the road is modelled as OSM paths between the official measurement points, whose
    chainage is known; each section is cut out of that by its start/end chainage. Before the
    first and after the last measurement point the line is extended along OSM by the
    chainage distance.
  * DW in Dolnośląskie: placed by the junctions named in the descriptions, see place_by_junctions.py.
  * Confidence: A = complete and length within 10% of the official length;
    B = complete within 25% or partly extended; sections that cannot be placed are
    left out and listed in the report.

Usage
  python pipeline/build_poland.py --dk-sdrr 25_dk_KRAJ_..._SDRR.xlsx --dk-sdrdr ..._SDRDR.xlsx --dk-sdrl ..._SDRL.xlsx \
      --dk-sections 2025_DK_OdcPom_Web.zip --dw-sections Tab01_25_dw_KRAJ_....xlsx --dw-traffic Tab02_25_dw_KRAJ_....xlsx \
      --osm malopolskie.osm.pbf slaskie.osm.pbf opolskie.osm.pbf podkarpackie-free.shp.zip \
      --output poland_traffic_2025.geojson [--report pl_report.csv] [--compare <V29.1 file>]
One more region for a map version:  ... --regions 2 --add-to V29.15-candidate
Then: python tools/prepare_data.py --out data --coverage-only   (in the folder of the map version)
Needs: pip install openpyxl geopandas pyogrio shapely pyproj networkx scipy osmium
"""
from __future__ import annotations
import argparse, csv, json, math, re, sys, warnings
from collections import Counter, defaultdict

warnings.filterwarnings('ignore')
import openpyxl
import shapely
from shapely.geometry import shape, LineString, MultiLineString, Point
from shapely.ops import transform, linemerge
from pyproj import Transformer

sys.path.insert(0, __import__('os').path.dirname(__file__))
from osm_roads import load_ref_ways, RoadNetwork, LinearRoad
from place_by_junctions import Roads, grade, inside, place_chain

EPSG = 2180                                  # PUWG 1992, metres
TO_M = Transformer.from_crs(4326, EPSG, always_xy=True).transform
TO_DEG = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
VOIV = {2: 'Dolnośląskie', 12: 'Małopolskie', 16: 'Opolskie', 18: 'Podkarpackie', 24: 'Śląskie'}
# GPR 2025 lists the Rzeszów-Barwinek part of the E371 corridor (Podkarpackie) as road 9;
# OSM still maps it as road 19. Tried only when the section cannot be placed on road 9.
DK_ALIAS = {(18, '9'): ['19']}
# Regions whose regional roads are placed by the junctions named in the section descriptions
# (place_by_junctions.py). The older regions keep their lines from the chainage method.
BY_JUNCTIONS = {2}
# Roads the descriptions still call by an old number: DK 3 west of Bolków is DK 5 since the S3 opened.
RENAMED = {2: {'3': '5'}}
# Section ends whose description names only a street: DW 367 follows DW 320 through Kamienna Góra.
END_HINTS = {'02171': {'320'}}
SOURCE = 'GDDKiA GPR 2025'


def osm_ref(r: str) -> str:
    """OSM road number for a GPR road code: '94g' -> '94', 'DK 84' -> '84'."""
    m = re.match(r'\D*?(\d+)', str(r))
    return m.group(1) if m else str(r)


def num(v):
    if v is None or v == '' or v == '-':
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        return float(str(v).replace(',', '.').replace(' ', ''))
    except ValueError:
        return None


def table_rows(path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    return [r for r in ws.iter_rows(values_only=True) if r and r[0] is not None and re.fullmatch(r'\d+', str(r[0]).strip())]


# ---------------------------------------------------------------- national roads (DK)
def read_dk(sdrr, sdrdr, sdrl):
    def by_id(path):
        out = {}
        for r in table_rows(path):
            out[str(r[0]).strip()] = r
        return out
    A, W, S = by_id(sdrr), by_id(sdrdr), by_id(sdrl)
    secs = []
    for sid, r in A.items():
        woj = int(num(r[19]) or 0)
        if woj not in VOIV:
            continue
        roads = [x.strip() for x in str(r[1]).split('\n') if x.strip()]
        if any(x[:1] in ('A', 'S') for x in roads):
            continue                                     # motorways and expressways excluded
        def vals(row):
            if row is None or num(row[8]) is None:
                return None, None
            heavy = sum(num(row[i]) or 0 for i in (13, 14, 15))
            return int(num(row[8])), int(heavy)
        at, ah = vals(r); wt, wh = vals(W.get(sid)); st, sh = vals(S.get(sid))
        secs.append(dict(gpr_id=sid, roads=roads, woj=woj, pkStart=num(r[3]), pkEnd=num(r[4]),
                         officialLengthKm=num(r[5]), name=str(r[6] or '').strip(), section_type=r[7],
                         annual=(at, ah), workday=(wt, wh), summer=(st, sh), note=(r[21] or None)))
    return secs


def read_dk_lines(path):
    """Official section lines by section number, as a list of parts (a section can consist of
    several pieces, e.g. a road and its separately chained variants)."""
    import geopandas as gpd
    g = gpd.read_file(f'zip://{path}').to_crs(EPSG)
    out = {}
    for sid, geom in zip(g['NR2025'].astype(str), g.geometry):
        if geom is None:
            continue
        m = linemerge(geom) if geom.geom_type == 'MultiLineString' else geom
        parts = [m] if m.geom_type == 'LineString' else list(m.geoms)
        out[sid.strip()] = [x for x in parts if x.length > 30]
    return out


# ---------------------------------------------------------------- voivodeship roads (DW)
def read_dw(sections_xlsx, traffic_xlsx):
    T = {str(r[0]).strip(): r for r in table_rows(traffic_xlsx)}
    secs = []
    for r in table_rows(sections_xlsx):
        sid = str(r[0]).strip()
        woj = int(num(r[13]) or 0)
        if woj not in VOIV:
            continue
        t = T.get(sid)
        total = num(t[7]) if t else None
        heavy = sum(num(t[i]) or 0 for i in (12, 13, 14)) if t and total is not None else None
        lat, lon = num(r[8]), num(r[9])
        secs.append(dict(gpr_id=sid, roads=[str(r[1]).strip()], woj=woj, pkStart=num(r[2]), pkEnd=num(r[3]),
                         officialLengthKm=num(r[4]), name=str(r[5] or '').strip(), section_type=r[6],
                         mp=num(r[7]), lat=lat, lon=lon, town=(str(r[12]).strip() if r[12] else None),
                         annual=(int(total) if total is not None else None, int(heavy) if heavy is not None else None),
                         note=(r[15] or None)))
    return secs


# ---------------------------------------------------------------- geometry
def place_dk(net, road, parts, official):
    """Place every part of an official section line; see place_dk_part."""
    placed, offs, qas = [], [], []
    for line in parts:
        res, why = place_dk_part(net, road, line, line.length * official / max(1.0, sum(x.length for x in parts)))
        if not res:
            return None, why
        placed.append(res[0]); offs.append(res[1]); qas.append(res[2])
    total = sum(g.length for g in placed)
    off = max(offs)
    tier = tier_for(total, official, 1.0, {'endpoints'}, off)
    if tier is None:
        return None, f'OSM path {total:.0f} m vs official {official:.0f} m'
    return (placed, off, ' | '.join(qas), tier), None


def place_dk_part(net, road, line, official):
    """Path along OSM road `road` between the two ends of the official (generalised) section line.
    If the direct path does not fit the official length, route through the official line's
    intermediate points instead (keeps the path on the official corridor, e.g. the old road
    rather than a bypass with the same number). Returns ((geom, off_ref, qa, tier), None) or (None, why)."""
    p0, p1 = line.coords[0], line.coords[-1]
    n0, d0 = net.snap(road, p0, 300); n1, d1 = net.snap(road, p1, 300)
    if n0 is None or n1 is None:
        return None, f'section end {max(d0 or 0, d1 or 0):.0f} m from OSM road {road}'
    tries = []
    path = net.path(road, n0, n1)
    if path and len(path) >= 2:
        tries.append(('direct', path))
    # waypoint route through the official line's vertices (and points every 500 m along it)
    pts = [line.interpolate(x) for x in range(500, int(line.length), 500)]
    wps = [n0]
    for pt in pts:
        n, d = net.snap(road, (pt.x, pt.y), 150)
        if n is not None and n != wps[-1]:
            wps.append(n)
    wps.append(n1)
    wpath = [n0]
    for u, v in zip(wps, wps[1:]):
        seg = net.path(road, u, v)
        if not seg:
            wpath = None; break
        wpath += seg[1:]
    if wpath and len(wpath) >= 2 and len(wps) > 2:
        tries.append(('via official line', wpath))
    best, why = None, 'OSM road not connected between the section ends'
    for how, pth in tries:
        geom = LineString(pth)
        if geom.length > 1.5 * official + 300:      # a waypoint path can double back; never accept that
            why = f'OSM path {geom.length:.0f} m vs official {official:.0f} m'; continue
        off = net.off_ref_share(road, pth)
        tier = tier_for(geom.length, official, 1.0, {'endpoints'}, off)
        if tier is None or not (0.8 * official - 100 <= geom.length <= 1.25 * official + 150):
            why = f'OSM path {geom.length:.0f} m vs official {official:.0f} m'; continue
        cand = (geom, off, f'end-point snaps {d0:.0f}/{d1:.0f} m; {how}; off road {road}: {off:.1%}', tier)
        if best is None or abs(geom.length - official) < abs(best[0].length - official):
            best = cand
    return (best, None) if best else (None, why)



def crossing_refs(text, own):
    """Road numbers named in a section-end description, e.g. 'ŻŁOBIZNA /DK94, DW462/' -> ['94', '462']."""
    out = []
    for m in re.finditer(r'\b(?:DK|DW)\s?(\d+)|\b([AS]\d+)\b', text or ''):
        r = m.group(1) or m.group(2)
        if r and r != own and r not in out:
            out.append(r)
    return out


def junction_anchors(net, road, secs):
    """Extra anchors at section ends: where this road meets the road named at that end
    (GPR names ends like 'GRODKÓW /UL. KRAKOWSKA (DW385)/'). Of several meeting points, the one
    whose distance along the road from the section's own measurement point fits the chainage
    is used; none is used if none fits within 15% (min 300 m)."""
    out = []
    for s in secs:
        if s['mp'] is None or s['lat'] is None or s['pkStart'] is None or s['pkEnd'] is None:
            continue
        if not (s['pkStart'] <= s['mp'] <= s['pkEnd']):
            continue
        mp_node, d = net.snap(road, TO_M(s['lon'], s['lat']), 250)
        if mp_node is None:
            continue
        along = None
        ends = s['name'].split(' - ')
        for text, pk in ((ends[0], s['pkStart']), (ends[-1], s['pkEnd'])):
            want = abs(s['mp'] - pk) * 1000
            if want < 30:
                continue
            cands = [c for r in crossing_refs(text, road) for c in net.junctions(road, r)]
            if not cands:
                continue
            if along is None:
                along = net.along(road, mp_node)
            scored = [(abs(along[c] - want), c) for c in cands if c in along]
            if scored:
                err, best = min(scored)
                if err <= max(300, 0.15 * want):
                    out.append((pk * 1000, best))
    return out



def tier_for(length_m, official_m, coverage, methods, off_ref):
    """A: complete, length within 10%, at most 5% off the numbered road, no extension.
    B: at least 80% placed, length within 25%, at most 20% off the numbered road."""
    err = abs(length_m - official_m * coverage) / (official_m * coverage) if official_m and coverage else 1
    if coverage >= 0.98 and err <= 0.10 and off_ref <= 0.05 and methods <= {'between anchors', 'endpoints'}:
        return 'A'
    if coverage >= 0.8 and err <= 0.25 and off_ref <= 0.2:
        return 'B'
    return None


def to_geojson(parts):
    def r(cs): return [[round(x, 6), round(y, 6)] for x, y in (TO_DEG(*c) for c in cs)]
    merged = linemerge(MultiLineString(parts)) if len(parts) > 1 else parts[0]
    lines = [merged] if merged.geom_type == 'LineString' else list(merged.geoms)
    if len(lines) == 1:
        return {'type': 'LineString', 'coordinates': r(lines[0].coords)}
    return {'type': 'MultiLineString', 'coordinates': [r(l.coords) for l in lines]}


def dw_properties(s, woj, code, tier, length_m, geometry_source, method, qa):
    road, (at, ah) = osm_ref(code), s['annual']
    official = 1000 * (s['pkEnd'] - s['pkStart'])
    p = {'gpr_id': s['gpr_id'], 'section_id': s['gpr_id'], 'road': road, 'network': 'DW', 'road_class': 'II',
         'roadDisplay': f'DW {road}', 'name': s['name'], 'voivodeship': VOIV[woj], 'town': s['town'],
         'pkStart': s['pkStart'], 'pkEnd': s['pkEnd'], 'officialLengthKm': s['officialLengthKm'], 'mp': s['mp'],
         'lat': s['lat'], 'lon': s['lon'], 'average': at, 'heavyCount': ah,
         'heavyPct': round(100 * ah / at, 1) if at else None, 'source': SOURCE,
         'geometrySource': geometry_source, 'geometryMethod': method, 'confidenceTier': tier,
         'geometryLengthKm': round(length_m / 1000, 3), 'lengthErrorPct': round(100 * (length_m - official) / official, 1),
         'alignmentQA': qa, 'searchKeys': [road, f'DW{road}'], '__country': 'PL'}
    if code != road:
        p['gprRoad'] = code          # GPR's own code for a separately chained part of the road
    if s['note']:
        p['note'] = str(s['note'])
    return p


def read_all_ways(extracts):
    from functools import partial
    from multiprocessing import Pool
    from fill_czech_gaps import read_ways
    with Pool(min(4, len(extracts))) as pool:
        return [w for part in pool.map(partial(read_ways, to_m=TO_M), extracts, chunksize=1) for w in part]


def point_misfit(s, line):
    """Metres between the measurement point's place on the line and its kilometre."""
    if s['lat'] is None or not inside(s, 0):
        return 0
    return abs(line.project(Point(TO_M(s['lon'], s['lat']))) - 1000 * (s['mp'] - s['pkStart']))


def add_by_junctions(roads, woj, code, secs, feats, report):
    """Regional roads of one chain, placed by the junctions named in their descriptions."""
    road = osm_ref(code)
    usable = [s for s in secs if s['pkStart'] is not None and s['pkEnd'] is not None and s['pkEnd'] > s['pkStart']]
    renamed = RENAMED.get(woj, {})
    named = lambda text: {x for r in crossing_refs(text, road) for x in (r, renamed.get(r, r))} - {road}
    ends = [set() for _ in range(len(usable) + 1)]
    for i, s in enumerate(usable):
        first, last = s['name'].split(' - ')[0], s['name'].split(' - ')[-1]
        ends[i] |= named(first) | END_HINTS.get(s['gpr_id'], set()); ends[i + 1] |= named(last)
    placed = place_chain(roads, road, usable, ends, TO_M) if usable else {}
    # (national roads come first in feats)
    drawn = shapely.union_all([transform(TO_M, shape(f['geometry'])) for f in feats if f['properties']['network'] == 'NATIONAL']).buffer(12)
    for s in secs:
        if s['annual'][0] is None:
            report.append((s['gpr_id'], f'DW {code}', 'no 2025 count', 'left out')); continue
        got = placed.get(s['gpr_id'])
        tier, why = grade(*got, s, TO_M) if got else (None, 'no way along OSM roads fits the named junctions, the measurement points and the length')
        if tier is None:
            report.append((s['gpr_id'], f'DW {code}', why, 'left out')); continue
        line, info = got
        # of two sections of one road that cover each other, the one whose measurement point fits its kilometres better stays
        rivals = [t for t in usable if t is not s and t['gpr_id'] in placed and line.intersection(placed[t['gpr_id']][0].buffer(12)).length
                  > 0.2 * min(line.length, placed[t['gpr_id']][0].length)]
        if any(point_misfit(s, line) > point_misfit(t, placed[t['gpr_id']][0]) for t in rivals):
            report.append((s['gpr_id'], f'DW {code}', 'the way found covers another section', 'left out')); continue
        if info['own'] < 0.8 and line.intersection(drawn).length > 0.4 * line.length:
            report.append((s['gpr_id'], f'DW {code}', 'the way found lies on a national road section', 'left out')); continue
        p = dw_properties(s, woj, code, tier, line.length,
                          'OSM road centreline through the GPR 2025 measurement point, between the junctions named in the section description',
                          'GPR_JUNCTIONS_OSM_ROUTE', f"{info['fixed']} of 2 ends at a named junction; on road {info['renumbered'] or road}: {info['own']:.0%}"
                          + (f"; OSM number {info['other']}: {info['other_share']:.0%}" if info['own'] < 0.8 and info['other'] else ''))
        feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson([line])})


def build(a):
    connectors = []
    ways = load_ref_ways(a.osm, EPSG, connectors=connectors)
    net = RoadNetwork(ways, connectors)
    feats, report = [], []

    # ---- DK
    dk_lines = read_dk_lines(a.dk_sections)
    for s in read_dk(a.dk_sdrr, a.dk_sdrdr, a.dk_sdrl):
        at, ah = s['annual']
        if at is None:
            report.append((s['gpr_id'], 'DK ' + '; '.join(s['roads']), 'no 2025 count', 'left out')); continue
        gpr_road = osm_ref(s['roads'][0])
        parts = dk_lines.get(s['gpr_id'])
        official = (s['officialLengthKm'] or 0) * 1000
        if not parts:
            report.append((s['gpr_id'], f'DK {gpr_road}', 'no official section line', 'left out')); continue
        why, placed = None, None
        for road in [gpr_road] + DK_ALIAS.get((s['woj'], gpr_road), []):
            placed, why = place_dk(net, road, parts, official)
            if placed:
                break
        if not placed:
            report.append((s['gpr_id'], f'DK {gpr_road}', why, 'left out')); continue
        geoms, off, qa, tier = placed
        length = sum(g.length for g in geoms)
        wt, wh = s['workday']; st, sh = s['summer']
        pct = lambda h, t: round(100 * h / t, 1) if t else None
        disp_road = '; '.join(s['roads'])
        p = {'gpr_id': s['gpr_id'], 'section_id': s['gpr_id'], 'road': road if road != gpr_road else disp_road,
             'network': 'NATIONAL', 'road_class': 'I', 'roadDisplay': f'DK {road}', 'name': s['name'],
             'voivodeship': VOIV[s['woj']], 'pkStart': s['pkStart'], 'pkEnd': s['pkEnd'], 'officialLengthKm': s['officialLengthKm'],
             'average': at, 'heavyCount': ah, 'heavyPct': pct(ah, at),
             'annual_total': at, 'annual_heavy': ah, 'annual_heavy_pct': pct(ah, at),
             'workday_total': wt, 'workday_heavy': wh, 'workday_heavy_pct': pct(wh, wt),
             'summer_total': st, 'summer_heavy': sh, 'summer_heavy_pct': pct(sh, st),
             'source': SOURCE, 'geometrySource': 'OSM road centreline between official GDDKiA section end points',
             'geometryMethod': 'GDDKIA_ENDPOINTS_OSM_ROUTE', 'confidenceTier': tier,
             'geometryLengthKm': round(length / 1000, 3),
             'lengthErrorPct': round(100 * (length - official) / official, 1) if official else None,
             'alignmentQA': qa, 'searchKeys': [road, f'DK{road}'], '__country': 'PL'}
        if road != gpr_road:
            p['sourceRoad'] = gpr_road
            p['sourceRoadNote'] = f"GPR 2025 lists this section as road {p['sourceRoad']}; it is signed and mapped as road {road}."
        if s['note']:
            p['note'] = str(s['note'])
        feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(geoms)})

    # ---- DW: one linear model per road and voivodeship, anchored at measurement points
    dw = read_dw(a.dw_sections, a.dw_traffic)
    groups = defaultdict(list)
    for s in dw:
        groups[(s['woj'], s['roads'][0])].append(s)    # one chainage system per GPR road code ('935', '935N', ...)
    chains = []
    for (woj, code), secs in groups.items():
        # split where the chainage jumps (e.g. a town section that GPR does not count): anchors on
        # either side of a jump cannot be joined by chainage
        secs = sorted(secs, key=lambda s: (s['pkStart'] is None, s['pkStart'] or 0))
        cur = []
        for s in secs:
            if cur and s['pkStart'] is not None and cur[-1]['pkEnd'] is not None and abs(s['pkStart'] - cur[-1]['pkEnd']) > 0.05:
                chains.append((woj, code, cur)); cur = []
            cur.append(s)
        chains.append((woj, code, cur))
    roads = Roads(read_all_ways(a.osm)) if set(VOIV) & BY_JUNCTIONS else None
    for woj, code, secs in chains:
        road = osm_ref(code)
        if woj in BY_JUNCTIONS:
            add_by_junctions(roads, woj, code, secs, feats, report)
            continue
        anchors = [(s['mp'] * 1000, TO_M(s['lon'], s['lat'])) for s in secs
                   if s['mp'] is not None and s['lat'] is not None and s['lon'] is not None]
        anchors += junction_anchors(net, road, secs)
        starts = [s['pkStart'] * 1000 for s in secs if s['pkStart'] is not None]
        ends = [s['pkEnd'] * 1000 for s in secs if s['pkEnd'] is not None]
        model = LinearRoad(net, road, anchors, snap_m=250, start_m=min(starts) if starts else None,
                           end_m=max(ends) if ends else None)
        for s in secs:
            at, ah = s['annual']
            if at is None:
                report.append((s['gpr_id'], f'DW {code}', 'no 2025 count', 'left out')); continue
            if s['pkStart'] is None or s['pkEnd'] is None or s['pkEnd'] <= s['pkStart']:
                report.append((s['gpr_id'], f'DW {code}', 'no usable chainage', 'left out')); continue
            a_m, b_m = s['pkStart'] * 1000, s['pkEnd'] * 1000
            parts, cov, methods, off = model.cut(a_m, b_m)
            L = sum(p.length for p in parts)
            tier = tier_for(L, b_m - a_m, cov, methods, off) if parts else None
            # safety net: a section must pass its own measurement point when that point lies inside it
            if tier and s['mp'] is not None and a_m <= s['mp'] * 1000 <= b_m and s['lat'] is not None:
                gap = MultiLineString(parts).distance(Point(TO_M(s['lon'], s['lat'])))
                if gap > 300:
                    report.append((s['gpr_id'], f'DW {code}', f'placed line passes {gap:.0f} m from its own measurement point', 'left out'))
                    continue
            if tier is None:
                why = '; '.join(sorted({w for c, w in model.problems if a_m - 20000 <= c <= b_m})) or 'could not place on OSM road'
                report.append((s['gpr_id'], f'DW {code}', f'covered {cov:.0%}: {why}'[:200], 'left out')); continue
            p = dw_properties(s, woj, code, tier, L,
                              'OSM road centreline anchored at official GPR 2025 measurement points and section chainage',
                              'GPR_MEASUREMENT_POINT_OSM_CHAINAGE',
                              f"coverage {cov:.0%}; {', '.join(sorted(methods))}; off road {road}: {off:.1%}")
            feats.append({'type': 'Feature', 'properties': p, 'geometry': to_geojson(parts)})
    return feats, report


def compare(feats, ref_path):
    ref = {str(f['properties']['gpr_id']): f for f in json.load(open(ref_path, encoding='utf-8'))['features']}
    mine = {str(f['properties']['gpr_id']): f for f in feats}
    common = set(ref) & set(mine)
    diff = Counter()
    for k in common:
        for name in ('average', 'heavyCount', 'workday_total', 'workday_heavy', 'summer_total', 'summer_heavy'):
            rv, mv = ref[k]['properties'].get(name), mine[k]['properties'].get(name)
            if rv is not None and (mv is None or abs(float(rv) - float(mv)) > 0.5):
                diff[name] += 1
    d = []
    for k in common:
        x = transform(TO_M, shape(mine[k]['geometry'])); y = transform(TO_M, shape(ref[k]['geometry']))
        d.append(x.hausdorff_distance(y))
    d.sort()
    print(f'reference {len(ref)} sections, built {len(mine)}; in both {len(common)}; only in reference {len(set(ref) - set(mine))}, only built {len(set(mine) - set(ref))}')
    print(f'traffic value differences: {dict(diff) or 0}')
    if d:
        print(f'geometry difference: median {d[len(d)//2]:.0f} m, 90% {d[int(.9*len(d))]:.0f} m, 95% {d[int(.95*len(d))]:.0f} m; within 50 m: {sum(x <= 50 for x in d)}')
    return sorted(set(ref) - set(mine)), sorted(set(mine) - set(ref)), {k: x for k, x in zip(sorted(common), [])}


def add_to_map(feats, folder):
    """Replace the built regions in the map-ready file of one map version; other sections stay as they are."""
    from pathlib import Path
    root = Path(folder).resolve()
    sys.path.insert(0, str(root / 'tools'))
    from prepare_data import DATASETS, file_entry, kept_properties, slim_geometry, write_manifest
    out = root / 'data'
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    entry = next(d for d in manifest['datasets'] if d['id'] == 'PL')
    path = out / entry['file']
    data = json.loads(path.read_text(encoding='utf-8'))
    new = [{'type': 'Feature', 'properties': kept_properties('PL', f['properties']),
            'geometry': slim_geometry(f['geometry'], 1.5, 5)} for f in feats]
    data['features'] = [f for f in data['features'] if f['properties']['voivodeship'] not in VOIV.values()] + new
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    entry['features'] = len(data['features'])
    entry['scope'] = next(d['scope'] for d in DATASETS if d['id'] == 'PL')
    entry.update(file_entry('PL', path))
    write_manifest(manifest, out)
    print(f'{path}: {len(new)} sections added, {len(data["features"])} in all')


def main():
    ap = argparse.ArgumentParser()
    for k in ('dk-sdrr', 'dk-sdrdr', 'dk-sdrl', 'dk-sections', 'dw-sections', 'dw-traffic', 'output'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--osm', nargs='+', required=True)
    ap.add_argument('--regions', nargs='+', type=int, choices=sorted(VOIV), help='voivodeship codes to build (default: all)')
    ap.add_argument('--add-to', metavar='FOLDER', help='map version (with data/ and tools/): put the built regions into its '
                    'data file as well and leave its other regions as they are')
    ap.add_argument('--report'); ap.add_argument('--compare')
    ap.add_argument('--carry-over', help='earlier published file: sections this build cannot place keep their '
                                         'earlier line (marked in geometryMethod), so nothing disappears')
    a = ap.parse_args()
    if a.regions:
        for code in set(VOIV) - set(a.regions):
            del VOIV[code]
    feats, report = build(a)
    if a.carry_over:
        have = {str(f['properties']['gpr_id']) for f in feats}
        n = 0
        for f in json.load(open(a.carry_over, encoding='utf-8'))['features']:
            p = dict(f['properties'])
            if str(p.get('gpr_id')) in have or p.get('average') is None:
                continue
            p['geometryMethod'] = 'CARRIED_OVER_V29_1:' + str(p.get('geometryMethod', ''))
            p['alignmentQA'] = 'Line kept from V29.1: this build could not place the section. ' + str(p.get('alignmentQA', ''))
            feats.append({'type': 'Feature', 'properties': p, 'geometry': f['geometry']}); n += 1
            report.append((p.get('gpr_id'), p.get('roadDisplay'), 'not placed by this build', 'line kept from V29.1'))
        print(f'carried over {n} sections from {a.carry_over}')
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(a.output, 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    tiers = Counter((f['properties']['network'], f['properties']['confidenceTier']) for f in feats)
    print(f'wrote {len(feats)} sections to {a.output}; {dict(tiers)}; left out {sum(1 for r in report if r[3] == "left out")}')
    if a.add_to:
        add_to_map(feats, a.add_to)
    if a.report:
        with open(a.report, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['gpr_id', 'road', 'problem', 'outcome']); w.writerows(report)
    if a.compare:
        compare(feats, a.compare)


if __name__ == '__main__':
    main()

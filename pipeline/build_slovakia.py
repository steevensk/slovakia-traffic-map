#!/usr/bin/env python3
"""Build slovakia_traffic_2022_2023.geojson from the official SSC census shapefile.

Source: Slovenská správa ciest (SSC), Celoštátne sčítanie dopravy 2022/2023,
"ScitacieUseky_Intenzity" shapefile (shp_su_intenzity.zip), one line per counting
section and direction, EPSG:25834.

Processing (reproduces production V29.1):
  * keep class I, II and III roads; motorways (diaľnica) and expressways
    (rýchlostná cesta) are excluded;
  * the 3 local / purpose-road sections in the census (miestna, účelová)
    are kept as class III, as in V29.1;
  * the two directions of each section (road + section number) are summed:
    s = all motor vehicles, t = heavy (SSC "T"), o = cars, m = motorcycles;
  * geometry: the section line in WGS84, lightly simplified for the web;
  * compact property names: r road, u section, c class, s, t, o, m,
    k region (kraj), d district (okres).

Usage:
  python pipeline/build_slovakia.py --input shp_su_intenzity.zip --output slovakia_traffic_2022_2023.geojson [--compare <V29.1 file>]
Needs: pip install geopandas pyogrio shapely pyproj
"""
import argparse, json, sys, warnings
warnings.filterwarnings('ignore')
import geopandas as gpd
from shapely.geometry import mapping, shape
from shapely.ops import linemerge, unary_union

CLASS = {'cesta I. triedy': 'I', 'cesta II. triedy': 'II', 'cesta III. triedy': 'III',
         'miestna neurčená': 'III', 'účelová cesta (UK)': 'III'}


def rnd(c, nd):
    return [rnd(x, nd) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], nd), round(c[1], nd)]


def build(src, simplify_m=5.0):
    g = gpd.read_file(src)
    g = g[g.triedaPK.isin(CLASS)].copy()
    g['geometry'] = g.geometry.force_2d()
    out = []
    for (road, sec), x in g.groupby(['cisloPK', 'cisloSU'], sort=False):
        # Both directions share the section line; use the first, merged into one line where possible.
        geom = x.geometry.iloc[0]
        geom = geom.simplify(simplify_m, preserve_topology=False)
        out.append({'r': road, 'u': sec, 'c': CLASS[x.triedaPK.iloc[0]],
                    's': int(round(x.s.sum())), 't': int(round(x.t.sum())), 'o': int(round(x.o.sum())), 'm': int(round(x.m.sum())),
                    'k': x.Kraj.iloc[0], 'd': x.Okres.iloc[0], 'geometry': geom})
    res = gpd.GeoDataFrame(out, crs=g.crs).to_crs('EPSG:4326')
    feats = []
    for row in res.itertuples():
        gm = mapping(row.geometry)
        feats.append({'type': 'Feature', 'properties': {k: getattr(row, k) for k in 'rucstomkd'},
                      'geometry': {'type': gm['type'], 'coordinates': rnd(gm['coordinates'], 6)}})
    return {'type': 'FeatureCollection', 'features': feats}


def compare(new, ref_path):
    ref = json.load(open(ref_path, encoding='utf-8'))['features']
    R = {(f['properties']['r'], f['properties']['u']): f for f in ref}
    N = {(f['properties']['r'], f['properties']['u']): f for f in new['features']}
    missing, extra = set(R) - set(N), set(N) - set(R)
    diffs = [k for k in set(R) & set(N) if R[k]['properties'] != N[k]['properties']]
    import pyproj
    from shapely.ops import transform
    tm = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:3035', always_xy=True).transform
    dev = sorted(transform(tm, shape(R[k]['geometry'])).hausdorff_distance(transform(tm, shape(N[k]['geometry']))) for k in set(R) & set(N))
    print(f'reference {len(R)} sections, built {len(N)}; missing {len(missing)}, extra {len(extra)}, property differences {len(diffs)}')
    print(f'geometry difference to reference: median {dev[len(dev)//2]:.1f} m, 95% {dev[int(len(dev)*.95)]:.1f} m, max {dev[-1]:.1f} m')
    for k in list(diffs)[:5]:
        print('  diff', k, R[k]['properties'], N[k]['properties'])
    return not missing and not extra and not diffs


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True); ap.add_argument('--output', required=True)
    ap.add_argument('--simplify-m', type=float, default=5.0); ap.add_argument('--compare')
    a = ap.parse_args()
    src = a.input if not a.input.lower().endswith('.zip') else 'zip://' + a.input
    fc = build(src, a.simplify_m)
    with open(a.output, 'w', encoding='utf-8') as f:
        json.dump(fc, f, ensure_ascii=False, separators=(',', ':'))
    print(f"wrote {len(fc['features'])} sections to {a.output}")
    if a.compare and not compare(fc, a.compare):
        sys.exit(1)

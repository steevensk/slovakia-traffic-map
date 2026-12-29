#!/usr/bin/env python3
"""Prepare web data files for the traffic map from the authoritative source GeoJSONs.

What it does (and nothing else):
  * rounds coordinates to 5 decimals (about 1 m) and removes points closer than
    the tolerance with Douglas-Peucker simplification (default 1.5 m);
  * writes compact JSON;
  * keeps every feature, and of its properties only those listed in FIELDS (what the
    map and the tests read), with values exactly as in the source;
  * builds the area the datasets cover (roads buffered by a few km), used to
    shade "no data" areas on the map: coverage.geojson for all datasets and
    coverage_default.geojson without Austria, which is switched off by default;
  * writes data/manifest.json with each file's SHA-256 (used for cache-busting), size
    and kept fields;
  * verifies the result: same feature count and order, identical kept properties,
    and every simplified line within the tolerance of the original.

Usage:
  python tools/prepare_data.py --src <folder with source GeoJSONs> --out data
  python tools/prepare_data.py --src <folder> --out data --only HU ATS    update these datasets, keep the others as they are
  python tools/prepare_data.py --out data --coverage-only     rebuild only the two areas from the files in data
  python tools/prepare_data.py --out data --fields-only       drop unlisted properties from the files in data, lines untouched
"""
from __future__ import annotations
import argparse, hashlib, json, sys, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
from pathlib import Path

from shapely.geometry import shape, mapping
from shapely.ops import unary_union, transform
from pyproj import Transformer

DATASETS = [
    # id, file, label, short label, year label, source
    dict(id="SK", file="slovakia_traffic_2022_2023.geojson", label="Slovakia",
         scope="national, class I–III roads", year="2022/2023",
         source="Slovenská správa ciest (SSC), Celoštátne sčítanie dopravy 2022/2023"),
    dict(id="HU", file="hungary_traffic_2025.geojson", label="Hungary",
         scope="national, numbered roads", year="2025",
         source="Magyar Közút Nonprofit Zrt., országos közúti forgalomszámlálás 2025"),
    dict(id="PL", file="poland_traffic_2025.geojson", label="Poland · South",
         scope="Podkarpackie, Małopolskie, Śląskie, Opolskie, Dolnośląskie", year="2025",
         source="GDDKiA, Generalny Pomiar Ruchu 2025"),
    dict(id="CZ", file="czech_traffic_2025.geojson", label="Czechia",
         scope="all 13 regions in the census (Prague's city roads are not in it), class I–III roads", year="2025",
         source="ŘSD, Celostátní sčítání dopravy 2025 (V2, preliminary)"),
    dict(id="AT", file="austria_burgenland_traffic_2023.geojson", label="Austria · Burgenland",
         scope="B and L roads, 263 of 327 official counting sections", year="2008–2023 (latest count per section, mostly 2023)",
         source="Land Burgenland, Verkehrszählung Dauerzählstellen und Zählabschnitte 2008–2023 (CC BY 4.0, data.gv.at); geometry GIP"),
    dict(id="ATN", file="austria_lower_traffic_2025.geojson", label="Austria · Lower Austria",
         scope="B roads drawn from 110 permanent counters; 18 L-road counters; 113 km of busy roads from EU noise mapping", year="2025 (noise-mapping stretches: year not stated)",
         source="Land Niederösterreich, automatische Dauerzählstellen 2025 (CC BY 4.0); EU noise mapping, major roads (CC BY 4.0); geometry GIP"),
    dict(id="ATO", file="austria_upper_traffic.geojson", label="Austria · Upper Austria",
         scope="B roads drawn from 107 permanent counters; 27 L-road counters", year="2015–2025 (latest full-year count per counter, mostly 2025)",
         source="Land Oberösterreich, Punktuelle Verkehrszählungsdaten (CC BY 4.0, data.gv.at); road lines Land Oberösterreich, Landesstraßen L + B (CC BY 4.0)"),
    dict(id="ATS", file="austria_salzburg_traffic_2025.geojson", label="Austria · Salzburg",
         scope="B roads drawn from 112 counters; 135 L-road counters", year="2025",
         source="Land Salzburg, Verkehrsstärken 2025; kilometre plates Land Salzburg (data.gv.at); road lines GIP.at (CC BY 4.0)"),
    dict(id="ATR", file="austria_west_traffic.geojson", label="Austria · Carinthia, Tyrol, Vorarlberg and 2020 sections",
         scope="Carinthia: B and L roads, 950 counts; Tyrol: 162 counters; Vorarlberg: 115 counters; B roads without a newer counter in Upper Austria (124 sections) and Styria (10 sections)",
         year="Carinthia 2024, Tyrol 2025 (9 counters: October 2025 to September 2026), all others 2020",
         source="Land Kärnten, Verkehrsdaten 2024; Land Tirol, Automatische Straßenverkehrszählung 2025 and Stundendaten; BMIMI, Straßenverkehrszählung 2020; kilometre points GIP.at (CC BY 4.0); road lines OpenStreetMap (ODbL)"),
    dict(id="ATM", file="austria_noise_roads.geojson", label="Austria · busy roads, other states",
         scope="B, L and P roads above about 3 million vehicles a year where no counter data is shown: mostly Vienna and Styria, plus gaps in the other states",
         year="not stated (EU noise mapping, round 2025)",
         source="EU Environmental Noise Directive, major roads, round 2025 (Umweltbundesamt / BMIMI, CC BY 4.0, data.gv.at)"),
]

# The properties that reach the visitor. Everything else stays in the source files.
# tests/ratings_test.mjs fails if js/data.js reads a property that is not listed here.
FIELDS = {
    "SK": "r c s t o m k d u",
    "HU": "road road_display county_display category station start_chainage_m end_chainage_m aadt_motor aadt_total "
          "aadt_heavy_motor bus_single bus_articulated truck_solo truck_trailer truck_artic_special "
          "profile data_source source_year last_count_year accuracy_pct",
    "PL": "road roadDisplay name voivodeship network gpr_id average heavyCount workday_total workday_heavy "
          "summer_total summer_heavy confidenceTier note historicalNote source dataYear officialLengthKm",
    "CZ": "road roadDisplay name region network section_id average heavyCount workday workday_heavy weekend weekend_heavy "
          "confidenceTier note source officialLengthKm roadNow",
    "AT": "road roadDisplay name network section_id station stationName average heavyCount trafficYear countType confidenceTier note",
    "ATN": "road roadDisplay name network kind station stationName stationKm directions municipality average heavyCount note "
           "workday workday_heavy mon mon_heavy tuethu tuethu_heavy fri fri_heavy sat sat_heavy sunhol sunhol_heavy drawn farKm",
    "ATO": "road roadDisplay network station stationName stationKm municipality countType average heavyCount "
           "workday workday_heavy trafficYear drawn farKm",
    "ATS": "road roadDisplay network station stationName stationKm countType average heavyCount "
           "workday workday_heavy weekend weekend_heavy drawn farKm",
    "ATR": "road roadDisplay network region station stationName stationKm sectionKm average heavyCount "
           "workday workday_heavy weekend weekend_heavy trafficYear kind source drawn farKm fromRoad fromRegion",
    "ATM": "road roadDisplay name network region noiseId average heavyCount confidence note",
}
FIELDS = {k: v.split() for k, v in FIELDS.items()}

TO_M = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True).transform
TO_DEG = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True).transform


def rnd(c, nd):
    if isinstance(c[0], (list, tuple)):
        return [rnd(x, nd) for x in c]
    return [round(c[0], nd), round(c[1], nd)]


def dedupe(coords):
    out = []
    for p in coords:
        if not out or out[-1] != p:
            out.append(p)
    return out


def slim_geometry(geom: dict, tol_m: float, nd: int) -> dict:
    g = shape(geom)
    gm = transform(TO_M, g)
    gs = gm.simplify(tol_m, preserve_topology=False)
    if gs.is_empty:
        gs = gm
    back = mapping(transform(TO_DEG, gs))
    t = back["type"]
    if t == "LineString":
        cs = dedupe(rnd(back["coordinates"], nd))
        if len(cs) < 2:
            cs = dedupe(rnd(geom["coordinates"], nd))
        return {"type": "LineString", "coordinates": cs}
    if t == "MultiLineString":
        parts = [dedupe(rnd(p, nd)) for p in back["coordinates"]]
        parts = [p for p in parts if len(p) >= 2]
        return {"type": "MultiLineString", "coordinates": parts}
    raise ValueError(f"unexpected geometry type {t}")


def max_deviation_m(orig: dict, new: dict) -> float:
    a = transform(TO_M, shape(orig))
    b = transform(TO_M, shape(new))
    return a.hausdorff_distance(b)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dataset_area(features: list, buffer_km: float):
    geoms = [transform(TO_M, shape(f["geometry"])) for f in features if f["geometry"]]
    return unary_union([g.buffer(buffer_km * 1000, quad_segs=4) for g in geoms]).simplify(500)


def write_coverage(areas: dict, out: Path) -> dict:
    """Write both covered areas, each merged into one shape so neighbouring countries don't overlap."""
    def r(o):
        return round(o, 4) if isinstance(o, float) else [r(x) for x in o] if isinstance(o, (list, tuple)) else o
    entries = {}
    for kind, name, ids in (("default", "coverage_default.geojson", [i for i in areas if not i.startswith("AT")]),
                            ("full", "coverage.geojson", list(areas))):
        g = mapping(transform(TO_DEG, unary_union([areas[i] for i in ids]).simplify(500)))
        fc = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {}, "geometry": {"type": g["type"], "coordinates": r(g["coordinates"])}}]}
        p = out / name
        p.write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")
        entries[kind] = {"file": name, "sha256": sha256(p)}
        print(f"coverage {kind}: {p.stat().st_size // 1024} KB")
    return entries


def kept_properties(ds_id: str, props: dict) -> dict:
    return {k: props[k] for k in FIELDS[ds_id] if k in props}


def file_entry(ds_id: str, p: Path) -> dict:
    return {"sha256": sha256(p), "bytes": p.stat().st_size, "fields": FIELDS[ds_id]}


def drop_unlisted_fields(manifest: dict, out: Path):
    """Remove unlisted properties from the files in the data folder. Lines and values are not touched."""
    for entry in manifest["datasets"]:
        p = out / entry["file"]
        before = p.stat().st_size
        d = json.loads(p.read_text(encoding="utf-8"))
        for f in d["features"]:
            f["properties"] = kept_properties(entry["id"], f["properties"])
        p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        entry.update(file_entry(entry["id"], p))
        print(f"{entry['id']}: {before / 1e6:.2f} MB -> {entry['bytes'] / 1e6:.2f} MB")


def write_manifest(manifest: dict, out: Path):
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tolerance-m", type=float, default=1.5)
    ap.add_argument("--decimals", type=int, default=5)
    ap.add_argument("--coverage-buffer-km", type=float, default=6.0)
    ap.add_argument("--coverage-only", action="store_true")
    ap.add_argument("--fields-only", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="ID", help="update these datasets only")
    a = ap.parse_args()
    out = Path(a.out)
    if a.coverage_only:
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        manifest["coverage"] = write_coverage(
            {d["id"]: dataset_area(json.loads((out / d["file"]).read_text(encoding="utf-8"))["features"], a.coverage_buffer_km)
             for d in manifest["datasets"]}, out)
        write_manifest(manifest, out)
        return
    if a.fields_only:
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        drop_unlisted_fields(manifest, out)
        write_manifest(manifest, out)
        return
    if not a.src:
        ap.error("--src is needed unless --coverage-only or --fields-only is used")
    src = Path(a.src)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"datasets": []}
    kept, old = {}, {}
    if a.only:
        old = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        kept = {d["id"]: d for d in old["datasets"] if d["id"] not in a.only}
    areas = {}
    ok = True
    for ds in DATASETS:
        if ds["id"] in kept:
            entry = kept[ds["id"]]
            areas[ds["id"]] = dataset_area(json.loads((out / entry["file"]).read_text(encoding="utf-8"))["features"], a.coverage_buffer_km)
            manifest["datasets"].append(entry)
            continue
        sp = src / ds["file"]
        d = json.loads(sp.read_text(encoding="utf-8"))
        feats = d["features"]
        new_feats, worst = [], 0.0
        for f in feats:
            g = f.get("geometry")
            ng = slim_geometry(g, a.tolerance_m, a.decimals) if g else None
            if g:
                worst = max(worst, max_deviation_m(g, ng))
            nf = {"type": "Feature", "properties": kept_properties(ds["id"], f["properties"]), "geometry": ng}
            new_feats.append(nf)
        od = {"type": "FeatureCollection", "features": new_feats}
        op = out / ds["file"]
        op.write_text(json.dumps(od, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        # verification
        chk = json.loads(op.read_text(encoding="utf-8"))["features"]
        same_props = len(chk) == len(feats) and all(
            x["properties"] == kept_properties(ds["id"], y["properties"]) for x, y in zip(chk, feats))
        line_ok = worst <= a.tolerance_m + 1.0  # + rounding (<1 m)
        ok &= same_props and line_ok
        print(f"{ds['id']}: {len(feats)} features, kept properties identical={same_props}, "
              f"max deviation {worst:.2f} m, {sp.stat().st_size/1e6:.1f} MB -> {op.stat().st_size/1e6:.1f} MB")
        areas[ds["id"]] = dataset_area(new_feats, a.coverage_buffer_km)
        entry = {k: ds[k] for k in ("id", "label", "scope", "year", "source")}
        entry.update(file=ds["file"], features=len(feats), source_sha256=sha256(sp), **file_entry(ds["id"], op))
        manifest["datasets"].append(entry)
    manifest["coverage"] = write_coverage(areas, out)
    if a.only:  # the cycling routes and the estimates have their own build scripts
        manifest.update({k: v for k, v in old.items() if k not in manifest})
    write_manifest(manifest, out)
    if not ok:
        print("VERIFICATION FAILED", file=sys.stderr)
        sys.exit(1)
    print("All datasets verified.")


if __name__ == "__main__":
    main()

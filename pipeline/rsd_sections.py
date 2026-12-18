#!/usr/bin/env python3
"""Merge the ŘSD census-map tiles saved by get_rsd_sections.ps1 into one file.

  python3 pipeline/rsd_sections.py --tiles rsd_2020/ --output rsd_sections_2020.json

Each tile is the map's GetMapObjects answer: {"d": "<json>"} with TmpMapObjects whose id is the
census section number (e.g. "5-0533") and whose JSONGeometry holds the line in S-JTSK (EPSG:5514),
simplified for the map scale. Output: {section id: [[[x, y], ...], ...]} (one list per line part).
A section that appears in several tiles keeps the copy with the most points.
"""
import argparse, glob, json, os, re


def read_tile(path):
    d = json.loads(json.loads(open(path, encoding='utf-8-sig').read())['d'] or '{}')
    out = {}
    for o in d.get('TmpMapObjects') or []:
        g = o.get('JSONGeometry') or ''
        m = re.search(r'parts:\[([^\]]*)\]', g)
        if not m:
            continue
        sizes = [int(x) for x in m.group(1).split(',') if x]
        pts = [[float(x), float(y)] for x, y in re.findall(r'x:(-?[\d.]+),y:(-?[\d.]+)', g)]
        parts, i = [], 0
        for n in sizes:
            parts.append(pts[i:i + n]); i += n
        out.setdefault(o['id'], []).extend(parts)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tiles', required=True)
    ap.add_argument('--output', required=True)
    a = ap.parse_args()
    merged = {}
    for f in sorted(glob.glob(os.path.join(a.tiles, 'tile_*.json'))):
        if os.path.getsize(f) < 100:
            continue                      # empty area outside Czechia
        for k, parts in read_tile(f).items():
            if k not in merged or sum(map(len, parts)) > sum(map(len, merged[k])):
                merged[k] = parts
    json.dump(merged, open(a.output, 'w'), separators=(',', ':'))
    print(f'{len(merged)} sections -> {a.output}')


if __name__ == '__main__':
    main()

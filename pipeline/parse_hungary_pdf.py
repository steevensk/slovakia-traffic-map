#!/usr/bin/env python3
"""Read the Magyar Közút yearly cross-section traffic table (PDF) into a CSV.

Source: "Az országos közutak 2024. évre vonatkozó keresztmetszeti forgalma",
Magyar Közút Nonprofit Zrt. The table "Évi átlagos napi forgalom 2024" runs over
facing pages: the left page describes each counting section (road, category,
county, chainage, data source...), the right page holds the counts for the same
rows (station code, capacity, AADT by vehicle class). Rows are paired in order
and checked by station code.

Needs poppler's pdftotext on PATH.
Usage: python pipeline/parse_hungary_pdf.py --input <pdf> --output hungary_2024_table.csv
"""
import argparse, csv, re, subprocess, sys

SRC = r'(mért|felszorzott|becsült|képzett)'
CHAIN = r'(\d+)\s*\+\s*(\d+)'
LEFT = re.compile(
    r'^\s*(?P<road>[0-9A-Z]+)\s+(?P<cat>\S.*?)\s+(?P<county>\S+ vármegye|Budapest\S*)\s+'
    rf'(?P<st>{CHAIN}|-?\d+)(?:\s+\([^)]*\))?\s+(?P<a>{CHAIN})\s+(?P<b>{CHAIN})\s+(?P<mid>.*?)\s(?P<len>\d+,\d{{3}})\s+'
    r'(?P<rest>.*)$')
RIGHT = re.compile(r'^\s*(?P<station>\d+)\s+(?P<nums>(?:\d+\s+){18}\d+)\s*(?P<star>\*)?\s*$')

def chain_m(s):
    if '+' not in s:
        return ''
    km, m = re.match(CHAIN, s).groups()
    return int(km) * 1000 + int(m)

def num(s):
    return float(s.replace(',', '.').rstrip('%'))   # 2025 edition writes accuracy as '15,0%'

def parse_rest(rest):
    """Tail of a left-page row: position, profile, type, lanes, [bike ids], [year], source, [days], [accuracy], station."""
    t = rest.split()
    out = {'position': t[0], 'profile': t[1]}
    m = re.search(rf'\s{SRC}\s', ' ' + rest + ' ')
    if not m:
        raise ValueError(rest)
    before = (' ' + rest)[:m.start()].split()
    after = (' ' + rest + ' ')[m.end():].split()
    out['data_source'] = m.group(1)
    yr = before[-1] if before and re.fullmatch(r'(19|20)\d\d', before[-1]) else ''
    out['last_count_year'] = yr
    out['station'] = after[-1]
    mid = after[:-1]
    acc = next((x for x in mid if ',' in x), '')
    days = next((x for x in mid if ',' not in x), '')
    out['accuracy_pct'] = num(acc) if acc else ''
    out['counted_days'] = days
    return out

RIGHT_FIELDS = ['mof', 'capacity', 'capacity_util_pct', 'aadt_total', 'aadt_total_pcu', 'aadt_motor',
                'aadt_motor_pcu', 'aadt_heavy_motor', 'aadt_heavy_motor_pcu', 'anet', 'aadt_trucks',
                'cars_light', 'bus_single', 'bus_articulated', 'truck_solo', 'truck_trailer',
                'truck_artic_special', 'motorcycle', 'bicycle']

def pages(pdf):
    n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout).group(1))
    txt = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True).stdout
    return txt.split('\f')[:n]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    a = ap.parse_args()
    pg = pages(a.input)
    rows, problems = [], []
    for i, p in enumerate(pg):
        if 'Évi átlagos napi forgalom' not in p or 'OKA csomópontjai' not in p:
            continue
        left = [l for l in p.splitlines() if LEFT.match(l)]
        hdr = next((l for l in p.splitlines() if 'kezdő' in l and 'vég' in l), '')
        kx, vx = hdr.find('kezdő') + 2, hdr.find('vég') + 1
        right = [l for l in pg[i + 1].splitlines() if RIGHT.match(l)] if i + 1 < len(pg) else []
        if len(left) != len(right):
            problems.append(f'page {i+1}: {len(left)} section rows but {len(right)} count rows')
        # Pair the facing pages by station code, in order: a row present on one page only (a road
        # closed to traffic, a wrapped row) is reported and skipped instead of shifting every later row.
        k = 0
        for j, l in enumerate(left):
            m = LEFT.match(l)
            try:
                tail = parse_rest(m['rest'])
            except ValueError:
                problems.append(f'page {i+1}: cannot read row tail: {" ".join(m["rest"].split())}'); continue
            nxt = next((x for x in range(k, min(k + 3, len(right))) if RIGHT.match(right[x])['station'] == tail['station']), None)
            if nxt is None:
                problems.append(f'page {i+1} row {j+1}: no count row for station {tail["station"]}'); continue
            for x in range(k, nxt):
                problems.append(f'page {i+2}: count row for station {RIGHT.match(right[x])["station"]} has no section row')
            mr = RIGHT.match(right[nxt]); k = nxt + 1
            # junction codes (OKA): either may be blank, so place each by its column under the header
            oka = {'oka_start': '', 'oka_end': ''}
            for cm in re.finditer(r'\S+', m['mid']):
                x = m.start('mid') + (cm.start() + cm.end()) / 2
                oka['oka_start' if abs(x - kx) <= abs(x - vx) else 'oka_end'] = cm.group()
            row = dict(road=m['road'], **oka, category=m['cat'].strip(), county=m['county'].strip(),
                       station_chainage_m=chain_m(m['st']), start_chainage_m=chain_m(m['a']),
                       end_chainage_m=chain_m(m['b']), length_km=num(m['len']), page=i + 1, **tail)
            row.update({k: int(v) for k, v in zip(RIGHT_FIELDS, mr['nums'].split())})
            row['bicycle_path_note'] = '*' if mr['star'] else ''
            rows.append(row)
        for x in range(k, len(right)):
            problems.append(f'page {i+2}: count row for station {RIGHT.match(right[x])["station"]} has no section row')
    if not rows:
        sys.exit('no table rows found')
    with open(a.output, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} rows, {len({r["station"] for r in rows})} stations -> {a.output}')
    for p in problems[:30]:
        print('CHECK', p)
    if problems:
        print(f'{len(problems)} problems')

if __name__ == '__main__':
    main()

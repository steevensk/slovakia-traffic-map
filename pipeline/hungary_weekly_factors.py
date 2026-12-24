#!/usr/bin/env python3
"""Workday and weekend factors for Hungary (HU_WEEK and HU_HEAVY in js/config.js).

Source: "A közúti forgalom figyelemmel kísérése 2025", Magyar Közút Nonprofit Zrt.,
https://internet.kozut.hu/kozerdeku-adatok/orszagos-kozuti-adatbank/forgalomszamlalas/
Chapter 2 prints, per station and vehicle class, the yearly average of all days (Átlagos),
of workdays (Hétköznap) and of Sundays (Vasárnap), with the station's profile (Jelleg).

Factors are medians over stations outside motorways with at least 50 heavy vehicles a day.
Saturday is not printed: it follows from 7 x average = 5 x workday + Saturday + Sunday.
Heavy vehicles are trucks plus buses, as in the map; their factor hardly depends on the
profile, so all stations share one.

Needs poppler's pdftotext on PATH.
Usage: python pipeline/hungary_weekly_factors.py --input <pdf>
"""
import argparse, re, statistics, subprocess

HEADER = re.compile(r'\s*(\S+)\s+\d+\+\s*\d+\s+.*?\s([a-f])\d\s+[KL]\s*$')
DAY = {'Átlagos': 'avg', 'Hétköznap': 'work', 'Vasárnap': 'sun'}
# Columns: total, total pcu, motor, motor pcu, trucks, cars, bus, articulated bus, 3 x truck, motorcycle, bicycle
MOTOR, TRUCKS, BUS, BUS_ART = 2, 4, 6, 7


def stations(pdf):
    text = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True, check=True).stdout
    lines, out, cur = text.replace('\f', '\n').split('\n'), [], None
    for i, line in enumerate(lines):
        if 'Út száma:' in line and 'Jelleg:' in line:
            m = next((m for m in map(HEADER.match, lines[i + 1:i + 4]) if m), None)
            if not m:
                raise ValueError(f'line {i + 1}: station header not readable')
            cur = {'road': m[1], 'profile': m[2]}
            out.append(cur)
        elif cur and re.search(r'\d{4}\. év', line):
            for row in lines[i - 1:i + 2]:
                day = next((v for k, v in DAY.items() if k in row), None)
                nums = re.findall(r'(?<!\S)\d+(?!\S)', re.sub(r'\d{4}\. év', '', row))
                if day and len(nums) == 13:
                    v = list(map(int, nums))
                    cur[day] = {'motor': v[MOTOR], 'heavy': v[TRUCKS] + v[BUS] + v[BUS_ART]}
    return out


def factors(rows, kind):
    med = lambda day: statistics.median(r[day][kind] / r['avg'][kind] for r in rows)
    work, sun = round(med('work'), 3), round(med('sun'), 3)
    return {'work': work, 'sat': round(7 - 5 * work - sun, 3), 'sun': sun}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    rows = stations(ap.parse_args().input)
    used = [r for r in rows if all(d in r for d in DAY.values())
            and not re.match(r'M\d', r['road']) and r['avg']['heavy'] >= 50]
    print(f'{len(rows)} stations read, {len(used)} used')
    for p in 'abcdef':
        s = [r for r in used if r['profile'] == p]
        print(f'all motor vehicles, profile {p} ({len(s)} stations):', factors(s, 'motor'))
    print('heavy vehicles, all profiles:', factors(used, 'heavy'))


if __name__ == '__main__':
    main()

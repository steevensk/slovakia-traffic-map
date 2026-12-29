// Regression test: the rating of every section must equal the approved V29.1
// production logic (annual average) and the V29.2 weekday logic. Lower Austria
// (ATN, new in V29.3) uses its measured weekday columns with the same bands; Upper Austria (ATO)
// its measured workday value; Salzburg (ATS) its measured workday and weekend values, as do Tyrol's counters (ATR, V29.17); the noise-mapping roads (ATM) the annual value only.
// It also fails if js/data.js reads a property that tools/prepare_data.py doesn't keep in the data files.
// Hungary (V29.8) uses the workday/Saturday/Sunday factors measured by Magyar Közút, heavy vehicles separately.
// Czechia (V29.9) uses ŘSD's estimated workday and weekend values of each section.
// Usage: node tests/ratings_test.mjs [data folder]
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ADAPTERS } from '../js/data.js';
import { state, bandIndexFor } from '../js/model.js';

const dir = process.argv[2] || new URL('../data/', import.meta.url).pathname;
const manifest = JSON.parse(readFileSync(join(dir, 'manifest.json'), 'utf8'));

// ---- independent port of the V29.1/V29.2 production functions -------------
const bands = [500, 1000, 2000, 3000, 5000, 10000, 20000, Infinity];
const n0 = v => { if (v === null || v === undefined) return 0; if (typeof v === 'number') return v; const n = Number(String(v).replace(/\s/g, '').replace(',', '.')); return Number.isFinite(n) ? n : 0; };
// [workday, Saturday, Sunday]
const huAll = { a: [1.075, .930, .695], b: [1.048, .985, .775], c: [1.037, .999, .816], d: [1.042, .955, .835], e: [.977, 1.099, 1.016], f: [.956, 1.218, 1.002] }, huHeavy = [1.252, .488, .252];
const skPass = { I: [1.00, .97, 1.00, 1.04, 1.15, .90, .89], H: [1.05, 1.02, 1.03, 1.06, 1.15, .88, .79], Z: [1.00, .96, .99, 1.02, 1.18, .98, .88], R: [.89, .88, .89, .93, 1.10, 1.18, 1.13] };
const skTruck = { I: [1.19, 1.20, 1.23, 1.20, 1.26, .55, .38], H: [1.18, 1.22, 1.27, 1.21, 1.28, .51, .34], Z: [1.17, 1.19, 1.21, 1.24, 1.31, .56, .32], R: [1.19, 1.16, 1.19, 1.14, 1.23, .65, .43] };
const di = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };
const atnCol = { Mon: 'mon', Tue: 'tuethu', Wed: 'tuethu', Thu: 'tuethu', Fri: 'fri', Sat: 'sat', Sun: 'sunhol' };
function raw(c, p) { return c === 'SK' ? n0(p.s) : (c === 'PL' || c === 'CZ' || c.startsWith('AT')) ? n0(p.average) : n0(p.aadt_motor || p.aadt_total); }
function truck(c, p) { return c === 'SK' ? n0(p.t) : (c === 'PL' || c === 'CZ' || c.startsWith('AT')) ? n0(p.heavyCount) : n0(p.aadt_heavy_motor || (n0(p.bus_single) + n0(p.bus_articulated) + n0(p.truck_solo) + n0(p.truck_trailer) + n0(p.truck_artic_special))); }
const GROUP = { WORK: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'], WEEKEND: ['Sat', 'Sun'] };
function comps(c, p, day) {
  if (GROUP[day]) {
    // Workday / weekend (V29.3): measured where the source has it, else the mean of the single days.
    if (c === 'ATN' && day === 'WORK' && p.workday != null) return { total: n0(p.workday), truck: n0(p.workday_heavy) };
    if (c === 'ATN' && day === 'WEEKEND' && p.sat != null && p.sunhol != null) return { total: (n0(p.sat) + n0(p.sunhol)) / 2, truck: (n0(p.sat_heavy) + n0(p.sunhol_heavy)) / 2 };
    if (c === 'ATS' && day === 'WORK' && p.workday != null) return { total: n0(p.workday), truck: n0(p.workday_heavy) };
    if (c === 'ATS' && day === 'WEEKEND' && p.weekend != null) return { total: n0(p.weekend), truck: n0(p.weekend_heavy) };
    if (c === 'ATR' && day === 'WORK' && p.workday != null) return { total: n0(p.workday), truck: n0(p.workday_heavy) };
    if (c === 'ATR' && day === 'WEEKEND' && p.weekend != null) return { total: n0(p.weekend), truck: n0(p.weekend_heavy) };
    if (c === 'CZ' && day === 'WORK' && p.workday != null) return { total: n0(p.workday), truck: n0(p.workday_heavy) };
    if (c === 'CZ' && day === 'WEEKEND' && p.weekend != null) return { total: n0(p.weekend), truck: n0(p.weekend_heavy) };
    if (c === 'ATO' && day === 'WORK' && p.workday != null) return { total: n0(p.workday), truck: n0(p.workday_heavy) };
    if (c === 'PL' && day === 'WORK' && p.workday_total != null) return { total: n0(p.workday_total), truck: n0(p.workday_heavy) };
    const v = GROUP[day].map(d => comps(c, p, d));
    return { total: v.reduce((a, x) => a + x.total, 0) / v.length, truck: v.reduce((a, x) => a + x.truck, 0) / v.length };
  }
  const total = raw(c, p), t = truck(c, p);
  if (c === 'ATN' && day !== 'AVG' && p[atnCol[day]] != null) return { total: n0(p[atnCol[day]]), truck: n0(p[atnCol[day] + '_heavy']) };
  if (day === 'AVG' || !(c === 'SK' || c === 'HU')) return { total, truck: t };
  const i = di[day];
  if (c === 'SK') { const prof = p.c === 'I' ? 'I' : 'AVG'; const pf = prof === 'AVG' ? (skPass.H[i] + skPass.Z[i] + skPass.R[i]) / 3 : skPass[prof][i]; const tf = prof === 'AVG' ? (skTruck.H[i] + skTruck.Z[i] + skTruck.R[i]) / 3 : skTruck[prof][i]; const non = Math.max(0, total - t); return { total: non * pf + t * tf, truck: t * tf }; }
  const k = Math.max(0, i - 4), v = total * (huAll[String(p.profile || 'c1').charAt(0).toLowerCase()] || huAll.c)[k];
  return { total: v, truck: Math.min(v, t * huHeavy[k]) };
}
function prodBand(c, p, day) {
  const x = comps(c, p, day); let i = 0; while (x.total > bands[i]) i++;
  const pct = x.total ? 100 * x.truck / x.total : 0; let pen = x.truck >= 1000 ? 2 : x.truck >= 250 ? 1 : 0; if (x.truck >= 250 && pct >= 30) pen += 1;
  return Math.min(7, i + Math.min(3, pen));
}
// ---------------------------------------------------------------------------
let checked = 0, bad = 0;
const missing = new Set();
for (const ds of manifest.datasets) {
  const gj = JSON.parse(readFileSync(join(dir, ds.file), 'utf8'));
  for (const f of gj.features) {
    const p = f.properties, seen = new Proxy(p, { get(o, k) { if (!ds.fields.includes(k)) missing.add(`${ds.id}.${String(k)}`); return o[k]; } });
    const n = ADAPTERS[ds.id](seen); n.country = ds.id;
    if (n.cls === 'ME' || !n.cls || n.aadt === null) continue;
    for (const day of ['AVG', 'WORK', 'WEEKEND', 'Mon', 'Fri', 'Sat', 'Sun']) {
      state.skProfile = 'AVG';
      const a = bandIndexFor(n, day, true), b = prodBand(ds.id, p, day);
      checked++; if (a !== b) { bad++; if (bad < 10) console.log('MISMATCH', ds.id, n.road, day, a, b); }
    }
  }
}
console.log(`${checked} ratings checked against the approved logic, ${bad} mismatches`);
if (missing.size) console.log('Read by js/data.js but not kept in the data files:', [...missing].join(', '));
process.exit(bad || missing.size ? 1 : 0);

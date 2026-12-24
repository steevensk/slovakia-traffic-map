// Traffic values for the selected day and the cycling rating that follows from them.
import { CYCLE_BANDS, heavyPenalty, HEAVY_COMMON, HU_TOTAL, HU_HEAVY, SK_PASS, SK_TRUCK, DAY_INDEX, DAY_GROUPS } from './config.js';

export const state = {
  day: 'AVG', skProfile: 'AVG', truckRisk: true, maxRating: 7,
  countries: new Set(), cats: new Set(['I', 'II', 'III']),
  coverageMask: true, commonHeavy: false
};

// Austria and Czechia have several datasets each; they count as one country (CZP is Prague).
export const countryKey = id => id.startsWith('AT') ? 'AT' : id.startsWith('CZ') ? 'CZ' : id;

// Traffic split into heavy and other vehicles for one day of one section.
// Returns {total, heavy, other, basis} where basis says what the value is.
export function valuesFor(n, day) {
  const total = n.aadt, heavy = n.heavy;
  const annual = { total, heavy, other: heavy === null ? null : Math.max(0, total - heavy), basis: 'annual' };
  if (n.model === 'PRG') {
    // The workday value is the published one; the annual average and the weekend are estimated from it.
    const [t, h] = day === 'WORK' ? [n.workday, n.workdayHeavy] : day === 'WEEKEND' ? [n.weekend, n.weekendHeavy] : [total, heavy];
    return { total: t, heavy: h, other: h === null ? null : Math.max(0, t - h), basis: day === 'WORK' ? 'published' : 'modelled' };
  }
  if (day === 'AVG') return annual;
  if (n.model === 'SK' || n.model === 'HU') {
    if (day === 'SUMMER') return annual;
    if (DAY_GROUPS[day]) {
      const g = DAY_GROUPS[day], v = g.map(d => valuesFor(n, d));
      const t = v.reduce((a, x) => a + x.total, 0) / g.length, h = v.reduce((a, x) => a + (x.heavy || 0), 0) / g.length;
      return { total: t, heavy: heavy === null ? null : h, other: t - h, basis: 'modelled' };
    }
    const i = DAY_INDEX[day];
    if (n.model === 'SK') {
      const prof = n.cls === 'I' ? 'I' : state.skProfile;
      const pf = prof === 'AVG' ? (SK_PASS.H[i] + SK_PASS.Z[i] + SK_PASS.R[i]) / 3 : SK_PASS[prof][i];
      const tf = prof === 'AVG' ? (SK_TRUCK.H[i] + SK_TRUCK.Z[i] + SK_TRUCK.R[i]) / 3 : SK_TRUCK[prof][i];
      const other = Math.max(0, total - (heavy || 0)) * pf, h = (heavy || 0) * tf;
      return { total: other + h, heavy: h, other, basis: 'modelled' };
    }
    const v = total * (HU_TOTAL[n.profile] || HU_TOTAL.c)[i];
    const h = heavy === null ? null : Math.min(v, heavy * HU_HEAVY[i]);
    return { total: v, heavy: h, other: v - (h || 0), basis: 'modelled' };
  }
  if (n.model === 'PL') {
    if (day === 'WORK' && n.workday !== null) return { total: n.workday, heavy: n.workdayHeavy, other: n.workday - (n.workdayHeavy || 0), basis: 'measured' };
    if (day === 'SUMMER' && n.summer !== null) return { total: n.summer, heavy: n.summerHeavy, other: n.summer - (n.summerHeavy || 0), basis: 'measured' };
  }
  if (n.model === 'ATN' && n.measured[day] && n.measured[day][0] !== null && n.measured[day][0] !== undefined) {
    const [t, h] = n.measured[day];
    return { total: t, heavy: h, other: h === null ? null : Math.max(0, t - h), basis: 'measured' };
  }
  if (n.model === 'CZ' && n.estimated[day] && n.estimated[day][0] !== null) {
    const [t, h] = n.estimated[day];
    return { total: t, heavy: h, other: h === null ? null : Math.max(0, t - h), basis: 'modelled' };
  }
  return annual;
}

// Bands added for heavy vehicles, for the values v of section n.
function penaltyFor(n, v, truckRisk) {
  if (!truckRisk || v.heavy == null) return 0;
  const factor = state.commonHeavy ? HEAVY_COMMON[n.country] ?? 1 : 1;
  return heavyPenalty(v.heavy * factor, v.total);
}

export function bandIndexFor(n, day = state.day, truckRisk = state.truckRisk) {
  const v = valuesFor(n, day);
  let i = 0;
  while (i < CYCLE_BANDS.length - 1 && v.total > CYCLE_BANDS[i].max) i++;
  return Math.min(CYCLE_BANDS.length - 1, i + penaltyFor(n, v, truckRisk));
}


// Cache of the current rating per feature, recomputed when day/profile/heavy toggle change.
export function recompute(features) {
  for (const f of features) {
    const n = f.n;
    n.v = valuesFor(n, state.day);
    n.band = bandIndexFor(n);
    n.penalty = penaltyFor(n, n.v, state.truckRisk);
  }
}

export function isShown(n) {
  return state.countries.has(n.country) && state.cats.has(n.cls) && n.band <= state.maxRating;
}

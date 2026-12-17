// Traffic values for the selected day and the cycling rating that follows from them.
import { CYCLE_BANDS, BIKE_BANDS, heavyPenalty, HU_FACTORS, SK_PASS, SK_TRUCK, DAYS, DAY_INDEX } from './config.js';

export const state = {
  day: 'AVG', skProfile: 'AVG', truckRisk: true, maxRating: 7,
  countries: new Set(), cats: new Set(['I', 'II', 'III']),
  colourBy: 'traffic', confStyle: false, coverageMask: true
};

// Traffic split into heavy and other vehicles for one day of one section.
// Returns {total, heavy, other, basis} where basis says what the value is.
export function valuesFor(n, day) {
  const total = n.aadt, heavy = n.heavy;
  const annual = { total, heavy, other: heavy === null ? null : Math.max(0, total - heavy), basis: 'annual' };
  if (day === 'AVG') return annual;
  if (n.model === 'SK' || n.model === 'HU') {
    if (day === 'SUMMER') return annual;
    if (day === 'WORK') {
      const v = DAYS.slice(0, 5).map(d => valuesFor(n, d));
      const t = v.reduce((a, x) => a + x.total, 0) / 5, h = v.reduce((a, x) => a + (x.heavy || 0), 0) / 5;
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
    const fac = (HU_FACTORS[n.profile] || HU_FACTORS.c)[i];
    const v = total * fac, share = total ? Math.max(0, Math.min(1, (heavy || 0) / total)) : 0;
    return { total: v, heavy: v * share, other: v * (1 - share), basis: 'modelled' };
  }
  if (n.model === 'PL') {
    if (day === 'WORK' && n.workday !== null) return { total: n.workday, heavy: n.workdayHeavy, other: n.workday - (n.workdayHeavy || 0), basis: 'measured' };
    if (day === 'SUMMER' && n.summer !== null) return { total: n.summer, heavy: n.summerHeavy, other: n.summer - (n.summerHeavy || 0), basis: 'measured' };
  }
  return annual;
}

export function bandIndexFor(n, day = state.day, truckRisk = state.truckRisk) {
  const v = valuesFor(n, day);
  let i = 0;
  while (i < CYCLE_BANDS.length - 1 && v.total > CYCLE_BANDS[i].max) i++;
  return Math.min(CYCLE_BANDS.length - 1, i + (truckRisk ? heavyPenalty(v.heavy, v.total) : 0));
}

export function bikeBandIndex(n) {
  if (n.bicycle === null || n.bicycle === undefined) return -1;
  let i = 0; while (i < BIKE_BANDS.length - 1 && n.bicycle > BIKE_BANDS[i].max) i++;
  return i;
}

// Cache of the current rating per feature, recomputed when day/profile/heavy toggle change.
export function recompute(features) {
  for (const f of features) {
    const n = f.n;
    n.v = valuesFor(n, state.day);
    n.band = bandIndexFor(n);
    n.penalty = state.truckRisk ? heavyPenalty(n.v.heavy, n.v.total) : 0;
  }
}

export function isShown(n) {
  return state.countries.has(n.country) && state.cats.has(n.cls) && n.band <= state.maxRating &&
    (state.colourBy !== 'bicycle' || n.country === 'HU');
}

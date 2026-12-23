// Fixed settings of the map. The traffic bands, colours and heavy-vehicle rules
// are the approved V29.1 values: change them only with an explicit decision.

export const CYCLE_BANDS = [
  { max: 500, color: '#2c7bb6', label: 'Very quiet', comfort: 'Excellent', short: '≤500' },
  { max: 1000, color: '#74add1', label: 'Quiet', comfort: 'Comfortable', short: '≤1k' },
  { max: 2000, color: '#1a9850', label: 'Moderate', comfort: 'Generally suitable', short: '≤2k' },
  { max: 3000, color: '#a6d96a', label: 'Noticeable', comfort: 'Usually acceptable', short: '≤3k' },
  { max: 5000, color: '#fee08b', label: 'Busy', comfort: 'Caution advised', short: '≤5k' },
  { max: 10000, color: '#fdae61', label: 'Heavy', comfort: 'Usually unattractive', short: '≤10k' },
  { max: 20000, color: '#e34a33', label: 'Very heavy', comfort: 'Generally avoid', short: '≤20k' },
  { max: Infinity, color: '#8b0000', label: 'Extremely heavy', comfort: 'Avoid', short: '>20k' }
];

// Optional colour-blind friendly palette (Map settings toggle, or #palette=cvd): ColorBrewer RdYlBu,
// readable with common colour-vision deficiencies. The default stays the approved palette.
export const PALETTES = {
  current: CYCLE_BANDS.map(b => b.color),
  cvd: ['#313695', '#4575b4', '#74add1', '#abd9e9', '#fee090', '#fdae61', '#f46d43', '#a50026']
};
export let paletteName = 'current';
export function applyPalette(name) {
  if (!PALETTES[name]) return;
  paletteName = name;
  PALETTES[name].forEach((c, i) => { CYCLE_BANDS[i].color = c; });
}

// Heavy-vehicle adjustment: absolute exposure first, share second, capped at +3 bands.
export function heavyPenalty(heavy, total) {
  if (heavy == null) return 0;
  const pct = total ? 100 * heavy / total : 0;
  let pen = heavy >= 1000 ? 2 : heavy >= 250 ? 1 : 0;
  if (heavy >= 250 && pct >= 30) pen += 1;
  return Math.min(3, pen);
}

// PREVIEW ONLY, not approved: opened with #heavy=common, off by default.
// Slovak and Czech counts include light vans, Hungarian and Polish ones only trucks and buses.
// These factors estimate the truck-and-bus part from official counts on both sides of the borders.
// They change the rating only; the road details keep the official number.
export const HEAVY_COMMON = { SK: 0.5, CZ: 0.6 };

export const CLASS_LABELS = { I: 'Primary road · Class I', II: 'Secondary road · Class II', III: 'Minor road · Class III' };

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const DAY_INDEX = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };
// The day choices on the map, and the weekdays each one averages.
export const DAY_CHOICES = ['AVG', 'WORK', 'WEEKEND'];
export const DAY_GROUPS = { WORK: DAYS.slice(0, 5), WEEKEND: DAYS.slice(5) };
// Links made before V29.3 can name a single day: map it to its group.
export const OLD_DAY = { Mon: 'WORK', Tue: 'WORK', Wed: 'WORK', Thu: 'WORK', Fri: 'WORK', Sat: 'WEEKEND', Sun: 'WEEKEND', SUMMER: 'AVG' };
export const DAY_NAMES = { AVG: 'Annual average', WORK: 'Workday average (Mon–Fri)', WEEKEND: 'Weekend average (Sat–Sun)', SUMMER: 'Summer holidays', Mon: 'Monday', Tue: 'Tuesday', Wed: 'Wednesday', Thu: 'Thursday', Fri: 'Friday', Sat: 'Saturday', Sun: 'Sunday' };

// Hungary comparative profile factors, normalised to a weekly mean of 1.0.
const HU_RAW = { a: [1.10, 1.11, 1.11, 1.11, 1.14, .76, .67], b: [1.07, 1.09, 1.09, 1.09, 1.13, .82, .71], c: [1.02, 1.03, 1.03, 1.03, 1.07, .94, .88], d: [1.00, 1.01, 1.01, 1.01, 1.05, .99, .93], e: [.94, .96, .96, .96, 1.03, 1.08, 1.14], f: [.84, .87, .87, .87, .98, 1.23, 1.34] };
export const HU_FACTORS = Object.fromEntries(Object.entries(HU_RAW).map(([k, a]) => { const m = a.reduce((x, y) => x + y, 0) / 7; return [k, a.map(v => v / m)]; }));

// Slovakia SSC weekly-variation factors (passenger/other and heavy vehicles).
export const SK_PASS = { I: [1.00, .97, 1.00, 1.04, 1.15, .90, .89], H: [1.05, 1.02, 1.03, 1.06, 1.15, .88, .79], Z: [1.00, .96, .99, 1.02, 1.18, .98, .88], R: [.89, .88, .89, .93, 1.10, 1.18, 1.13] };
export const SK_TRUCK = { I: [1.19, 1.20, 1.23, 1.20, 1.26, .55, .38], H: [1.18, 1.22, 1.27, 1.21, 1.28, .51, .34], Z: [1.17, 1.19, 1.21, 1.24, 1.31, .56, .32], R: [1.19, 1.16, 1.19, 1.14, 1.23, .65, .43] };

export const DEFAULT_VIEW = { lat: 47.9, lng: 19.1, zoom: 7 };
export const NOMINATIM_COUNTRIES = 'sk,hu,pl,cz,at';

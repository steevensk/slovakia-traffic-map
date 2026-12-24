// Fixed settings of the map. The traffic bands, colours and heavy-vehicle rules
// are the approved V29.1 values: change them only with an explicit decision.

// Their names are in js/lang/*.js (band.0 to band.7, comfort.0 to comfort.7).
export const CYCLE_BANDS = [
  { max: 500, color: '#2c7bb6' },
  { max: 1000, color: '#74add1' },
  { max: 2000, color: '#1a9850' },
  { max: 3000, color: '#a6d96a' },
  { max: 5000, color: '#fee08b' },
  { max: 10000, color: '#fdae61' },
  { max: 20000, color: '#e34a33' },
  { max: Infinity, color: '#8b0000' }
];

// Optional palette for colour vision deficiency, CVD (legend and Map settings, or #palette=cvd): ColorBrewer RdYlBu. The default stays the approved palette.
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

// Relative luminance and contrast of two #rrggbb colours (WCAG 2).
const luminance = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255)
  .map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4).reduce((a, x, i) => a + x * [.2126, .7152, .0722][i], 0);
export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + .05) / (lo + .05);
}
// Black or white, whichever is easier to read on this colour: at least 4.5 to 1 on every band.
export const inkOn = c => contrast(c, '#ffffff') >= 4.5 ? '#fff' : '#000';

// Heavy-vehicle adjustment: absolute exposure first, share second, capped at +3 bands.
export function heavyPenalty(heavy, total) {
  if (heavy == null) return 0;
  const pct = total ? 100 * heavy / total : 0;
  let pen = heavy >= 1000 ? 2 : heavy >= 250 ? 1 : 0;
  if (heavy >= 250 && pct >= 30) pen += 1;
  return Math.min(3, pen);
}

// PREVIEW ONLY, not approved: opened with #heavy=common, off by default.
// Slovak counts include light vans up to 3.5 t; Czech (TV), Hungarian and Polish ones do not.
// The factor estimates the truck-and-bus part from official counts on both sides of the borders.
// It changes the rating only; the road details keep the official number.
export const HEAVY_COMMON = { SK: 0.5 };

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const DAY_INDEX = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };
// The day choices on the map, and the weekdays each one averages.
export const DAY_CHOICES = ['AVG', 'WORK', 'WEEKEND'];
export const DAY_GROUPS = { WORK: DAYS.slice(0, 5), WEEKEND: DAYS.slice(5) };
// Links made before V29.3 can name a single day: map it to its group.
export const OLD_DAY = { Mon: 'WORK', Tue: 'WORK', Wed: 'WORK', Thu: 'WORK', Fri: 'WORK', Sat: 'WEEKEND', Sun: 'WEEKEND', SUMMER: 'AVG' };

// Hungary: measured by Magyar Közút at 200 stations in 2025, relative to the yearly average of all days
// (pipeline/hungary_weekly_factors.py). The source has one value for Monday to Friday; Saturday is derived.
// HU_TOTAL: all motor vehicles, by the section's traffic profile. HU_HEAVY: trucks and buses, all profiles.
const huWeek = (work, sat, sun) => [work, work, work, work, work, sat, sun];
export const HU_TOTAL = {
  a: huWeek(1.075, .930, .695), b: huWeek(1.048, .985, .775), c: huWeek(1.037, .999, .816),
  d: huWeek(1.042, .955, .835), e: huWeek(.977, 1.099, 1.016), f: huWeek(.956, 1.218, 1.002)
};
export const HU_HEAVY = huWeek(1.252, .488, .252);

// Slovakia SSC weekly-variation factors (passenger/other and heavy vehicles).
export const SK_PASS = { I: [1.00, .97, 1.00, 1.04, 1.15, .90, .89], H: [1.05, 1.02, 1.03, 1.06, 1.15, .88, .79], Z: [1.00, .96, .99, 1.02, 1.18, .98, .88], R: [.89, .88, .89, .93, 1.10, 1.18, 1.13] };
export const SK_TRUCK = { I: [1.19, 1.20, 1.23, 1.20, 1.26, .55, .38], H: [1.18, 1.22, 1.27, 1.21, 1.28, .51, .34], Z: [1.17, 1.19, 1.21, 1.24, 1.31, .56, .32], R: [1.19, 1.16, 1.19, 1.14, 1.23, .65, .43] };

export const DEFAULT_VIEW = { lat: 47.9, lng: 19.1, zoom: 7 };
export const NOMINATIM_COUNTRIES = 'sk,hu,pl,cz,at';

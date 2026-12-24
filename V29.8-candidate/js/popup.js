// Road details shown on hover (desktop) and in the details panel (tap/click).
import { CYCLE_BANDS, DAYS, DAY_GROUPS, DAY_NAMES } from './config.js';
import { state, valuesFor } from './model.js';

export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
const fmt = v => Math.round(v).toLocaleString('en');
const compact = v => v >= 1000 ? (v / 1000).toFixed(1) + 'k' : Math.round(v).toString();
const COUNTRY = { SK: 'Slovakia', HU: 'Hungary', PL: 'Poland', CZ: 'Czechia', AT: 'Austria', ATN: 'Austria', ATO: 'Austria', ATS: 'Austria', ATM: 'Austria' };
export const countryName = c => COUNTRY[c] || c;

const SHORT_CLASS = { I: 'Class I', II: 'Class II', III: 'Class III' };
function title(n) {
  return `${n.road || 'Road'} · ${n.model === 'AT' || n.model === 'ATN' ? n.roadType : SHORT_CLASS[n.cls]}`;
}

// Short tag after the key numbers: what kind of value is shown, only when it isn't the plain annual count.
function valueTag(n) {
  const b = n.v.basis, d = state.day;
  if (d !== 'AVG' && b === 'annual') return 'annual average';
  if (b === 'modelled') return 'estimate';
  if (b === 'measured' && d !== 'AVG') return 'measured';
  return '';
}

// One short line on why a value or its position may be less exact. Nothing for solid data.
function caveats(n) {
  const out = [], notes = (n.notes || []).join(' ');
  if (n.model === 'HU' && n.confidence !== 'high') {
    const yr = (n.confidenceNote.match(/last counted (\d{4})/) || [])[1];
    out.push(n.confidence === 'low' ? `Estimate from an older count${yr ? ` (${yr})` : ''}` : `Scaled from a ${yr || 'recent'} count`);
  }
  if (n.model === 'ATN' && n.noDays) {
    out.push('No counter here: annual value from EU noise mapping');
    const long = notes.match(/one value for (\d+) km/);
    if (long) out.push(`One value for ${long[1]} km of this road`);
  }
  else if (n.model === 'ATN' && n.confidence === 'medium' && n.cls === 'I') out.push('Value from the nearest counter, up to 15 km away');
  if (n.sampled) out.push('Yearly average from sample counts of 1 to 4 weeks');
  if (['PL', 'CZ', 'AT'].includes(n.model) && n.confidence !== 'high') out.push('Position on the map is approximate');
  if (n.model === 'CZ' && /Not counted in 2025/.test(notes)) out.push('Not counted in 2025: value of a neighbouring section');
  if ((n.model === 'AT' || n.model === 'ATN') && Number(n.valueYear) && Number(n.valueYear) < 2020) out.push(`Counted in ${n.valueYear}`);
  if (n.model === 'PL' && notes) out.push('The count has a source note (see source details)');
  return out;
}

function weekChart(n) {
  if ((n.model !== 'SK' && n.model !== 'HU' && n.model !== 'ATN') || n.noDays || n.noWeek) return `<div class="week-none">No breakdown by day for this road.</div>`;
  const vals = DAYS.map(d => valuesFor(n, d));
  const mx = Math.max(...vals.map(x => x.total), n.aadt, 1);
  const H = 64;
  const bars = vals.map((c, i) => {
    const h = Math.max(4, Math.round(c.total / mx * H));
    const th = Math.max(c.heavy > 0 ? 1 : 0, Math.round(h * (c.total ? c.heavy / c.total : 0)));
    return `<div class="witem"><div class="wv">${compact(c.total)}</div><div class="wb${(DAY_GROUPS[state.day] || []).includes(DAYS[i]) ? ' sel' : ''}" style="height:${h}px"><div class="wb-non" style="height:${h - th}px"></div><div class="wb-truck" style="height:${th}px"></div></div><div class="wl">${DAYS[i]}</div></div>`;
  }).join('');
  return `<div class="week"><div class="week-head"><span>Traffic by day · ${n.model === 'ATN' ? 'measured' : 'estimate'}</span><span class="wkey"><i class="k-heavy"></i>heavy</span></div>
    <div class="week-bars">${bars}</div></div>`;
}

// Everything a cyclist does not need to decide, kept one click away for checking the data.
function sourceDetails(n) {
  const lab = { high: 'High', medium: 'Moderate', low: 'Lower' }[n.confidence];
  const rows = [n.meta.filter(Boolean).map(esc).join(' · '), `${lab} confidence: ${esc(n.confidenceNote)}`, `${esc(countryName(n.country))} · data year ${esc(n.valueYear)}`]
    .concat((n.notes || []).map(x => `Note: ${esc(x)}`));
  return `<details class="src"><summary>Source details</summary><div>${rows.join('<br>')}</div></details>`;
}

function card(f, withSource) {
  const n = f.n, b = CYCLE_BANDS[n.band], v = n.v;
  const dark = n.band <= 0 || n.band >= 6;
  const badge = `<span class="rate" style="background:${b.color};color:${dark ? '#fff' : '#1f1e1d'}">${esc(b.label)}</span><span class="rate-txt">${esc(b.comfort)}</span>`;
  const tag = valueTag(n);
  let heavy = '<span class="muted">heavy vehicles: no data</span>';
  if (v.heavy !== null) {
    const pct = v.total ? 100 * v.heavy / v.total : 0;
    heavy = `<b>${fmt(v.heavy)}</b> heavy (${pct < 1 && pct > 0 ? '<1' : Math.round(pct)}%)`;
  }
  const bump = v.heavy !== null && state.truckRisk && n.penalty ? `<div class="bump">Heavy vehicles raise the rating by ${n.penalty} band${n.penalty > 1 ? 's' : ''}</div>` : '';
  const cav = caveats(n);
  return `<div class="popup-title">${esc(title(n))}</div>
    <div class="rate-row">${badge}</div>
    <div class="key"><b>${fmt(v.total)}</b> vehicles/day · ${heavy}${tag ? ` <span class="vtag">${tag}</span>` : ''}</div>${bump}
    ${weekChart(n)}
    ${cav.length ? `<div class="caveat">${cav.map(esc).join('<br>')}</div>` : ''}
    ${withSource ? sourceDetails(n) : ''}`;
}

export function detailsHtml(f) { return card(f, true); }
export function tooltipHtml(f) { return card(f, false); }

// A whole road, chosen in the search: its sections differ, so it shows the range and the km per rating.
export function roadHtml(name, features) {
  const totals = features.map(f => f.n.v.total), km = features.reduce((a, f) => a + f.n.km, 0);
  const perBand = CYCLE_BANDS.map((b, i) => ({ ...b, km: features.reduce((a, f) => a + (f.n.band === i ? f.n.km : 0), 0) })).filter(b => b.km > 0);
  const length = x => x < 1 ? 'under 1 km' : `${fmt(x)} km`;
  return `<div class="popup-title">${esc(name)}</div>
    <div class="key"><b>${fmt(Math.min(...totals))} to ${fmt(Math.max(...totals))}</b> vehicles/day</div>
    <div class="muted">${features.length} sections · ${length(km)} · ${esc(DAY_NAMES[state.day])}</div>
    <div class="road-bar" aria-hidden="true">${perBand.map(b => `<i style="flex-grow:${b.km.toFixed(3)};background:${b.color}"></i>`).join('')}</div>
    <ul class="road-bands">${perBand.map(b => `<li><i style="background:${b.color}"></i>${esc(b.label)}<span>${length(b.km)}</span></li>`).join('')}</ul>
    <div class="muted road-hint">${state.truckRisk && features.some(f => f.n.penalty) ? 'Heavy vehicles raise some of these ratings. ' : ''}Choose a section on the map for its own numbers.</div>`;
}

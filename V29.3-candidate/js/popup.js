// Road details shown on hover (desktop) and in the details panel (tap/click).
import { CYCLE_BANDS, CLASS_LABELS, DAYS, DAY_NAMES } from './config.js';
import { state, valuesFor } from './model.js';

export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
const fmt = v => Math.round(v).toLocaleString('en');
const compact = v => v >= 1000 ? (v / 1000).toFixed(1) + 'k' : Math.round(v).toString();
const COUNTRY = { SK: 'Slovakia', HU: 'Hungary', PL: 'Poland', CZ: 'Czechia', AT: 'Austria', ATN: 'Austria' };
export const countryName = c => COUNTRY[c] || c;

function title(n) {
  return `${n.road || 'Road'} · ${n.model === 'AT' || n.model === 'ATN' ? n.roadType : CLASS_LABELS[n.cls]}`;
}

function valueLabel(n) {
  const b = n.v.basis, d = state.day;
  if (d === 'AVG' || b === 'annual') return d === 'AVG' ? 'Annual daily average' : 'Annual daily average (no estimate for this day)';
  if (b === 'measured') return n.model === 'ATN' ? `${d === 'Sun' ? 'Sunday and holiday' : d === 'Tue' || d === 'Wed' || d === 'Thu' ? 'Tuesday–Thursday' : DAY_NAMES[d]} average (measured)` : d === 'WORK' ? 'Working-day average (measured)' : 'Summer holiday average (measured)';
  return `${DAY_NAMES[d]} (modelled estimate)`;
}

function weekChart(n) {
  if (n.model !== 'SK' && n.model !== 'HU' && n.model !== 'ATN') {
    const why = n.model === 'CZ' ? 'the Czech CSD 2025 preview' : n.model === 'AT' ? 'the Burgenland 2025 pilot' : 'Polish GPR data';
    let extra = '';
    if (n.model === 'PL' && (n.workday !== null || n.summer !== null)) {
      extra = `<br>Measured by GPR 2025: ${n.workday !== null ? `working days <b>${fmt(n.workday)}</b>` : ''}${n.workday !== null && n.summer !== null ? ' · ' : ''}${n.summer !== null ? `summer holidays <b>${fmt(n.summer)}</b>` : ''} vehicles/day.`;
    }
    return `<div class="week"><div class="week-head"><span>Traffic by weekday</span></div><div class="note">Weekday estimates are not available for ${why}.${extra}</div></div>`;
  }
  const vals = DAYS.map(d => valuesFor(n, d));
  const mx = Math.max(...vals.map(x => x.total), n.aadt, 1);
  const H = 72, refPx = Math.round(n.aadt / mx * H) + 14; // 14 px = label row under the bars
  const bars = vals.map((c, i) => {
    const h = Math.max(4, Math.round(c.total / mx * H));
    const th = Math.max(c.heavy > 0 ? 1 : 0, Math.round(h * (c.total ? c.heavy / c.total : 0)));
    return `<div class="witem"><div class="wv">${compact(c.total)}</div><div class="wb${state.day === DAYS[i] ? ' sel' : ''}" style="height:${h}px"><div class="wb-non" style="height:${h - th}px"></div><div class="wb-truck" style="height:${th}px"></div></div><div class="wl">${DAYS[i]}</div></div>`;
  }).join('');
  const measured = n.model === 'ATN';
  return `<div class="week"><div class="week-head"><span>${measured ? 'Measured traffic by weekday (2025)' : 'Modelled traffic by weekday'}</span><span class="truck-legend-text">heavy vehicles</span></div>
    <div class="week-bars">${bars}<div class="wref" style="bottom:${refPx}px" title="annual average ${compact(n.aadt)}"></div></div>
    <div class="note">Red shows heavy vehicles within each total. The dashed line is the annual average (${compact(n.aadt)}). ${measured ? 'Tuesday to Thursday share one measured average; Sunday includes public holidays. Heavy vehicles here include cars with trailers.' : 'Weekday values are comparative two-way estimates.'}</div></div>`;
}

function confidenceBadge(n) {
  const lab = { high: 'High confidence', medium: 'Moderate confidence', low: 'Lower confidence' }[n.confidence];
  return `<span class="badge conf-${n.confidence}">${lab}</span>`;
}

export function detailsHtml(f) {
  const n = f.n, b = CYCLE_BANDS[n.band], v = n.v;
  const rating = `<div class="popup-assessment">Traffic: ${esc(b.label)} <span class="comfort-badge"><i class="sw" style="background:${b.color}"></i>${esc(b.comfort)}</span></div>`;
  let primary;
  if (v.heavy === null) {
    primary = `${valueLabel(n)}: <b>${fmt(v.total)}</b> vehicles/day. Heavy-vehicle detail is not available in this source, so no heavy-vehicle adjustment is applied.`;
  } else {
    const pct = v.total ? 100 * v.heavy / v.total : 0;
    const adj = !state.truckRisk ? 'heavy-vehicle adjustment off' : n.penalty ? `raising the rating by <b>+${n.penalty} band${n.penalty > 1 ? 's' : ''}</b>` : 'with no rating increase';
    primary = `${valueLabel(n)}: <b>${fmt(v.total)}</b> vehicles/day, of which ${pct.toFixed(1)}% (<b>${fmt(v.heavy)}</b>) are heavy vehicles (trucks, buses), ${adj}.`;
  }
  let extra = '';
  if (n.model === 'AT') {
    const c = n.cycling;
    extra = `<div class="week"><div class="week-head"><span>Cycling infrastructure (GIP)</span></div><div class="note"><b>${esc(c.summary || 'No dedicated cycling infrastructure found')}</b><br>Separated path within ~50 m: ${c.sep.toFixed(1)}% of section<br>Cycle lane on road: ${c.lane.toFixed(1)}%<br>Signed/main cycle-route indication: ${c.route.toFixed(1)}%</div></div>`;
  } else {
    extra = weekChart(n);
  }
  const notes = (n.notes || []).length ? `<div class="why caution"><b>Source note:</b> ${n.notes.map(esc).join('<br>')}</div>` : '';
  const meta = `<div class="popup-meta">${confidenceBadge(n)} ${esc(n.confidenceNote)}<br>${n.meta.map(esc).join(' · ')}<br>${esc(countryName(n.country))} · data year ${esc(n.valueYear)} · both road directions combined</div>`;
  return `<div class="popup-title">${esc(title(n))}</div>${rating}<div class="popup-primary">${primary}</div>${notes}${extra}${meta}`;
}

export function tooltipHtml(f) { return detailsHtml(f); }


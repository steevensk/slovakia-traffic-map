// Road details shown on hover (desktop) and in the details panel (tap/click).
import { CYCLE_BANDS, DAYS, DAY_GROUPS, inkOn } from './config.js';
import { state, valuesFor } from './model.js';
import { t, fmt, fmt1, lang } from './i18n.js';

export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
// Above the bars: 10.2k in English; other languages have no such short form, so they get the full number.
const compact = v => v >= 1000 && lang === 'en' ? fmt1(v / 1000) + 'k' : fmt(v);
export const countryName = c => t('country.' + (c.startsWith('AT') ? 'AT' : c));

function title(n) {
  return `${n.road || t('road.road')} · ${n.model === 'AT' || n.model === 'ATN' ? n.roadType : t('cls.' + n.cls)}`;
}

// Short tag after the key numbers: what kind of value is shown, only when it isn't the plain annual count.
function valueTag(n) {
  const b = n.v.basis, d = state.day;
  if (d !== 'AVG' && b === 'annual') return t('road.annual');
  if (b === 'modelled') return t('road.estimate');
  if (b === 'measured' && d !== 'AVG') return t('road.measured');
  return '';
}

// One short line on why a value or its position may be less exact. Nothing for solid data.
function caveats(n) {
  const out = [];
  if (n.model === 'HU' && n.confidence !== 'high') {
    out.push(t((n.confidence === 'low' ? 'caveat.older' : 'caveat.scaled') + (n.countYear ? 'Year' : ''), { year: n.countYear }));
  }
  if (n.model === 'ATN' && n.noDays) {
    out.push(t('caveat.noise'));
    if (n.oneValueKm) out.push(t('caveat.noiseLong', { km: n.oneValueKm }));
  }
  else if (n.drawn === 'carinthia') out.push(t('caveat.stretch'));
  else if (n.drawn === 'junction') out.push(t('caveat.junction', { km: n.farKm }));
  else if (n.drawn === 'border') out.push(t('caveat.border', { ...n.from, km: n.farKm }));
  else if (n.model === 'ATN' && n.confidence === 'medium' && n.cls === 'I') out.push(t('caveat.nearest'));
  if (n.sampled) out.push(t('caveat.sampled'));
  if (['PL', 'CZ', 'AT'].includes(n.model) && n.confidence !== 'high') out.push(t('caveat.position'));
  if (n.renumbered) out.push(t('note.renumbered', n.renumbered));
  if (n.neighbour) out.push(t('caveat.neighbour'));
  if ((n.model === 'AT' || n.model === 'ATN') && Number(n.valueYear) && Number(n.valueYear) < 2020) out.push(t('caveat.counted', { year: n.valueYear }));
  if (n.model === 'ATN' && String(n.valueYear) === '2020') out.push(t('caveat.covid'));
  if (n.model === 'PL' && n.notes.length) out.push(t('caveat.sourceNote'));
  return out;
}

function weekChart(n) {
  if ((n.model !== 'SK' && n.model !== 'HU' && n.model !== 'ATN') || n.noDays || n.noWeek) return `<div class="week-none">${t('road.noDays')}</div>`;
  const vals = DAYS.map(d => valuesFor(n, d));
  const mx = Math.max(...vals.map(x => x.total), n.aadt, 1);
  const H = 64;
  const bars = vals.map((c, i) => {
    const h = Math.max(4, Math.round(c.total / mx * H));
    const th = Math.max(c.heavy > 0 ? 1 : 0, Math.round(h * (c.total ? c.heavy / c.total : 0)));
    return `<div class="witem"><div class="wv">${compact(c.total)}</div><div class="wb${(DAY_GROUPS[state.day] || []).includes(DAYS[i]) ? ' sel' : ''}" style="height:${h}px"><div class="wb-non" style="height:${h - th}px"></div><div class="wb-truck" style="height:${th}px"></div></div><div class="wl">${t('day.' + DAYS[i])}</div></div>`;
  }).join('');
  return `<div class="week"><div class="week-head"><span>${t('road.byDay')} · ${t(n.model === 'ATN' ? 'road.measured' : 'road.estimate')}</span><span class="wkey"><i class="k-heavy"></i>${t('road.heavyKey')}</span></div>
    <div class="week-bars">${bars}</div></div>`;
}

// Everything a cyclist does not need to decide, kept one click away for checking the data.
function sourceDetails(n) {
  const rows = [n.meta.filter(Boolean).map(esc).join(' · '), `${t('src.' + n.confidence)}: ${esc(n.confidenceNote)}`, `${esc(countryName(n.country))} · ${esc(t('src.year', { year: n.valueYear }))}`]
    .concat((n.notes || []).map(x => esc(t('src.note', { text: x }))));
  return `<details class="src"><summary>${t('src.heading')}</summary><div>${rows.join('<br>')}</div></details>`;
}

function card(f, withSource) {
  const n = f.n, b = CYCLE_BANDS[n.band], v = n.v;
  const badge = `<span class="rate" style="background:${b.color};color:${inkOn(b.color)}">${esc(t('band.' + n.band))}</span><span class="rate-txt">${esc(t('comfort.' + n.band))}</span>`;
  const tag = valueTag(n);
  let heavy = `<span class="muted">${t('road.noHeavy')}</span>`;
  if (v.heavy !== null) {
    const pct = v.total ? 100 * v.heavy / v.total : 0;
    heavy = t('road.heavy', { n: `<b>${fmt(v.heavy)}</b>`, pct: pct < 1 && pct > 0 ? '&lt;1' : String(Math.round(pct)) });
  }
  const bump = v.heavy !== null && state.truckRisk && n.penalty ? `<div class="bump">${t('road.bump', { n: n.penalty })}</div>` : '';
  const cav = caveats(n);
  return `<div class="popup-title">${esc(title(n))}</div>
    <div class="rate-row">${badge}</div>
    <div class="key"><b>${fmt(v.total)}</b> ${t('road.perDay')} · ${heavy}${tag ? ` <span class="vtag">${tag}</span>` : ''}</div>${bump}
    ${weekChart(n)}
    ${cav.length ? `<div class="caveat">${cav.map(esc).join('<br>')}</div>` : ''}
    ${withSource ? sourceDetails(n) : ''}`;
}

export function detailsHtml(f) { return card(f, true); }
export function tooltipHtml(f) { return card(f, false); }

// A whole road, chosen in the search: its sections differ, so it shows the range and the km per rating.
export function roadHtml(name, features) {
  const totals = features.map(f => f.n.v.total), km = features.reduce((a, f) => a + f.n.km, 0);
  const perBand = CYCLE_BANDS.map((b, i) => ({ ...b, label: t('band.' + i), km: features.reduce((a, f) => a + (f.n.band === i ? f.n.km : 0), 0) })).filter(b => b.km > 0);
  const length = x => x < 1 ? t('road.under1') : `${fmt(x)} km`;
  return `<div class="popup-title">${esc(name)}</div>
    <div class="key"><b>${t('road.range', { from: Math.min(...totals), to: Math.max(...totals) })}</b> ${t('road.perDay')}</div>
    <div class="muted">${t('road.sections', { n: features.length })} · ${length(km)} · ${esc(t(`day.${state.day}.long`))}</div>
    <div class="road-bar" aria-hidden="true">${perBand.map(b => `<i style="flex-grow:${b.km.toFixed(3)};background:${b.color}"></i>`).join('')}</div>
    <ul class="road-bands">${perBand.map(b => `<li><i style="background:${b.color}"></i>${esc(b.label)}<span>${length(b.km)}</span></li>`).join('')}</ul>
    <div class="muted road-hint">${state.truckRisk && features.some(f => f.n.penalty) ? t('road.someHeavy') + ' ' : ''}${t('road.choose')}</div>`;
}

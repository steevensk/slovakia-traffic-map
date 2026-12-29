// Roads without a count that are probably not busy: an extra layer, off by default and downloaded only when
// switched on. An estimate, so it never looks like a count: a thin dashed grey line, no colour and no number.
// How it is made and tested: pipeline/quiet_roads/README.md.
import { state } from './model.js';
import { esc } from './popup.js';
import { t } from './i18n.js';

export const ESTIMATE_ZOOM = 12; // further out, so many lines would hide the counted roads
let map;
const layers = {}; // one per country
const colour = () => getComputedStyle(document.documentElement).getPropertyValue('--estimate').trim() || '#4d4943';
const style = () => ({ color: colour(), weight: 2.4, opacity: .9 * state.strength / 100, dashArray: '5 5', lineCap: 'butt' });
// The class these roads have elsewhere on the map: Austria's L roads are class II.
const classOf = country => country === 'AT' ? 'II' : 'III';
// Austria is one switch for several datasets, all with ids that begin with AT.
export const countryOn = country => country === 'AT' ? [...state.countries].some(id => id.startsWith('AT')) : state.countries.has(country);
const isOn = country => state.estimates && map.getZoom() >= ESTIMATE_ZOOM && countryOn(country) && state.cats.has(classOf(country));
export const estimateVisible = f => isOn(f.properties.c);

export function addEstimates(m, renderer, data, onPick) {
  map = m;
  const hover = matchMedia('(hover:hover) and (pointer:fine)').matches;
  for (const c of new Set(data.features.map(f => f.properties.c))) {
    layers[c] = L.geoJSON({ type: 'FeatureCollection', features: data.features.filter(f => f.properties.c === c) }, {
      renderer, style,
      onEachFeature: (f, l) => {
        if (hover) l.bindTooltip(() => estimateHtml(f), { sticky: true, opacity: .97 });
        l.on('click', e => { l.closeTooltip?.(); L.DomEvent.stopPropagation(e); onPick(f); });
      }
    });
  }
}
export function restyleEstimates() { for (const l of Object.values(layers)) if (map.hasLayer(l)) l.setStyle(style); }
// Adds or removes the lines, under the counted roads. Returns true if any were added.
export function showEstimates() {
  let added = false;
  for (const [c, l] of Object.entries(layers)) {
    if (!isOn(c)) l.remove();
    else if (!map.hasLayer(l)) { l.addTo(map).bringToBack(); added = true; }
  }
  restyleEstimates();
  return added;
}
export const eachEstimate = fn => { for (const l of Object.values(layers)) if (map.hasLayer(l)) l.eachLayer(fn); };

export function estimateHtml(f) {
  const { c, r, m: remote } = f.properties;
  // Polish county roads mostly have no number in OpenStreetMap.
  const name = c === 'CZ' ? 'III/' + r : r || t('estimate.county');
  return `<div class="popup-title">${esc(name)}${r ? ` · ${c === 'PL' ? t('estimate.county') : t('cls.' + classOf(c))}` : ''}</div>
    <div class="rate-row"><span class="rate estimate-kind">${t('settings.estimates')}</span></div>
    <div class="key"><b>${t('estimate.limit')}</b></div>
    <div class="caveat">${[t(c === 'PL' ? 'estimate.basis.pl' : 'estimate.basis'), remote && t('estimate.remote'), t('estimate.misses')].filter(Boolean).join('<br>')}</div>`;
}

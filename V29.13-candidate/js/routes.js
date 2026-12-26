// Hand-picked cycling routes: an extra layer, off by default and downloaded only when switched on.
// Under the roads lies a pale band, which takes taps; over them runs a thin line, dashed where the route is unpaved, so on a shared road both
// the route and the traffic colour can be seen, and a tap there still opens the road's traffic.
import { esc } from './popup.js';
import { t, fmt, has, lang } from './i18n.js';

let map, band, line, shown = false, routes = new Map();
const SHOW_BUSY_KM = .5;
const colour = () => getComputedStyle(document.documentElement).getPropertyValue('--route').trim() || '#7b2cbf';
const bandStyle = () => ({ color: colour(), weight: map.getZoom() <= 8 ? 6 : 11, opacity: .28, lineCap: 'round' });
// Paved stretches are a full line, unpaved ones (g: 1 in the data) are dashed.
const lineStyle = f => {
  const far = map.getZoom() <= 8;
  return { color: colour(), weight: far ? 1.8 : 2.6, opacity: 1, ...(f.properties.g ? { dashArray: far ? '4 4' : '8 7', lineCap: 'butt' } : { dashArray: null, lineCap: 'round' }) };
};

export const routesOf = f => f.properties.r.map(id => routes.get(id));
export const stretchesOf = ids => band.getLayers().map(l => l.feature).filter(f => f.properties.r.some(id => ids.includes(id)));

export function addRoutes(m, renderer, data, onPick) {
  map = m;
  routes = new Map(data.routes.map(r => [r.id, r]));
  const hover = matchMedia('(hover:hover) and (pointer:fine)').matches;
  band = L.geoJSON(data, {
    renderer, style: bandStyle,
    onEachFeature: (f, l) => {
      if (hover) l.bindTooltip(() => routesOf(f).map(r => card(r)).join('<hr>'), { sticky: true, opacity: .97 });
      l.on('click', e => { l.closeTooltip?.(); L.DomEvent.stopPropagation(e); onPick(f); });
    }
  });
  line = L.geoJSON(data, { renderer, interactive: false, style: lineStyle });
  map.on('zoomend', restyleRoutes);
}
export function restyleRoutes() { if (band) { band.setStyle(bandStyle); line.setStyle(lineStyle); } }
// Also called when a country's roads arrive later: they must lie between the band and the line.
export function showRoutes(on = shown) {
  shown = on;
  if (!band) return;
  if (!on) { band.remove(); line.remove(); return; }
  band.addTo(map).bringToBack(); line.addTo(map).bringToFront();
}
export const eachRoute = fn => { if (band && shown) band.eachLayer(fn); };

function card(r, withSource) {
  const lines = [`<div class="key"><b>${fmt(r.km)} km</b> · ${t('route.paved', { pct: r.paved })}</div>`];
  if (r.kind !== 'forest') lines.push(`<div>${t('route.apart', { pct: r.apart })}</div>`);
  lines.push(`<div>${r.busy >= SHOW_BUSY_KM ? t('route.busy', { km: Math.max(1, Math.round(r.busy)) }) + (r.roads.length ? ` (${r.roads.map(esc).join(', ')})` : '') : t('route.noBusy')}</div>`);
  if (r.note && has('route.note.' + r.note)) lines.push(`<div class="caveat">${esc(t('route.note.' + r.note, { km: r.cut }))}</div>`);
  if (withSource) {
    const links = r.osm.map(id => `<a href="https://www.openstreetmap.org/relation/${Number(id)}" target="_blank" rel="noopener">${Number(id)}</a>`).join(', ');
    lines.push(`<details class="src"><summary>${t('src.heading')}</summary><div>${t(r.src === 'gip' ? 'route.source.gip' : 'route.source', { pct: r.known })}${links ? `<br>${t('route.relation')}: ${links}` : ''}</div></details>`);
  }
  return `<div class="popup-title">${esc(r.names[lang] ?? r.names.en)}</div><div class="rate-row"><span class="rate route-kind">${esc(t('route.kind.' + r.kind))}</span></div>${lines.join('')}`;
}
export const routeHtml = f => routesOf(f).map(r => card(r, true)).join('<hr>');

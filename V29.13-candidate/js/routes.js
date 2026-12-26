// Hand-picked cycling routes: an extra layer, off by default and downloaded only when switched on.
// Under the roads lies a pale band, which takes taps; over them run thin dashes, so on a shared road both
// the route and the traffic colour can be seen, and a tap there still opens the road's traffic.
import { esc } from './popup.js';
import { t, fmt, has, lang } from './i18n.js';

let map, band, dashes, shown = false, routes = new Map();
const SHOW_BUSY_KM = .5;
const colour = () => getComputedStyle(document.documentElement).getPropertyValue('--route').trim() || '#7b2cbf';
const bandStyle = () => ({ color: colour(), weight: map.getZoom() <= 8 ? 6 : 11, opacity: .28, lineCap: 'round' });
const dashStyle = () => map.getZoom() <= 8 ? { color: colour(), weight: 2.2, opacity: 1, dashArray: '6 4', lineCap: 'butt' }
  : { color: colour(), weight: 3, opacity: 1, dashArray: '9 8', lineCap: 'butt' };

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
  dashes = L.geoJSON(data, { renderer, interactive: false, style: dashStyle });
  map.on('zoomend', restyleRoutes);
}
export function restyleRoutes() { if (band) { band.setStyle(bandStyle); dashes.setStyle(dashStyle); } }
// Also called when a country's roads arrive later: they must lie between the band and the dashes.
export function showRoutes(on = shown) {
  shown = on;
  if (!band) return;
  if (!on) { band.remove(); dashes.remove(); return; }
  band.addTo(map).bringToBack(); dashes.addTo(map).bringToFront();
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

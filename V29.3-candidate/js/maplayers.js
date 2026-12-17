// Map layers. Each road is drawn in three layers that are built once:
// a white halo, the coloured line, and a wider invisible line that catches
// hover and taps. Filter, day and zoom changes only restyle them.
import { CYCLE_BANDS, BIKE_BANDS } from './config.js';
import { state, isShown, bikeBandIndex } from './model.js';

let map, halo, line, hit, highlight = null, maskLayer = null, features = [];
const renderer = () => L.canvas({ padding: .5 });

// How prominent a road class is at the current zoom. Class I is calmer at
// overview zooms so the quieter network stays readable.
function prominence(cls) {
  const z = map.getZoom();
  if (cls === 'I') return z <= 6 ? { s: .5, o: .85 } : z === 7 ? { s: .7, o: .92 } : { s: 1, o: .96 };
  if (cls === 'II') return z <= 5 ? null : z === 6 ? { s: .36, o: .34 } : z === 7 ? { s: .6, o: .7 } : { s: 1, o: .96 };
  return z <= 7 ? null : z === 8 ? { s: .36, o: .38 } : z === 9 ? { s: .68, o: .7 } : { s: 1, o: .96 };
}

export function isVisible(f) { return isShown(f.n) && !!prominence(f.n.cls); }

function colourOf(n) {
  if (state.colourBy === 'bicycle') { const i = bikeBandIndex(n); return i < 0 ? '#b9c0c7' : BIKE_BANDS[i].color; }
  return CYCLE_BANDS[n.band].color;
}
function widthIndex(n) {
  if (state.colourBy === 'bicycle') return Math.max(0, bikeBandIndex(n)) * 1.2;
  return n.band;
}
const dashed = n => state.confStyle && n.confidence === 'low';
const HIDDEN = { weight: 0, opacity: 0 };

function haloStyle(f) {
  if (!isShown(f.n)) return HIDDEN;
  const p = prominence(f.n.cls); if (!p) return HIDDEN;
  return { color: '#fff', weight: (6 + Math.min(3, widthIndex(f.n) * .45)) * p.s, opacity: p.o * .85, lineCap: 'round', dashArray: null };
}
function lineStyle(f) {
  if (!isShown(f.n)) return HIDDEN;
  const p = prominence(f.n.cls); if (!p) return HIDDEN;
  const w = (3.2 + Math.min(2.8, widthIndex(f.n) * .4)) * p.s;
  return { color: colourOf(f.n), weight: w, opacity: p.o, lineCap: dashed(f.n) ? 'butt' : 'round', dashArray: dashed(f.n) ? `${Math.max(4, w * 2)} ${Math.max(3, w * 1.4)}` : null };
}
function hitStyle(f) {
  const vis = isVisible(f);
  const touch = matchMedia('(pointer:coarse)').matches;
  return { color: '#000', weight: vis ? (touch ? 22 : 10) : 0, opacity: vis ? .001 : 0 };
}

// Panes keep the shading and the search highlight underneath the roads.
export function initPanes(m) {
  map = m;
  map.createPane('maskPane').style.zIndex = 350;
  map.createPane('hlPane').style.zIndex = 390;
}

export function initLayers(m, feats, onPick, tooltipHtml) {
  map = m; features = feats;
  // Draw busier roads first so quiet roads sit on top where lines cross.
  const order = feats.slice().sort((a, b) => b.n.band - a.n.band);
  const fc = { type: 'FeatureCollection', features: order };
  const r = renderer();
  halo = L.geoJSON(fc, { renderer: r, interactive: false, style: haloStyle }).addTo(map);
  line = L.geoJSON(fc, { renderer: r, interactive: false, style: lineStyle }).addTo(map);
  const hover = matchMedia('(hover:hover) and (pointer:fine)').matches;
  hit = L.geoJSON(fc, {
    renderer: r, style: hitStyle,
    onEachFeature: (f, l) => {
      if (hover) l.bindTooltip(() => isVisible(f) ? tooltipHtml(f) : '', { sticky: true, opacity: .97 });
      l.on('click', e => { if (!isVisible(f)) return; l.closeTooltip?.(); L.DomEvent.stopPropagation(e); onPick(f); });
      l.on('tooltipopen', e => { if (!isVisible(f)) l.closeTooltip(); });
    }
  }).addTo(map);
  map.on('zoomend', restyle);
}

export function restyle() {
  if (!line) return;
  halo.setStyle(haloStyle); line.setStyle(lineStyle); hit.setStyle(hitStyle);
}

export function highlightFeatures(fs) {
  clearHighlight();
  if (!fs.length) return;
  highlight = L.geoJSON({ type: 'FeatureCollection', features: fs }, {
    interactive: false, renderer: L.canvas({ pane: 'hlPane' }),
    style: { color: '#111', weight: 11, opacity: .55, lineCap: 'round' }
  }).addTo(map);
  setTimeout(clearHighlight, 8000);
}
export function clearHighlight() { if (highlight) { map.removeLayer(highlight); highlight = null; } }

export function boundsOf(fs) {
  const b = L.latLngBounds([]);
  for (const f of fs) {
    const g = f.geometry; const lines = g.type === 'LineString' ? [g.coordinates] : g.coordinates;
    for (const ln of lines) for (const [x, y] of ln) b.extend([y, x]);
  }
  return b.isValid() ? b : null;
}

// Grey shading outside the area covered by any dataset.
export function setCoverage(geojson) {
  if (maskLayer) { map.removeLayer(maskLayer); maskLayer = null; }
  if (!geojson) return;
  const g = geojson.features[0].geometry;
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  const outer = [[85, -180], [85, 180], [-85, 180], [-85, -180]];
  const holes = polys.map(p => p[0].map(([x, y]) => [y, x]));
  maskLayer = L.polygon([outer, ...holes], {
    interactive: false, renderer: L.canvas({ pane: 'maskPane' }), stroke: true, color: '#4a5562', weight: 1, dashArray: '4 4',
    fillColor: '#6b7785', fillOpacity: .28
  });
  updateCoverage();
}
export function updateCoverage() {
  if (!maskLayer) return;
  if (state.coverageMask) { if (!map.hasLayer(maskLayer)) maskLayer.addTo(map); }
  else if (map.hasLayer(maskLayer)) map.removeLayer(maskLayer);
}

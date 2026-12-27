// Map layers. Each road is drawn in two layers that are built once: a halo and
// the coloured line, which also takes hover and taps. Filter, day and zoom
// changes only restyle them.
import { CYCLE_BANDS, contrast } from './config.js';
import { state, isShown } from './model.js';

let map, renderer, highlight = null;
const layers = []; // one { halo, line } pair per batch of roads added to the map
const masks = {}; // grey shading per covered area: 'default' without Austria, 'full' with it
// One canvas for all roads, drawn 25% beyond the screen on each side (a 50% margin made
// every redraw about 5x slower in tests). Clicks and hover use the visible line itself,
// widened by the renderer's tolerance (bigger for touch), so no invisible hit layer is drawn.
const makeRenderer = () => L.canvas({ padding: .25, tolerance: matchMedia('(pointer:coarse)').matches ? 9 : 3 });
// Colours that follow the page theme (canvas needs resolved values, so read them once per theme change).
let HALO = '#fff', RIM = '#fff', MARK = '#111', MASK = { line: '#4a5562', fill: '#6b7785', op: .28 };
function readTheme() {
  const cs = getComputedStyle(document.documentElement), v = k => cs.getPropertyValue(k).trim();
  HALO = v('--halo') || '#fff'; RIM = v('--rim') || HALO; MARK = v('--mark') || '#111';
  MASK = { line: v('--mask-line') || '#4a5562', fill: v('--mask-fill') || '#6b7785', op: Number(v('--mask-op')) || .28 };
}
export function refreshTheme() {
  readTheme();
  for (const m of Object.values(masks)) m.setStyle({ color: MASK.line, fillColor: MASK.fill, fillOpacity: MASK.op });
  restyle();
}

// How prominent a road class is at the current zoom. Class I is calmer at
// overview zooms so the quieter network stays readable. Quiet class III roads
// (up to 3,000 vehicles/day) already show, thin, at zoom 7. Same rule for every country.
function prominence(cls, n) {
  const z = map.getZoom();
  if (cls === 'III' && z === 7 && n && n.band <= 3) return { s: .42, o: .75 };
  if (cls === 'I') return z <= 6 ? { s: .5, o: .85 } : z === 7 ? { s: .7, o: .92 } : { s: 1, o: .96 };
  if (cls === 'II') return z <= 5 ? null : z === 6 ? { s: .36, o: .34 } : z === 7 ? { s: .6, o: .7 } : { s: 1, o: .96 };
  return z <= 7 ? null : z === 8 ? { s: .36, o: .38 } : z === 9 ? { s: .68, o: .7 } : { s: 1, o: .96 };
}

export function isVisible(f) { return isShown(f.n) && !!prominence(f.n.cls, f.n); }

function colourOf(n) {
  return CYCLE_BANDS[n.band].color;
}
function widthIndex(n) {
  return n.band;
}
// The reader's own line strength. The halo fades faster, so the map underneath shows through.
const strength = () => state.strength / 100;
const HIDDEN = { weight: 0, opacity: 0 };
// Overview zooms: busy bands recede (thinner, fainter, no halo) so quiet roads stand out.
const CALM = [1, 1, 1, 1, .85, .6, .45, .4];
function calm(n) { return map.getZoom() <= 8 ? CALM[n.band] : 1; }

// In dark mode a very dark line would drown in the dark map: it gets a light rim instead of the dark outline.
// The colours themselves stay the approved ones.
const needsRim = n => RIM !== HALO && contrast(colourOf(n), HALO) < 2.5;

function haloStyle(f) {
  if (!isShown(f.n)) return HIDDEN;
  const p = prominence(f.n.cls, f.n); if (!p) return HIDDEN;
  const c = calm(f.n);
  if (needsRim(f.n)) return { color: RIM, weight: lineStyle(f).weight + 2.4 * p.s, opacity: p.o * c * strength(), lineCap: 'round' };
  if (c < .7) return HIDDEN; // receded busy roads get no halo (weight 0 is not drawn at all)
  return { color: HALO, weight: (c < 1 ? 4.5 : 6 + Math.min(3, widthIndex(f.n) * .45)) * p.s, opacity: p.o * .85 * c * strength() ** 2, lineCap: 'round' };
}
function lineStyle(f) {
  if (!isShown(f.n)) return HIDDEN;
  const p = prominence(f.n.cls, f.n); if (!p) return HIDDEN;
  const c = calm(f.n);
  const w = (c < 1 ? 3.2 * (.55 + .45 * c) : 3.2 + Math.min(2.8, widthIndex(f.n) * .4)) * p.s;
  return { color: colourOf(f.n), weight: w, opacity: p.o * c * strength(), lineCap: 'round' };
}
// Panes keep the shading and the search highlight underneath the roads.
export function initPanes(m) {
  map = m;
  map.createPane('maskPane').style.zIndex = 350;
  map.createPane('hlPane').style.zIndex = 390;
}

// The one canvas for roads and cycling routes, made by whichever is there first.
export function roadCanvas() {
  if (!renderer) { renderer = makeRenderer(); readTheme(); map.on('zoomend', restyle); }
  return renderer;
}
// Adds a batch of roads: the default countries at the start, Austria or a retried country later.
export function addRoads(feats, onPick, tooltipHtml) {
  if (!feats.length) return;
  roadCanvas();
  // Draw busier roads first so quiet roads sit on top where lines cross.
  const order = feats.slice().sort((a, b) => b.n.band - a.n.band);
  const fc = { type: 'FeatureCollection', features: order };
  const halo = L.geoJSON(fc, { renderer, interactive: false, style: haloStyle }).addTo(map);
  const hover = matchMedia('(hover:hover) and (pointer:fine)').matches;
  const line = L.geoJSON(fc, {
    renderer, style: lineStyle,
    onEachFeature: (f, l) => {
      if (hover) l.bindTooltip(() => isVisible(f) ? tooltipHtml(f) : '', { sticky: true, opacity: .97 });
      l.on('click', e => { if (!isVisible(f)) return; l.closeTooltip?.(); L.DomEvent.stopPropagation(e); onPick(f); });
      l.on('tooltipopen', e => { if (!isVisible(f)) l.closeTooltip(); });
    }
  }).addTo(map);
  layers.push({ halo, line });
}

export function restyle() {
  for (const { halo, line } of layers) {
    halo.setStyle(haloStyle); line.setStyle(lineStyle);
    // Hidden roads must not catch clicks meant for a visible road nearby.
    line.eachLayer(l => { l.options.interactive = isVisible(l.feature); });
  }
}

export function highlightFeatures(fs) {
  clearHighlight();
  if (!fs.length) return;
  highlight = L.geoJSON({ type: 'FeatureCollection', features: fs }, {
    interactive: false, renderer: L.canvas({ pane: 'hlPane' }),
    style: { color: MARK, weight: 11, opacity: .55, lineCap: 'round' }
  }).addTo(map);
  setTimeout(clearHighlight, 8000);
}
export function clearHighlight() { if (highlight) { map.removeLayer(highlight); highlight = null; } }

// The visible line nearest to a point of the map, at most `reach` pixels away (for the keyboard): a road, or one of
// the extra layers, given as { kind: function that visits its lines }.
export function nearestLine(point, extra, reach = 60) {
  const p = map.containerPointToLayerPoint(point);
  const near = L.latLngBounds(map.containerPointToLatLng(point.subtract([reach, reach])), map.containerPointToLatLng(point.add([reach, reach])));
  let best = null, distance = reach;
  const look = kind => l => {
    if (!(kind || isVisible(l.feature)) || !near.intersects(l.getBounds())) return;
    const c = l.closestLayerPoint(p);
    if (c && c.distance < distance) { best = { feature: l.feature, kind }; distance = c.distance; }
  };
  for (const { line } of layers) line.eachLayer(look(''));
  for (const [kind, each] of Object.entries(extra)) each(look(kind));
  return best;
}

export function boundsOf(fs) {
  const b = L.latLngBounds([]);
  for (const f of fs) {
    const g = f.geometry; const lines = g.type === 'LineString' ? [g.coordinates] : g.coordinates;
    for (const ln of lines) for (const [x, y] of ln) b.extend([y, x]);
  }
  return b.isValid() ? b : null;
}

// Grey shading outside the covered area. There are two areas: 'default' leaves Austria out and is
// used while Austria is switched off, so its empty area does not look covered. 'full' is loaded with
// Austria; until it is there, the default one stays.
export const coverageKind = () => [...state.countries].some(id => id.startsWith('AT')) ? 'full' : 'default';
export function setCoverage(kind, geojson) {
  const g = geojson.features[0].geometry;
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  const outer = [[85, -180], [85, 180], [-85, 180], [-85, -180]];
  const holes = polys.map(p => p[0].map(([x, y]) => [y, x]));
  if (masks[kind]) masks[kind].remove();
  masks[kind] = L.polygon([outer, ...holes], {
    interactive: false, renderer: L.svg({ pane: 'maskPane' }), stroke: true, color: MASK.line, weight: 1, dashArray: '4 4',
    fillColor: MASK.fill, fillOpacity: MASK.op
  });
  updateCoverage();
}
export function updateCoverage() {
  const kind = masks[coverageKind()] ? coverageKind() : 'default';
  for (const [k, layer] of Object.entries(masks)) {
    if (state.coverageMask && k === kind) layer.addTo(map); else layer.remove();
  }
}

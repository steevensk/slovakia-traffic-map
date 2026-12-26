// Compares the rating drawn by the extension with the map's own rating, section by section, and validates the layers.
// Usage: node tests/ratings_test.mjs <folder of @maplibre/maplibre-gl-style-spec>
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import vm from 'node:vm';
const root = new URL('../../', import.meta.url);
const spec = await import(createRequire(import.meta.url).resolve(process.argv[2]));
const { ADAPTERS } = await import(new URL('js/data.js', root)), { bandIndexFor } = await import(new URL('js/model.js', root)), { CYCLE_BANDS } = await import(new URL('js/config.js', root));

let overlays;
const handle = { setOverlays: o => { overlays = JSON.parse(JSON.stringify(o)); }, onVisibilityChange() {}, getVisibility: () => ({}), setControls() {} };
vm.runInNewContext(readFileSync(new URL('../content.js', import.meta.url), 'utf8'), { window: { ridewithgps: { map: { version: 1, registerExtension: () => handle } } }, localStorage: { getItem: () => null }, console });

const errors = spec.validateStyleMin({ version: 8, sources: Object.assign({}, ...overlays.map(o => Object.fromEntries(Object.entries(o.sources).map(([k, s]) => [`${o.id}:${k}`, s])))),
  layers: overlays.flatMap(o => o.layers.map(l => ({ ...l, id: `${o.id}:${l.id}`, source: `${o.id}:${l.source}` }))), glyphs: 'https://example.com/{fontstack}/{range}.pbf' });
let bad = errors.length, checked = 0;
errors.forEach(e => console.log('INVALID', e.message));
for (const [id, adapter] of [['traffic-sk', 'SK'], ['traffic-cz', 'CZ']]) {
  const overlay = overlays.find(o => o.id === id);
  const lines = overlay.layers.filter(l => l.id.startsWith('road-')).map(l => ({
    show: spec.featureFilter(l.filter, 'filter'), colour: spec.createExpression(l.paint['line-color'], 'line-color', spec.latest.paint_line['line-color']).value }));
  const data = JSON.parse(readFileSync(new URL('data/' + overlay.sources.roads.data.split('/').pop(), root), 'utf8'));
  for (const f of data.features) {
    const n = ADAPTERS[adapter](f.properties), feature = { type: 2, properties: f.properties };
    const drawn = lines.filter(l => l.show.filter({ zoom: 12 }, feature));
    const wanted = ['I', 'II', 'III'].includes(n.cls) && n.aadt !== null ? CYCLE_BANDS[bandIndexFor({ ...n, country: adapter }, 'AVG', true)].color : null;
    const c = drawn[0]?.colour.evaluate({ zoom: 12 }, feature);
    const got = c ? '#' + [c.r, c.g, c.b].map(x => Math.round(x * 255).toString(16).padStart(2, '0')).join('') : null;
    checked++;
    if (drawn.length > 1 || got !== wanted) { if (bad++ < 10) console.log(id, n.road, 'extension', got, 'map', wanted, f.properties); }
  }
}
console.log(`${checked} sections checked, ${bad} problems`);
process.exit(bad ? 1 : 0);

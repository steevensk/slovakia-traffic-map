// Compares the rating drawn by the extension with the map's own rating, section by section, and validates the layers.
// Also for workdays and weekends, and with "Highlight busy roads", where calm roads are faint and have no number.
// Usage: node tests/ratings_test.mjs <folder of @maplibre/maplibre-gl-style-spec>
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import vm from 'node:vm';
const root = new URL('../../' + (process.env.MAP ? process.env.MAP + '/' : ''), import.meta.url); // MAP: a test version of the map
const spec = await import(createRequire(import.meta.url).resolve(process.argv[2]));
const { ADAPTERS } = await import(new URL('js/data.js', root)), { bandIndexFor, valuesFor } = await import(new URL('js/model.js', root)), { CYCLE_BANDS } = await import(new URL('js/config.js', root));

let bad = 0, checked = 0;
for (const [day, busy] of [['AVG', false], ['WORK', false], ['WEEKEND', false], ['WEEKEND', true]]) {
let overlays;
const handle = { setOverlays: o => { overlays = JSON.parse(JSON.stringify(o)); }, onVisibilityChange() {}, getVisibility: () => ({}), setControls() {}, setOverlayVisibility() {} };
const stored = { 'traffic-map-for-cyclists:day': JSON.stringify(day), 'traffic-map-for-cyclists:busy': String(busy) };
// The details shown while Shift is held use the same rules in plain JavaScript: hand them out for the comparison.
const script = readFileSync(new URL('../content.js', import.meta.url), 'utf8').replace(/\}\)\(\);\s*$/, 'inside.detailsOf = detailsOf; inside.COUNTRIES = COUNTRIES; })();'), inside = {};
vm.runInNewContext(script, { inside, addEventListener() {}, window: { ridewithgps: { map: { version: 1, registerExtension: () => handle } } }, localStorage: { getItem: key => stored[key] ?? null }, console });

const errors = spec.validateStyleMin({ version: 8, sources: Object.assign({}, ...overlays.map(o => Object.fromEntries(Object.entries(o.sources).map(([k, s]) => [`${o.id}:${k}`, s])))),
  layers: overlays.flatMap(o => o.layers.map(l => ({ ...l, id: `${o.id}:${l.id}`, source: `${o.id}:${l.source}` }))), glyphs: 'https://example.com/{fontstack}/{range}.pbf' });
bad += errors.length;
errors.forEach(e => console.log('INVALID', e.message));
const FILES = { slovakia: 'SK', czech: 'CZ', hungary: 'HU', poland: 'PL', austria_burgenland: 'AT', austria_lower: 'ATN', austria_upper: 'ATO', austria_salzburg: 'ATS', austria_noise: 'ATM', austria_west: 'ATR' };
const seen = new Set(), hex = c => c && '#' + [c.r, c.g, c.b].map(x => Math.round(x * 255).toString(16).padStart(2, '0')).join('');
for (const overlay of overlays.filter(o => o.id.startsWith('traffic-'))) for (const [source, { data: url }] of Object.entries(overlay.sources)) {
  const file = url.split('/').pop(), adapter = Object.entries(FILES).find(([k]) => file.startsWith(k))[1]; seen.add(adapter);
  const layers = overlay.layers.filter(l => l.source === source).map(l => ({ kind: l.id.split('-')[0], show: spec.featureFilter(l.filter, 'filter'),
    opacity: l.type === 'line' && spec.createExpression(l.paint['line-opacity'], 'line-opacity', spec.latest.paint_line['line-opacity']).value,
    colour: l.type === 'line' && spec.createExpression(l.paint['line-color'], 'line-color', spec.latest.paint_line['line-color']).value,
    text: l.type === 'symbol' && spec.createExpression(l.layout['text-field'], 'text-field', spec.latest.layout_symbol['text-field']).value }));
  for (const f of JSON.parse(readFileSync(new URL('data/' + file, root), 'utf8')).features) {
    const n = { ...ADAPTERS[adapter](f.properties), country: adapter.slice(0, 2) }, feature = { type: 2, properties: f.properties }, at = { zoom: 12 };
    const on = kind => layers.filter(l => l.kind === kind && l.show.filter(at, feature));
    const wanted = ['I', 'II', 'III'].includes(n.cls) && n.aadt !== null ? [CYCLE_BANDS[bandIndexFor(n, day, true)].color] : [];
    const right = ['road', 'open'].every(kind => String(on(kind).map(l => hex(l.colour.evaluate(at, feature)))) === String(wanted));
    const faint = busy && wanted.length > 0 && bandIndexFor(n, day, true) < 4, full = kind => on(kind).every(l => (l.opacity.evaluate(at, feature) < .42) === faint);
    const text = on('number').map(l => String(l.text.evaluate(at, feature)).replace(/,/g, ''));
    checked++;
    const data = inside.COUNTRIES.flatMap(c => c.files).find(d => d.file === file), d = inside.detailsOf(data, f.properties, { day }), v = valuesFor(n, day);
    const same = wanted.length ? d && CYCLE_BANDS[d.band].color === wanted[0] && Math.abs(d.total - v.total) < .01 && (v.heavy === null ? !d.heavy : Math.abs(d.heavy - v.heavy) < .01) && d.road && !/undefined|null/.test(d.road) : !d;
    if (!same && bad++ < 10) console.log('DETAILS', day, adapter, n.road, d, v, wanted);
    if (!right || !full('road') || !full('open') || on('halo').length !== (faint ? 0 : wanted.length) || text.length !== (faint ? 0 : wanted.length) || (text.length && Math.abs(text[0] - valuesFor(n, day).total) > .51)) { if (bad++ < 10) console.log(day, adapter, n.road, on('road').map(l => hex(l.colour.evaluate(at, feature))), 'map', wanted, text, f.properties); }
  }
}
if (seen.size !== Object.keys(FILES).length) { bad++; console.log('MISSING FILES', [...seen]); }
}
console.log(`${checked} ratings checked (average, workday, weekend, busy roads highlighted), ${bad} problems`);
process.exit(bad ? 1 : 0);

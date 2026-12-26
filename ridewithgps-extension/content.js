// Traffic Map for Cyclists on Ride with GPS. Uses only the official Browser Extension Map API:
// https://ridewithgps.com/api/v1/doc/browser_extensions/overview
// It runs in the page's own JavaScript world, so everything stays inside this function.
(() => {
  const SITE = 'https://steevensk.github.io/slovakia-traffic-map/';
  const STORE = 'traffic-map-for-cyclists:visible', STRENGTH = 'traffic-map-for-cyclists:strength';
  const FIRST_STRENGTH = 45; // percent
  const NAME = 'Traffic Map for Cyclists';

  // Bands, colours and the heavy-vehicle rule are those of the map (js/config.js); tests/ratings_test.mjs compares every section.
  const BANDS = [
    [500, '#2c7bb6', 'Very quiet'], [1000, '#74add1', 'Quiet'], [2000, '#1a9850', 'Moderate'], [3000, '#a6d96a', 'Noticeable'],
    [5000, '#fee08b', 'Busy'], [10000, '#fdae61', 'Heavy'], [20000, '#e34a33', 'Very heavy'], [Infinity, '#8b0000', 'Extremely heavy']
  ];
  const ROUTE = '#7b2cbf';

  // The data files of the live map. Each has its own field names, so the total, the heavy vehicles and the class (I, II, III) are read
  // by a map expression of its own, which does the same as the map's adapters (js/data.js). Yearly average only.
  const get = name => ['get', name], number = name => ['to-number', get(name), 0];
  const austrian = file => ({ file, total: get('average'), heavy: number('heavyCount'), cls: ['case', ['==', get('network'), 'L'], 'II', 'I'] });
  const COUNTRIES = [
    { id: 'traffic-sk', name: 'Traffic: Slovakia', on: true, credit: 'Traffic: SSC 2022/2023', files: [
      { file: 'slovakia_traffic_2022_2023.geojson', total: get('s'), heavy: number('t'), cls: get('c') }] },
    { id: 'traffic-cz', name: 'Traffic: Czechia', on: true, credit: 'Traffic: ŘSD CSD 2025 / © OpenStreetMap', files: [
      { file: 'czech_traffic_2025.geojson', total: get('average'), heavy: number('heavyCount'), cls: get('network') }] },
    { id: 'traffic-hu', name: 'Traffic: Hungary', on: true, credit: 'Traffic: Magyar Közút 2025 / © OpenStreetMap', files: [
      { file: 'hungary_traffic_2025.geojson', total: ['case', ['>', number('aadt_motor'), 0], get('aadt_motor'), get('aadt_total')],
        // A total of 0 next to buses and trucks is a gap in the table: their columns are summed instead.
        heavy: ['case', ['>', number('aadt_heavy_motor'), 0], number('aadt_heavy_motor'), ['+', ...['bus_single', 'bus_articulated', 'truck_solo', 'truck_trailer', 'truck_artic_special'].map(number)]],
        cls: ['match', get('category'), 'I. rendű főút', 'I', 'II. rendű főút', 'II', ['autópálya', 'autóút'], 'motorway', 'III'] }] },
    { id: 'traffic-pl', name: 'Traffic: southern Poland', on: true, credit: 'Traffic: GDDKiA GPR 2025 / © OpenStreetMap', files: [
      { file: 'poland_traffic_2025.geojson', total: get('average'), heavy: number('heavyCount'), cls: ['case', ['==', get('network'), 'NATIONAL'], 'I', 'II'] }] },
    { id: 'traffic-at', name: 'Traffic: Austria (incomplete)', on: false, credit: 'Traffic: Austrian states and EU noise mapping, CC BY 4.0; lines GIP.at', files: [
      austrian('austria_burgenland_traffic_2023.geojson'), austrian('austria_lower_traffic_2025.geojson'), austrian('austria_upper_traffic.geojson'),
      austrian('austria_salzburg_traffic_2025.geojson'), austrian('austria_noise_roads.geojson')] }
  ];

  // The rating as a map expression: the band of all traffic, plus up to three bands for heavy vehicles.
  function bandOf({ total, heavy }) {
    const base = ['case'];
    BANDS.slice(0, -1).forEach(([max], i) => base.push(['<=', ['var', 'total'], max], i));
    base.push(BANDS.length - 1);
    const penalty = ['+', ['case', ['>=', ['var', 'heavy'], 1000], 2, ['>=', ['var', 'heavy'], 250], 1, 0],
      ['case', ['all', ['>=', ['var', 'heavy'], 250], ['>=', ['*', 100, ['var', 'heavy']], ['*', 30, ['var', 'total']]]], 1, 0]];
    return ['let', 'total', ['to-number', total, 0], 'heavy', heavy, ['min', BANDS.length - 1, ['+', base, penalty]]];
  }

  // Smaller roads appear when zoomed in, as on the map: [class, first zoom, width at that zoom, at zoom 10 and at zoom 12].
  const CLASSES = [['III', 7, 1, 3.5, 5], ['II', 5, 1.2, 4.2, 6], ['I', 0, 1.6, 5, 7]];
  // From here on a road is drawn as two coloured edges, so the road itself and the rider's route stay visible between them.
  const OPEN = 12;
  const byZoom = (...stops) => ['interpolate', ['linear'], ['zoom'], ...stops];

  // strength: 0 to 1, chosen with the slider. The narrow edges get a little more, because thin lines look paler.
  function trafficOverlay(country, strength, visible) {
    const sources = {}, below = [], above = [], numbers = [];
    country.files.forEach((data, i) => {
      const source = `roads${i}`;
      sources[source] = { type: 'geojson', data: `${SITE}data/${data.file}`, attribution: country.credit };
      const colour = ['match', bandOf(data), ...BANDS.slice(0, -1).flatMap(([, c], b) => [b, c]), BANDS.at(-1)[1]];
      const counted = ['==', ['typeof', data.total], 'number'];
      for (const [cls, from, first, near, close] of CLASSES) {
        const road = { type: 'line', source, filter: ['all', counted, ['==', data.cls, cls]], layout: { 'line-join': 'round' } }, start = Math.max(5, from);
        below.push({ ...road, id: `halo-${cls}-${i}`, minzoom: from, maxzoom: OPEN,
          paint: { 'line-color': '#ffffff', 'line-opacity': .7 * strength, 'line-width': byZoom(start, first + 1.5, 10, near + 2, OPEN, close + 2) } });
        above.push({ ...road, id: `road-${cls}-${i}`, minzoom: from, maxzoom: OPEN,
          paint: { 'line-color': colour, 'line-opacity': strength, 'line-width': byZoom(start, first, 10, near, OPEN, close) } });
        above.push({ ...road, id: `open-${cls}-${i}`, minzoom: OPEN,
          paint: { 'line-color': colour, 'line-opacity': Math.sqrt(strength), 'line-width': byZoom(OPEN, 3.5, 15, 5), 'line-gap-width': byZoom(OPEN, 8, 15, 14, 18, 26) } });
      }
      numbers.push({
        id: `number-${i}`, type: 'symbol', source, minzoom: 11, filter: ['all', counted, ['in', data.cls, ['literal', ['I', 'II', 'III']]]],
        // Beside the road once its middle is open.
        layout: { 'symbol-placement': 'line', 'symbol-spacing': 320, 'text-field': ['number-format', data.total, { locale: 'en-US', 'max-fraction-digits': 0 }], 'text-size': 13,
          'text-offset': ['step', ['zoom'], ['literal', [0, 0]], OPEN, ['literal', [0, 1.4]], 15, ['literal', [0, 1.8]]] },
        paint: { 'text-color': '#1b2631', 'text-halo-color': '#ffffff', 'text-halo-width': 2 }
      });
    });
    return {
      id: country.id, name: country.name, description: 'Vehicles per day, rated for cyclists', placement: 'below-routes', ...(visible === undefined ? {} : { visible }),
      sources, layers: [...below, ...above, ...numbers]
    };
  }

  // A pale band, wider than any road, over it a thin line, dashed where a section is unpaved (g: 1 in the data).
  function routesOverlay(visible) {
    const layout = { 'line-cap': 'round', 'line-join': 'round' };
    const width = byZoom(6, 1.2, 9, 2.4, 14, 3.5);
    return {
      id: 'cycling-routes', name: 'Hand-picked cycling routes', description: 'Violet; dashed where unpaved', placement: 'below-routes', ...(visible === undefined ? {} : { visible }),
      sources: { routes: { type: 'geojson', data: `${SITE}data/cycling_routes.geojson`, attribution: 'Cycling routes: © OpenStreetMap contributors (ODbL), GIP.at (CC BY 4.0)' } },
      layers: [
        { id: 'band', type: 'line', source: 'routes', layout, paint: { 'line-color': ROUTE, 'line-opacity': .4, 'line-width': byZoom(6, 3.5, 8, 7, 10, 13, 12, 18, 15, 26) } },
        { id: 'paved', type: 'line', source: 'routes', filter: ['!', ['has', 'g']], layout, paint: { 'line-color': ROUTE, 'line-width': width } },
        { id: 'unpaved', type: 'line', source: 'routes', filter: ['has', 'g'], paint: { 'line-color': ROUTE, 'line-width': width, 'line-dasharray': [3, 2.5] } }
      ]
    };
  }

  const read = key => { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } };
  const save = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage is off: the settings last until the page closes */ } };

  // The legend, opened by the toolbar button. A shadow root keeps the styles of the page and ours apart.
  function legend(map, strength, onStrength) {
    let host = null, button = null;
    const close = () => { host?.remove(); host = null; removeEventListener('keydown', onKey, true); removeEventListener('pointerdown', onOutside, true); };
    const onKey = e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
    // A press on our own button is left to its click, which closes the window; closed here, the click would open it again.
    const onButton = e => button && e.clientX >= button.left && e.clientX <= button.right && e.clientY >= button.top && e.clientY <= button.bottom;
    const onOutside = e => { if (!e.composedPath().includes(host) && !onButton(e)) close(); };
    const el = (tag, text, style) => { const n = document.createElement(tag); if (text) n.textContent = text; if (style) n.style.cssText = style; return n; };
    const range = i => i === 0 ? 'up to 500' : i === BANDS.length - 1 ? 'over 20,000' : `up to ${BANDS[i][0].toLocaleString('en-US')}`;

    function open(anchor) {
      button = anchor;
      host = el('div', '', `position:fixed;z-index:2147483000;top:${Math.min(anchor.bottom + 8, innerHeight - 120)}px;right:${Math.max(8, innerWidth - anchor.right)}px`);
      const root = host.attachShadow({ mode: 'open' }), box = el('div');
      const css = el('style', `div.box{font:13px/1.45 system-ui,sans-serif;color:#1b2631;background:#fff;border-radius:8px;box-shadow:0 2px 14px #0005;padding:12px 14px;width:270px;max-height:70vh;overflow:auto}
        h2{font-size:15px;margin:0 0 6px}ul{list-style:none;margin:0 0 8px;padding:0}li{display:flex;align-items:center;gap:8px}i{flex:none;width:26px;height:6px;border-radius:3px}p{margin:6px 0}a{color:#1f5fa8}label{display:block;font-weight:600;margin:4px 0 8px}input{display:block;width:100%;margin:4px 0 0;accent-color:#1f5fa8}.hint{background:#fff3cd;padding:6px 8px;border-radius:5px}`);
      box.className = 'box'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', NAME); box.tabIndex = -1;
      box.append(el('h2', NAME));
      if (map.getMapInfo()?.engine === 'google') { const p = el('p', 'Layers of extensions do not work on Google maps. Choose another map type, such as RWGPS Cycle.'); p.className = 'hint'; box.append(p); }
      const label = el('label'), shown = el('span', `Line strength: ${strength}%`), slider = el('input');
      Object.assign(slider, { type: 'range', min: 30, max: 100, step: 5, value: strength });
      slider.addEventListener('input', () => { strength = Number(slider.value); shown.textContent = `Line strength: ${strength}%`; onStrength(strength); });
      label.append(shown, slider); box.append(label);
      box.append(el('p', 'Vehicles per day, yearly average. Many trucks and buses move a road up to three colours higher.'));
      const list = el('ul');
      BANDS.forEach(([, colour, name], i) => { const li = el('li'); li.append(el('i', '', `background:${colour}`), el('span', `${name}, ${range(i)}`)); list.append(li); });
      for (const [style, name] of [[`background:${ROUTE};height:3px`, 'Cycling route, paved'], [`background:repeating-linear-gradient(90deg,${ROUTE} 0 7px,transparent 7px 12px);height:3px`, 'Cycling route, unpaved section']]) {
        const li = el('li'); li.append(el('i', '', style), el('span', name)); list.append(li);
      }
      box.append(list, el('p', 'Switch the layers on and off in the Layers menu. Roads without a count are not shown.'));
      const view = map.getViewport(), link = el('a', 'Open the full map here');
      // Leaflet counts zoom levels one higher than this map.
      link.href = SITE + (view ? `#map=${Math.round(view.zoom + 1)}/${view.center.lat.toFixed(4)}/${view.center.lng.toFixed(4)}` : '');
      link.target = '_blank'; link.rel = 'noopener';
      const osm = el('a', '© OpenStreetMap contributors'); osm.href = 'https://www.openstreetmap.org/copyright'; osm.target = '_blank'; osm.rel = 'noopener';
      const p = el('p'); p.append(link); box.append(p);
      const src = el('p', 'Sources: SSC, ŘSD, Magyar Közút, GDDKiA, Land Burgenland, Niederösterreich, Oberösterreich and Salzburg, Umweltbundesamt / BMIMI, GIP.at (CC BY 4.0), '); src.append(osm, ' (ODbL). Not made or endorsed by Ride with GPS.'); box.append(src);
      root.append(css, box); document.body.append(host); box.focus({ preventScroll: true });
      addEventListener('keydown', onKey, true); addEventListener('pointerdown', onOutside, true);
    }
    return anchor => host ? close() : open(anchor);
  }

  function start(map) {
    if (map.version !== 1) { console.warn(`${NAME}: Ride with GPS changed its extension interface (version ${map.version}); switched off until it is updated.`); return; }
    const ext = map.registerExtension({ id: 'traffic-map-for-cyclists', name: NAME });
    const saved = read(STORE) || {};
    let strength = read(STRENGTH), timer;
    if (!(strength >= 30 && strength <= 100)) strength = FIRST_STRENGTH;
    // Routes first, so they lie under the roads: on a shared road the traffic colour stays visible inside the violet band.
    // Drawn again without "visible", an overlay keeps the rider's own switch.
    const draw = first => ext.setOverlays([routesOverlay(first ? saved['cycling-routes'] ?? true : undefined),
      ...COUNTRIES.map(c => trafficOverlay(c, strength / 100, first ? saved[c.id] ?? c.on : undefined))]);
    draw(true);
    ext.onVisibilityChange(() => save(STORE, ext.getVisibility()));
    const toggle = legend(map, strength, value => { strength = value; clearTimeout(timer); timer = setTimeout(() => { save(STRENGTH, strength); draw(false); }, 200); });
    ext.setControls([{ id: 'legend', label: 'Traffic settings', title: `${NAME}: line strength, legend and sources`, onClick: ({ anchorRect }) => toggle(anchorRect) }]);
  }

  if (window.ridewithgps?.map) start(window.ridewithgps.map);
  else addEventListener('ridewithgps:ready', () => { if (window.ridewithgps?.map) start(window.ridewithgps.map); }, { once: true });
})();

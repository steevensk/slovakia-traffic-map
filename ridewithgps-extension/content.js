// Traffic Map for Cyclists on Ride with GPS (trial). Uses only the official Browser Extension Map API:
// https://ridewithgps.com/api/v1/doc/browser_extensions/overview
// It runs in the page's own JavaScript world, so everything stays inside this function.
(() => {
  const SITE = 'https://steevensk.github.io/slovakia-traffic-map/';
  const STORE = 'traffic-map-for-cyclists:visible';
  const NAME = 'Traffic Map for Cyclists';

  // Bands, colours and the heavy-vehicle rule are those of the map (js/config.js); tests/ratings_test.mjs compares every section.
  const BANDS = [
    [500, '#2c7bb6', 'Very quiet'], [1000, '#74add1', 'Quiet'], [2000, '#1a9850', 'Moderate'], [3000, '#a6d96a', 'Noticeable'],
    [5000, '#fee08b', 'Busy'], [10000, '#fdae61', 'Heavy'], [20000, '#e34a33', 'Very heavy'], [Infinity, '#8b0000', 'Extremely heavy']
  ];
  const ROUTE = '#7b2cbf';

  // The data files of the live map, with their own field names. The trial shows the yearly average only.
  const COUNTRIES = [
    { id: 'traffic-sk', name: 'Traffic: Slovakia', file: 'slovakia_traffic_2022_2023.geojson', total: 's', heavy: 't', cls: 'c', on: true, credit: 'Traffic: SSC 2022/2023' },
    { id: 'traffic-cz', name: 'Traffic: Czechia (speed test)', file: 'czech_traffic_2025.geojson', total: 'average', heavy: 'heavyCount', cls: 'network', on: false, credit: 'Traffic: ŘSD CSD 2025; lines © OpenStreetMap contributors' }
  ];

  // The rating as a map expression: the band of all traffic, plus up to three bands for heavy vehicles.
  function bandOf({ total, heavy }) {
    const base = ['case'];
    BANDS.slice(0, -1).forEach(([max], i) => base.push(['<=', ['var', 'total'], max], i));
    base.push(BANDS.length - 1);
    const penalty = ['+', ['case', ['>=', ['var', 'heavy'], 1000], 2, ['>=', ['var', 'heavy'], 250], 1, 0],
      ['case', ['all', ['>=', ['var', 'heavy'], 250], ['>=', ['*', 100, ['var', 'heavy']], ['*', 30, ['var', 'total']]]], 1, 0]];
    return ['let', 'total', ['get', total], 'heavy', ['to-number', ['get', heavy], 0], ['min', BANDS.length - 1, ['+', base, penalty]]];
  }

  // Smaller roads appear when zoomed in, as on the map: [class, first zoom, width from there to zoom 10 and 14].
  const CLASSES = [['I', 0, 1.8, 7, 11], ['II', 5, 1.2, 6, 10], ['III', 7, 1, 5, 9]];
  const widen = (from, first, near, close, extra) => ['interpolate', ['linear'], ['zoom'], Math.max(5, from), first + extra, 10, near + extra, 14, close + extra];

  function trafficOverlay(country, visible) {
    const colour = ['match', bandOf(country), ...BANDS.slice(0, -1).flatMap(([, c], i) => [i, c]), BANDS.at(-1)[1]];
    const counted = ['==', ['typeof', ['get', country.total]], 'number'];
    const layers = [];
    // White edges of all classes first, so no edge cuts through another road.
    for (const [part, extra, paint] of [['edge', 2, { 'line-color': '#ffffff', 'line-opacity': .8 }], ['road', 0, { 'line-color': colour, 'line-opacity': .9 }]]) {
      for (const [cls, from, first, near, close] of [...CLASSES].reverse()) {
        layers.push({
          id: `${part}-${cls}`, type: 'line', source: 'roads', minzoom: from, filter: ['all', counted, ['==', ['get', country.cls], cls]],
          layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { ...paint, 'line-width': widen(from, first, near, close, extra) }
        });
      }
    }
    layers.push({
      id: 'number', type: 'symbol', source: 'roads', minzoom: 11, filter: ['all', counted, ['in', ['get', country.cls], ['literal', ['I', 'II', 'III']]]],
      layout: { 'symbol-placement': 'line', 'symbol-spacing': 320, 'text-field': ['number-format', ['get', country.total], { locale: 'en-US' }], 'text-size': 13 },
      paint: { 'text-color': '#1b2631', 'text-halo-color': '#ffffff', 'text-halo-width': 2 }
    });
    return {
      id: country.id, name: country.name, description: 'Vehicles per day, rated for cyclists', placement: 'below-routes', visible,
      sources: { roads: { type: 'geojson', data: `${SITE}data/${country.file}`, attribution: country.credit } }, layers
    };
  }

  // A pale band, wider than any road, over it a thin line, dashed where a section is unpaved (g: 1 in the data).
  function routesOverlay(visible) {
    const layout = { 'line-cap': 'round', 'line-join': 'round' };
    const width = ['interpolate', ['linear'], ['zoom'], 6, 1.8, 10, 2.6, 14, 3.5];
    return {
      id: 'cycling-routes', name: 'Hand-picked cycling routes', description: 'Violet; dashed where unpaved', placement: 'below-routes', visible,
      sources: { routes: { type: 'geojson', data: `${SITE}data/cycling_routes.geojson`, attribution: 'Cycling routes: © OpenStreetMap contributors (ODbL), GIP.at (CC BY 4.0)' } },
      layers: [
        { id: 'band', type: 'line', source: 'routes', layout, paint: { 'line-color': ROUTE, 'line-opacity': .4, 'line-width': ['interpolate', ['linear'], ['zoom'], 6, 5, 10, 14, 14, 20] } },
        { id: 'paved', type: 'line', source: 'routes', filter: ['!', ['has', 'g']], layout, paint: { 'line-color': ROUTE, 'line-width': width } },
        { id: 'unpaved', type: 'line', source: 'routes', filter: ['has', 'g'], paint: { 'line-color': ROUTE, 'line-width': width, 'line-dasharray': [3, 2.5] } }
      ]
    };
  }

  const readVisible = () => { try { return JSON.parse(localStorage.getItem(STORE)) || {}; } catch { return {}; } };
  const saveVisible = v => { try { localStorage.setItem(STORE, JSON.stringify(v)); } catch { /* storage is off: the switches start as new */ } };

  // The legend, opened by the toolbar button. A shadow root keeps the styles of the page and ours apart.
  function legend(map) {
    let host = null;
    const close = () => { host?.remove(); host = null; removeEventListener('keydown', onKey, true); removeEventListener('pointerdown', onOutside, true); };
    const onKey = e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
    const onOutside = e => { if (!e.composedPath().includes(host)) close(); };
    const el = (tag, text, style) => { const n = document.createElement(tag); if (text) n.textContent = text; if (style) n.style.cssText = style; return n; };
    const range = i => i === 0 ? 'up to 500' : i === BANDS.length - 1 ? 'over 20,000' : `up to ${BANDS[i][0].toLocaleString('en-US')}`;

    function open(anchor) {
      host = el('div', '', `position:fixed;z-index:2147483000;top:${Math.min(anchor.bottom + 8, innerHeight - 120)}px;right:${Math.max(8, innerWidth - anchor.right)}px`);
      const root = host.attachShadow({ mode: 'open' }), box = el('div');
      const css = el('style', `div.box{font:13px/1.45 system-ui,sans-serif;color:#1b2631;background:#fff;border-radius:8px;box-shadow:0 2px 14px #0005;padding:12px 14px;width:270px;max-height:70vh;overflow:auto}
        h2{font-size:15px;margin:0 0 6px}ul{list-style:none;margin:0 0 8px;padding:0}li{display:flex;align-items:center;gap:8px}i{flex:none;width:26px;height:6px;border-radius:3px}p{margin:6px 0}a{color:#1f5fa8}.hint{background:#fff3cd;padding:6px 8px;border-radius:5px}`);
      box.className = 'box'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', NAME); box.tabIndex = -1;
      box.append(el('h2', NAME));
      if (map.getMapInfo()?.engine === 'google') { const p = el('p', 'Layers of extensions do not work on Google maps. Choose another map type, such as RWGPS Cycle.'); p.className = 'hint'; box.append(p); }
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
      const src = el('p', 'Sources: SSC (Slovakia), ŘSD (Czechia), GIP.at (CC BY 4.0), '); src.append(osm, ' (ODbL). Not made or endorsed by Ride with GPS.'); box.append(src);
      root.append(css, box); document.body.append(host); box.focus({ preventScroll: true });
      addEventListener('keydown', onKey, true); addEventListener('pointerdown', onOutside, true);
    }
    return anchor => host ? close() : open(anchor);
  }

  function start(map) {
    if (map.version !== 1) { console.warn(`${NAME}: Ride with GPS changed its extension interface (version ${map.version}); switched off until it is updated.`); return; }
    const ext = map.registerExtension({ id: 'traffic-map-for-cyclists', name: NAME });
    const saved = readVisible();
    // Routes first, so they lie under the roads: on a shared road the traffic colour stays visible inside the violet band.
    ext.setOverlays([routesOverlay(saved['cycling-routes'] ?? true), ...COUNTRIES.map(c => trafficOverlay(c, saved[c.id] ?? c.on))]);
    ext.onVisibilityChange(() => saveVisible(ext.getVisibility()));
    const toggle = legend(map);
    ext.setControls([{ id: 'legend', label: 'Traffic', title: `${NAME}: legend and sources`, onClick: ({ anchorRect }) => toggle(anchorRect) }]);
  }

  if (window.ridewithgps?.map) start(window.ridewithgps.map);
  else addEventListener('ridewithgps:ready', () => { if (window.ridewithgps?.map) start(window.ridewithgps.map); }, { once: true });
})();

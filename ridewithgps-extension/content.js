// Traffic Map for Cyclists on Ride with GPS. Uses only the official Browser Extension Map API:
// https://ridewithgps.com/api/v1/doc/browser_extensions/overview
// It runs in the page's own JavaScript world, so everything stays inside this function.
(() => {
  const SITE = 'https://steevensk.github.io/slovakia-traffic-map/';
  const STORE = 'traffic-map-for-cyclists:visible', STRENGTH = 'traffic-map-for-cyclists:strength';
  const DAY = 'traffic-map-for-cyclists:day', BUSY = 'traffic-map-for-cyclists:busy', OFF = 'traffic-map-for-cyclists:off';
  const FIRST_STRENGTH = 45; // percent
  const NAME = 'Traffic Map for Cyclists';

  // Bands, colours and the heavy-vehicle rule are those of the map (js/config.js); tests/ratings_test.mjs compares every section.
  const BANDS = [
    [500, '#2c7bb6', 'Very quiet'], [1000, '#74add1', 'Quiet'], [2000, '#1a9850', 'Moderate'], [3000, '#a6d96a', 'Noticeable'],
    [5000, '#fee08b', 'Busy'], [10000, '#fdae61', 'Heavy'], [20000, '#e34a33', 'Very heavy'], [Infinity, '#8b0000', 'Extremely heavy']
  ];
  const ROUTE = '#7b2cbf';
  const DAYS = { AVG: 'Average', WORK: 'Workday', WEEKEND: 'Weekend' };
  const FIRST_BUSY = 4; // "Busy roads only" shows the bands from Busy up

  // The data files of the live map. Each has its own field names, so the total, the heavy vehicles and the class (I, II, III) are read
  // by a map expression of its own, which does the same as the map's adapters (js/data.js).
  const get = name => ['get', name], number = name => ['to-number', get(name), 0];
  // Workday and weekend (day.WORK, day.WEEKEND) give total and heavy as js/model.js does; a day without values of its own keeps the yearly average.
  const has = name => ['==', ['typeof', get(name)], 'number'], times = (a, b) => ['*', a, b], mean = (a, b) => ['/', ['+', a, b], 2];
  const own = (total, heavy) => yearly => ({ total: ['case', has(total), get(total), yearly.total], heavy: ['case', has(total), number(heavy), yearly.heavy] });
  // Slovakia: factors for heavy and other vehicles, for class I and for the rest (averages of SK_PASS and SK_TRUCK in js/config.js).
  const slovak = (otherI, other, heavyI, heavy) => yearly => {
    const byClass = (a, b) => ['case', ['==', get('c'), 'I'], a, b], trucks = times(yearly.heavy, byClass(heavyI, heavy));
    return { total: ['+', times(['max', 0, ['-', ['to-number', yearly.total, 0], yearly.heavy]], byClass(otherI, other)), trucks], heavy: trucks };
  };
  // Hungary: factors for all vehicles by the section's traffic profile (HU_TOTAL), for heavy ones the same everywhere (HU_HEAVY).
  const hungarian = (factors, heavy) => yearly => {
    const profile = ['downcase', ['slice', ['to-string', ['coalesce', get('profile'), 'c']], 0, 1]];
    const total = times(['to-number', yearly.total, 0], ['match', profile, ...Object.entries(factors).flat(), factors.c]);
    return { total, heavy: ['min', total, times(yearly.heavy, heavy)] };
  };
  const both = (a, b) => yearly => { const x = a(yearly), y = b(yearly); return { total: mean(x.total, y.total), heavy: mean(x.heavy, y.heavy) }; };
  const HU_WEEKEND = both(hungarian({ a: .930, b: .985, c: .999, d: .955, e: 1.099, f: 1.218 }, .488), hungarian({ a: .695, b: .775, c: .816, d: .835, e: 1.016, f: 1.002 }, .252));
  const satSun = yearly => {
    const counted = ['all', has('sat'), has('sunhol')];
    return { total: ['case', counted, mean(number('sat'), number('sunhol')), yearly.total], heavy: ['case', counted, mean(number('sat_heavy'), number('sunhol_heavy')), yearly.heavy] };
  };
  const austrian = (file, day = {}) => ({ file, total: get('average'), heavy: number('heavyCount'), cls: ['case', ['==', get('network'), 'L'], 'II', 'I'], day });
  const COUNTRIES = [
    { id: 'traffic-sk', name: 'Traffic: Slovakia', on: true, credit: 'Traffic: SSC 2022/2023', files: [
      { file: 'slovakia_traffic_2022_2023.geojson', total: get('s'), heavy: number('t'), cls: get('c'),
        day: { WORK: slovak(1.032, 1.01, 1.216, 1.212667), WEEKEND: slovak(.895, .973333, .465, .468333) } }] },
    { id: 'traffic-cz', name: 'Traffic: Czechia', on: true, credit: 'Traffic: ŘSD CSD 2025 / © OpenStreetMap', files: [
      { file: 'czech_traffic_2025.geojson', total: get('average'), heavy: number('heavyCount'), cls: get('network'),
        day: { WORK: own('workday', 'workday_heavy'), WEEKEND: own('weekend', 'weekend_heavy') } }] },
    { id: 'traffic-hu', name: 'Traffic: Hungary', on: true, credit: 'Traffic: Magyar Közút 2025 / © OpenStreetMap', files: [
      { file: 'hungary_traffic_2025.geojson', total: ['case', ['>', number('aadt_motor'), 0], get('aadt_motor'), get('aadt_total')],
        // A total of 0 next to buses and trucks is a gap in the table: their columns are summed instead.
        heavy: ['case', ['>', number('aadt_heavy_motor'), 0], number('aadt_heavy_motor'), ['+', ...['bus_single', 'bus_articulated', 'truck_solo', 'truck_trailer', 'truck_artic_special'].map(number)]],
        cls: ['match', get('category'), 'I. rendű főút', 'I', 'II. rendű főút', 'II', ['autópálya', 'autóút'], 'motorway', 'III'],
        day: { WORK: hungarian({ a: 1.075, b: 1.048, c: 1.037, d: 1.042, e: .977, f: .956 }, 1.252), WEEKEND: HU_WEEKEND } }] },
    { id: 'traffic-pl', name: 'Traffic: southern Poland', on: true, credit: 'Traffic: GDDKiA GPR 2025 / © OpenStreetMap', files: [
      { file: 'poland_traffic_2025.geojson', total: get('average'), heavy: number('heavyCount'), cls: ['case', ['==', get('network'), 'NATIONAL'], 'I', 'II'],
        day: { WORK: own('workday_total', 'workday_heavy') } }] },
    { id: 'traffic-at', name: 'Traffic: Austria (incomplete)', on: false, credit: 'Traffic: Austrian states and EU noise mapping, CC BY 4.0; lines GIP.at', files: [
      austrian('austria_burgenland_traffic_2023.geojson'), austrian('austria_lower_traffic_2025.geojson', { WORK: own('workday', 'workday_heavy'), WEEKEND: satSun }),
      austrian('austria_upper_traffic.geojson', { WORK: own('workday', 'workday_heavy') }),
      austrian('austria_salzburg_traffic_2025.geojson', { WORK: own('workday', 'workday_heavy'), WEEKEND: own('weekend', 'weekend_heavy') }), austrian('austria_noise_roads.geojson')] }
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

  // look: what the rider chose in the window: { strength: 30 to 100, day, busy }. The narrow edges get a little more, because thin lines look paler.
  function trafficOverlay(country, look, visible) {
    const strength = look.strength / 100, sources = {}, below = [], above = [], numbers = [];
    country.files.forEach((data, i) => {
      const source = `roads${i}`;
      sources[source] = { type: 'geojson', data: `${SITE}data/${data.file}`, attribution: country.credit };
      const values = data.day?.[look.day]?.(data) ?? data, band = bandOf(values);
      const colour = ['match', band, ...BANDS.slice(0, -1).flatMap(([, c], b) => [b, c]), BANDS.at(-1)[1]];
      const counted = ['all', ['==', ['typeof', data.total], 'number'], ...(look.busy ? [['>=', band, FIRST_BUSY]] : [])];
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
        layout: { 'symbol-placement': 'line', 'symbol-spacing': 320, 'text-field': ['number-format', values.total, { locale: 'en-US', 'max-fraction-digits': 0 }], 'text-size': 13,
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
  function legend(map, look, onChange) {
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
        h2{font-size:15px;margin:0 0 6px}ul{list-style:none;margin:0 0 8px;padding:0}li{display:flex;align-items:center;gap:8px}i{flex:none;width:26px;height:6px;border-radius:3px}p{margin:6px 0}a{color:#1f5fa8}label{display:block;font-weight:600;margin:4px 0 8px}input{accent-color:#1f5fa8}input[type=range]{display:block;width:100%;margin:4px 0 0}fieldset{display:flex;flex-wrap:wrap;gap:2px 12px;border:0;margin:0 0 6px;padding:0}legend{font-weight:600;padding:0;margin-bottom:2px}fieldset label,label.check{display:flex;align-items:center;gap:5px;font-weight:400;margin:0;cursor:pointer}label.check{margin-bottom:8px}fieldset input,.check input{margin:0}.hint{background:#fff3cd;padding:6px 8px;border-radius:5px}`);
      box.className = 'box'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', NAME); box.tabIndex = -1;
      box.append(el('h2', NAME));
      if (map.getMapInfo()?.engine === 'google') { const p = el('p', 'Layers of extensions do not work on Google maps. Choose another map type, such as RWGPS Cycle.'); p.className = 'hint'; box.append(p); }
      const label = el('label'), shown = el('span', `Line strength: ${look.strength}%`), slider = el('input');
      Object.assign(slider, { type: 'range', min: 30, max: 100, step: 5, value: look.strength });
      slider.addEventListener('input', () => { look.strength = Number(slider.value); shown.textContent = `Line strength: ${look.strength}%`; onChange(); });
      label.append(shown, slider);
      const days = el('fieldset'); days.append(el('legend', 'Traffic on'));
      for (const [day, name] of Object.entries(DAYS)) {
        const choice = el('label'), radio = el('input'); Object.assign(radio, { type: 'radio', name: 'day', value: day, checked: look.day === day });
        radio.addEventListener('change', () => { look.day = day; onChange(); });
        choice.append(radio, el('span', name)); days.append(choice);
      }
      const only = el('label'), busy = el('input'); only.className = 'check';
      Object.assign(busy, { type: 'checkbox', checked: look.busy }); busy.addEventListener('change', () => { look.busy = busy.checked; onChange(); });
      only.append(busy, el('span', 'Busy roads only (hides blue and green)'));
      box.append(days, only, label);
      box.append(el('p', 'Workday and weekend are estimates in Slovakia, Czechia and Hungary, and counts in parts of Austria and, for workdays, Poland. Roads without them stay on the average.'));
      box.append(el('p', 'Vehicles per day. Many trucks and buses move a road up to three colours higher.'));
      const list = el('ul');
      BANDS.forEach(([, colour, name], i) => { const li = el('li'); li.append(el('i', '', `background:${colour}`), el('span', `${name}, ${range(i)}`)); list.append(li); });
      for (const [style, name] of [[`background:${ROUTE};height:3px`, 'Cycling route, paved'], [`background:repeating-linear-gradient(90deg,${ROUTE} 0 7px,transparent 7px 12px);height:3px`, 'Cycling route, unpaved section']]) {
        const li = el('li'); li.append(el('i', '', style), el('span', name)); list.append(li);
      }
      box.append(list, el('p', 'Switch the layers on and off in the Layers menu. Roads without a count are not shown.'));
      const link = el('a', 'Open the full map here');
      const aim = () => { // Leaflet counts zoom levels one higher than this map.
        const view = map.getViewport();
        link.href = SITE + (view ? `#map=${Math.round(view.zoom + 1)}/${view.center.lat.toFixed(4)}/${view.center.lng.toFixed(4)}${look.day === 'AVG' ? '' : `&day=${look.day}`}` : '');
      };
      aim(); box.addEventListener('change', aim);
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
    const ids = ['cycling-routes', ...COUNTRIES.map(c => c.id)], first = { 'cycling-routes': true, ...Object.fromEntries(COUNTRIES.map(c => [c.id, c.on])) };
    const strength = read(STRENGTH), day = read(DAY);
    const look = { strength: strength >= 30 && strength <= 100 ? strength : FIRST_STRENGTH, day: DAYS[day] ? day : 'AVG', busy: read(BUSY) === true };
    // chosen: the rider's own switches, kept while the button "Traffic" hides everything.
    let chosen = { ...first, ...read(STORE) }, off = read(OFF) === true, timer;
    // Routes first, so they lie under the roads: on a shared road the traffic colour stays visible inside the violet band.
    // Drawn again without "visible", an overlay keeps its switch.
    const draw = start => {
      const shown = id => start ? !off && chosen[id] : undefined;
      ext.setOverlays([routesOverlay(shown('cycling-routes')), ...COUNTRIES.map(c => trafficOverlay(c, look, shown(c.id)))]);
    };
    const toggle = legend(map, look, () => {
      clearTimeout(timer);
      timer = setTimeout(() => { save(STRENGTH, look.strength); save(DAY, look.day); save(BUSY, look.busy); draw(false); }, 200);
    });
    const controls = () => ext.setControls([
      { id: 'all', label: off ? 'Traffic is off' : 'Traffic is on', title: `${NAME}: ${off ? 'show the layers again' : 'hide all layers'}`, active: !off, onClick: () => switchAll(!off) },
      { id: 'legend', label: 'Traffic settings', title: `${NAME}: day, busy roads, line strength, legend and sources`, onClick: ({ anchorRect }) => toggle(anchorRect) }
    ]);
    function switchAll(hide) {
      off = hide; save(OFF, off);
      if (!off && !ids.some(id => chosen[id])) { chosen = { ...first }; save(STORE, chosen); } // nothing was chosen: start afresh
      ids.forEach(id => ext.setOverlayVisibility(id, !off && !!chosen[id]));
      controls();
    }
    draw(true);
    controls();
    // Only the rider's own clicks in the Layers menu arrive here. Switching on a layer there also ends "off".
    ext.onVisibilityChange(() => { chosen = ext.getVisibility(); save(STORE, chosen); if (off) { off = false; save(OFF, off); controls(); } });
  }

  if (window.ridewithgps?.map) start(window.ridewithgps.map);
  else addEventListener('ridewithgps:ready', () => { if (window.ridewithgps?.map) start(window.ridewithgps.map); }, { once: true });
})();

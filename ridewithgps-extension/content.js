// Traffic Map for Cyclists on Ride with GPS. Uses the official Browser Extension Map API (only the route summary reads a saved route besides it):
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
  // Roads without a count that probably carry less than 3,000 vehicles a day (pipeline/quiet_roads in the map's
  // repository). An estimate, so it never looks like a count: a thin dashed grey line, no number, and never added to the counted kilometres.
  const GUESS = { id: 'probably-not-busy', name: 'Probably not busy', colour: '#4d4943', from: 11, files: [ // each with the countries it covers
    { file: 'estimated_quiet_roads.geojson', areas: ['traffic-sk', 'traffic-cz'] }, { file: 'estimated_quiet_roads_austria.geojson', areas: ['traffic-at'] }, { file: 'estimated_quiet_roads_poland.geojson', areas: ['traffic-pl'] }] };
  // Polish county roads mostly have no number in the data.
  const guessName = p => p.c === 'AT' ? p.r : p.c === 'PL' ? p.r || 'County road' : `III/${p.r}`;
  const dashes = `repeating-linear-gradient(90deg,${GUESS.colour} 0 5px,transparent 5px 9px)`;
  const DAYS = { AVG: 'Average', WORK: 'Workday', WEEKEND: 'Weekend' };
  const FIRST_BUSY = 4; // "Highlight busy roads": the bands from Busy up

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
  const austrian = (file, day = {}) => ({ file, total: get('average'), heavy: number('heavyCount'), cls: ['case', ['==', get('network'), 'L'], 'II', 'I'], day, road: p => p.roadDisplay });
  const COUNTRIES = [
    { id: 'traffic-sk', name: 'Traffic: Slovakia', on: true, credit: 'Traffic: SSC 2022/2023', files: [
      { file: 'slovakia_traffic_2022_2023.geojson', total: get('s'), heavy: number('t'), cls: get('c'), road: p => `${p.c}/${String(p.r).replace(/^0+(?=\d)/, '')}`, estimated: true,
        day: { WORK: slovak(1.032, 1.01, 1.216, 1.21266667), WEEKEND: slovak(.895, .97333333, .465, .46833333) } }] },
    { id: 'traffic-cz', name: 'Traffic: Czechia', on: true, credit: 'Traffic: ŘSD CSD 2025 / © OpenStreetMap', files: [
      { file: 'czech_traffic_2025.geojson', total: get('average'), heavy: number('heavyCount'), cls: get('network'), road: p => p.roadNow ? `${p.roadNow} (was ${p.roadDisplay})` : p.roadDisplay, estimated: true,
        day: { WORK: own('workday', 'workday_heavy'), WEEKEND: own('weekend', 'weekend_heavy') } }] },
    { id: 'traffic-hu', name: 'Traffic: Hungary', on: true, credit: 'Traffic: Magyar Közút 2025 / © OpenStreetMap', files: [
      { file: 'hungary_traffic_2025.geojson', total: ['case', ['>', number('aadt_motor'), 0], get('aadt_motor'), get('aadt_total')],
        // A total of 0 next to buses and trucks is a gap in the table: their columns are summed instead.
        heavy: ['case', ['>', number('aadt_heavy_motor'), 0], number('aadt_heavy_motor'), ['+', ...['bus_single', 'bus_articulated', 'truck_solo', 'truck_trailer', 'truck_artic_special'].map(number)]],
        cls: ['match', get('category'), 'I. rendű főút', 'I', 'II. rendű főút', 'II', ['autópálya', 'autóút'], 'motorway', 'III'], road: p => p.road_display, estimated: true,
        day: { WORK: hungarian({ a: 1.075, b: 1.048, c: 1.037, d: 1.042, e: .977, f: .956 }, 1.252), WEEKEND: HU_WEEKEND } }] },
    { id: 'traffic-pl', name: 'Traffic: southern Poland', on: true, credit: 'Traffic: GDDKiA GPR 2025 / © OpenStreetMap', files: [
      { file: 'poland_traffic_2025.geojson', total: get('average'), heavy: number('heavyCount'), cls: ['case', ['==', get('network'), 'NATIONAL'], 'I', 'II'], road: p => p.roadDisplay,
        day: { WORK: own('workday_total', 'workday_heavy') } }] },
    { id: 'traffic-at', name: 'Traffic: Austria (incomplete)', on: false, credit: 'Traffic: Austrian states, BMIMI and EU noise mapping; lines GIP.at, © OpenStreetMap', files: [
      austrian('austria_burgenland_traffic_2023.geojson'), austrian('austria_lower_traffic_2025.geojson', { WORK: own('workday', 'workday_heavy'), WEEKEND: satSun }),
      austrian('austria_upper_traffic.geojson', { WORK: own('workday', 'workday_heavy') }),
      austrian('austria_salzburg_traffic_2025.geojson', { WORK: own('workday', 'workday_heavy'), WEEKEND: own('weekend', 'weekend_heavy') }), austrian('austria_noise_roads.geojson'),
      // Carinthia, Tyrol, Vorarlberg and sections of the 2020 census. Vorarlberg's former federal roads are class I.
      { ...austrian('austria_west_traffic.geojson', { WORK: own('workday', 'workday_heavy'), WEEKEND: own('weekend', 'weekend_heavy') }),
        cls: ['case', ['any', ['==', get('network'), 'B'], ['all', ['==', get('region'), 'Vorarlberg'], ['==', get('drawn'), 'half']]], 'I', 'II'] }] }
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
  const OPEN = 12, FAINT = .6;
  const byZoom = (...stops) => ['interpolate', ['linear'], ['zoom'], ...stops];

  // look: what the rider chose in the window: { strength: 30 to 100, day, busy }. The narrow edges get a little more, because thin lines look paler.
  function trafficOverlay(country, look, visible) {
    const strength = look.strength / 100, sources = {}, below = [], above = [], numbers = [];
    country.files.forEach((data, i) => {
      const source = `roads${i}`;
      sources[source] = { type: 'geojson', data: `${SITE}data/${data.file}`, attribution: country.credit };
      const values = data.day?.[look.day]?.(data) ?? data, band = bandOf(values);
      const colour = ['match', band, ...BANDS.slice(0, -1).flatMap(([, c], b) => [b, c]), BANDS.at(-1)[1]];
      const counted = ['==', ['typeof', data.total], 'number'], isBusy = ['>=', band, FIRST_BUSY];
      // "Highlight busy roads": calm roads stay, thin and faint and without numbers, so they do not look like roads without a count.
      const calm = (full, faint) => look.busy ? ['case', isBusy, full, faint] : full, lead = look.busy ? ['all', counted, isBusy] : counted;
      for (const [cls, from, first, near, close] of CLASSES) {
        const road = { type: 'line', source, filter: ['all', counted, ['==', data.cls, cls]], layout: { 'line-join': 'round' } }, start = Math.max(5, from);
        below.push({ ...road, filter: ['all', lead, ['==', data.cls, cls]], id: `halo-${cls}-${i}`, minzoom: from, maxzoom: OPEN,
          paint: { 'line-color': '#ffffff', 'line-opacity': .7 * strength, 'line-width': byZoom(start, first + 1.5, 10, near + 2, OPEN, close + 2) } });
        above.push({ ...road, id: `road-${cls}-${i}`, minzoom: from, maxzoom: OPEN,
          paint: { 'line-color': colour, 'line-opacity': calm(strength, FAINT * strength), 'line-width': byZoom(start, calm(first, first / 2), 10, calm(near, near / 2), OPEN, calm(close, close / 2)) } });
        above.push({ ...road, id: `open-${cls}-${i}`, minzoom: OPEN,
          paint: { 'line-color': colour, 'line-opacity': calm(Math.sqrt(strength), FAINT * Math.sqrt(strength)), 'line-width': byZoom(OPEN, calm(3.5, 1.8), 15, calm(5, 2.5)), 'line-gap-width': byZoom(OPEN, 8, 15, 14, 18, 26) } });
      }
      numbers.push({
        id: `number-${i}`, type: 'symbol', source, minzoom: 11, filter: ['all', lead, ['in', data.cls, ['literal', ['I', 'II', 'III']]]],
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

  function guessOverlay(look, visible) {
    return {
      id: GUESS.id, name: `${GUESS.name} (estimate)`, description: 'No count; not in Hungary; zoom in to see them', placement: 'below-routes', ...(visible === undefined ? {} : { visible }),
      sources: Object.fromEntries(GUESS.files.map(({ file }, i) => [`guess${i}`, { type: 'geojson', data: `${SITE}data/${file}`, attribution: 'Estimates: © OpenStreetMap contributors (ODbL)' }])),
      layers: GUESS.files.map((_, i) => ({ id: `guess${i}`, type: 'line', source: `guess${i}`, minzoom: GUESS.from,
        paint: { 'line-color': GUESS.colour, 'line-opacity': Math.sqrt(look.strength / 100) * (look.busy ? FAINT : 1), 'line-width': 2.4, 'line-dasharray': [2.1, 2.1] } }))
    };
  }

  // The value of one of the expressions above for a road, so that the details follow the same rules as the colours.
  function valueOf(x, p, vars = {}) {
    if (!Array.isArray(x)) return x;
    const [op, ...args] = x, v = i => valueOf(args[i], p, vars);
    switch (op) {
      case 'get': return p[args[0]] ?? null;
      case 'literal': return args[0];
      case 'var': return vars[args[0]];
      case 'let': { const more = { ...vars }; for (let i = 0; i < args.length - 1; i += 2) more[args[i]] = v(i + 1); return valueOf(args.at(-1), p, more); }
      case 'case': for (let i = 0; i < args.length - 1; i += 2) if (v(i)) return v(i + 1); return v(args.length - 1);
      case 'match': { const key = v(0); for (let i = 1; i < args.length - 1; i += 2) if ([].concat(args[i]).includes(key)) return v(i + 1); return v(args.length - 1); }
      case 'any': return args.some((_, i) => v(i));
      case 'all': return args.every((_, i) => v(i));
      case 'coalesce': for (let i = 0; i < args.length; i++) if (v(i) !== null) return v(i); return null;
      case 'typeof': return v(0) === null ? 'null' : typeof v(0);
      case 'to-number': { const n = Number(v(0)); return Number.isNaN(n) ? v(1) : n; }
      case 'to-string': return String(v(0));
      case 'downcase': return v(0).toLowerCase();
      case 'slice': return v(0).slice(v(1), v(2));
      case '==': return v(0) === v(1);
      case '>': return v(0) > v(1);
      case '>=': return v(0) >= v(1);
      case '<=': return v(0) <= v(1);
      case '+': return args.reduce((sum, _, i) => sum + v(i), 0);
      case '*': return args.reduce((product, _, i) => product * v(i), 1);
      case '-': return v(0) - v(1);
      case '/': return v(0) / v(1);
      case 'min': return Math.min(...args.map((_, i) => v(i)));
      case 'max': return Math.max(...args.map((_, i) => v(i)));
      default: throw new Error(`unknown expression ${op}`);
    }
  }
  // What the details show for a road, or null when it is not on the map.
  function detailsOf(data, p, look) {
    const cls = valueOf(data.cls, p), day = data.day?.[look.day]?.(data), values = day ?? data;
    if (typeof valueOf(data.total, p) !== 'number' || !CLASSES.some(c => c[0] === cls)) return null;
    const band = valueOf(bandOf(values), p), total = valueOf(values.total, p), heavy = valueOf(values.heavy, p);
    // A road without a value of its own for the day keeps the average, and says so.
    const average = look.day === 'AVG' || !day || (!data.estimated && total === valueOf(data.total, p));
    return { cls, band, total, heavy: 'heavyCount' in p && p.heavyCount === null ? null : heavy, road: data.road(p), when: average ? 'yearly average' : DAYS[look.day].toLowerCase() + (data.estimated ? ', estimate' : '') };
  }

  // Road details: hold Shift and point at a road. Ride with GPS reports no pointer events of the map to extensions,
  // so the place under the pointer is worked out from the area that the map shows.
  const mercator = (lng, lat) => [(lng + 180) / 360, .5 - Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360)) / (2 * Math.PI)];
  function placeUnder(rect, view, x, y) {
    const [left, top] = mercator(view.bounds.west, view.bounds.north), [right, bottom] = mercator(view.bounds.east, view.bounds.south);
    const scale = Math.abs(view.bearing) < .01 ? rect.width / (right - left) : 512 * 2 ** view.zoom; // pixels for the width of the world
    const angle = view.bearing * Math.PI / 180, dx = x - rect.left - rect.width / 2, dy = y - rect.top - rect.height / 2;
    return { at: [(left + right) / 2 + (dx * Math.cos(angle) - dy * Math.sin(angle)) / scale, (top + bottom) / 2 + (dx * Math.sin(angle) + dy * Math.cos(angle)) / scale], scale };
  }
  const loaded = new Map(); // file name: promise of its roads, [{ p, box, lines }] in Mercator coordinates; for the cycling routes also their list, routes
  function roadsOf(file) {
    if (!loaded.has(file)) loaded.set(file, fetch(`${SITE}data/${file}`).then(r => r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))).then(({ features, routes }) => Object.assign(features.map(f => {
      const lines = (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.coordinates).map(l => l.map(c => mercator(c[0], c[1])));
      const box = [Infinity, Infinity, -Infinity, -Infinity];
      for (const l of lines) for (const [x, y] of l) { box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y); box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y); }
      return { p: f.properties, box, lines };
    }), { routes })).catch(e => { loaded.delete(file); throw e; }));
    return loaded.get(file);
  }
  function distance([x, y], lines) {
    let best = Infinity;
    for (const l of lines) for (let i = 1; i < l.length; i++) {
      const [ax, ay] = l[i - 1], bx = l[i][0] - ax, by = l[i][1] - ay, t = Math.max(0, Math.min(1, ((x - ax) * bx + (y - ay) * by) / (bx * bx + by * by || 1)));
      best = Math.min(best, Math.hypot(x - ax - t * bx, y - ay - t * by));
    }
    return best;
  }
  // The nearest road and the cycling routes under the pointer. Both, where they lie together; otherwise only the nearer one.
  async function detailsAt(place, zoom, look, { countries, routes, guesses }) {
    const [counted, guess, trail] = await Promise.all([nearestRoad(place, zoom, look, countries), guesses && zoom >= GUESS.from ? nearestGuess(place, zoom).catch(() => ({ failed: true })) : null, routes ? nearestRoutes(place, zoom).catch(() => ({ failed: true })) : null]);
    const road = counted?.failed || !guess ? counted : !counted || guess.failed || guess.away < counted.away ? guess : counted;
    if (road?.failed || trail?.failed || !road || !trail) return { road, trail };
    const together = Math.max(6, 12 * place.scale / (40075016.7 / Math.cosh(Math.PI * (1 - 2 * place.at[1])))); // 6 pixels, or 12 m when zoomed in
    return { road: road.away <= trail.away + together ? road : null, trail: trail.away <= road.away + together ? trail : null };
  }
  async function nearestPart({ at, scale }, zoom, file) {
    const reach = (zoom >= OPEN ? 18 : 12) / scale, [x, y] = at, parts = await roadsOf(file); let best = null, near = reach;
    for (const { p, box, lines } of parts) {
      if (x < box[0] - reach || x > box[2] + reach || y < box[1] - reach || y > box[3] + reach) continue;
      const d = distance(at, lines); if (d < near) { best = p; near = d; }
    }
    return best && { away: near * scale, p: best, parts };
  }
  async function nearestRoutes(place, zoom) {
    const found = await nearestPart(place, zoom, 'cycling_routes.geojson');
    return found && { away: found.away, unpaved: found.p.g === 1, routes: found.p.r.map(id => found.parts.routes.find(r => r.id === id)) };
  }
  async function nearestGuess(place, zoom) {
    const here = AREAS.filter(([, west, south, east, north]) => { const [left, top] = mercator(west, north), [right, bottom] = mercator(east, south); return place.at[0] > left && place.at[0] < right && place.at[1] > top && place.at[1] < bottom; }).map(a => a[0]);
    const all = await Promise.all(GUESS.files.filter(f => f.areas.some(a => here.includes(a))).map(f => nearestPart(place, zoom, f.file)));
    const found = all.filter(Boolean).sort((a, b) => a.away - b.away)[0];
    return found && { away: found.away, guess: true, road: guessName(found.p), remote: found.p.m === 1 };
  }
  async function nearestRoad({ at, scale }, zoom, look, countries) {
    const reach = (zoom >= OPEN ? 18 : 12) / scale, [x, y] = at;
    const files = countries.flatMap(c => c.files), all = await Promise.allSettled(files.map(f => roadsOf(f.file)));
    let best = null, near = reach;
    all.forEach(({ value = [] }, i) => { for (const { p, box, lines } of value) {
      if (x < box[0] - reach || x > box[2] + reach || y < box[1] - reach || y > box[3] + reach) continue;
      const d = distance(at, lines); if (d >= near) continue;
      const found = detailsOf(files[i], p, look);
      if (found && zoom >= CLASSES.find(c => c[0] === found.cls)[1]) { best = found; near = d; }
    } });
    if (best) best.away = near * scale;
    return best || (all.some(a => a.status === 'rejected') ? { failed: true } : null);
  }
  function roadDetails(map, look, shownLayers) {
    let host = null, x = 0, y = 0, turn = 0, waiting = false;
    const hide = () => { turn++; host?.remove(); host = null; };
    // parts: one block per road or route, { lines, colour }.
    function show(parts) {
      host?.remove();
      host = document.createElement('div'); host.style.cssText = 'position:fixed;z-index:2147483000;pointer-events:none;left:0;top:0';
      const root = host.attachShadow({ mode: 'open' }), box = document.createElement('div');
      box.style.cssText = 'font:13px/1.45 system-ui,sans-serif;color:#1b2631;background:#fff;border-radius:6px;box-shadow:0 2px 10px #0005;overflow:hidden;width:max-content;max-width:min(330px,80vw)';
      box.setAttribute('role', 'status');
      parts.forEach(({ lines, colour }, k) => {
        const part = document.createElement('div'); part.style.cssText = `padding:7px 10px${colour ? `;border-left:6px solid ${colour}` : ''}${k ? ';border-top:1px solid #dde3e8' : ''}`;
        lines.forEach((text, i) => { const n = document.createElement('div'); n.textContent = text; if (!i && colour) n.style.fontWeight = '600'; part.append(n); });
        box.append(part);
      });
      root.append(box); document.body.append(host);
      const { width, height } = box.getBoundingClientRect();
      host.style.left = `${x + 18 + width > innerWidth ? x - 18 - width : x + 18}px`; host.style.top = `${Math.max(4, Math.min(y + 14, innerHeight - height - 4))}px`;
    }
    // The map's canvas under the pointer, unless a panel or a button lies over it there.
    function canvasHere() {
      for (const n of document.elementsFromPoint(x, y)) {
        if (n.tagName === 'CANVAS' && n.clientWidth > 300) return n;
        if (n.tagName === 'BUTTON' || !/^(transparent|rgba\(.*, 0\))$/.test(getComputedStyle(n).backgroundColor)) return null;
      }
      return null;
    }
    async function inspect() {
      const mine = ++turn, canvas = canvasHere(), view = canvas && map.getViewport(), layers = shownLayers(), say = text => show([{ lines: [text] }]);
      if (!view || !(layers.countries.length || layers.routes || layers.guesses) || map.getMapInfo()?.engine === 'google') return hide();
      if (view.pitch > .5) return say('Details work only while the map is not tilted');
      const late = setTimeout(() => { if (mine === turn) say('Loading…'); }, 250);
      const { road, trail } = await detailsAt(placeUnder(canvas.getBoundingClientRect(), view, x, y), view.zoom, look, layers);
      clearTimeout(late);
      if (mine !== turn) return;
      if (!road && !trail) return hide();
      const n = v => Math.round(v).toLocaleString('en-US'), parts = [];
      if (road?.failed || trail?.failed) parts.push({ lines: ['Some data could not be loaded'] });
      if (road?.guess) parts.push({ colour: GUESS.colour, lines: [`${road.road} · ${GUESS.name}`, 'Likely less than 3,000 vehicles a day', road.remote ? 'Estimate, not counted; less certain on this remote road' : 'Estimate, not counted'] });
      else if (road && !road.failed) parts.push({ colour: BANDS[road.band][1], lines: [`${road.road} · ${BANDS[road.band][2]}`, `${n(road.total)} vehicles a day (${road.when})`,
        road.heavy === null ? 'Heavy vehicles: not known' : `${n(road.heavy)} heavy vehicles (${Math.round(100 * road.heavy / (road.total || 1))}%)`] });
      if (trail && !trail.failed) for (const r of trail.routes) parts.push({ colour: ROUTE, lines: [r.names.en, `Cycling route · ${n(r.km)} km · ${r.paved}% paved${trail.unpaved ? ' · unpaved here' : ''}`] });
      show(parts);
    }
    const writing = () => { let a = document.activeElement; while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement; return a?.isContentEditable || a?.tagName === 'TEXTAREA' || (a?.tagName === 'INPUT' && !/^(checkbox|radio|range|button)$/.test(a.type)); };
    // At most once per frame.
    const soon = () => { if (!waiting) { waiting = true; requestAnimationFrame(() => { waiting = false; if (held) inspect(); }); } };
    let held = false;
    const hold = on => { if (on === held) return; held = on; if (on) soon(); else hide(); };
    addEventListener('pointermove', e => { x = e.clientX; y = e.clientY; hold(e.shiftKey && !e.buttons && e.pointerType === 'mouse' && !writing()); if (held) soon(); }, { capture: true, passive: true });
    addEventListener('keydown', e => hold(e.key === 'Shift' && !writing()), true);
    addEventListener('keyup', e => { if (e.key === 'Shift') hold(false); }, true);
    addEventListener('pointerdown', () => hold(false), true);
    addEventListener('blur', () => hold(false));
  }

  // Route summary: how much traffic a saved route meets. Ride with GPS has no official way for extensions to read a route,
  // so the page's own address of the saved route is asked, with the rider's own sign-in. Nothing is sent anywhere else.
  const AREAS = [ // west, south, east, north of each country's data, so that only the files that a route needs are read
    ['traffic-sk', 16.8, 47.7, 22.6, 49.7], ['traffic-cz', 12, 48.5, 18.9, 51.1], ['traffic-hu', 16.1, 45.7, 22.9, 48.6], ['traffic-pl', 14.7, 49, 23.6, 51.9], ['traffic-at', 9.5, 46.3, 17.2, 49.1]
  ];
  const STEP = 25, REACH = 25, NEAR_STREET = 10, SHORT = 100; // metres
  // Road types of the route points (https://ridewithgps.com/api/v1/doc/reference/surface_and_road_types).
  const PATHS = new Set([14, 15, 21, 22, 25, 28]), STREETS = new Set([6, 12, 13]); // pedestrian, track, footway, bridleway, path, cycleway; residential, living street, service
  // The summary puts the eight bands into three levels: [first band, name, colour, explanation]. Busy starts where "Highlight busy roads" does.
  const LEVELS = [[0, 'Calm', '#1a9850', 'Blue and green roads'], [FIRST_BUSY, 'Busy', '#fee08b', 'Yellow roads'], [5, 'Heavy', '#e34a33', 'Orange, red and dark red roads']];
  const levelOf = band => LEVELS.findLastIndex(l => band >= l[0]);
  const routeHere = () => /^\/routes\/(\d+)(?:\/edit)?\/?$/.exec(location.pathname)?.[1];
  async function savedRoute(id) {
    const code = new URLSearchParams(location.search).get('privacy_code');
    const answer = await fetch(`/routes/${id}.json${code ? `?privacy_code=${encodeURIComponent(code)}` : ''}`, { headers: { Accept: 'application/json' }, cache: 'no-store' });
    if (!answer.ok) throw new Error(`answer ${answer.status}`);
    const data = await answer.json().catch(() => { throw new Error('not a route file'); });
    const points = ((data.route ?? data).track_points ?? []).filter(p => Number.isFinite(p.x) && Number.isFinite(p.y));
    if (points.length < 2) throw new Error('no points in it');
    return points;
  }
  // The route in steps of about 25 m, each with the counted road it follows, or without one the road with an estimate:
  // { at, metres, path, road: { p, data } or null, guess: its properties or null }.
  async function followRoads(points) {
    const steps = [];
    for (let i = 1; i < points.length; i++) {
      const a = mercator(points[i - 1].x, points[i - 1].y), b = mercator(points[i].x, points[i].y), dx = b[0] - a[0], dy = b[1] - a[1];
      const size = 40075016.7 * Math.cos((points[i - 1].y + points[i].y) * Math.PI / 360), metres = Math.hypot(dx, dy) * size, n = Math.ceil(metres / STEP), type = points[i].R ?? points[i - 1].R;
      for (let k = 0; k < n; k++) steps.push({ at: [a[0] + dx * (k + .5) / n, a[1] + dy * (k + .5) / n], angle: Math.atan2(dy, dx), size, metres: metres / n, path: PATHS.has(type), reach: STREETS.has(type) ? NEAR_STREET : REACH, best: Infinity, road: null, guess: null });
    }
    // Steps by squares of the map, so that each road is compared only with the steps next to it.
    const CELL = 1e-5, cells = new Map(), key = (x, y) => x * 1e6 + y, cell = v => Math.floor(v / CELL);
    for (const s of steps) if (!s.path) { const k = key(cell(s.at[0]), cell(s.at[1])); if (!cells.has(k)) cells.set(k, []); cells.get(k).push(s); }
    let west = 180, south = 90, east = -180, north = -90;
    for (const { x, y } of points) { west = Math.min(west, x); east = Math.max(east, x); south = Math.min(south, y); north = Math.max(north, y); }
    const [left, top] = mercator(west, north), [right, bottom] = mercator(east, south), edge = REACH / (40075016.7 * Math.cos(Math.max(Math.abs(south), Math.abs(north)) * Math.PI / 180));
    const areas = AREAS.filter(a => west < a[3] && east > a[1] && south < a[4] && north > a[2]).map(a => a[0]), files = areas.flatMap(id => COUNTRIES.find(c => c.id === id).files);
    const [guesses, ...all] = await Promise.all([Promise.all(GUESS.files.filter(f => f.areas.some(a => areas.includes(a))).map(f => roadsOf(f.file))), ...files.map(f => roadsOf(f.file))]);
    // Gives each step the nearest road that runs along it; wanted: what to note for a road, or null to pass it over.
    const match = (roads, kind, wanted) => { for (const { p, box, lines } of roads) {
      if (right < box[0] - edge || left > box[2] + edge || bottom < box[1] - edge || top > box[3] + edge) continue;
      const road = wanted(p); if (!road) continue;
      for (const line of lines) for (let j = 1; j < line.length; j++) {
        const a = line[j - 1], b = line[j], angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
        for (let cx = cell(Math.min(a[0], b[0]) - edge); cx <= cell(Math.max(a[0], b[0]) + edge); cx++) for (let cy = cell(Math.min(a[1], b[1]) - edge); cy <= cell(Math.max(a[1], b[1]) + edge); cy++) {
          for (const s of cells.get(key(cx, cy)) ?? []) {
            if (Math.abs(Math.sin(angle - s.angle)) > .5) continue; // more than 30 degrees apart: a crossing
            const d = distance(s.at, [[a, b]]) * s.size;
            if (d <= s.reach && d < s.best) { s.best = d; s[kind] = road; }
          }
        }
      }
    } };
    all.forEach((roads, i) => match(roads, 'road', p => detailsOf(files[i], p, { day: 'AVG' }) && { p, data: files[i] })); // drawn on the map, that is, counted
    // Short holes on one road are filled, and touching a road for less than 100 m is not riding on it.
    const runs = test => { const found = []; let from = -1, sum = 0; steps.forEach((s, i) => { if (test(s)) { if (from < 0) { from = i; sum = 0; } sum += s.metres; } else if (from >= 0) { found.push([from, i, sum]); from = -1; } }); if (from >= 0) found.push([from, steps.length, sum]); return found; };
    const name = s => s?.road && s.road.data.road(s.road.p);
    for (const [from, to, metres] of runs(s => !s.road)) if (metres < SHORT && name(steps[from - 1]) && name(steps[from - 1]) === name(steps[to]) && !steps.slice(from, to).some(s => s.path)) for (let i = from; i < to; i++) steps[i].road = steps[from - 1].road;
    for (const [from, to, metres] of runs(s => s.road)) if (metres < SHORT) for (let i = from; i < to; i++) steps[i].road = null;
    // A count always wins: estimates are looked up only for the steps that are left.
    for (const s of steps) s.best = s.road ? -1 : Infinity;
    for (const roads of guesses) match(roads, 'guess', p => p);
    for (const [from, to, metres] of runs(s => s.guess)) if (metres < SHORT) for (let i = from; i < to; i++) steps[i].guess = null;
    return steps;
  }
  // Metres per level, on paths, on roads that are probably not busy and on the rest without a count, and the stretches on busy roads, worst first.
  function summaryOf(steps, day) {
    const levels = LEVELS.map(() => 0), found = new Map(), stretches = []; let path = 0, guessed = 0, unknown = 0, total = 0, last = null;
    for (const { at, metres, road, guess, path: onPath } of steps) {
      if (road && !found.has(road)) found.set(road, detailsOf(road.data, road.p, { day }));
      const d = road && found.get(road);
      const level = d && levelOf(d.band);
      if (d) levels[level] += metres; else if (onPath) path += metres; else if (guess) guessed += metres; else unknown += metres;
      if (d && level > 0) {
        // One stretch per road and level; interruptions of up to 100 m do not cut it.
        if (!last || last.road !== d.road || last.level !== level || total - last.to > SHORT) stretches.push(last = { road: d.road, level, from: total, to: total, area: [...at, ...at] });
        last.to = total + metres; last.area = [Math.min(last.area[0], at[0]), Math.min(last.area[1], at[1]), Math.max(last.area[2], at[0]), Math.max(last.area[3], at[1])];
      }
      total += metres;
    }
    return { total, levels, path, guessed, unknown, stretches: stretches.sort((a, b) => b.level - a.level || (b.to - b.from) - (a.to - a.from)) };
  }

  // Moves the map to an area, [west, north, east, south] in Mercator coordinates. The interface of Ride with GPS only reads the map's position,
  // so this turns the mouse wheel over the map, as a rider would. Zooming around a well-chosen point also shifts the map, so nothing is
  // dragged and no route point can be added or moved. True when the map has arrived.
  let journey = 0;
  async function moveTo(map, area) {
    const mine = ++journey, frame = () => new Promise(requestAnimationFrame), pause = ms => new Promise(r => setTimeout(r, ms));
    const canvas = [...document.querySelectorAll('canvas')].sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0];
    if (!canvas || map.getMapInfo()?.engine === 'google') return false;
    const stop = e => { if (e.isTrusted && mine === journey) journey++; }; // the rider takes over
    addEventListener('wheel', stop, true); addEventListener('pointerdown', stop, true);
    // Where the middle of the area is, in pixels from the middle of the map, and how far to zoom until the area fits.
    const look = () => {
      const view = map.getViewport(), rect = canvas.getBoundingClientRect(); if (!view || view.pitch > .5) return null;
      const { at, scale } = placeUnder(rect, view, rect.left + rect.width / 2, rect.top + rect.height / 2), angle = view.bearing * Math.PI / 180;
      const dx = ((area[0] + area[2]) / 2 - at[0]) * scale, dy = ((area[1] + area[3]) / 2 - at[1]) * scale;
      const fit = Math.min(rect.width * .6 / (area[2] - area[0]), rect.height * .6 / (area[3] - area[1]), 512 * 2 ** 14.5);
      return { rect, zoom: view.zoom, x: dx * Math.cos(angle) + dy * Math.sin(angle), y: dy * Math.cos(angle) - dx * Math.sin(angle), more: Math.log2(fit / scale) };
    };
    // Turns the wheel at a point until the zoom is reached. Steps under 4 are taken as a touchpad's, which the map follows at once.
    const zoomTo = async (goal, x, y) => {
      for (let i = 0, still = 0, before = null, last = performance.now() - 16; i < 400 && still < 30 && mine === journey; i++) {
        const now = look(); if (!now) return false;
        const left = goal - now.zoom; if (Math.abs(left) < .03) { await pause(260); return true; } // the map needs a moment before it accepts another point
        still = now.zoom === before ? still + 1 : 0; before = now.zoom;
        const time = performance.now(), step = Math.min(Math.abs(left), .6, (time - last) / 100); last = time; // ten zoom levels a second, on slow computers too
        const turn = -100 * Math.log(2 / 2 ** step - 1), n = Math.ceil(turn / 3.7);
        for (let k = 0; k < n; k++) canvas.dispatchEvent(new WheelEvent('wheel', { deltaY: -Math.sign(left) * turn / n, clientX: now.rect.left + now.rect.width / 2 + x, clientY: now.rect.top + now.rect.height / 2 + y, bubbles: true, cancelable: true, view: window }));
        await frame();
      }
      return false;
    };
    try {
      for (let round = 0; round < 5 && mine === journey; round++) {
        const { rect, zoom, x, y, more } = look() ?? {}; if (!rect) return false;
        if (Math.abs(more) < .2 && Math.abs(x) < rect.width * .06 && Math.abs(y) < rect.height * .06) return true;
        // Zooming by the factor s around the point a moves the middle of the area from p to a + s (p - a). It ends in the middle of the map for a = s p / (s - 1).
        const edgeX = rect.width * .45, edgeY = rect.height * .45, s = 2 ** more, a = [s * x / (s - 1), s * y / (s - 1)];
        let goal = zoom + more, point = a;
        if (Math.abs(more) < .2 || Math.abs(a[0]) > edgeX || Math.abs(a[1]) > edgeY) { // that point lies outside the map: first out, until the area is in the middle
          const out = Math.min(edgeX / (Math.abs(x) + edgeX), edgeY / (Math.abs(y) + edgeY), .75); goal = zoom + Math.log2(out); point = [-out * x / (1 - out), -out * y / (1 - out)];
        }
        if (!await zoomTo(goal, ...point)) return false;
      }
      return false;
    } finally { removeEventListener('wheel', stop, true); removeEventListener('pointerdown', stop, true); }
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
      const css = el('style', `div.box{font:13px/1.45 system-ui,sans-serif;color:#1b2631;background:#fff;border-radius:8px;box-shadow:0 2px 14px #0005;padding:12px 14px;width:230px;max-height:70vh;overflow:auto}
        [hidden]{display:none!important}ul{list-style:none;margin:0 0 8px;padding:0}li{display:flex;align-items:center;gap:8px}i{flex:none;width:26px;height:6px;border-radius:3px}p{margin:6px 0}a{color:#1f5fa8}label{display:block;font-weight:600;margin:4px 0 8px}input{accent-color:#1f5fa8}input[type=range]{display:block;width:100%;margin:4px 0 0}fieldset{display:flex;flex-wrap:wrap;gap:2px 12px;border:0;margin:0 0 6px;padding:0}legend{font-weight:600;padding:0;margin-bottom:2px}fieldset label,label.check{display:flex;align-items:center;gap:5px;font-weight:400;margin:0;cursor:pointer}label.check{margin-bottom:8px}fieldset input,.check input{margin:0}button{display:block;width:100%;margin:0 0 8px;padding:5px;font:inherit;color:#1b2631;background:#eef2f6;border:1px solid #b9c4ce;border-radius:5px;cursor:pointer}button.go{display:flex;align-items:center;gap:8px;margin:0;padding:1px 0;background:none;border:0;border-radius:3px;text-align:left}button.go:hover,button.go:focus-visible{background:#eef2f6}button.go span:first-of-type{color:#1f5fa8;text-decoration:underline}button:disabled{color:#5a6672;cursor:default}.hint{background:#fff3cd;padding:6px 8px;border-radius:5px}`);
      box.className = 'box'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', NAME); box.tabIndex = -1;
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
      only.append(busy, el('span', 'Highlight busy roads')); only.title = 'Makes the blue and green roads thin and faint';
      box.append(days, only, label);
      days.title = 'Workday and weekend are estimates in Slovakia, Czechia and Hungary. Roads without such values keep the average.';
      const unit = el('b', 'Vehicles per day'); unit.title = 'Many trucks and buses move a road up to three colours higher.'; box.append(unit);
      const list = el('ul');
      BANDS.forEach(([, colour, name], i) => { const li = el('li'); li.append(el('i', '', `background:${colour}`), el('span', name), el('span', range(i), 'margin-left:auto;color:#5a6672')); list.append(li); });
      const route = el('li'); route.append(el('i', '', `background:${ROUTE};height:3px`), el('span', 'Cycling route'), el('span', 'dashed: unpaved', 'margin-left:auto;color:#5a6672')); list.append(route);
      const guess = el('li'); guess.append(el('i', '', `background:${dashes};height:3px`), el('span', GUESS.name), el('span', 'estimate', 'margin-left:auto;color:#5a6672')); guess.title = 'Roads without a count that likely carry less than 3,000 vehicles a day (not in Hungary). Switch them on in the Layers menu and zoom in.'; list.append(guess);
      const tip = el('p', 'Hold Shift and point at a road or route for details.');
      box.append(list, tip);
      const rest = [only, label, unit, list, tip], sum = el('button', 'Route summary'), report = el('div'), id = routeHere(); let steps = null;
      sum.type = 'button'; sum.disabled = !id; sum.title = id ? 'How much of the route, as last saved, follows roads with traffic counts' : 'Save the route first';
      const km = metres => metres < 9950 ? (metres / 1000).toFixed(1) : String(Math.round(metres / 1000));
      // While a route is edited, the summary still belongs to its saved version: say so.
      const editing = /\/edit\/?$/.test(location.pathname), offer = editing && id ? 'Summary of the saved route' : 'Route summary';
      const note = () => { if (!editing) return []; const p = el('p', 'Changes you have not saved are not included.'); p.className = 'hint'; return [p]; };
      sum.textContent = offer;
      const write = () => {
        const s = summaryOf(steps, look.day), rows = el('ul'), bar = el('div', '', 'display:flex;height:10px;border-radius:3px;overflow:hidden;margin:4px 0 8px');
        const row = (colour, name, metres, title) => { if (metres < 50) return; const li = el('li'); li.append(el('i', '', `background:${colour}`), el('span', name), el('span', `${km(metres)} km`, 'margin-left:auto')); if (title) li.title = title; rows.append(li); bar.append(el('div', '', `background:${colour};flex:${metres} 0 0`)); };
        row(ROUTE, 'Paths and tracks', s.path); LEVELS.forEach(([, name, colour, title], i) => row(colour, name, s.levels[i], title));
        row(dashes, GUESS.name, s.guessed, 'Estimate, not counted: likely less than 3,000 vehicles a day. Not available in Hungary.'); row('#c3cad1', 'No count', s.unknown, 'Not a sign of little traffic: neither a count nor an estimate is known here.');
        report.replaceChildren(el('b', `Last saved version: ${km(s.total)} km`), ...note(), bar, rows);
        if (s.stretches.length) {
          const worst = el('ul'), fault = el('p', 'The map could not be moved. This works on maps that are not tilted, and not on Google maps.'); fault.className = 'hint'; fault.hidden = true; report.append(el('b', 'Busiest stretches'), worst, fault);
          for (const t of s.stretches.slice(0, 5)) { const li = el('li'), go = el('button'); go.type = 'button'; go.className = 'go'; go.append(el('i', '', `background:${LEVELS[t.level][2]}`), el('span', t.road), el('span', `km ${(t.from / 1000).toFixed(1)}–${(t.to / 1000).toFixed(1)}`, 'margin-left:auto;color:#5a6672')); go.title = `${LEVELS[t.level][1]}: zoom in on this stretch`; li.append(go); worst.append(li);
            go.addEventListener('click', async () => { const mine = journey + 1, there = await moveTo(map, t.area); fault.hidden = there || journey !== mine; }); }
        }
      };
      sum.addEventListener('click', async () => {
        if (!report.hidden && report.isConnected) { report.remove(); rest.forEach(n => { n.hidden = false; }); sum.textContent = offer; steps = null; return; }
        sum.disabled = true; sum.textContent = 'Reading the route…'; let failed = '';
        try {
          const points = await savedRoute(id).catch(e => { throw new Error(`The saved route could not be read (${e.message}).`); });
          steps = await followRoads(points).catch(() => { throw new Error('The traffic data could not be loaded.'); });
        } catch (e) { failed = e.message; }
        sum.disabled = false;
        if (failed) { steps = null; report.replaceChildren(el('p', failed)); sum.textContent = 'Back'; } else { write(); sum.textContent = 'Back'; }
        rest.forEach(n => { n.hidden = true; }); days.after(report);
      });
      days.addEventListener('change', () => { if (steps) write(); });
      box.append(sum);
      const link = el('a', 'Full map and sources');
      const aim = () => { // Leaflet counts zoom levels one higher than this map.
        const view = map.getViewport();
        link.href = SITE + (view ? `#map=${Math.round(view.zoom + 1)}/${view.center.lat.toFixed(4)}/${view.center.lng.toFixed(4)}${look.day === 'AVG' ? '' : `&day=${look.day}`}` : '');
      };
      aim(); box.addEventListener('change', aim);
      link.target = '_blank'; link.rel = 'noopener';
      const help = el('a', 'Help', 'float:right'); Object.assign(help, { title: 'User guide and privacy policy', href: `${SITE}extension/`, target: '_blank', rel: 'noopener' });
      box.append(link, help);
      root.append(css, box); document.body.append(host); box.focus({ preventScroll: true });
      addEventListener('keydown', onKey, true); addEventListener('pointerdown', onOutside, true);
    }
    return anchor => host ? close() : open(anchor);
  }

  function start(map) {
    if (map.version !== 1) { console.warn(`${NAME}: Ride with GPS changed its extension interface (version ${map.version}); switched off until it is updated.`); return; }
    const ext = map.registerExtension({ id: 'traffic-map-for-cyclists', name: NAME });
    const ids = ['cycling-routes', GUESS.id, ...COUNTRIES.map(c => c.id)], first = { 'cycling-routes': true, [GUESS.id]: false, ...Object.fromEntries(COUNTRIES.map(c => [c.id, c.on])) };
    const strength = read(STRENGTH), day = read(DAY);
    const look = { strength: strength >= 30 && strength <= 100 ? strength : FIRST_STRENGTH, day: DAYS[day] ? day : 'AVG', busy: read(BUSY) === true };
    // chosen: the rider's own switches, kept while the button "Traffic" hides everything.
    let chosen = { ...first, ...read(STORE) }, off = read(OFF) === true, timer;
    // Routes first, so they lie under the roads: on a shared road the traffic colour stays visible inside the violet band.
    // Drawn again without "visible", an overlay keeps its switch.
    const draw = start => {
      const shown = id => start ? !off && chosen[id] : undefined;
      ext.setOverlays([routesOverlay(shown('cycling-routes')), guessOverlay(look, shown(GUESS.id)), ...COUNTRIES.map(c => trafficOverlay(c, look, shown(c.id)))]);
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
    roadDetails(map, look, () => { const now = ext.getVisibility(); return { countries: COUNTRIES.filter(c => now[c.id]), routes: now['cycling-routes'], guesses: now[GUESS.id] }; });
    // Only the rider's own clicks in the Layers menu arrive here. Switching on a layer there also ends "off".
    ext.onVisibilityChange(() => { chosen = ext.getVisibility(); save(STORE, chosen); if (off) { off = false; save(OFF, off); controls(); } });
  }

  if (window.ridewithgps?.map) start(window.ridewithgps.map);
  else addEventListener('ridewithgps:ready', () => { if (window.ridewithgps?.map) start(window.ridewithgps.map); }, { once: true });
})();

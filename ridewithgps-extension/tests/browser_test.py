"""Loads the extension into Chromium and opens a stand-in for the Ride with GPS planner at its address.

Usage:  CHROME=<path> python tests/browser_test.py <folder maplibre-gl/dist> [folder for pictures]
The test itself answers every request to ridewithgps.com; the road and route files come from the live map. Exit code 1 if any check fails.
"""
import json, math, os, re, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright

EXT = Path(__file__).resolve().parent.parent
LIB, OUT = Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None
DATA = 'https://steevensk.github.io/slovakia-traffic-map/data/'
MAP = EXT.parent / os.environ.get('MAP', '.')  # a folder with a version of the map that is not live yet
results = []
def check(name, ok, detail=''): results.append((name, bool(ok), str(detail)))
def answer(r):
    path = r.request.url.split('ridewithgps.com', 1)[1].split('?')[0]
    if path.startswith('/test/'):
        f = LIB / path[6:]
        return r.fulfill(body=f.read_bytes(), content_type='text/css' if f.suffix == '.css' else 'text/javascript')
    if path == '/routes/7.json': # as last saved: one kilometre of field, a counted road, the cycle path beside it, and the road back
        return r.fulfill(status=200 if r.request.headers.get('accept') == 'application/json' else 406, body=json.dumps(ROUTE), content_type='application/json')
    if path == '/routes/9.json': return r.fulfill(body=json.dumps(QUIET_ROUTE), content_type='application/json')
    if path in ('/routes/new', '/routes/9', '/embeds', '/routes/7', '/routes/7/edit', '/routes/8/edit'): return r.fulfill(body=(EXT / 'tests/stand_in.html').read_text(), content_type='text/html')
    r.fulfill(status=404, body='')

# A made-up saved route along the section of road I/13 near Veľký Meder that is busy on average and calm at the weekend, about 8 m beside it.
ROADS = json.loads((MAP / 'data/slovakia_traffic_2022_2023.geojson').read_text())['features']
line = next(f for f in ROADS if f['properties']['r'].lstrip('0') == '13' and f['properties']['c'] == 'I' and 2600 < f['properties']['s'] < 2700)['geometry']['coordinates']
line = line if isinstance(line[0][0], (int, float)) else line[0]
def metres(l): return sum(math.hypot((b[0] - a[0]) * 111320 * math.cos(math.radians(a[1])), (b[1] - a[1]) * 111320) for a, b in zip(l, l[1:]))
beside = lambda l, kind: [{'x': x + 8e-5, 'y': y + 3e-5, 'R': kind} for x, y in (c[:2] for c in l)]
x, y = line[0][:2]
FIELD = [{'x': x + .0136, 'y': y - .002, 'R': 5}]
ROUTE = {'type': 'route', 'route': {'track_points': FIELD + beside(line, 2) + beside(line[::-1], 28)}}
ROAD_KM = metres(line) / 1000

# A made-up route along a road without a count that is probably not busy, 3 to 5 km in one piece, after a kilometre of field.
GUESSES = json.loads((MAP / 'data/estimated_quiet_roads.geojson').read_text())['features']
guess = next(f for f in GUESSES if f['properties']['c'] == 'SK' and 'm' not in f['properties'] and len(f['geometry']['coordinates']) == 1 and 3000 < metres(f['geometry']['coordinates'][0]) < 5000)
guess_line, GUESS_ROAD = guess['geometry']['coordinates'][0], 'III/' + guess['properties']['r']
gx, gy = guess_line[0]
QUIET_ROUTE = {'type': 'route', 'route': {'track_points': [{'x': gx + .0136, 'y': gy, 'R': 5}] + beside(guess_line, 4)}}
GUESS_KM = metres(guess_line) / 1000

# A place where a cycling route runs along a counted road: a point of a route within 3 m of a road's line.
def shared():
    marks = {}
    for f in ROADS:
        for l in [f['geometry']['coordinates']] if f['geometry']['type'] == 'LineString' else f['geometry']['coordinates']:
            for a, b in zip(l, l[1:]):
                n = max(1, int(metres([a[:2], b[:2]]) / 3))
                for k in range(n): marks[round((a[0] + (b[0] - a[0]) * k / n) * 2e4), round((a[1] + (b[1] - a[1]) * k / n) * 3e4)] = 1
    for f in json.loads((MAP / 'data/cycling_routes.geojson').read_text())['features']:
        for l in [f['geometry']['coordinates']] if f['geometry']['type'] == 'LineString' else f['geometry']['coordinates']:
            run = 0
            for x, y in (c[:2] for c in l):
                run = run + 1 if (round(x * 2e4), round(y * 3e4)) in marks else 0
                if run == 6: return x, y
SHARED = shared()

with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
    c = p.chromium.launch_persistent_context(profile, headless=False, executable_path=os.environ.get('CHROME'), viewport={'width': 1300, 'height': 850},
        args=['--headless=new', f'--disable-extensions-except={EXT}', f'--load-extension={EXT}', '--use-angle=swiftshader', '--proxy-bypass-list=ridewithgps.com', '--host-resolver-rules=MAP ridewithgps.com ~NOTFOUND', '--enable-unsafe-swiftshader'])
    c.route('https://ridewithgps.com/**', answer)
    if 'MAP' in os.environ: c.route(DATA + '**', lambda r: r.fulfill(body=(MAP / 'data' / r.request.url.split('/data/')[1].split('?')[0]).read_bytes(), content_type='application/json', headers={'access-control-allow-origin': '*'}))
    def show(query='', path='routes/new'):
        g = c.new_page(); g.bad = []; g.asked = []
        g.on('pageerror', lambda e: g.bad.append(str(e))); g.on('request', lambda r: g.asked.append(r.url))
        g.goto(f'https://ridewithgps.com/{path}?{query}'); return g
    def settle(g):
        g.wait_for_function('() => window.testAdded', timeout=30000); t = time.time()
        g.wait_for_function('() => testMap.loaded() && testMap.areTilesLoaded()', timeout=90000); return time.time() - t
    drawn = lambda g, overlay, kind='': g.evaluate('([o, k]) => testMap.queryRenderedFeatures().filter(f => f.layer.id.startsWith(`ext:x:${o}:${k}`)).length', [overlay, kind])
    shot = lambda g, name: OUT and g.screenshot(path=str(OUT / name))

    g = show(); settle(g)
    check('the extension registers under its name', g.evaluate('testRegistered.name') == 'Traffic Map for Cyclists')
    check('Slovak roads and cycling routes are drawn', drawn(g, 'traffic-sk', 'road') > 100 and drawn(g, 'cycling-routes') > 0, (drawn(g, 'traffic-sk', 'road'), drawn(g, 'cycling-routes')))
    check('all countries but Austria start switched on, as on the map', g.evaluate('testVisible') == {'cycling-routes': True, 'probably-not-busy': False, 'traffic-sk': True, 'traffic-cz': True, 'traffic-hu': True, 'traffic-pl': True, 'traffic-at': False}, g.evaluate('testVisible'))
    order = g.evaluate('testMap.getStyle().layers.map(l => l.id)')
    check('our layers lie below the route of the rider', order[-1] == 'route', order[-2:])
    shot(g, 'overview.png')
    g.evaluate('testToggle("cycling-routes")'); g.wait_for_timeout(300)
    check('a layer can be switched off', drawn(g, 'cycling-routes') == 0)
    g.click('#bar button:last-child')
    text = g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.textContent || '').join('')")
    check('the button opens the legend with colours and link', all(s in text for s in ('Very quiet', 'over 20,000', 'dashed: unpaved', 'Probably not busy', 'Full map and sources')) and 'Google' not in text, text[-200:])
    link = g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.querySelector('a')?.href).find(Boolean)")
    check('the link opens the map at the same place, one zoom level higher', re.search(r'#map=10/48\.75\d*/19\.40\d*$', link), link)
    check('the window links to the guide and the privacy policy', g.evaluate("() => [...document.body.children].flatMap(e => [...(e.shadowRoot?.querySelectorAll('a') || [])]).map(a => a.href)")[1:] == ['https://steevensk.github.io/slovakia-traffic-map/extension/'])
    credit = g.evaluate("document.querySelector('.maplibregl-ctrl-attrib')?.textContent || ''")
    check('the map itself names the sources', all(s in credit for s in ('SSC', 'ŘSD', 'Magyar Közút', 'GDDKiA')), credit)
    check('the window needs no scrolling', g.evaluate("() => { const b = [...document.body.children].map(e => e.shadowRoot?.querySelector('.box')).find(Boolean); return b.scrollHeight <= b.clientHeight }"))
    shot(g, 'legend.png')
    strength = lambda: g.evaluate("testMap.getPaintProperty('ext:x:traffic-sk:road-I-0', 'line-opacity')")
    check('the lines start at 45% strength', strength() == .45, strength())
    g.locator('input[type=range]').fill('60'); g.wait_for_timeout(600); settle(g)
    check('the slider makes the lines fainter and keeps the switches', strength() == .6 and g.evaluate('testVisible["cycling-routes"]') is False and drawn(g, 'traffic-sk', 'road') > 100 and 'Line strength: 60%' in g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.textContent || '').join('')"), strength())
    shot(g, 'faint.png'); g.keyboard.press('Escape')
    check('Escape closes the legend', not g.evaluate("() => [...document.body.children].some(e => e.shadowRoot)"))
    is_open = lambda: g.evaluate("() => [...document.body.children].some(e => e.shadowRoot)")
    g.click('#bar button:last-child'); first = is_open(); g.click('#bar button:last-child'); second = is_open(); g.click('#bar button:last-child'); third = is_open(); g.mouse.click(300, 600)
    check('the button opens and closes the window, a click elsewhere closes it', (first, second, third, is_open()) == (True, False, True, False), (first, second, third, is_open()))
    # day, busy roads and the button that hides everything
    colours = lambda: g.evaluate("() => { const n = {}; for (const f of testMap.queryRenderedFeatures()) if (f.layer.id.startsWith('ext:x:traffic-sk:road')) { const c = f.layer.paint['line-color']; const k = [c.r, c.g, c.b].map(x => Math.round(x * 255)).join(); n[k] = (n[k] || 0) + 1 } return n }")
    QUIET = {'44,123,182', '116,173,209', '26,152,80', '166,217,106'}
    average = colours(); g.click('#bar button:last-child')
    check('the average is chosen at first', g.is_checked('input[value=AVG]') and not g.is_checked('input[type=checkbox]'))
    g.check('input[value=WEEKEND]'); g.wait_for_timeout(600); settle(g); weekend = colours()
    check('the weekend recolours the roads', weekend != average and sum(weekend.values()) > 100, (average, weekend))
    check('a quieter weekend: fewer dark red roads', weekend.get('139,0,0', 0) < average.get('139,0,0', 0), (average, weekend))
    link = g.evaluate("() => [...document.body.children].map(e => [...(e.shadowRoot?.querySelectorAll('a') || [])].find(a => a.href.includes('#map='))?.href).find(Boolean)"); g.keyboard.press('Escape')
    g.click('#bar button:last-child'); fresh = g.evaluate("() => [...document.body.children].map(e => [...(e.shadowRoot?.querySelectorAll('a') || [])].find(a => a.href.includes('#map='))?.href).find(Boolean)")
    check('the link to the full map carries the day', 'day=WEEKEND' in link and 'day=WEEKEND' in fresh, (link, fresh))
    g.check('input[type=checkbox]'); g.wait_for_timeout(600); settle(g); busy = colours()
    bold = lambda: g.evaluate("() => { const n = {}; for (const f of testMap.queryRenderedFeatures()) if (f.layer.id.startsWith('ext:x:traffic-sk:road')) { const c = f.layer.paint['line-color'], k = [c.r, c.g, c.b].map(x => Math.round(x * 255)).join(); (n[k] ??= []).push(f.layer.paint['line-opacity']); } return n; }")
    b = bold(); calm = [o for k, l in b.items() if k in QUIET for o in l]; loud = [o for k, l in b.items() if k not in QUIET for o in l]
    check('"Highlight busy roads" keeps blue and green roads, but faint', set(busy) == set(weekend) and calm and loud and max(calm) < .65 * min(loud), (weekend, busy, set(calm), set(loud)))
    shot(g, 'busy_weekend.png'); g.keyboard.press('Escape')
    before = g.evaluate('({ ...testVisible })'); g.click('#bar button:first-child'); g.wait_for_timeout(300)
    check('one click hides every layer', not any(g.evaluate('testVisible').values()) and drawn(g, 'traffic-sk') == 0 and g.inner_text('#bar button:first-child') == 'Traffic is off')
    g.click('#bar button:last-child'); g.locator('input[type=range]').fill('70'); g.wait_for_timeout(600); g.locator('input[type=range]').fill('60'); g.wait_for_timeout(600); g.keyboard.press('Escape')
    check('a change of the settings does not bring them back', not any(g.evaluate('testVisible').values()))
    g.reload(); settle(g)
    check('still off after a reload', not any(g.evaluate('testVisible').values()) and drawn(g, 'traffic-sk') == 0)
    g.click('#bar button:first-child'); g.wait_for_timeout(500); settle(g)
    check('the next click brings back the same layers', g.evaluate('testVisible') == before and drawn(g, 'traffic-sk') > 0, (before, g.evaluate('testVisible')))
    check('day and busy roads are remembered', colours() == busy, (busy, colours()))
    g.click('#bar button:first-child'); g.evaluate('testToggle("traffic-hu")'); g.wait_for_timeout(300)
    check('a layer switched on in the Layers menu ends "off"', g.inner_text('#bar button:first-child') == 'Traffic is on' and [k for k, v in g.evaluate('testVisible').items() if v] == ['traffic-hu'])
    for k, v in before.items():
        if g.evaluate(f'testVisible["{k}"]') != v: g.evaluate(f'testToggle("{k}")')
    g.click('#bar button:last-child'); g.check('input[value=AVG]'); g.uncheck('input[type=checkbox]'); g.wait_for_timeout(600); g.keyboard.press('Escape')
    check('no errors', not g.bad and not g.evaluate('testErrors'), g.bad + g.evaluate('testErrors')); 
    other = [u for u in g.asked if not u.startswith(('https://ridewithgps.com/', DATA, 'blob:', 'data:'))]
    check('requests go only to the data of the live map', not other, other[:3])
    g.close()

    g = show('at=12.5,48.735,19.15&wait=1500'); settle(g)
    check('the choice of layers is remembered, also when Ride with GPS is ready late', g.evaluate('testVisible["cycling-routes"]') is False and drawn(g, 'traffic-sk') > 0)
    check('the strength is remembered', g.evaluate("testMap.getPaintProperty('ext:x:traffic-sk:road-I-0', 'line-opacity')") == .6)
    check('zoomed in, roads are two edges with an open middle', drawn(g, 'traffic-sk', 'open') > 0 and drawn(g, 'traffic-sk', 'road') == 0)
    check('numbers are written along the roads when zoomed in', drawn(g, 'traffic-sk', 'number') > 0, drawn(g, 'traffic-sk', 'number'))
    # road details while Shift is held
    note = lambda: g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.querySelector('[role=status]')?.innerText).find(Boolean) || ''")
    ON_ROAD = '''() => { // a point on a road, in the free part of the map, with its number
      for (const f of testMap.queryRenderedFeatures().filter(f => f.layer.id.startsWith('ext:x:traffic-sk:open'))) {
        const lines = f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.coordinates;
        for (const c of lines.flat()) { const p = testMap.project(c); if (p.x > 200 && p.x < 900 && p.y > 150 && p.y < 700) return [p.x, p.y, f.properties.r.replace(/^0+/, ''), f.properties.c]; } } }'''
    def point(shift=True):
        px, py, number, cls = g.evaluate(ON_ROAD); g.mouse.move(px - 5, py - 5)
        if shift: g.keyboard.down('Shift')
        g.mouse.move(px, py); g.wait_for_timeout(1500); text = note(); return text, f'{cls}/{number} ·'
    text, road = point(False); check('pointing alone shows nothing', text == '', text)
    text, road = point(); check('with Shift held, the road under the pointer is described', text.startswith(road) and 'vehicles a day (yearly average)' in text and 'heavy vehicles (' in text, (road, text)); shot(g, 'details.png')
    g.keyboard.up('Shift'); g.wait_for_timeout(200); check('letting go hides the details', note() == '')
    for turn in ('void testMap.setBearing(40)', 'void testMap.setPadding({ left: 300 })', 'void testMap.setZoom(11)'):
        g.evaluate(turn); settle(g); g.wait_for_timeout(300)
        if 'Zoom' in turn: g.evaluate('void testMap.setBearing(0)')
        spot = g.evaluate(ON_ROAD.replace('sk:open', 'sk:road') if 'Zoom' in turn else ON_ROAD); g.mouse.move(spot[0] - 5, spot[1]); g.keyboard.down('Shift'); g.mouse.move(spot[0], spot[1]); g.wait_for_timeout(500); text = note(); g.keyboard.up('Shift')
        check(f'the right road after {turn}', text.startswith(f'{spot[3]}/{spot[2]} ·'), (spot, text))
    g.evaluate('void testMap.jumpTo({ zoom: 12.5, bearing: 0, pitch: 50, padding: { left: 0 } })'); settle(g); text, _ = point(); check('a tilted map says why there are no details', 'not tilted' in text, text); g.keyboard.up('Shift')
    g.evaluate('void testMap.setPitch(0)'); settle(g)
    g.evaluate("() => { const p = document.createElement('div'); p.id = 'panel'; p.style.cssText = 'position:fixed;left:0;top:0;width:1000px;height:850px;background:#fff'; p.innerHTML = '<input id=field>'; document.body.append(p); }")
    text, _ = point(); check('no details over a panel of the page', text == '', text); g.keyboard.up('Shift')
    g.evaluate("document.getElementById('panel').style.cssText = 'position:fixed;left:0;top:800px;background:none'"); g.focus('#field')
    text, _ = point(); check('no details while a text is written', text == '', text); g.keyboard.up('Shift'); g.evaluate("document.getElementById('panel').remove()")
    g.click('#bar button:first-child'); g.wait_for_timeout(300); g.evaluate("window.hidden = 1")
    g.mouse.move(500, 400); g.keyboard.down('Shift'); g.mouse.move(505, 405); g.wait_for_timeout(500); check('no details while traffic is off', note() == '', note()); g.keyboard.up('Shift'); g.click('#bar button:first-child'); g.wait_for_timeout(300)
    check('no errors with the details', not g.bad and not g.evaluate('testErrors'), g.bad + g.evaluate('testErrors'))
    g.evaluate('testToggle("cycling-routes")'); g.wait_for_timeout(1500); settle(g); shot(g, 'close.png'); g.close()

    g = show('at=6,48.6,16.5'); t = time.time(); settle(g); g.evaluate('testToggle("traffic-at")')
    g.wait_for_function("() => ['sk', 'cz', 'hu', 'pl', 'at'].every(c => testMap.queryRenderedFeatures().some(f => f.layer.id.startsWith(`ext:x:traffic-${c}:road`)))", timeout=60000); settle(g); took = time.time() - t
    check('all five countries are drawn within 30 seconds without a graphics card', took < 30 and not g.bad and not g.evaluate('testErrors'), f'{took:.1f} s'); print(f'All countries ready after {took:.1f} s'); shot(g, 'all_countries.png'); g.close()

    # cycling routes while Shift is held
    ON_ROUTE = '''want => { const kinds = ['paved', 'unpaved'].map(k => `ext:x:cycling-routes:${k}`);
      const near = (p, ids) => testMap.queryRenderedFeatures([[p.x - 25, p.y - 25], [p.x + 25, p.y + 25]]).some(f => ids(f.layer.id));
      for (const f of testMap.queryRenderedFeatures().filter(f => kinds.includes(f.layer.id))) for (const c of (f.geometry.type === 'LineString' ? [f.geometry.coordinates] : f.geometry.coordinates).flat()) {
        const p = testMap.project(c); if (p.x < 100 || p.x > 1000 || p.y < 100 || p.y > 750) continue;
        const road = near(p, i => /traffic-.*:open/.test(i)); if (want === 'alone' && !road) return [p.x, p.y, [].concat(typeof f.properties.r === "string" ? JSON.parse(f.properties.r) : f.properties.r)]; } }'''
    ROUTES = {r['id']: r for r in json.loads((MAP / 'data/cycling_routes.geojson').read_text())['routes']}
    g = show('at=12.5,48.155,17.15'); settle(g)
    if not g.evaluate('testVisible["cycling-routes"]'): g.evaluate('testToggle("cycling-routes")'); g.wait_for_timeout(800); settle(g)
    def hold(px, py): g.mouse.move(px - 4, py); g.keyboard.down('Shift'); g.mouse.move(px, py); g.wait_for_timeout(1200); text = note(); return text
    px, py, ids = g.evaluate(ON_ROUTE, 'alone'); text = hold(px, py); shot(g, 'route_details.png'); g.keyboard.up('Shift'); r = ROUTES[ids[0]]
    check('Shift describes a cycling route', all(ROUTES[i]['names']['en'] in text for i in ids) and f"{r['km']:,} km · {r['paved']}% paved" in text and 'vehicles' not in text, (ids, text))
    g.evaluate('testToggle("cycling-routes")'); g.wait_for_timeout(300); text = hold(px, py); g.keyboard.up('Shift'); check('a route that is switched off is not described', 'Cycling route' not in text, text)
    g.evaluate('testToggle("cycling-routes")'); lng, lat = SHARED; g.evaluate(f'void testMap.jumpTo({{ center: [{lng}, {lat}], zoom: 13 }})'); settle(g); text = hold(650, 425); shot(g, 'shared_details.png'); g.keyboard.up('Shift')
    check('where a route and a counted road lie together, both are described', 'Cycling route' in text and 'vehicles a day' in text, text)
    check('no errors with the routes', not g.bad and not g.evaluate('testErrors'), g.bad + g.evaluate('testErrors')); g.close()
    # roads without a count that are probably not busy
    window_text = lambda g: g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.querySelector('.box')?.innerText).find(Boolean) || ''")
    mx, my = guess_line[len(guess_line) // 2]
    g = show(f'at=12.5,{my},{mx}', 'routes/9'); settle(g)
    def point_at(): q = g.evaluate(f'testMap.project([{mx}, {my}])'); return hold(q['x'], q['y'])
    before = point_at(); g.keyboard.up('Shift'); check('estimates start switched off, also for Shift', drawn(g, 'probably-not-busy') == 0 and 'Probably' not in before, before)
    g.evaluate('testToggle("probably-not-busy")'); g.wait_for_timeout(800); settle(g); text = point_at(); shot(g, 'estimates.png'); g.keyboard.up('Shift')
    check('switched on, they are drawn when zoomed in', drawn(g, 'probably-not-busy') > 0)
    check('Shift says that it is an estimate', text.startswith(f'{GUESS_ROAD} · Probably not busy') and 'less than 3,000 vehicles a day' in text and 'Estimate, not counted' in text and 'heavy' not in text, text)
    order = g.evaluate('testMap.getStyle().layers.map(l => l.id)'); check('they lie under the counted roads and the route of the rider', order.index('ext:x:probably-not-busy:guess0') < order.index('ext:x:traffic-sk:open-I-0') and order[-1] == 'route')
    g.evaluate('void testMap.setZoom(10.9)'); settle(g); check('zoomed out they are gone', drawn(g, 'probably-not-busy') == 0)
    g.evaluate('testToggle("probably-not-busy")'); g.click('#bar button:last-child'); shot(g, 'legend_estimates.png'); g.click('button:has-text("Route summary")'); g.wait_for_selector('b:has-text("Last saved version")', timeout=60000); text = window_text(g); shot(g, 'summary_estimates.png')
    km_of = lambda name: float((re.search(name + r'\s+([\d.]+) km', text) or [0, 0])[1])
    check('the summary counts them in a row of their own, also while the layer is off', abs(km_of('Probably not busy') - GUESS_KM) < .3 and .6 < km_of('No count') < 1.4, (GUESS_KM, text))
    check('and not as calm', km_of('Calm') < .3 and text.index('Probably not busy') < text.index('No count'), text)
    check('no errors with the estimates', not g.bad and not g.evaluate('testErrors'), g.bad + g.evaluate('testErrors')); g.close()
    # the same in Austria and Poland, each with its own file
    for country, name in (('austria', None), ('poland', 'County road')):
        f = next(f for f in json.loads((MAP / f'data/estimated_quiet_roads_{country}.geojson').read_text())['features'] if 'm' not in f['properties'] and (not name or not f['properties']['r']) and len(f['geometry']['coordinates']) == 1
                 and 3000 < metres(f['geometry']['coordinates'][0]) < 5000 and (country == 'austria' or f['geometry']['coordinates'][0][0][0] < 16.5))
        l = f['geometry']['coordinates'][0]; mx, my = l[len(l) // 2]
        QUIET_ROUTE['route']['track_points'] = beside(l, 4)
        g = show(f'at=12.5,{my},{mx}', 'routes/9'); settle(g)
        if not g.evaluate('testVisible["probably-not-busy"]'): g.evaluate('testToggle("probably-not-busy")'); g.wait_for_timeout(800); settle(g)
        text = point_at()
        for _ in range(20): # near a border the first look reads the files of both countries
            if not text.startswith('Loading'): break
            g.keyboard.up('Shift'); g.wait_for_timeout(1000); text = point_at()
        shot(g, f'estimates_{country}.png'); g.keyboard.up('Shift')
        check(f'{country}: Shift names the road and says that it is an estimate', text.startswith(f"{name or f['properties']['r']} · Probably not busy") and 'Estimate, not counted' in text, text)
        g.click('#bar button:last-child'); g.click('button:has-text("Route summary")'); g.wait_for_selector('b:has-text("Last saved version")', timeout=60000); text = window_text(g)
        check(f'{country}: the summary finds the estimate', abs(km_of('Probably not busy') - metres(l) / 1000) < .4, (metres(l) / 1000, text))
        check(f'{country}: no errors', not g.bad and not g.evaluate('testErrors'), g.bad + g.evaluate('testErrors')); g.close()
    # the summary of a saved route
    g = show(); settle(g); g.click('#bar button:last-child')
    check('a route that is not saved has no summary', g.is_disabled('button:has-text("Route summary")')); g.close()
    g = show(f'at=11,{y},{x}&privacy_code=abc', 'routes/7/edit'); settle(g); g.click('#bar button:last-child'); g.click('button:has-text("Summary of the saved route")')
    g.wait_for_selector('b:has-text("Last saved version")', timeout=30000); text = window_text(g); shot(g, 'summary.png')
    check('the saved route is read with its privacy code', any(u.endswith('/routes/7.json?privacy_code=abc') for u in g.asked))
    number = lambda name: float((re.search(name + r'\s+([\d.]+) km', text) or [0, 0])[1])
    check('the kilometres on the road and on the path beside it are right', abs(number('Calm') + number('(?<!Very )Busy') + number('Heavy') - ROAD_KM) < .2 and abs(number('Paths and tracks') - ROAD_KM) < .2 and .6 < number('No count') < 1.3, (ROAD_KM, text))
    check('three levels instead of eight colours', not any(n in text for n in ('Quiet', 'Moderate', 'Noticeable', 'Very')), text)
    check('while editing, the window says that unsaved changes are missing', 'Last saved version' in text and 'not saved are not included' in text, text)
    check('the busiest stretches name the road', 'Busiest stretches' in text and 'I/13' in text, text)
    check('the summary hides the other settings but not the day', not g.is_visible('input[type=range]') and not g.is_visible('input[type=checkbox]') and g.is_visible('input[value=WEEKEND]'))
    check('paths and tracks come first', text.index('Paths and tracks') < text.index('Heavy') < text.index('No count'), text)
    mid = [(min(c[k] for c in line) + max(c[k] for c in line)) / 2 for k in (0, 1)]
    INSIDE = 'line => { const w = innerWidth, h = innerHeight; return line.every(c => { const p = testMap.project(c); return p.x > 0 && p.x < w && p.y > 0 && p.y < h; }) }'
    for name, start in (('nearby', ''), ('far away', 'void testMap.jumpTo({ center: [21.5, 49.2], zoom: 13 })'), ('zoomed in beside it', f'void testMap.jumpTo({{ center: [{mid[0] + .15}, {mid[1]}], zoom: 14 }})'), ('zoomed in on it', f'void testMap.jumpTo({{ center: [{mid[0]}, {mid[1]}], zoom: 16 }})'), ('turned', 'void testMap.jumpTo({ center: [18.5, 48.3], zoom: 9, bearing: 130 })')):
        if start: g.evaluate(start); g.wait_for_timeout(500)
        t = time.time(); g.click('button.go')
        g.wait_for_function('([x, y]) => { const c = testMap.project([x, y]), was = window.lastSpot; window.lastSpot = c.x + "," + c.y + testMap.getZoom(); return !testMap.isMoving() && was === window.lastSpot && Math.abs(c.x - innerWidth / 2) < innerWidth * .07 && Math.abs(c.y - innerHeight / 2) < innerHeight * .07 }', arg=mid, timeout=15000, polling=300)
        g.wait_for_timeout(500); z = g.evaluate('testMap.getZoom()')
        check(f'a click on a stretch zooms in on it: {name}', g.evaluate(INSIDE, [c[:2] for c in line]) and z > 11.5 and 'could not be moved' not in window_text(g), (z, window_text(g))); print(f'Map moved, {name}: {time.time() - t:.1f} s'); shot(g, 'stretch.png') if name == 'nearby' else None
    g.evaluate('void testMap.jumpTo({ pitch: 50, bearing: 0 })'); g.wait_for_timeout(300); g.click('button.go'); g.wait_for_timeout(500)
    check('on a tilted map the window says why nothing moves', 'could not be moved' in window_text(g)); g.evaluate('void testMap.setPitch(0)')
    g.evaluate('void testMap.jumpTo({ center: [21.5, 49.2], zoom: 13 })'); g.click('button.go'); g.wait_for_timeout(250); g.mouse.move(400, 600); g.mouse.wheel(0, 100); g.wait_for_timeout(300); a = g.evaluate('testMap.getZoom()'); g.wait_for_timeout(1500)
    check('the rider can take over at any time', abs(a - g.evaluate('testMap.getZoom()')) < .5 and 'could not be moved' not in window_text(g), (a, g.evaluate('testMap.getZoom()')))
    g.check('input[value=WEEKEND]'); g.wait_for_timeout(500); weekend = window_text(g)
    check('the summary follows the day', re.search(r'Heavy\s+[\d.]+ km', text) and re.search(r'Calm\s+[\d.]+ km', weekend) and 'Busiest' not in weekend, weekend); g.check('input[value=AVG]')
    g.click('button:has-text("Back")'); check('back to the settings', g.is_visible('input[type=range]') and 'Last saved version' not in window_text(g))
    check('no errors with the summary', not g.bad and not g.evaluate('testErrors'), g.bad + g.evaluate('testErrors')); g.close()
    g = show(path='routes/7'); settle(g); g.click('#bar button:last-child'); g.click('button:has-text("Route summary")'); g.wait_for_selector('b:has-text("Last saved version")', timeout=30000)
    check('on the page of the route there is no warning about changes', 'not included' not in window_text(g)); g.close()
    g = show('', 'routes/8/edit'); settle(g); g.click('#bar button:last-child'); g.click('button:has-text("Summary of the saved route")'); g.wait_for_selector('p:has-text("could not be read")', timeout=9000)
    check('a route that cannot be read says so', 'answer 404' in window_text(g), window_text(g)); g.close()

    g = show('engine=google'); settle(g); g.click('#bar button:last-child')
    check('the legend explains Google maps', 'do not work on Google maps' in g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.textContent || '').join('')")); g.close()
    g = show('version=2'); g.wait_for_timeout(1500)
    check('an unknown version of the interface switches the extension off', g.evaluate('window.testRegistered === undefined') and not g.bad); g.close()
    g = show(path='embeds'); g.wait_for_timeout(1500)
    check('embedded maps are left alone', g.evaluate('window.testRegistered === undefined')); g.close()
    c.close()

for name, ok, detail in results: print('PASS' if ok else 'FAIL', name, '' if ok else f'-> {detail}')
print(f'{sum(r[1] for r in results)} of {len(results)} checks passed')
sys.exit(not all(r[1] for r in results))

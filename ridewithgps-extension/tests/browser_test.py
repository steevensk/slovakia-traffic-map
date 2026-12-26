"""Loads the extension into Chromium and opens a stand-in for the Ride with GPS planner at its address.

Usage:  CHROME=<path> python tests/browser_test.py <folder maplibre-gl/dist> [folder for pictures]
The test itself answers every request to ridewithgps.com; the road and route files come from the live map. Exit code 1 if any check fails.
"""
import json, os, re, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright

EXT = Path(__file__).resolve().parent.parent
LIB, OUT = Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None
DATA = 'https://steevensk.github.io/slovakia-traffic-map/data/'
results = []
def check(name, ok, detail=''): results.append((name, bool(ok), str(detail)))
def answer(r):
    path = r.request.url.split('ridewithgps.com', 1)[1].split('?')[0]
    if path.startswith('/test/'):
        f = LIB / path[6:]
        return r.fulfill(body=f.read_bytes(), content_type='text/css' if f.suffix == '.css' else 'text/javascript')
    if path in ('/routes/new', '/embeds'): return r.fulfill(body=(EXT / 'tests/stand_in.html').read_text(), content_type='text/html')
    r.fulfill(status=404, body='')

with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
    c = p.chromium.launch_persistent_context(profile, headless=False, executable_path=os.environ.get('CHROME'), viewport={'width': 1300, 'height': 850},
        args=['--headless=new', f'--disable-extensions-except={EXT}', f'--load-extension={EXT}', '--use-angle=swiftshader', '--proxy-bypass-list=ridewithgps.com', '--host-resolver-rules=MAP ridewithgps.com ~NOTFOUND', '--enable-unsafe-swiftshader'])
    c.route('https://ridewithgps.com/**', answer)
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
    check('all countries but Austria start switched on, as on the map', g.evaluate('testVisible') == {'cycling-routes': True, 'traffic-sk': True, 'traffic-cz': True, 'traffic-hu': True, 'traffic-pl': True, 'traffic-at': False}, g.evaluate('testVisible'))
    order = g.evaluate('testMap.getStyle().layers.map(l => l.id)')
    check('our layers lie below the route of the rider', order[-1] == 'route', order[-2:])
    shot(g, 'overview.png')
    g.evaluate('testToggle("cycling-routes")'); g.wait_for_timeout(300)
    check('a layer can be switched off', drawn(g, 'cycling-routes') == 0)
    g.click('#bar button:last-child')
    text = g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.textContent || '').join('')")
    check('the button opens the legend with colours and link', all(s in text for s in ('Very quiet', 'over 20,000', 'dashed: unpaved', 'Full map and sources')) and 'Google' not in text, text[-200:])
    link = g.evaluate("() => [...document.body.children].map(e => e.shadowRoot?.querySelector('a')?.href).find(Boolean)")
    check('the link opens the map at the same place, one zoom level higher', re.search(r'#map=10/48\.75\d*/19\.40\d*$', link), link)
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
    check('"Busy roads only" hides blue and green roads', busy and not QUIET & set(busy) and {k: v for k, v in weekend.items() if k not in QUIET} == busy, (weekend, busy))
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
    for turn in ('testMap.setBearing(40)', 'testMap.setPadding({ left: 300 })', 'testMap.setZoom(11)'):
        g.evaluate(turn); settle(g); g.wait_for_timeout(300)
        if 'Zoom' in turn: g.evaluate('testMap.setBearing(0)')
        spot = g.evaluate(ON_ROAD.replace('sk:open', 'sk:road') if 'Zoom' in turn else ON_ROAD); g.mouse.move(spot[0] - 5, spot[1]); g.keyboard.down('Shift'); g.mouse.move(spot[0], spot[1]); g.wait_for_timeout(500); text = note(); g.keyboard.up('Shift')
        check(f'the right road after {turn}', text.startswith(f'{spot[3]}/{spot[2]} ·'), (spot, text))
    g.evaluate('testMap.jumpTo({ zoom: 12.5, bearing: 0, pitch: 50, padding: { left: 0 } })'); settle(g); text, _ = point(); check('a tilted map says why there are no details', 'not tilted' in text, text); g.keyboard.up('Shift')
    g.evaluate('testMap.setPitch(0)'); settle(g)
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

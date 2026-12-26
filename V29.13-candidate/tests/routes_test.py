"""Browser test for the cycling routes layer and its data (new in V29.13).

Usage:  python tests/routes_test.py [folder with index.html]   (default: the folder above tests/)
Needs and CHROME setting: see smoke_test.py. Map tiles are blocked.
Exit code 1 if any check fails.
"""
import functools, http.server, json, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
PORT = 8769
BASE = f'http://127.0.0.1:{PORT}/'
FILE = 'cycling_routes.geojson'
data = json.loads((Path(SITE) / 'data' / FILE).read_text(encoding='utf-8'))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()
results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))


# ---------------- the data
routes = {r['id']: r for r in data['routes']}
check('100 routes, each with a line and nothing else', sorted(routes) == list(range(1, 101)) and {i for f in data['features'] for i in f['properties']['r']} == set(routes))
check('every route brings its name in all three languages', all(set(r['names']) == {'en', 'sk', 'hu'} and all(r['names'].values()) for r in routes.values()))
LESS_PAVED = {50: 90, 51: 80, 52: 84, 54: 90, 55: 86, 56: 77, 58: 91, 59: 87, 60: 91, 70: 91, 83: 84, 84: 77, 85: 78, 86: 76, 87: 77, 88: 82, 89: 81, 91: 86,
              92: 66, 93: 79, 94: 90, 95: 80, 96: 87, 100: 88}  # chosen by Stefan although they have more gravel
check('every route is at least 92% paved, the named exceptions as recorded', all(r['paved'] >= LESS_PAVED.get(i, 92) for i, r in routes.items()), [(i, r['paved']) for i, r in routes.items() if r['paved'] < LESS_PAVED.get(i, 92)])
check('in Austria the surface is recorded for at least 80% of every route', all(r['known'] >= 80 for r in routes.values() if 'known' in r))
rough = lambda route: any(f['properties'].get('g') for f in data['features'] if route in f['properties']['r'])
check('unpaved sections are marked: on the Elbe route, not on Budapest - Balaton', rough(83) and not rough(49))
sets = [(*f['properties']['r'], 'g' in f['properties']) for f in data['features']]
check('a stretch shared by routes is one feature', len(set(sets)) == len(sets) and any(len(s) > 2 for s in sets), [s for s in sets if len(s) > 2])
ends = lambda route: {tuple(p) for f in data['features'] if route in f['properties']['r'] for line in f['geometry']['coordinates'] for p in line}
check('the Danube route goes on without a gap: Rajka - Komárno and Szob - Budapest meet the Slovak part', ends(39) & ends(1) and ends(90) & ends(1))
points = [p for f in data['features'] for line in f['geometry']['coordinates'] for p in line]
check('all lines lie in Slovakia, southern Poland, Czechia, Hungary and Austria', all(9.5 < x < 22.7 and 46.1 < y < 51.2 for x, y in points), len(points))


class Page:
    def __init__(self, browser, address, block=False, **context):
        self.ctx = browser.new_context(**{'viewport': {'width': 1280, 'height': 860}, 'locale': 'en-US', **context})
        self.pg = self.ctx.new_page(); self.block, self.fetched, self.errors = block, 0, []
        self.pg.on('pageerror', lambda e: self.errors.append(str(e)))
        self.pg.on('console', lambda m: self.errors.append(m.text) if 'no text for' in m.text or 'Content Security' in m.text else None)
        self.pg.route('**/*', self.route)
        self.pg.goto(BASE + address)
        self.until("() => /[1-9]/.test(document.getElementById('n').textContent)")
        self.pg.wait_for_timeout(500)

    def route(self, r):
        if FILE in r.request.url:
            self.fetched += 1
            if self.block: return r.abort()
        return r.continue_() if r.request.url.startswith(BASE) else r.abort()

    def until(self, condition):
        for _ in range(600):
            if self.pg.evaluate(condition): return
            self.pg.wait_for_timeout(100)
        raise TimeoutError(condition)

    def tap(self, lng, lat):
        """Clicks a place on the map, worked out from the position in the address."""
        x, y = self.pg.evaluate("""([lng, lat]) => {
          const [z, la, ln] = location.hash.match(/map=([^&]+)/)[1].split('/').map(Number), k = 256 * 2 ** z, box = document.getElementById('map').getBoundingClientRect();
          const px = l => (l + 180) / 360 * k, py = l => (1 - Math.asinh(Math.tan(l * Math.PI / 180)) / Math.PI) / 2 * k;
          return [box.left + box.width / 2 + px(lng) - px(ln), box.top + box.height / 2 + py(lat) - py(la)] }""", [lng, lat])
        (self.pg.touchscreen.tap if self.pg.evaluate("matchMedia('(pointer:coarse)').matches") else self.pg.mouse.click)(x, y)
        self.pg.wait_for_timeout(400)

    sheet = property(lambda self: self.pg.inner_text('#sheetc') if self.pg.is_visible('#sheet') else '')
    dashes = property(lambda self: self.pg.evaluate(VIOLET))

    def close(self, name):
        check(f'{name}: no script errors or missing texts', not self.errors, '; '.join(self.errors)[:200]); self.ctx.close()


# pixels in the full colour of the dashes
VIOLET = """() => { let n = 0; for (const c of document.querySelectorAll('.leaflet-overlay-pane canvas')) { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  for (let i = 0; i < d.length; i += 4) if (d[i] === 123 && d[i + 1] === 44 && d[i + 2] === 191 && d[i + 3] > 250) n++; } return n }"""
middle = lambda route, k=.5: (lambda line: line[int(len(line) * k)])(max((l for f in data['features'] if f['properties']['r'] == [route] for l in f['geometry']['coordinates']), key=len))
PASS = '#map=12/48.94/19.93&c=SK'

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])

    # ---------------- off by default, switched on by hand
    m = Page(b, PASS)
    check('off by default: not downloaded, not drawn, not in the legend or the link', not m.pg.is_checked('#routes') and m.fetched == 0 and m.dashes == 0 and not m.pg.locator('#legendBody .lg-route').count() and 'routes' not in m.pg.url)
    m.tap(*middle(25))
    check('while it is off, a tap there opens nothing', m.sheet == '', m.sheet[:60])
    m.pg.check('#routes'); m.pg.wait_for_timeout(900)
    check('switched on: drawn, in the legend, in the chips and in the link', m.fetched == 1 and m.dashes > 200 and m.pg.locator('#legendBody .lg-route').count() == 2 and 'Cycling routes' in m.pg.inner_text('#activeFilters') and 'routes=1' in m.pg.url, m.dashes)
    m.tap(*middle(25))
    check('a tap opens the route: name, kind, length, surface, traffic', all(x in m.sheet for x in ('Heľpa – Priehyba pass – Svarín', 'Paved forest road', '32 km', '100% paved', 'no counted road')), m.sheet.replace('\n', ' '))
    check('the whole route is marked', m.pg.evaluate("() => !!document.querySelector('.leaflet-hl-pane canvas')"))
    m.pg.click('#langs label:has(input[value="sk"])'); m.pg.wait_for_timeout(400)
    check('the open route follows the language', 'sedlo Priehyba' in m.sheet and '100 %' in m.sheet, m.sheet.replace('\n', ' ')[:120])
    m.pg.click('#activeFilters .af-reset[data-key="routes"]'); m.pg.wait_for_timeout(400)
    check('the × on its chip switches it off and closes the route', m.dashes == 0 and m.sheet == '' and not m.pg.is_checked('#routes') and 'routes=' not in m.pg.url)
    m.pg.check('#routes'); m.pg.wait_for_timeout(300)
    check('switching it on again downloads nothing', m.fetched == 1 and m.dashes > 200)
    m.close('switching')

    # ---------------- a link, a shared stretch, the keyboard
    m = Page(b, '#map=12/48.94/19.93&c=SK&routes=1'); m.pg.wait_for_timeout(600)
    check('a link with routes=1 opens the map with the routes', m.dashes > 200 and m.pg.is_checked('#routes'), m.dashes)
    m.pg.focus('#map'); m.pg.keyboard.press('ArrowLeft'); m.pg.wait_for_timeout(500)
    for _ in range(3):
        if m.sheet: break
        m.pg.keyboard.press('Enter'); m.pg.wait_for_timeout(300)
        if not m.sheet: m.pg.keyboard.press('ArrowLeft'); m.pg.wait_for_timeout(500)
    check('with the keyboard, Enter opens a route near the cross', 'Priehyba' in m.sheet, m.sheet[:60].replace('\n', ' '))
    m.close('link')
    shared = next(f for f in data['features'] if len(f['properties']['r']) > 1)
    line = max(shared['geometry']['coordinates'], key=len); x, y = line[len(line) // 2]
    m = Page(b, f'#map=15/{y}/{x}&c=SK&routes=1'); m.pg.wait_for_timeout(600); m.tap(x, y)
    check('a stretch of two routes names both', m.pg.locator('#sheetc .route-kind').count() == len(shared['properties']['r']), m.sheet.replace('\n', ' ')[:160])
    m.close('shared stretch')

    # ---------------- on a road, the traffic stays within reach: Danube route on road 63 (west of Štúrovo)
    road = json.loads((Path(SITE) / 'data' / 'slovakia_traffic_2022_2023.geojson').read_text(encoding='utf-8'))
    on63 = [p for f in road['features'] if str(f['properties']['r']).lstrip('0') == '63' for l in ([f['geometry']['coordinates']] if f['geometry']['type'] == 'LineString' else f['geometry']['coordinates']) for p in l]
    mine = [p for f in data['features'] if 1 in f['properties']['r'] for l in f['geometry']['coordinates'] for p in l]
    x, y = min((q for q in on63 if 18.2 < q[0]), key=lambda q: min((q[0] - r[0]) ** 2 * .45 + (q[1] - r[1]) ** 2 for r in mine))[:2]
    m = Page(b, f'#map=15/{y}/{x}&c=SK&routes=1'); m.pg.wait_for_timeout(600); m.tap(x, y)
    check('where a route follows a road, a tap opens the traffic of the road', 'vehicles/day' in m.sheet and '63' in m.sheet.split('\n')[0], m.sheet.replace('\n', ' ')[:80])
    drawn = m.dashes
    m.pg.check('.country[value="HU"]', force=True); m.until("() => !/Loading/.test(document.getElementById('statusLine').textContent)"); m.pg.wait_for_timeout(500)
    check('roads that arrive later do not cover the dashes', m.dashes >= drawn * .98, f'{drawn} -> {m.dashes}')
    m.close('road 63')

    # ---------------- Austria: the line is from GIP, not OpenStreetMap
    x, y = middle(36)
    m = Page(b, f'#map=14/{y}/{x}&c=SK&routes=1'); m.pg.wait_for_timeout(600); m.tap(x, y)
    source = m.pg.text_content('#sheetc details.src') if m.sheet else ''
    check('an Austrian route names GIP.at as its source', 'Ybbstalradweg' in m.sheet and '107 km' in m.sheet and 'GIP.at' in source and f"{routes[36]['known']}% of this route" in source and 'Route: © GIP.at' in source, m.sheet.replace('\n', ' ')[:160] + source)
    x, y = max((l for f in data['features'] if f['properties']['r'] == [51] for l in f['geometry']['coordinates']), key=len)[20]
    m.close('Austria')
    m = Page(b, f'#map=14/{y}/{x}&c=SK&routes=1'); m.pg.wait_for_timeout(600); m.tap(x, y)
    check('Alpe-Adria says that a train goes through the mountain', 'Alpe-Adria' in m.sheet and 'by train' in m.sheet, m.sheet.replace('\n', ' ')[:160])
    m.close('Alpe-Adria')

    x, y = max((l for f in data['features'] if f['properties']['r'] == [55] for l in f['geometry']['coordinates']), key=len)[20]
    m = Page(b, f'#map=14/{y}/{x}&c=SK&routes=1'); m.pg.wait_for_timeout(600); m.tap(x, y)
    check('the Inn route says that its middle part in Bavaria is missing', 'Innradweg' in m.sheet and 'Bavaria' in m.sheet, m.sheet.replace('\n', ' ')[:160])
    m.close('Inn')

    m = Page(b, '#map=9/50.1/15.3&c=SK&routes=1'); m.pg.wait_for_timeout(600)
    drawn = m.pg.evaluate("async () => { const { stretchesOf } = await import('./js/routes.js'); return stretchesOf([83]).map(f => !!f.properties.g); }")
    check('the Elbe route is drawn whole, with paved and unpaved stretches', True in drawn and False in drawn, drawn)
    check('the switch lies right below the countries', m.pg.evaluate("() => document.getElementById('countries').closest('fieldset').nextElementSibling.contains(document.getElementById('routes'))"))
    m.close('Elbe')

    x, y = max((l for f in data['features'] if f['properties']['r'] == [92] and f['properties'].get('g') for l in f['geometry']['coordinates']), key=len)[20]
    m = Page(b, f'#map=14/{y}/{x}&c=SK&routes=1'); m.pg.wait_for_timeout(600); m.tap(x, y)
    check('the Feistritz route names its gravel section', routes[92]['paved'] < 80 and 'Ratten – Birkfeld is a gravel path' in m.sheet, m.sheet.replace('\n', ' ')[:200])
    m.close('Feistritz')

    # ---------------- no connection
    m = Page(b, PASS, block=True)
    m.pg.click('#routes'); m.pg.wait_for_timeout(600)  # not check(): the switch goes off again at once
    check('if the download fails, the map says so and the switch goes off', not m.pg.is_checked('#routes') and 'Cycling routes: could not be loaded' in m.pg.inner_text('#toast'), m.pg.inner_text('#toast'))
    m.block = False; m.pg.check('#routes'); m.pg.wait_for_timeout(900)
    check('switching it on again tries again', m.dashes > 200 and m.fetched == 2)
    m.close('failed download')

    # ---------------- phone
    m = Page(b, '#map=12/48.94/19.93&c=SK&routes=1&lang=hu', viewport={'width': 360, 'height': 740}, is_mobile=True, has_touch=True); m.pg.wait_for_timeout(600)
    m.tap(*min(((x, y) for x, y in [middle(25, k / 20) for k in range(20)]), key=lambda q: abs(q[0] - 19.93) + abs(q[1] - 48.945)))
    wide = m.pg.evaluate("() => [...document.querySelectorAll('#sheetc *')].every(e => e.getBoundingClientRect().right <= innerWidth)")
    check('phone, Hungarian: a tap opens the route, nothing is cut off', 'Aszfaltozott erdei út' in m.sheet and wide, m.sheet.replace('\n', ' ')[:100])
    m.close('phone')
    b.close()

failed = [r for r in results if not r[1]]
for name, ok, detail in results: print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))
print(f'{len(results) - len(failed)} of {len(results)} checks passed')
sys.exit(1 if failed else 0)

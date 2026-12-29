"""Browser test for the layer "Probably not busy" and its data (new in V29.16).

Usage:  python tests/estimates_test.py [folder with index.html]   (default: the folder above tests/)
Needs and CHROME setting: see smoke_test.py. Map tiles are blocked.
Exit code 1 if any check fails.
"""
import functools, http.server, json, math, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
PORT = 8771
BASE = f'http://127.0.0.1:{PORT}/'
FILE = 'estimated_quiet_roads.geojson'
read = lambda name: json.loads((Path(SITE) / 'data' / name).read_text(encoding='utf-8'))
data = read(FILE)['features']
MORE = {'AT': 'estimated_quiet_roads_austria.geojson', 'PL': 'estimated_quiet_roads_poland.geojson'}  # own files since V29.17-c3
more = {c: read(f)['features'] for c, f in MORE.items()}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()
results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))


# ---------------- the data
def km(line):
    return sum(math.hypot((x2 - x1) * math.cos(math.radians(y1)), y2 - y1) * 111.2 for (x1, y1), (x2, y2) in zip(line, line[1:]))
total = {c: sum(km(l) for f in data if f['properties']['c'] == c for l in f['geometry']['coordinates']) for c in ('SK', 'CZ')}
check('Slovakia and Czechia, about the expected length', 4000 < total['SK'] < 4900 and 22000 < total['CZ'] < 25500, total)
check('no number that could be taken for a count: only country, road and the remote mark', all(set(f['properties']) <= {'c', 'r', 'm'} for f in data))
check('all lines lie in the two countries', all(12 < x < 22.7 and 47.7 < y < 51.1 for f in data for l in f['geometry']['coordinates'] for x, y in l))
cell = lambda x, y: (round(x * 2000), round(y * 3000))  # about 35 m
counted = {}
for name, road in (('slovakia_traffic_2022_2023', 'r'), ('czech_traffic_2025', 'road')):
    for f in json.loads((Path(SITE) / 'data' / f'{name}.geojson').read_text(encoding='utf-8'))['features']:
        g = f['geometry']
        for l in [g['coordinates']] if g['type'] == 'LineString' else g['coordinates']:
            for p in l: counted.setdefault(str(f['properties'][road]).lstrip('0'), set()).add(cell(*p[:2]))
points = [(f['properties']['r'], cell(*p)) for f in data for l in f['geometry']['coordinates'] for p in l[1:-1]]
double = sum(c in counted.get(r, ()) for r, c in points) / len(points)
check('no estimate on a stretch that has a count', double < .005, f'{double:.2%} of the points')

for c, (low, high), box in (('AT', (10800, 12000), (9.5, 46.3, 17.2, 49.1)), ('PL', (10200, 11500), (14.7, 49, 23.7, 52))):
    length = sum(km(l) for f in more[c] for l in f['geometry']['coordinates'])
    check(f'{c}: about the expected length', low < length < high, round(length))
    check(f'{c}: only country, road and the remote mark, all inside the country', all(set(f['properties']) <= {'c', 'r', 'm'} and f['properties']['c'] == c for f in more[c])
          and all(box[0] < x < box[2] and box[1] < y < box[3] for f in more[c] for l in f['geometry']['coordinates'] for x, y in l))
    taken = set()
    for name in [d['file'] for d in read('manifest.json')['datasets'] if d['file'].startswith({'AT': 'austria', 'PL': 'poland'}[c])]:
        for f in read(name)['features']:
            g = f['geometry']
            for l in [g['coordinates']] if g['type'] == 'LineString' else g['coordinates']:
                for a, b in zip(l, l[1:]):
                    n = max(1, int(km([a[:2], b[:2]]) / .02))
                    taken.update(cell(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1))
    points = [cell(*p) for f in more[c] for l in f['geometry']['coordinates'] for p in l[1:-1]]
    double = sum(p in taken for p in points) / len(points)
    check(f'{c}: hardly any estimate on a stretch that has a count', double < .01, f'{double:.2%} of the points')

m = read('manifest.json')
check('an older saved copy of the program can still read the manifest', isinstance(m['estimates'], dict) and m['estimates']['file'] == FILE and m['estimates']['sha256'])


class Page:
    def __init__(self, browser, address, block=False, **context):
        self.ctx = browser.new_context(**{'viewport': {'width': 1280, 'height': 860}, 'locale': 'en-US', 'color_scheme': 'light', **context})
        self.pg = self.ctx.new_page(); self.block, self.fetched, self.errors, self.files = block, 0, [], set()
        self.pg.on('pageerror', lambda e: self.errors.append(str(e)))
        self.pg.on('console', lambda m: self.errors.append(m.text) if 'no text for' in m.text or 'Content Security' in m.text else None)
        self.pg.route('**/*', self.route)
        self.pg.goto(BASE + address)
        self.until("() => /[1-9]/.test(document.getElementById('n').textContent)")
        self.pg.wait_for_timeout(500)

    def route(self, r):
        self.files |= {c for c, f in {'SKCZ': FILE, **MORE}.items() if f'/{f}?' in r.request.url}
        if FILE in r.request.url:
            self.fetched += 1
            if self.block: return r.abort()
        return r.continue_() if r.request.url.startswith(BASE) else r.abort()

    def until(self, condition):
        for _ in range(600):  # not wait_for_function(): the map's security policy blocks it
            if self.pg.evaluate(condition): return
            self.pg.wait_for_timeout(100)
        raise TimeoutError(condition)

    def settle(self): self.pg.wait_for_timeout(700)

    def tap(self, lng, lat):
        """Clicks a place on the map, worked out from the position in the address."""
        x, y = self.pg.evaluate("""([lng, lat]) => {
          const [z, la, ln] = location.hash.match(/map=([^&]+)/)[1].split('/').map(Number), k = 256 * 2 ** z, box = document.getElementById('map').getBoundingClientRect();
          const px = l => (l + 180) / 360 * k, py = l => (1 - Math.asinh(Math.tan(l * Math.PI / 180)) / Math.PI) / 2 * k;
          return [box.left + box.width / 2 + px(lng) - px(ln), box.top + box.height / 2 + py(lat) - py(la)] }""", [lng, lat])
        (self.pg.touchscreen.tap if self.pg.evaluate("matchMedia('(pointer:coarse)').matches") else self.pg.mouse.click)(x, y)
        self.pg.wait_for_timeout(400)

    sheet = property(lambda self: self.pg.inner_text('#sheetc') if self.pg.is_visible('#sheet') else '')
    lines = property(lambda self: self.pg.evaluate("() => import('./js/estimates.js').then(m => { let n = 0; m.eachEstimate(() => n++); return n; })"))

    def close(self, name):
        check(f'{name}: no script errors or missing texts', not self.errors, '; '.join(self.errors)[:200]); self.ctx.close()


def place(country, remote, numbered=True):
    """The middle of a long line, far from its ends."""
    data = more.get(country) or globals()['data']
    line = max((l for f in data if bool(f['properties']['r']) == numbered and f['properties']['c'] == country and ('m' in f['properties']) == remote for l in f['geometry']['coordinates']), key=len)
    f = next(f for f in data if line in f['geometry']['coordinates'])
    return *line[len(line) // 2], f['properties']['r']


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])
    x, y, road = place('SK', False)
    view = f'#map=13/{y}/{x}&c=SK'

    # ---------------- off by default, switched on by hand
    m = Page(b, view)
    check('off by default: not downloaded, not in the legend or the link', not m.pg.is_checked('#estimates') and m.fetched == 0 and m.lines == 0 and not m.pg.locator('#legendBody .lg-estimate').count() and 'est' not in m.pg.url)
    m.tap(x, y); check('while it is off, a tap there opens nothing', m.sheet == '', m.sheet[:60])
    before = m.pg.inner_text('#km')
    m.pg.check('#estimates'); m.until("() => import('./js/estimates.js').then(m => { let n = 0; m.eachEstimate(() => n++); return n > 0; })"); m.settle()
    check('switched on: drawn, in the legend, the chips and the link', m.fetched == 1 and m.pg.locator('#legendBody .lg-estimate').count() == 1 and 'Probably not busy' in m.pg.inner_text('#activeFilters') and 'est=1' in m.pg.url)
    check('the estimates do not change the numbers of the counted roads', m.pg.inner_text('#km') == before)
    m.tap(x, y)
    check('a tap says that it is an estimate, with the limit and no other number', road in m.sheet.split('\n')[0] and 'Likely less than 3,000 vehicles a day' in m.sheet and 'Estimate, not counted' in m.sheet and 'more remote' not in m.sheet, m.sheet.replace('\n', ' '))
    m.pg.click('#langs label:has(input[value="hu"])'); m.settle()
    check('the open road follows the language', 'Becslés, nem számlálás' in m.sheet, m.sheet.replace('\n', ' '))
    m.pg.evaluate("document.getElementById('strength').value = 50; document.getElementById('strength').dispatchEvent(new Event('input', { bubbles: true }))"); m.settle()
    faded = m.pg.evaluate("() => import('./js/estimates.js').then(m => { let o; m.eachEstimate(l => { o = l.options.opacity; }); return o; })")
    check('the slider for the traffic lines fades them too', abs(faded - .45) < .01, faded)
    m.pg.click('.leaflet-control-zoom-out'); m.settle()
    check('at zoom 12 they are still there', m.lines > 0 and 'map=12/' in m.pg.url, m.lines)
    m.pg.click('.leaflet-control-zoom-out'); m.settle()
    check('at zoom 11 they are gone and the open road is closed', m.lines == 0 and m.sheet == '', m.lines)
    m.pg.click('#activeFilters .af-reset[data-key="estimates"]'); m.settle()
    m.pg.check('#estimates'); m.settle()
    check('switched on while zoomed out, the map says to zoom in', 'nagyításkor' in m.pg.inner_text('#toast') and m.fetched == 1, m.pg.inner_text('#toast'))
    m.close('switching')

    # ---------------- country, class, a remote road, the keyboard
    x, y, road = place('CZ', True)
    m = Page(b, f'#map=13/{y}/{x}&c=CZ&est=1'); m.settle(); m.tap(x, y)
    check('a remote Czech road says so', f'III/{road}' in m.sheet and 'more remote' in m.sheet, m.sheet.replace('\n', ' '))
    m.pg.keyboard.press('Escape'); m.pg.focus('#map'); m.pg.keyboard.press('Enter'); m.settle()
    check('with the keyboard, Enter opens a line near the cross', m.sheet != '')
    m.pg.locator('.cat[value="III"]').uncheck(force=True); m.settle()
    check('they are class III roads: that switch hides them', m.lines == 0)
    m.pg.locator('.cat[value="III"]').check(force=True); m.settle(); shown = m.lines
    m.pg.locator('.country[value="SK"]').check(force=True); m.pg.locator('.country[value="CZ"]').uncheck(force=True); m.settle()
    check('they follow the country switches', shown > 5000 and 0 < m.lines < 2500, (shown, m.lines))
    m.close('filters')

    # ---------------- a counted road stays within reach where the two meet, also with the cycling routes
    x, y, road = place('SK', False)
    m = Page(b, f'#map=13/{y}/{x}&c=SK&est=1&routes=1'); m.settle()
    order = m.pg.evaluate("""() => import('./js/maplayers.js').then(m => { const kinds = []; for (let o = m.roadCanvas()._drawFirst; o; o = o.next) { const f = o.layer.feature;
      const k = f?.n ? 'road' : f?.properties.c ? 'estimate' : 'route'; if (kinds.at(-1) !== k) kinds.push(k); } return kinds; })""")
    check('order from below: band of the routes, estimates, counted roads, line of the routes', order == ['route', 'estimate', 'road', 'route'], order)
    m.close('order')

    # ---------------- Austria and Poland: own files, each downloaded only with its country (V29.17-c3)
    x, y, road = place('AT', False)
    m = Page(b, f'#map=13/{y}/{x}&c=SK&est=1'); m.settle()
    check('without Austria and Poland, only the file of Slovakia and Czechia is downloaded', m.files == {'SKCZ'}, m.files)
    m.pg.locator('.country[value*="ATN"]').check(force=True)
    m.until("() => import('./js/estimates.js').then(m => { let n = 0; m.eachEstimate(l => n += l.feature.properties.c === 'AT'); return n > 0; })"); m.settle()
    check('switching Austria on downloads its file', m.files == {'SKCZ', 'AT'}, m.files)
    m.tap(x, y)
    check('an Austrian L road opens as class II, like the counted ones', f'{road} · Class II' in m.sheet and 'Likely less than 3,000' in m.sheet and '98 of 100' in m.sheet, m.sheet.replace('\n', ' '))
    m.pg.locator('.cat[value="II"]').uncheck(force=True); m.settle()
    check('the class II switch hides it', m.sheet == '' and m.pg.evaluate("() => import('./js/estimates.js').then(m => { let n = 0; m.eachEstimate(l => n += l.feature.properties.c === 'AT'); return n; })") == 0)
    m.close('Austria')
    for numbered in (True, False):
        x, y, road = place('PL', False, numbered)
        m = Page(b, f'#map=13/{y}/{x}&c=PL&est=1'); m.settle(); m.tap(x, y)
        check(f'a Polish county road {"with" if numbered else "without"} a number names its own check', 'County road' in m.sheet and road in m.sheet and 'no national count' in m.sheet and m.files == {'PL'}, m.sheet.replace('\n', ' '))
        m.close('Poland')

    # ---------------- no connection
    m = Page(b, view, block=True)
    m.pg.click('#estimates'); m.settle()  # not check(): the switch goes off again at once
    check('if the download fails, the map says so and the switch goes off', not m.pg.is_checked('#estimates') and 'Probably not busy: could not be loaded' in m.pg.inner_text('#toast'), m.pg.inner_text('#toast'))
    m.block = False; m.pg.check('#estimates'); m.settle()
    check('switching it on again tries again', m.lines > 0 and m.fetched == 2)
    m.close('failed download')

    # ---------------- phone, dark, in every language
    for code in ('en', 'sk', 'hu'):
        x, y, road = place('SK', True)
        m = Page(b, f'#map=14/{y}/{x}&c=SK&est=1&lang={code}', viewport={'width': 360, 'height': 740}, is_mobile=True, has_touch=True, color_scheme='dark'); m.settle()
        m.tap(x, y)
        wide = m.pg.evaluate("() => [...document.querySelectorAll('#sheetc *')].every(e => e.getBoundingClientRect().right <= innerWidth)")
        low = m.pg.evaluate("""() => { const rgb = c => c.match(/[\\d.]+/g).map(Number), lum = c => rgb(c).slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
          const s = getComputedStyle(document.querySelector('.estimate-kind')), [a, b] = [lum(s.color), lum(s.backgroundColor)].sort((p, q) => q - p); return (a + .05) / (b + .05); }""")
        check(f'phone, dark, {code}: a tap opens the road, readable and not cut off', road in m.sheet and wide and low >= 4.5, (m.sheet.replace('\n', ' ')[:80], low))
        m.close(f'phone {code}')
    b.close()

failed = [r for r in results if not r[1]]
for name, ok, detail in results: print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))
print(f'{len(results) - len(failed)} of {len(results)} checks passed')
sys.exit(1 if failed else 0)

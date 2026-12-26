"""Browser test for loading, links, errors and the security policy (new in V29.6).

Usage:  python tests/loading_test.py [folder with index.html]   (default: the folder above tests/)
Needs and CHROME setting: see smoke_test.py. Map tiles are blocked and town search is answered here.
Exit code 1 if any check fails.
"""
import functools, http.server, json, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
PORT = 8766
BASE = f'http://127.0.0.1:{PORT}/'
DATA = Path(SITE) / 'data'
LOADED = "() => /loaded from/.test(document.getElementById('statusLine')?.textContent)"
AUSTRIA = '.country[value^="AT"]'
# Slovakia only: the smallest country, so each page opens fast.
SK = '#map=9/48.7/19.5&c=SK'


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))


def wait_until(pg, condition, seconds=60):
    """Not wait_for_function: some Playwright versions run it with eval, which the page's security policy refuses."""
    for _ in range(seconds * 10):
        try:
            if pg.evaluate(condition): return
        except Exception as e:  # the page is reloading
            if 'navigat' not in str(e) and 'context' not in str(e): raise
        pg.wait_for_timeout(100)
    raise TimeoutError(condition)


class Page:
    """An open map. `fetched` lists the data files it asked for; `special` maps part of a URL to a handler."""
    def __init__(self, browser, address='', special=None, wait=LOADED, **context):
        self.ctx = browser.new_context(viewport={'width': 1280, 'height': 860}, **context)
        self.pg = self.ctx.new_page()
        self.special, self.fetched, self.errors, self.refused = special or {}, [], [], []
        self.pg.on('pageerror', lambda e: self.errors.append(str(e)))
        self.pg.on('console', lambda m: self.refused.append(m.text) if 'Content Security Policy' in m.text else None)
        self.pg.route('**/*', self.route)
        self.pg.goto(BASE + address)
        if wait: wait_until(self.pg, wait)
        self.pg.wait_for_timeout(300)

    def route(self, r):
        url = r.request.url
        if '/data/' in url: self.fetched.append(url.split('/data/')[1].split('?')[0])
        for part, handler in self.special.items():
            if part in url: return handler(r)
        if url.startswith(BASE): return r.continue_()
        if 'nominatim' in url: return r.fulfill(status=200, content_type='application/json', body='[]')
        return r.abort()

    notice = property(lambda self: self.pg.inner_text('#notice') if self.pg.is_visible('#notice') else '')
    sections = property(lambda self: self.pg.inner_text('#n'))
    toast = property(lambda self: self.pg.inner_text('#toast') if self.pg.evaluate("document.getElementById('toast').classList.contains('show')") else '')

    def close(self, name):
        check(f'{name}: no script errors, nothing refused by the security policy', not self.errors and not self.refused, '; '.join(self.errors + self.refused)[:200])
        self.ctx.close()


def changed(file, change):
    """A handler that serves a data file after change(features) altered it."""
    def handler(r):
        d = json.loads((DATA / file).read_text(encoding='utf-8'))
        change(d['features'])
        r.fulfill(status=200, content_type='application/json', body=json.dumps(d))
    return handler


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])

    # ---------------- what is downloaded, and when
    held = []
    m = Page(b, special={'czech_traffic': held.append}, wait=None)
    for _ in range(100):
        if held: break
        m.pg.wait_for_timeout(100)
    wait_until(m.pg, "() => (document.getElementById('statusList').textContent.match(/ sections/g) || []).length === 3")
    done = m.pg.evaluate("parseInt(document.querySelector('#notice .pct').textContent)")
    check('while loading, the map says so with the share that has arrived', 'Loading traffic data…' in m.notice and 45 < done < 60, m.notice)
    check('while loading, the legend and the filters are already there', m.pg.locator('#legendBody .lg-bands').count() == 1 and m.pg.locator('.country').count() == 5)
    held[0].continue_()
    wait_until(m.pg, LOADED)
    check('the loading message goes away', m.notice == '', m.notice)
    check('Austria is not downloaded at the start', not any('austria' in f for f in m.fetched) and 'coverage.geojson' not in m.fetched, ', '.join(m.fetched))
    before = m.sections
    m.pg.check(AUSTRIA, force=True)
    wait_until(m.pg, f"() => document.getElementById('n').textContent !== '{before}'")
    check('switching Austria on downloads and shows it', sum('austria' in f for f in m.fetched) == 5 and 'coverage.geojson' in m.fetched and '5 countries' in m.pg.inner_text('#statusLine'), m.pg.inner_text('#statusLine'))
    n = len(m.fetched)
    m.pg.uncheck(AUSTRIA, force=True); m.pg.check(AUSTRIA, force=True); m.pg.wait_for_timeout(500)
    check('switching it off and on again downloads nothing', len(m.fetched) == n)
    m.close('default start')

    # ---------------- links
    m = Page(b, SK)
    check('a link with one country downloads only that country', [f for f in m.fetched if 'traffic' in f] == ['slovakia_traffic_2022_2023.geojson'], ', '.join(m.fetched))
    m.pg.fill('#mapSearch', 'L 2090'); m.pg.click('#searchBtn')
    m.pg.wait_for_selector('.search-result', timeout=60000)
    check('a road number found nowhere is looked up in the other countries', 'Austria, Lower Austria · L 2090' in m.pg.inner_text('#searchResults'), m.pg.inner_text('#searchResults').replace('\n', ' '))
    m.pg.click('.search-result'); m.pg.wait_for_timeout(900)
    check('choosing it switches its country on', m.pg.is_checked(AUSTRIA))
    m.pg.evaluate("location.hash = '#map=10/47.5/19.05&c=HU&day=WORK&max=4'"); m.pg.wait_for_timeout(700)
    check('another link pasted into the open map is followed', m.pg.is_checked('.country[value="HU"]') and not m.pg.is_checked('.country[value="SK"]')
          and m.pg.is_checked('#day input[value="WORK"]') and m.pg.is_checked('#maxRating input[value="4"]') and 'map=10/47.5' in m.pg.url, m.pg.url[len(BASE):])
    m.pg.evaluate("location.hash = '#map=9/48.7/19.5'"); m.pg.wait_for_timeout(700)
    check('what a new link leaves out returns to its standard value', m.pg.locator('.country:checked').count() == 4 and m.pg.is_checked('#day input[value="AVG"]'), m.pg.url[len(BASE):])
    m.close('links')

    for link, what in (('#map=8//&c=SK', 'empty position'), ('#map=8/0/0&c=SK', 'position in the Atlantic'), ('#map=abc&c=SK&max=99&day=XYZ&cls=IX', 'nonsense values')):
        m = Page(b, link)
        view = m.pg.url.split('map=')[1].split('&')[0].split('/')
        check(f'broken link, {what}: opens on the roads with a message', 47 < float(view[1]) < 50 and 17 < float(view[2]) < 23 and m.sections == '2,608' and 'could not be read' in m.toast, m.pg.url[len(BASE):] + ' | ' + m.toast)
        m.close(f'broken link, {what}')
    m = Page(b, '#c=XX')
    check('link to an unknown country: standard countries with a message', m.pg.locator('.country:checked').count() == 4 and 'could not be read' in m.toast, m.toast)

    # ---------------- nothing matches
    for x in ('I', 'II', 'III'): m.pg.uncheck(f'.cat[value="{x}"]', force=True)
    check('no matching roads: a message with a reset', 'No roads match these filters.' in m.notice and m.sections == '0', m.notice)
    m.pg.click('#notice .x'); m.pg.wait_for_timeout(200)
    check('the message can be closed', m.notice == '', m.notice)
    m.pg.check('.cat[value="I"]', force=True); m.pg.wait_for_timeout(300); m.pg.uncheck('.cat[value="I"]', force=True); m.pg.wait_for_timeout(300)
    check('it comes back when the roads disappear again', 'No roads match' in m.notice, m.notice)
    m.pg.click('#notice .act'); m.pg.wait_for_timeout(500)
    check('the reset brings the roads back', m.notice == '' and m.sections == '17,979', m.sections)
    for c in ('SK', 'HU', 'PL', 'CZ'): m.pg.uncheck(f'.country[value="{c}"]', force=True)
    m.pg.wait_for_timeout(300)
    check('all countries switched off: no roads and no message', m.notice == '' and m.sections == '0', m.notice)
    m.close('nothing matches')

    # ---------------- failed downloads
    fail = {'hungary_traffic': lambda r: r.fulfill(status=503, body='')}
    m = Page(b, '#map=8/48/19.5&c=SK,HU', special=fail)
    check('one country fails: message, and the others are shown', 'Hungary could not be loaded (error 503)' in m.notice and m.sections == '2,608', m.notice)
    fail.clear()
    m.pg.click('#notice .act'); wait_until(m.pg, "() => document.getElementById('n').textContent === '8,941'")
    check('Try again loads it', m.notice == '', m.sections)
    m.close('failed country')
    for what, answer in (('damaged file', lambda r: r.fulfill(status=200, body='{"features": [')), ('no connection', lambda r: r.abort())):
        m = Page(b, SK, special={'slovakia_traffic': answer})
        check(f'{what}: said in the message', what.split()[-1] in m.notice and 'Try again' in m.notice, m.notice)
        m.close(what)
    fail = {'manifest.json': lambda r: r.fulfill(status=404, body='')}
    m = Page(b, SK, special=fail, wait=None)
    m.pg.wait_for_selector('#notice button', timeout=10000)
    check('the data list fails: message on the map', 'The map could not be loaded (error 404)' in m.notice, m.notice)
    fail.clear(); m.pg.click('#notice button'); wait_until(m.pg, LOADED)
    check('Try again starts the map', m.sections == '2,608', m.sections)
    m.close('failed data list')
    m = Page(b, SK, special={'js/model.js': lambda r: r.abort()}, wait=None)
    m.pg.wait_for_timeout(500)
    check("one of the map's own scripts fails: message on the map", 'reload the page' in m.notice, m.notice)
    m.ctx.close()

    # ---------------- one unusable road must not stop the others
    def spoil(features):
        features[0]['geometry'] = None
        features[1]['geometry']['coordinates'] = [[19, None], [19.1, 48]]
        features[2]['geometry'] = {'type': 'Point', 'coordinates': [19, 48]}
        features[3]['properties'] = None
    m = Page(b, SK, special={'slovakia_traffic': changed('slovakia_traffic_2022_2023.geojson', spoil)})
    check('unusable roads are left out, the rest is shown', m.sections == '2,604' and '4 unusable left out' in m.pg.text_content('#statusList'), m.pg.text_content('#statusList')[:80])
    m.close('unusable roads')

    # ---------------- security policy and privacy
    m = Page(b, SK)
    m.pg.evaluate("() => { const s = document.createElement('script'); s.textContent = 'window.injected = 1'; document.body.append(s); fetch('https://example.com/').catch(() => {}); }")
    m.pg.wait_for_timeout(300)
    check('the security policy refuses foreign scripts and connections', m.pg.evaluate('window.injected') is None and len(m.refused) >= 2, len(m.refused))
    m.refused.clear()
    m.pg.fill('#mapSearch', 'Brno'); m.pg.click('#searchBtn'); m.pg.wait_for_timeout(500)
    check('town search is still allowed', 'No matching town' in m.pg.inner_text('#searchMsg'), m.pg.inner_text('#searchMsg'))
    m.pg.click('#aboutBtn')
    about = m.pg.inner_text('#aboutBody')
    check('About has the privacy note and no Esri', 'IP address' in about and 'no cookies' in about and 'Esri' not in about)
    check('no cookies are set', not m.ctx.cookies(), m.ctx.cookies())
    m.close('security policy')
    b.close()

srv.shutdown()
fails = 0
for n, ok, d in results:
    print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''))
    fails += not ok
print(f'{len(results) - fails}/{len(results)} checks passed')
sys.exit(1 if fails else 0)

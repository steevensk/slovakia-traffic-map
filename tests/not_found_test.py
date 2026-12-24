"""Browser test for 404.html, served the way GitHub Pages does it: for every missing address, at any folder depth.

Usage:  python tests/not_found_test.py [folder with index.html]   (default: the folder above tests/)
Needs and CHROME setting: see smoke_test.py. Exit code 1 if any check fails.
"""
import http.server, os, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent).resolve()
PREFIX = '/slovakia-traffic-map/'
PORT = 8767
BASE = f'http://127.0.0.1:{PORT}{PREFIX}'


class Pages(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = path.split('?')[0].split('#')[0]
        return str(SITE / path[len(PREFIX):]) if path.startswith(PREFIX) else str(SITE / 'no-such-file')

    def send_error(self, code, *a, **k):
        body = (SITE / '404.html').read_bytes()
        self.send_response(404)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Pages)
threading.Thread(target=srv.serve_forever, daemon=True).start()

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))


VIEW = '#map=11/48.7/19.5&c=SK'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None)
    for address, target in [('nope', BASE), ('removed-candidate/a/b.html', BASE), ('removed-candidate/' + VIEW, BASE + VIEW)]:
        pg = b.new_page(viewport={'width': 360, 'height': 740})
        problems = []
        pg.on('pageerror', lambda e: problems.append(str(e)))
        pg.on('console', lambda m: problems.append(m.text) if 'Content Security Policy' in m.text else None)
        pg.on('response', lambda r: problems.append(r.url) if r.status >= 400 and not r.request.is_navigation_request() else None)
        status = pg.goto(BASE + address).status
        pg.wait_for_timeout(300)
        check(f'{address}: status 404 and the page\'s own files load', status == 404 and not problems, problems)
        check(f'{address}: the button opens the map', pg.evaluate("document.getElementById('open').href") == target, target)
        check(f'{address}: fits a narrow phone', pg.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        pg.close()
    for locale, words in (('en-US', 'No traffic here'), ('sk-SK', 'Žiadna premávka'), ('hu-HU', 'Itt nincs forgalom')):
        ctx = b.new_context(viewport={'width': 360, 'height': 740}, locale=locale); pg = ctx.new_page()
        pg.goto(BASE + 'nope'); pg.wait_for_timeout(300)
        check(f'{locale}: the page is in that language and fits a narrow phone', words in pg.inner_text('h1') and pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), pg.inner_text('h1'))
        ctx.close()
    b.close()

srv.shutdown()
fails = 0
for n, ok, d in results:
    print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d and not ok else ''))
    fails += not ok
print(f'{len(results) - fails}/{len(results)} checks passed')
sys.exit(1 if fails else 0)

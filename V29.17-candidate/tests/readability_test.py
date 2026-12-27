"""Browser test for readability, keyboard use and the language switch (new in V29.10).

Usage:  python tests/readability_test.py [folder with index.html]   (default: the folder above tests/)
Needs and CHROME setting: see smoke_test.py. Map tiles and town search are blocked.
Exit code 1 if any check fails.
"""
import functools, http.server, os, re, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
PORT = 8767
BASE = f'http://127.0.0.1:{PORT}/'
SK = '#map=11/48.15/17.3&c=SK'


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()
results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))


# Visible text under 12 px, with a contrast under 4.5 to 1, or cut off by its own box.
AUDIT = r"""() => {
  const probe = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = c => { probe.clearRect(0, 0, 1, 1); probe.fillStyle = c; probe.fillRect(0, 0, 1, 1); const d = probe.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const lum = c => c.slice(0, 3).map(x => x / 255).map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4).reduce((a, x, i) => a + x * [.2126, .7152, .0722][i], 0);
  const back = e => { const layers = []; for (; e; e = e.parentElement) { const c = rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) layers.push(c); if (c[3] === 1) break; } return layers.reverse().reduce((a, c) => over(c, a), [255, 255, 255, 1]); };
  const bad = [];
  for (const l of document.querySelectorAll('.chips label')) {
    const box = l.getBoundingClientRect(); if (!box.width || !l.checkVisibility({ visibilityProperty: true })) continue;
    const r = document.createRange(); r.selectNodeContents(l); const end = Math.max(...[...l.children].filter(e => e.tagName === 'SPAN' && !e.hidden).map(e => { r.selectNodeContents(e); return r.getBoundingClientRect().right; }));
    if (end > box.right - 6) bad.push(`too long for its button "${l.textContent.trim().slice(0, 30)}"`);
  }
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const text = walk.currentNode.textContent.trim(), e = walk.currentNode.parentElement, s = getComputedStyle(e);
    if (!text || !e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) || e.closest('noscript, option, script')) continue;
    const range = document.createRange(); range.selectNodeContents(walk.currentNode); const r = range.getBoundingClientRect();
    if (!r.width || r.right < 0 || r.left > innerWidth || s.clipPath !== 'none') continue;
    const px = parseFloat(s.fontSize), bg = back(e), a = lum(over(rgba(s.color), bg)), b = lum(bg), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
    if (px < 12) bad.push(`${px}px "${text.slice(0, 30)}"`);
    if (k < 4.5) bad.push(`contrast ${k.toFixed(2)} "${text.slice(0, 30)}"`);
    const box = e.closest('header h1, .seg label, .chips label, .legend, .stat, .witem, .modal-box, .sheet, .card, .head-btn, .menu')?.getBoundingClientRect();
    if (box && !e.closest('.scroll, .witem') && (r.right > box.right + 1 || r.left < box.left - 1)) bad.push(`cut off "${text.slice(0, 30)}"`);
    if (r.right > innerWidth + 1 && !e.closest('.active-filters, .scroll')) bad.push(`off screen "${text.slice(0, 30)}"`);
  }
  return [...new Set(bad)];
}"""
ENGLISH = re.compile(r'\b(the|and|roads?|traffic|vehicles?|loaded|sections?|filters?|heavy|average|settings|weekend|workday|source|note|not|with|from|years?)\b', re.I)


def wait_for(pg, condition, seconds=60):
    """Not wait_for_function: some Playwright versions run it with eval, which the page's security policy refuses."""
    for _ in range(seconds * 10):
        if pg.evaluate(condition): return
        pg.wait_for_timeout(100)
    raise TimeoutError(condition)


def open_map(browser, address=SK, **context):
    ctx = browser.new_context(**{'viewport': {'width': 1280, 'height': 860}, **context})
    pg = ctx.new_page(); pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.on('console', lambda m: pg.errors.append(m.text) if 'no text for' in m.text or 'Content Security' in m.text else None)
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith(BASE) else r.abort())
    pg.goto(BASE + address)
    wait_for(pg, "() => /[1-9]/.test(document.getElementById('n').textContent)")
    pg.wait_for_timeout(200)
    return ctx, pg


def open_road_by_keyboard(pg):
    pg.focus('#map'); pg.keyboard.press('ArrowRight'); pg.wait_for_timeout(500); pg.keyboard.press('Enter'); pg.wait_for_timeout(200)


PHONE = {'viewport': {'width': 360, 'height': 740}, 'is_mobile': True, 'has_touch': True}

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])

    # ---------------- every language, light and dark, desktop and a small phone
    for code in ('en', 'sk', 'hu'):
        for mode in ('light', 'dark'):
            for size, context in (('desktop', {}), ('phone 360', PHONE)):
                ctx, pg = open_map(b, f'{SK}&lang={code}&mode={mode}', **context)
                name, bad, seen = f'{code}, {mode}, {size}', [], ''
                # every button switched on: the dot in front takes room (styles only, so nothing is downloaded)
                pg.evaluate("document.querySelectorAll('.chips input').forEach(x => { x.checked = true; })")
                def look():
                    global bad, seen
                    bad += pg.evaluate(AUDIT); seen += '\n' + pg.inner_text('body')
                look()
                if context: pg.click('#legendTitle'); pg.wait_for_timeout(100); look(); pg.click('#menu'); pg.wait_for_timeout(350); look(); pg.click('#menu'); pg.wait_for_timeout(350)
                open_road_by_keyboard(pg)
                pg.click('.src summary'); look()
                for i in range(8):  # the rating badge in every band colour
                    pg.evaluate("i => import('./js/config.js').then(c => { const e = document.querySelector('.rate'); e.style.background = c.CYCLE_BANDS[i].color; e.style.color = c.inkOn(c.CYCLE_BANDS[i].color); })", i)
                    bad += [x for x in pg.evaluate(AUDIT) if x.startswith('contrast')]
                pg.keyboard.press('Escape'); pg.click('#aboutBtn'); look()
                check(f'{name}: text at least 12 px, contrast at least 4.5, nothing cut off', not bad, '; '.join(sorted(set(bad)))[:400])
                if code != 'en':
                    left = [x for x in seen.split('\n') if ENGLISH.search(re.sub(r'\(.*?\)', '', x)) and not re.search(r'GitHub|Licence|EN', x)]
                    check(f'{name}: no English left', not left, ' | '.join(sorted(set(left)))[:300])
                check(f'{name}: no script errors or missing texts', not pg.errors, '; '.join(pg.errors)[:200])
                ctx.close()

    # ---------------- cycling routes: legend, switch and an open route (since V29.13)
    for code in ('en', 'sk', 'hu'):
        for mode in ('light', 'dark'):
            ctx, pg = open_map(b, f'#map=12/48.925/19.90&c=SK&routes=1&lang={code}&mode={mode}', **(PHONE if code == 'hu' else {}))
            pg.wait_for_timeout(500)
            for _ in range(4):  # move until the cross is near the route over Priehyba
                pg.focus('#map'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
                if pg.locator('#sheet .route-kind').count(): break
                pg.keyboard.press('Escape'); pg.focus('#map'); pg.keyboard.press('ArrowLeft' if code != 'hu' else 'ArrowRight'); pg.wait_for_timeout(500)
            opened = pg.locator('#sheet .route-kind').count() == 1
            if opened: pg.click('.src summary')
            bad = pg.evaluate(AUDIT); text = pg.inner_text('body')
            left = [x for x in text.split('\n') if ENGLISH.search(re.sub(r'\(.*?\)', '', x)) and not re.search(r'GitHub|Licence|EN', x)] if code != 'en' else []
            check(f'{code}, {mode}: an open cycling route is readable and in the right language', opened and not bad and not left and not pg.errors, '; '.join(bad + left + pg.errors)[:300] or f'opened: {opened}')
            ctx.close()

    # ---------------- switching
    ctx, pg = open_map(b, SK, locale='en-US')
    open_road_by_keyboard(pg)
    road, view, days = pg.inner_text('.popup-title').split(' ·')[0], pg.url, pg.inner_text('#n')
    pg.click('#langs label:has(input[value="sk"])'); pg.wait_for_timeout(500)
    check('switching to Slovak translates the page in place', pg.evaluate('document.documentElement.lang') == 'sk' and 'trieda' in pg.inner_text('.popup-title') and pg.title().startswith('Mapa dopravy'), pg.inner_text('.popup-title'))
    check('the view, the filters and the open road stay', pg.url == view and pg.inner_text('.popup-title').startswith(road) and pg.locator('.country:checked').count() == 1, pg.url[len(BASE):])
    check('numbers follow the language', re.sub(r'\s', ',', pg.inner_text('#n')) == days, pg.inner_text('#n'))
    pg.reload(); wait_for(pg, "() => /[1-9]/.test(document.getElementById('n').textContent)")
    check('the choice is remembered', pg.evaluate('document.documentElement.lang') == 'sk' and pg.is_checked('input[name=lang][value=sk]'))
    pg.fill('#mapSearch', '75'); pg.click('#searchBtn'); pg.wait_for_timeout(300)
    check('search answers in Slovak', 'Slovensko · 75' in pg.inner_text('#searchResults') and 'úsekov s údajmi' in pg.inner_text('#searchResults'), pg.inner_text('#searchResults').replace('\n', ' ')[:80])
    ctx.close()
    for locale, want in (('sk-SK', 'sk'), ('hu-HU', 'hu'), ('de-AT', 'en')):
        ctx, pg = open_map(b, SK, locale=locale)
        check(f'a browser set to {locale} opens the map in {want}', pg.evaluate('document.documentElement.lang') == want and 'lang=' not in pg.url)
        ctx.close()
    ctx, pg = open_map(b, SK + '&lang=hu', locale='sk-SK')
    check('a link with lang=hu wins over the browser and keeps the language', pg.evaluate('document.documentElement.lang') == 'hu' and 'lang=hu' in pg.url)
    ctx.close()
    ctx, pg = open_map(b, SK, locale='en-US', **PHONE)
    pg.select_option('#langList', 'hu'); pg.wait_for_timeout(400)
    check('phone: the language list works', pg.inner_text('#langCode') == 'HU' and pg.inner_text('header h1').startswith('Forgalmi'))
    check('phone: the closed filter panel is out of the Tab order', not pg.evaluate("() => { document.getElementById('mapSearch').focus(); return document.activeElement.id === 'mapSearch' }"))
    ctx.close()

    # ---------------- keyboard
    ctx, pg = open_map(b, SK, locale='en-US')
    pg.mouse.click(1000, 300); pg.wait_for_timeout(200)
    check('a mouse click on the map shows no cross', not pg.is_visible('#cross span'))
    pg.reload(); wait_for(pg, "() => /[1-9]/.test(document.getElementById('n').textContent)"); pg.wait_for_timeout(300)
    pg.keyboard.press('Tab'); pg.keyboard.press('Enter')
    check('the first Tab stop leads to the map, where the cross appears', pg.evaluate('document.activeElement.id') == 'map' and pg.is_visible('#cross span'))
    open_road_by_keyboard(pg)
    check('Enter opens the road nearest to the cross and moves to its details', pg.is_visible('#sheet') and pg.evaluate('document.activeElement.id') == 'close', pg.inner_text('#sheetc')[:40].replace('\n', ' '))
    cross = pg.evaluate("() => { const c = document.getElementById('cross').style, s = document.getElementById('sheet').getBoundingClientRect(); return parseFloat(c.left) > s.right }")
    check('the details do not cover the cross', cross)
    pg.keyboard.press('Escape')
    check('Escape closes them and returns to the map', not pg.is_visible('#sheet') and pg.evaluate('document.activeElement.id') == 'map')
    pg.click('#aboutBtn')
    inside = [pg.keyboard.press('Tab') or pg.evaluate("document.activeElement === document.body || !!document.activeElement.closest('#about')") for _ in range(25)]
    check('Tab stays inside About while it is open', all(inside))
    pg.keyboard.press('Escape')
    check('closing About returns to its button', pg.evaluate('document.activeElement.id') == 'aboutBtn')
    pg.click('#legendCvd'); pg.wait_for_timeout(300)
    check('the legend switches to the CVD-friendly colours', pg.is_checked('#cvdPalette') and 'palette=cvd' in pg.url and pg.inner_text('#legendCvd') == 'Standard colours')
    ctx.close()

    # ---------------- strength of the traffic lines (since V29.14)
    ctx, pg = open_map(b, SK + '&routes=1', locale='sk-SK')
    look = "() => import('./js/maplayers.js').then(m => { const r = Object.values(m.roadCanvas()._layers).filter(l => l.options.weight > 0); const o = f => Math.max(...r.filter(f).map(l => l.options.opacity)); return { road: o(l => l.feature.n && l.options.interactive), route: o(l => l.feature.properties.r) } })"
    pg.wait_for_function("() => import('./js/routes.js').then(m => { let n = 0; m.eachRoute(() => n++); return n > 0 })")
    full = pg.evaluate(look)
    check('the traffic lines start at full strength', pg.input_value('#strength') == '100' and full['road'] > .9 and full['route'] == 1, full)
    pg.focus('#strength')
    for _ in range(10): pg.keyboard.press('ArrowLeft')
    pg.wait_for_timeout(400)
    half = pg.evaluate(look)
    check('the slider fades the traffic lines and not the cycling routes', pg.inner_text('#strengthOut') == '50 %' and abs(half['road'] - full['road'] / 2) < .01 and half['route'] == 1, half)
    pg.reload(); wait_for(pg, "() => /[1-9]/.test(document.getElementById('n').textContent)")
    check('the strength is remembered', pg.input_value('#strength') == '50' and pg.inner_text('#strengthOut') == '50 %' and pg.evaluate(look)['road'] < .5)
    ctx.close()

    # ---------------- dark mode: every road colour, or its light rim, stands out from the map
    ctx, pg = open_map(b, SK + '&mode=dark')
    low = pg.evaluate("""() => import('./js/config.js').then(({ contrast, PALETTES }) => {
      const cs = getComputedStyle(document.documentElement), v = k => cs.getPropertyValue(k).trim();
      return Object.entries(PALETTES).flatMap(([n, p]) => p.map(c => [n, c, contrast(c, v('--halo')), contrast(v('--rim'), v('--halo'))]))
        .filter(([, , line, rim]) => (line < 2.5 ? rim : line) < 3).map(x => x.join(' ')) })""")
    check('dark mode: every road stands out from the map by at least 3 to 1', not low, low)
    ctx.close()
    b.close()

srv.shutdown()
fails = 0
for n, ok, d in results:
    print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''))
    fails += not ok
print(f'{len(results) - fails}/{len(results)} checks passed')
sys.exit(1 if fails else 0)

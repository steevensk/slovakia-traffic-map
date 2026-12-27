"""Browser smoke test for the traffic map (release checklist B, C, D and the features since V29.3).
Loading, links, errors and the security policy have their own file: loading_test.py.

Usage:  python tests/smoke_test.py [folder with index.html]   (default: the folder above tests/)
Needs:  pip install playwright && python -m playwright install chromium
Env:    CHROME=<path> to use an installed Chrome/Chromium instead of Playwright's.
The script serves the folder itself over HTTP. Map tiles and town search are
blocked during the test so it does not depend on outside services.
Exit code 1 if any check fails.
"""
import os, sys, threading, http.server, functools, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
PORT = 8765
EXPECTED_SECTIONS = '18,402'  # Austria is off by default; 423 more Polish sections (Dolnośląskie) than V29.14

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{PORT}/'

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))

outside = []
def route(r):
    u = r.request.url
    if u.startswith(BASE):
        return r.continue_()
    if 'nominatim' in u:
        return r.fulfill(status=200, content_type='application/json', body='[]')
    if 'tile.openstreetmap.org' not in u:
        outside.append(u)
    return r.abort()

FIND_PIXEL = """() => {
  const cs=[...document.querySelectorAll('.leaflet-overlay-pane canvas')];
  const map=document.getElementById('map').getBoundingClientRect();
  for(const c of cs){const ctx=c.getContext('2d');const r=c.getBoundingClientRect();
    const d=ctx.getImageData(0,0,c.width,c.height).data;const sx=c.width/r.width, sy=c.height/r.height;
    for(let y=Math.floor(c.height*0.25);y<c.height*0.75;y+=3)for(let x=Math.floor(c.width*0.2);x<c.width*0.8;x+=3){
      const i=(y*c.width+x)*4;const R=d[i],G=d[i+1],B=d[i+2],A=d[i+3];
      if(A>200 && !(R>235&&G>235&&B>235)){
        let solid=true;for(const [dx,dy] of [[2,0],[-2,0],[0,2],[0,-2]]){const j=((y+dy)*c.width+(x+dx))*4;if(d[j+3]<200)solid=false}
        if(solid){const px=r.left+x/sx,py=r.top+y/sy;const top=document.elementFromPoint(px,py);if(px>map.left+60&&px<map.right-60&&py>map.top+60&&py<map.bottom-60&&top&&top.tagName==='CANVAS'&&top.closest('#map'))return {x:px,y:py}}}
    }}
  return null}"""
MASK_PATH = "() => { const e = [...document.querySelectorAll('.leaflet-mask-pane svg path')]; return e.length === 1 ? e[0].getAttribute('d') : e.length + ' paths' }"
CANVAS_HASH = "() => [...document.querySelectorAll('.leaflet-overlay-pane canvas')].map(c=>c.toDataURL()).join('')"

LOADED = "() => /loaded from/.test(document.getElementById('statusLine')?.textContent)"

def wait_until(pg, condition, seconds):
    # Not wait_for_function: some Playwright versions run it with eval, which the page's security policy refuses.
    for _ in range(seconds * 10):
        if pg.evaluate(condition): return
        pg.wait_for_timeout(100)
    raise TimeoutError(condition)

def load(ctx, url=BASE):
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/*', route)
    pg.goto(url)
    wait_until(pg, LOADED, 90)
    pg.wait_for_timeout(1200)
    return pg, errs

def tap_road(pg, label, touch):
    pt = pg.evaluate(FIND_PIXEL)
    if not pt:
        check(f'{label}: road found to tap', False); return
    (pg.touchscreen.tap if touch else pg.mouse.click)(pt['x'], pt['y'])
    pg.wait_for_timeout(500)
    ok = pg.evaluate("() => { const s=document.getElementById('sheet'); return s.classList.contains('open') && getComputedStyle(s).display!=='none' && s.getBoundingClientRect().height>50 }")
    txt = pg.inner_text('#sheetc') if ok else ''
    if not ok: print('   debug:', pt, pg.evaluate(f"(() => {{ const e=document.elementFromPoint({pt['x']},{pt['y']}); return e.tagName+'.'+e.className+' #'+e.id }})()"), pg.evaluate('location.hash'))
    check(f'{label}: tap/click on a road opens its details', ok and 'vehicles/day' in txt, txt[:70].replace('\n', ' '))

def search(pg, q):
    pg.fill('#mapSearch', q); pg.click('#searchBtn'); pg.wait_for_timeout(250)
    return pg.inner_text('#searchResults')

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])

    # ---------------- desktop
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx)
    st = pg.text_content('#statusList')
    check('the four default countries are loaded, Austria is not', pg.inner_text('#statusLine') == EXPECTED_SECTIONS + ' sections loaded from 4 countries' and 'could not' not in st and 'Austria: is downloaded when you switch it on' in st, st)
    check('the list of loaded countries is closed', not pg.evaluate("document.getElementById('status').open") and not pg.is_visible('#statusList'))
    check('"Show roads up to" is the first setting, visible without scrolling', pg.evaluate("document.querySelector('#side .card').contains(document.getElementById('maxRating')) && document.getElementById('maxRating').getBoundingClientRect().bottom < 200"))
    check(f'visible sections = {EXPECTED_SECTIONS}', pg.inner_text('#n') == EXPECTED_SECTIONS, pg.inner_text('#n'))
    # Search: a prefix or a country means that country's road; a plain number lists every country's.
    first = lambda r: r.split('\n')[0]
    res = search(pg, '75')
    check('search 75 -> Slovakia 75 with 47 sections, then the other countries', res.startswith('Slovakia · 75\n47 traffic sections') and 'Hungary · 75' in res and 'Poland · DK 75' in res, res.replace('\n', ' ')[:160])
    for q, want in [('I/75', 'Slovakia · 75'), ('I 75', 'Slovakia · 75'), ('000075', 'Slovakia · 75'), ('75 SK', 'Slovakia · 75'), ('I/63', 'Slovakia · 63'), ('II/500', 'Slovakia · 500'),
                    ('HU 8', 'Hungary · 8'), ('DW835', 'Poland · DW 835'), ('DW396', 'Poland · DW 396'), ('DK19', 'Poland · DK 19'), ('dk 19', 'Poland · DK 19'), ('M1', 'Hungary · M1')]:
        r = search(pg, q); check(f'search {q} -> {want} first', first(r) == want, r.replace('\n', ' ')[:90])
    r = search(pg, 'DK19')
    check('search DK19 lists only the Polish road and offers the others', pg.locator('.search-result').count() == 1 and 'Show other roads numbered 19' in r, r.replace('\n', ' '))
    pg.click('.search-more'); pg.wait_for_timeout(200)
    check('the offer shows them', pg.locator('.search-result').count() == 3 and 'Czechia · I/19' in pg.inner_text('#searchResults'), pg.inner_text('#searchResults').replace('\n', ' '))
    r = search(pg, 'M3')
    check('search for a motorway says it is not on the map', 'Motorways' in pg.inner_text('#searchMsg') and 'Hungary · 3' in r, pg.inner_text('#searchMsg'))
    r = search(pg, '19')
    check('a plain number offers to look in Austria too', 'Austria' not in r.replace('Search Austria too', '') and 'Search Austria too' in r, r.replace('\n', ' ')[-60:])
    pg.fill('#mapSearch', 'B50'); pg.click('#searchBtn'); pg.wait_for_selector('.search-result:has-text("Austria · B 50")', timeout=20000)
    check('search B50 looks in Austria, one line for all states, and leaves Austria switched off', pg.inner_text('.search-result').startswith('Austria · B 50\n47 traffic') and pg.locator('.search-result').count() == 1
          and not pg.is_checked('.country[value^="AT"]') and pg.inner_text('#n') == EXPECTED_SECTIONS, pg.inner_text('#searchResults').replace('\n', ' '))
    r = search(pg, 'L 5')
    check('Austrian L roads name their state', first(r) == 'Austria, Carinthia · L 5', r.replace('\n', ' ')[:80])
    r = search(pg, 'L 502')
    check('search finds the number of the next state on a road counted across the border', 'Austria, Styria · L 502' in r, r.replace('\n', ' ')[:120])
    for q in ('LR61', 'L 61'):
        r = search(pg, q); check(f'search {q} finds Carinthia\'s LR 61', 'Austria, Carinthia · LR 61' in r, r.replace('\n', ' ')[:120])
    r = search(pg, '1067')
    check('at the overview, small roads are not called hidden by filters', pg.locator('.search-result').count() > 0 and 'Hidden' not in r, r.replace('\n', ' ')[:120])
    # search turns on hidden filters and highlights
    pg.uncheck('.country[value="SK"]', force=True); pg.wait_for_timeout(300)
    r = search(pg, '75')
    check('search marks results hidden by filters', 'Hidden by your filters' in r, r.replace('\n', ' ')[:160])
    pg.click('.search-result:has-text("Slovakia · 75")'); pg.wait_for_timeout(900)
    check('choosing a hidden road turns its country back on', pg.is_checked('.country[value="SK"]'))
    check('chosen road is highlighted', pg.evaluate("() => !!document.querySelector('.leaflet-hl-pane canvas')"))
    sheet = pg.inner_text('#sheetc')
    check('choosing a road opens its overview: range, length and km per rating', sheet.startswith('Slovakia · 75') and '47 sections' in sheet and ' to ' in sheet and 'vehicles/day' in sheet and pg.locator('.road-bands li').count() >= 3, sheet.replace('\n', ' ')[:140])
    over = pg.evaluate("() => { const s = document.getElementById('sheet').getBoundingClientRect(), r = document.querySelector('.leaflet-hl-pane canvas'); const c = r.getContext('2d'), b = r.getBoundingClientRect(), k = r.width / b.width, d = c.getImageData(0, 0, r.width, r.height).data; let hid = 0, all = 0; for (let y = 0; y < r.height; y += 4) for (let x = 0; x < r.width; x += 4) if (d[(y * r.width + x) * 4 + 3]) { all++; const X = b.left + x / k, Y = b.top + y / k; if (X < s.right && X > s.left && Y > s.top) hid++; } return [hid, all] }")
    check('the whole road is visible next to its overview', over[1] > 50 and over[0] == 0, over)
    before = sheet; pg.click('#day input[value="WEEKEND"] + span'); pg.wait_for_timeout(500)
    check('the overview follows the chosen day', pg.inner_text('#sheetc') != before and 'Weekend' in pg.inner_text('#sheetc'))
    pg.click('#day input[value="AVG"] + span'); pg.wait_for_timeout(300)
    r = search(pg, '4696'); pg.click('.search-result'); pg.wait_for_timeout(700)
    check('a road with one section opens that section', 'Source details' in pg.inner_text('#sheetc') and '4696' in pg.inner_text('#sheetc'), pg.inner_text('#sheetc')[:60].replace('\n', ' '))
    pg.click('#close'); r = search(pg, '75'); pg.click('.search-result:has-text("Slovakia · 75")'); pg.wait_for_timeout(900)
    # weekday / season
    pg.evaluate("() => { }")
    h_avg = hashlib.md5(pg.evaluate(CANVAS_HASH).encode()).hexdigest()
    pg.click('#day input[value="WEEKEND"] + span'); pg.wait_for_timeout(700)
    h_sat = hashlib.md5(pg.evaluate(CANVAS_HASH).encode()).hexdigest()
    check('Weekend recolours the map', h_avg != h_sat)
    pg.click('#day input[value="AVG"] + span'); pg.wait_for_timeout(700)
    check('annual average restores the same picture', hashlib.md5(pg.evaluate(CANVAS_HASH).encode()).hexdigest() == h_avg)
    a0 = pg.inner_text('#avg'); pg.click('#day input[value="WORK"] + span'); pg.wait_for_timeout(600); a1 = pg.inner_text('#avg')
    check('Workday changes the averages', a0 != a1, f'{a0} -> {a1}')
    check('only three day choices remain', pg.evaluate("() => document.querySelectorAll('input[name=day]').length") == 3)
    pg.click('#day input[value="AVG"] + span'); pg.wait_for_timeout(400)
    # rating filter
    n_all = pg.inner_text('#n'); pg.click('#maxRating input[value="2"] + span'); pg.wait_for_timeout(500); n_q = pg.inner_text('#n')
    check('rating filter reduces the visible roads', int(n_q.replace(',', '')) < int(n_all.replace(',', '')), f'{n_all} -> {n_q}')
    pg.click('#maxRating input[value="7"] + span'); pg.wait_for_timeout(400)
    check('rating filter has four choices: Calm, Busy, Heavy, All', pg.inner_text('#maxRating').split() == ['Calm', 'Busy', 'Heavy', 'All'], pg.inner_text('#maxRating'))
    check('map shows a summary of active settings', pg.inner_text('#activeFilters').split('\n') == ['All roads', 'Annual average'], pg.inner_text('#activeFilters'))
    pg.click('#maxRating input[value="2"] + span'); pg.uncheck('.cat[value="III"]', force=True); pg.wait_for_timeout(400)
    af = pg.inner_text('#activeFilters')
    check('summary shows changed settings with a reset button', 'Calm roads only' in af and 'Class I–II' in af and pg.locator('#activeFilters .af-reset').count() == 2, af.replace('\n', ' | '))
    pg.click('#activeFilters .af-reset[data-key="rating"]'); pg.click('#activeFilters .af-reset[data-key="cats"]'); pg.wait_for_timeout(400)
    check('reset buttons restore the defaults', pg.inner_text('#activeFilters').split('\n') == ['All roads', 'Annual average'] and pg.is_checked('.cat[value="III"]'))
    check('Slovak weekday-profile setting is gone', pg.evaluate("() => !document.getElementById('skProfile')"))
    check('Austria is off and has one line in the list', not pg.is_checked('.country[value^="AT"]') and pg.text_content('#statusList').count('Austria') == 1, pg.text_content('#statusList')[-60:])
    check('light/dark button switches the theme', (pg.click('#modeBtn') or True) and pg.evaluate("document.documentElement.dataset.scheme") == 'dark')
    pg.click('#modeBtn'); pg.wait_for_timeout(200)
    check('bicycle view and confidence dashing are removed', pg.evaluate("() => !document.getElementById('colourBy') && !document.getElementById('confStyle')"))
    h2 = hashlib.md5(pg.evaluate(CANVAS_HASH).encode()).hexdigest(); pg.check('#cvdPalette'); pg.wait_for_timeout(500)
    check('CVD toggle recolours map and legend', hashlib.md5(pg.evaluate(CANVAS_HASH).encode()).hexdigest() != h2 and pg.locator('.lg-bands li').count() == 8 and '#313695' in pg.inner_html('#legend').lower().replace('rgb(49, 54, 149)', '#313695'))
    check('CVD choice goes into the link', 'palette=cvd' in pg.url)
    pg.uncheck('#cvdPalette'); pg.wait_for_timeout(500)
    check('turning it off restores the usual colours', hashlib.md5(pg.evaluate(CANVAS_HASH).encode()).hexdigest() == h2)
    check('area-without-data shading is drawn', pg.evaluate("() => !!document.querySelector('.leaflet-mask-pane svg path')"))
    off = pg.evaluate(MASK_PATH); pg.check('.country[value^="AT"]', force=True); pg.wait_for_timeout(1500)
    on = pg.evaluate(MASK_PATH); pg.uncheck('.country[value^="AT"]', force=True); pg.wait_for_timeout(500)
    check('Austria is shaded while it is off and clear while it is on', off != on and 'paths' not in off + on and pg.evaluate(MASK_PATH) == off, f'{len(off)} / {len(on)} characters')
    # details on click, about panel
    tap_road(pg, 'desktop 1280', touch=False)
    pg.click('#aboutBtn'); check('About the data opens', pg.is_visible('#about'))
    pg.keyboard.press('Escape'); check('About closes with Escape', not pg.is_visible('#about'))
    att = pg.inner_text('.leaflet-control-attribution')
    check('one base map, with its OpenStreetMap credit', 'OpenStreetMap' in att and 'Data sources and licences' in att and not pg.locator('.leaflet-control-layers').count(), att[:100])
    pg.click('#creditsBtn'); pg.wait_for_timeout(200)
    cr = pg.evaluate("() => { const h = document.getElementById('about-credits'), b = document.querySelector('#about .modal-box').getBoundingClientRect(), r = h.getBoundingClientRect(); return { seen: r.top >= b.top && r.bottom <= b.bottom, text: h.nextElementSibling.textContent + h.nextElementSibling.nextElementSibling.textContent } }")
    check('credit line on the map opens the full list of sources', cr['seen'] and all(x in cr['text'] for x in ('SSC', 'Magyar Közút', 'GDDKiA', 'ŘSD', 'Niederösterreich', 'Burgenland', 'Oberösterreich', 'Umweltbundesamt', 'OpenStreetMap', 'GIP.at')), cr['text'][:80])
    pg.keyboard.press('Escape')
    # shareable link
    pg.click('#day input[value="WEEKEND"] + span'); pg.wait_for_timeout(400)
    url = pg.evaluate('location.href')
    check('view is written to the link', 'day=WEEKEND' in url and 'map=' in url, url[len(BASE):])
    check('desktop: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg2, errs2 = load(ctx, url)
    check('opening a shared link restores the day', pg2.is_checked('#day input[value="WEEKEND"]'))
    pg3, _ = load(ctx, BASE + '#day=Sat')
    check('an old link with day=Sat opens the weekend view', pg3.is_checked('#day input[value="WEEKEND"]'))
    check('Austria has one switch, tagged work in progress', pg3.evaluate("() => [...document.querySelectorAll('.country')].filter(x => x.value.includes('AT')).length") == 1 and 'Work in progress' in (pg3.get_attribute('#countries .beta', 'data-tip') or ''))
    pg3.click('#countries .beta'); pg3.wait_for_timeout(200)
    check('tapping the beta mark explains it without switching Austria on', pg3.evaluate("document.querySelector('#countries .beta').classList.contains('show')") and not pg3.is_checked('.country[value^="AT"]'))
    widths = pg3.evaluate("[...document.querySelectorAll('#countries label')].map(l => Math.round(l.getBoundingClientRect().width))")
    check('country buttons have equal width', len(set(widths)) == 1, str(widths))
    check('shared link: no uncaught script errors', not errs2, '; '.join(errs2)[:200])
    ctx.close()

    # ---------------- preview of comparable heavy-vehicle ratings: only through its own link
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=9/48.7/19.5&max=2')
    calm = pg.inner_text('#n'); check('heavy-vehicle preview is off by default', 'Preview' not in pg.inner_text('#activeFilters'))
    pg.close(); pg, errs = load(ctx, BASE + '#map=9/48.7/19.5&max=2&heavy=common')
    more = pg.inner_text('#n')
    check('heavy-vehicle preview changes the ratings and is labelled', 'Preview: comparable heavy vehicles' in pg.inner_text('#activeFilters') and more != calm, f'calm sections {calm} -> {more}')
    pg.click('#activeFilters .af-reset[data-key="common"]'); pg.wait_for_timeout(500)
    check('closing the preview restores the approved ratings', pg.inner_text('#n') == calm and 'heavy=common' not in pg.url, pg.inner_text('#n'))
    check('preview: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- "Show my location" must not block road details
    ctx = b.new_context(viewport={'width': 1280, 'height': 860}, geolocation={'latitude': 48.377, 'longitude': 17.588}, permissions=['geolocation'])
    pg, errs = load(ctx)
    pg.click('.locate-btn a'); pg.wait_for_timeout(1500)
    check('location marker is drawn', pg.evaluate("() => !!document.querySelector('.leaflet-markPane-pane canvas, .leaflet-mark-pane canvas')"))
    tap_road(pg, 'after Show my location', touch=False)
    check('location: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- Lower Austria: counter stretches with measured weekday values
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=11/48.2040/15.6300&c=ATN&day=WEEKEND')
    tap_road(pg, 'Lower Austria', touch=False)
    txt = pg.text_content('#sheetc')
    check('Lower Austria: details show a measured weekend value, the day chart and (in source details) the counter',
          'Landesstraße' in txt and 'measured' in txt and 'Traffic by day · measured' in txt and 'Land Niederösterreich' in txt and 'heavy (' in txt,
          txt[:160].replace('\n', ' '))
    check('Lower Austria: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- Lower Austria: busy road with no counter, from EU noise mapping (B 212)
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=15/48.0000/16.2385&c=ATN')
    tap_road(pg, 'Lower Austria noise-mapping stretch', touch=False)
    txt = pg.text_content('#sheetc')
    check('Lower Austria noise stretch: annual value only, noted as noise mapping, no day chart',
          'EU noise mapping' in txt and 'No breakdown by day' in txt and 'Traffic by day' not in txt and 'heavy vehicles: no data' in txt,
          txt[:200].replace('\n', ' '))
    ctx.close()

    # ---------------- Upper Austria: counter stretch with a measured workday value, no day chart (B 1 Timelkam)
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=16/48.00393/13.64061&c=ATO&day=WORK')
    tap_road(pg, 'Upper Austria', touch=False)
    txt = pg.text_content('#sheetc')
    check('Upper Austria: measured workday value with heavy vehicles, no day chart, counter in source details',
          'measured' in txt and 'heavy (' in txt and 'No breakdown by day' in txt and 'Land Oberösterreich' in txt and 'Timelkam' in txt,
          txt[:200].replace('\n', ' '))
    check('Upper Austria: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- Salzburg: counter stretch with measured workday and weekend values (B 99 Radstadt)
    for day, value in (('WORK', '4,783'), ('WEEKEND', '5,088')):
        ctx = b.new_context(viewport={'width': 1280, 'height': 860})
        pg, errs = load(ctx, BASE + f'#map=15/47.3444/13.5028&c=ATS&day={day}')
        tap_road(pg, 'Salzburg ' + day, touch=False)
        txt = pg.text_content('#sheetc')
        check(f'Salzburg {day}: measured value with heavy vehicles, no day chart, counter in source details',
              value in txt and 'measured' in txt and 'heavy (' in txt and 'No breakdown by day' in txt and 'Land Salzburg' in txt and 'Radstadt' in txt,
              txt[:200].replace('\n', ' '))
        check(f'Salzburg {day}: no uncaught script errors', not errs, '; '.join(errs)[:200])
        ctx.close()

    # ---------------- Hungary: a section hidden in V29.4 and redrawn in V29.5 (road 11)
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=15/47.8145/18.8028&c=HU')
    tap_road(pg, 'redrawn Hungarian road 11', touch=False)
    txt = pg.text_content('#sheetc')
    check('Hungary: redrawn road 11 is on the map with its count', '3,810' in txt, txt[:200].replace('\n', ' '))
    # its own weekend pattern for heavy vehicles (V29.8): 493 x 0.37 = 182, all traffic 3,810 x 1.0575 = 4,029
    pg.click('#day input[value="WEEKEND"] + span'); pg.wait_for_timeout(500)
    txt = pg.text_content('#sheetc')
    check('Hungary: weekend estimate has its own heavy-vehicle value', '4,029' in txt and '182' in txt and 'estimate' in txt, txt[:200].replace('\n', ' '))
    check('Hungary: no uncaught script errors on the redrawn road', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- Czechia: ŘSD's workday and weekend values, shown as estimates (V29.9, II/150 near Havlíčkův Brod)
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=15/49.63309/15.4770&c=CZ')
    tap_road(pg, 'Czech road II/150', touch=False)
    for day, total, heavy, rating in (('AVG', '5,420', '401', 'Very heavy'), ('WORK', '5,890', '498', 'Very heavy'), ('WEEKEND', '4,085', '167', 'Busy')):
        pg.click(f'#day input[value="{day}"] + span'); pg.wait_for_timeout(500)
        txt = pg.text_content('#sheetc')
        check(f'Czechia {day}: own value, heavy vehicles and rating, called an estimate except the yearly average',
              total in txt and heavy + ' heavy' in txt and rating in txt and ('estimate' in txt) == (day != 'AVG') and 'measured' not in txt,
              txt[:200].replace('\n', ' '))
    check('Czechia: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- Czechia: sections added or moved in V29.11, with today's road number
    for place, what, count, note in (('49.02145/14.49924', 'added road I/3 at Borek', '5,849', 'Counted as I/3 in the data sheet; now II/603'),
                                     ('49.58986/17.23795', 'road I/35 moved back to Olomouc', '28,590', 'Counted as I/35 in the data sheet; now II/635')):
        ctx = b.new_context(viewport={'width': 1280, 'height': 860})
        pg, errs = load(ctx, BASE + f'#map=17/{place}&c=CZ')
        tap_road(pg, what, touch=False)
        txt = pg.text_content('#sheetc')
        check(f'Czechia: {what} is on the map with its count and new number', count in txt and note in txt, txt[:300].replace('\n', ' '))
        check(f'Czechia: no uncaught script errors on {what}', not errs, '; '.join(errs)[:200])
        ctx.close()

    # ---------------- Austria elsewhere: busy road from EU noise mapping (Styria, B 67b in Graz)
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=15/47.08702/15.42362&c=ATM')
    tap_road(pg, 'Styrian noise-mapping road', touch=False)
    txt = pg.text_content('#sheetc')
    check('Styrian noise road: annual value only, noted as noise mapping, region in source details',
          'EU noise mapping' in txt and 'No breakdown by day' in txt and 'heavy vehicles: no data' in txt and 'Styria' in txt,
          txt[:200].replace('\n', ' '))
    check('Styrian noise road: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- Carinthia, Tyrol, Vorarlberg and the 2020 sections (V29.17)
    for what, place, day, has, lacks in (
            ('Tyrol L 21 at Namlos', '15/47.35645/10.64425', 'WEEKEND', ('L 21', '500', 'measured', 'shown up to 17 km away', 'next town or junction with a main or busy road', 'Land Tirol'), ('1 km of road',)),
            ('Tyrol L 25 near Huben', '15/46.92119/12.52132', 'AVG', ('L 25', '2,155', '121 heavy', 'counter 8302'), ()),
            ('Carinthia L 32', '15/46.72282/13.50537', 'WORK', ('L 32', '600', '29 heavy', 'annual average', 'our estimate', 'Land Kärnten', '2024'), ('measured',)),
            ('Vorarlberg L 200', '15/47.34783/9.94267', 'AVG', ('L 200', '5,183', 'Covid-19', 'BMIMI'), ()),
            ('Styria B 97, section of 2020', '15/47.08416/13.94219', 'AVG', ('B 97', '2,780', 'Covid-19', 'km 16.4–22.1', 'Styria'), ('nearest counter',)),
            ('Salzburg L 102, longer stretch', '15/47.91209/13.11117', 'AVG', ('L 102', '8,001', 'shown up to', 'at most 5 km each way'), ('1 km of road',)),
            ('Styria L 502, value from Carinthia', '15/47.0856/14.31785', 'AVG', ('L 502', '1,234', 'Counted in the next state (Carinthia, LR 61), up to 20 km away', 'across the state border', 'Styria', 'Land Kärnten', 'carried forward'), ()),
            ('Upper Austria L 1025, value from Salzburg', '15/48.09396/13.11038', 'WEEKEND', ('L 1025', '1,718', 'measured', 'Salzburg, L 221'), ('carried forward',))):
        ctx = b.new_context(viewport={'width': 1280, 'height': 860})
        pg, errs = load(ctx, BASE + f"#map={place}&c={'ATS' if 'Salzburg' in what else 'ATR'}&day={day}")
        tap_road(pg, what, touch=False)
        txt = pg.text_content('#sheetc')
        check(f'{what}: value, notes and source', all(x in txt for x in has) and not any(x in txt for x in lacks), txt[:500].replace('\n', ' '))
        check(f'{what}: no uncaught script errors', not errs, '; '.join(errs)[:200])
        ctx.close()

    # ---------------- Burgenland: official counting sections with heavy vehicles
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, BASE + '#map=14/47.3526/16.4169&c=AT')
    tap_road(pg, 'Burgenland', touch=False)
    txt = pg.text_content('#sheetc')
    vis = pg.inner_text('#sheetc')
    check('Burgenland: heavy vehicles as number and share; section and source only under Source details',
          'heavy (' in txt and 'Land Burgenland' in txt and 'section ' in txt and 'Land Burgenland' not in vis and 'Source details' in vis,
          txt[:200].replace('\n', ' '))
    check('Burgenland: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- tablet (touch, 1024 wide)
    ctx = b.new_context(viewport={'width': 1024, 'height': 768}, has_touch=True, is_mobile=True)
    pg, errs = load(ctx)
    pg.click('.leaflet-control-zoom-in'); pg.wait_for_timeout(700)
    tap_road(pg, 'tablet 1024 touch', touch=True)
    check('tablet: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- phone
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg, errs = load(ctx)
    check('phone: header text fits its bar', pg.evaluate("() => { const h=document.querySelector('header'); return h.scrollHeight<=h.clientHeight+1 }"))
    check('phone: legend starts collapsed', not pg.evaluate("() => document.getElementById('legend').open"))
    pg.click('.leaflet-control-zoom-in'); pg.wait_for_timeout(700)
    tap_road(pg, 'phone 390', touch=True)
    pg.click('#close'); pg.click('#menu'); pg.click('#day input[value="WEEKEND"] + span'); pg.wait_for_timeout(300)
    check('phone: Filters button counts active filters', pg.inner_text('#menu') == 'Filters (1)', pg.inner_text('#menu'))
    check('phone: no uncaught script errors', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- phone: choosing a road closes the panel and shows the road above its overview
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg, errs = load(ctx)
    pg.click('#menu'); pg.wait_for_timeout(300); search(pg, 'DK19'); pg.click('.search-result'); pg.wait_for_timeout(1000)
    check('phone: a chosen road opens its overview and closes the panel', 'Poland · DK 19' in pg.inner_text('#sheetc') and not pg.evaluate("document.getElementById('side').classList.contains('open')"))
    check('phone: no uncaught script errors after a search', not errs, '; '.join(errs)[:200])
    ctx.close()

    # ---------------- phone: a real tap on the legend title opens it, and messages show with the panel closed
    for w, h in ((360, 740), (390, 844), (430, 932)):
        ctx = b.new_context(viewport={'width': w, 'height': h}, has_touch=True, is_mobile=True, device_scale_factor=2)  # location not allowed
        pg, errs = load(ctx)
        r = pg.evaluate("() => { const r = document.getElementById('legendTitle').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2] }")
        pg.touchscreen.tap(*r); pg.wait_for_timeout(400)
        check(f'phone {w}: tapping the legend opens it', pg.evaluate("() => { const l = document.getElementById('legend'), r = l.getBoundingClientRect(); return l.open && r.top > 0 && r.bottom <= innerHeight }"))
        if w == 390:
            pg.click('.locate-btn a'); pg.wait_for_timeout(900)
            check('phone: message about blocked location is visible on the map', pg.evaluate("() => { const t = document.getElementById('toast'); return getComputedStyle(t).opacity === '1' && /location is not available/.test(t.textContent) }"))
        check(f'phone {w}: no uncaught script errors', not errs, '; '.join(errs)[:200])
        ctx.close()
    b.close()

check('no requests to outside sites except map tiles and town search', not outside, '; '.join(sorted(set(outside)))[:200])
srv.shutdown()
fails = 0
for n, ok, d in results:
    print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''))
    fails += (not ok)
print(f'{len(results) - fails}/{len(results)} checks passed')
sys.exit(1 if fails else 0)

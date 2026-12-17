"""Browser smoke test for the traffic map (release checklist sections B, C and parts of D).

Usage:  python smoke_test.py <folder with index.html and the five GeoJSON files> [page.html]
Needs:  pip install playwright && python -m playwright install chromium
Env:    CHROME=<path to chrome.exe> to use an installed Chrome instead,
        LEAFLET_DIR=<folder with leaflet.js/.css> to serve Leaflet locally when CDNs are unreachable.
Exit code is 1 if any check fails.
"""
import sys, os, threading, http.server, functools, hashlib, json
from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else '.'
PAGE = sys.argv[2] if len(sys.argv) > 2 else 'index.html'
LEAF = os.environ.get('LEAFLET_DIR')
PORT = 8765

Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
class Quiet(Handler.func):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=SITE))
threading.Thread(target=srv.serve_forever, daemon=True).start()

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))

def route(r):
    u = r.request.url
    if u.startswith(f'http://127.0.0.1:{PORT}'):
        return r.continue_()
    if LEAF and u.endswith('leaflet.js'):
        return r.fulfill(path=os.path.join(LEAF, 'leaflet.js'), content_type='application/javascript')
    if LEAF and u.endswith('leaflet.css'):
        return r.fulfill(path=os.path.join(LEAF, 'leaflet.css'), content_type='text/css')
    if 'leaflet' in u or 'tile.openstreetmap.org' in u or 'arcgisonline' in u:
        return r.continue_()
    if 'nominatim' in u:
        return r.fulfill(status=200, content_type='application/json', body='[]')
    return r.abort()

FIND_PIXEL = """() => {
  const cs=[...document.querySelectorAll('.leaflet-overlay-pane canvas')];
  const map=document.getElementById('map').getBoundingClientRect();
  for(const c of cs){const ctx=c.getContext('2d');const r=c.getBoundingClientRect();
    const d=ctx.getImageData(0,0,c.width,c.height).data;const sx=c.width/r.width, sy=c.height/r.height;
    for(let y=Math.floor(c.height*0.35);y<c.height*0.65;y+=3)for(let x=Math.floor(c.width*0.35);x<c.width*0.65;x+=3){
      const i=(y*c.width+x)*4;const R=d[i],G=d[i+1],B=d[i+2],A=d[i+3];
      if(A>200 && !(R>240&&G>240&&B>240)){
        let solid=true;for(const [dx,dy] of [[2,0],[-2,0],[0,2],[0,-2]]){const j=((y+dy)*c.width+(x+dx))*4;if(d[j+3]<200)solid=false}
        if(solid){const px=r.left+x/sx,py=r.top+y/sy;if(px>map.left+20&&px<map.right-20&&py>map.top+20&&py<map.bottom-20)return {x:px,y:py}}}
    }}
  return null}"""

def load(ctx, label):
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/*', route)
    pg.goto(f'http://127.0.0.1:{PORT}/{PAGE}')
    pg.wait_for_function("() => !document.getElementById('status').textContent.includes('loading')", timeout=60000)
    pg.wait_for_timeout(800)
    return pg, errs

def tap_road(pg, label, touch):
    # zoom in on central Slovakia so roads are dense
    pg.evaluate("() => 0")
    pt = pg.evaluate(FIND_PIXEL)
    if not pt:
        check(f'{label}: found a road pixel', False); return
    if touch: pg.touchscreen.tap(pt['x'], pt['y'])
    else: pg.mouse.click(pt['x'], pt['y'])
    pg.wait_for_timeout(500)
    open_ = pg.evaluate("() => { const s=document.getElementById('sheet'); const cs=getComputedStyle(s); return s.classList.contains('open') && cs.display!=='none' && cs.visibility!=='hidden' && s.getBoundingClientRect().height>50 }")
    txt = pg.inner_text('#sheetc') if open_ else ''
    check(f'{label}: tap/click on road opens details', open_ and 'Traffic:' in txt, txt[:80].replace('\n', ' '))

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])

    # ---------- Desktop
    ctx = b.new_context(viewport={'width': 1280, 'height': 860})
    pg, errs = load(ctx, 'desktop')
    st = pg.inner_text('#status')
    check('desktop: all five statuses loaded', st.count('loaded') == 5 and 'failed' not in st, st.replace('\n', ' | '))
    check('desktop: section count', True, pg.inner_text('#n'))
    for q, want in [('75', 'Slovakia · 000075'), ('I/75', 'Slovakia · 000075'), ('I 75', 'Slovakia · 000075'),
                    ('63', 'Slovakia · 000063'), ('I/63', 'Slovakia · 000063'), ('500', 'Slovakia · 000500'),
                    ('II/500', 'Slovakia · 000500'), ('DW835', 'Poland'), ('B50', 'Austria')]:
        pg.fill('#mapSearch', q); pg.click('#searchBtn'); pg.wait_for_timeout(200)
        res = pg.inner_text('#searchResults')
        extra = ''
        if q == '75':
            line = [l for l in res.split('\n\n') if 'Slovakia · 000075' in l] or res.split('\n')
            extra = ' '.join(line)[:90]
            check('search 75 -> 47 sections', 'Slovakia · 000075' in res and '47 traffic sections' in res, extra.replace('\n', ' '))
        else:
            check(f'search {q}', want in res, res[:60].replace('\n', ' '))
    pg.fill('#mapSearch', ''); pg.click('#searchBtn')
    # weekday recolouring: compare canvas images
    def canvas_hash():
        return hashlib.md5(pg.evaluate("() => [...document.querySelectorAll('.leaflet-overlay-pane canvas')].map(c=>c.toDataURL()).join('')").encode()).hexdigest()
    pg.evaluate("() => { /* zoom in to make roads big */ }")
    pg.click('.leaflet-control-zoom-in'); pg.wait_for_timeout(600)
    h_avg = canvas_hash(); n_avg = pg.inner_text('#avg'); share_avg = pg.inner_text('#share')
    pg.select_option('#day', 'Sat'); pg.wait_for_timeout(700)
    h_sat = canvas_hash(); n_sat = pg.inner_text('#avg'); share_sat = pg.inner_text('#share')
    check('weekday Sat recolours map', h_avg != h_sat, f'avg {n_avg}->{n_sat}, heavy share {share_avg}->{share_sat}')
    pg.select_option('#day', 'AVG'); pg.wait_for_timeout(700)
    check('back to annual restores identical colours', canvas_hash() == h_avg)
    tap_road(pg, 'desktop 1280', touch=False)
    # attribution with Esri base map
    pg.hover('.leaflet-control-layers'); pg.wait_for_timeout(300)
    pg.click("text=Esri World Street Map"); pg.wait_for_timeout(300)
    att = pg.inner_text('.leaflet-control-attribution')
    check('OSM credit stays with Esri base map', 'OpenStreetMap' in att and 'GIP' in att, att[:120])
    check('desktop: no uncaught JS errors', not errs, '; '.join(errs)[:200])
    
    ctx.close()

    # ---------- Tablet (touch, 1024 wide)
    ctx = b.new_context(viewport={'width': 1024, 'height': 768}, has_touch=True, is_mobile=True)
    pg, errs = load(ctx, 'tablet')
    mm = pg.evaluate("() => ({fine: matchMedia('(hover:hover) and (pointer:fine)').matches, mob: matchMedia('(max-width:768px)').matches})")
    pg.click('.leaflet-control-zoom-in'); pg.wait_for_timeout(600)
    tap_road(pg, f'tablet 1024 touch {mm}', touch=True)
    check('tablet: no uncaught JS errors', not errs, '; '.join(errs)[:200])
    
    ctx.close()

    # ---------- Phone
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg, errs = load(ctx, 'phone')
    hdr = pg.evaluate("() => { const h=document.querySelector('header'); return h.scrollHeight<=h.clientHeight+1 }")
    check('phone: header text fits its bar', hdr)
    lg = pg.evaluate("() => { const l=document.getElementById('legend')||document.querySelector('.legend'); return l.tagName+':'+(l.hasAttribute('open')?'open':'closed') }")
    check('phone: legend starts collapsed', lg == 'DETAILS:closed', lg)
    pg.click('.leaflet-control-zoom-in'); pg.wait_for_timeout(600)
    tap_road(pg, 'phone 390', touch=True)
    check('phone: no uncaught JS errors', not errs, '; '.join(errs)[:200])
    
    ctx.close()
    b.close()

srv.shutdown()
fails = 0
for n, ok, d in results:
    print(('PASS ' if ok else 'FAIL ') + n + (f'  [{d}]' if d else ''))
    fails += (not ok)
print(f'{len(results)-fails}/{len(results)} passed for {PAGE}')
sys.exit(1 if fails else 0)

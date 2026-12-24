// Start-up and user interface wiring.
import { CYCLE_BANDS, DEFAULT_VIEW, DAY_NAMES, DAY_CHOICES, OLD_DAY, applyPalette, paletteName } from './config.js';
import { loadManifest, loadDataset, fetchJson, DATA } from './data.js';
import { state, recompute, isShown } from './model.js';
import { initPanes, addRoads, refreshTheme, restyle, highlightFeatures, clearHighlight, boundsOf, setCoverage, updateCoverage, coverageKind, isVisible } from './maplayers.js';
import { detailsHtml, tooltipHtml, roadHtml, esc } from './popup.js';
import { parseRoad, findRoads, townSearch, roadResultHtml, roadName } from './search.js';

const $ = id => document.getElementById(id);
const isMob = () => matchMedia('(max-width:768px)').matches;
let map, manifest, FEATURES = [], searchMarker = null, selected = null, markRenderer = null;
let groups = [];  // one per country switch: { key, ids, label, wip }; Austria's datasets share one
const load = {};  // per dataset: { state: 'idle' | 'loading' | 'ok' | 'failed', bytes, n, noCount, broken, error, done }

// ---------- map
function createMap() {
  map = L.map('map', { preferCanvas: true, zoomControl: true }).setView([DEFAULT_VIEW.lat, DEFAULT_VIEW.lng], DEFAULT_VIEW.zoom);
  initPanes(map);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: 'Map tiles © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(map);
  // One short line on the map; the full list of sources is in About. The former five-line credit
  // covered the collapsed legend on phones, so it could not be opened.
  map.attributionControl.setPrefix(false).addAttribution('<button type="button" id="creditsBtn" class="credits">Data sources and licences</button>');
  // "Show my location" button
  const Locate = L.Control.extend({
    options: { position: 'topleft' },
    onAdd() {
      const div = L.DomUtil.create('div', 'leaflet-bar locate-btn');
      const a = L.DomUtil.create('a', '', div); a.href = '#'; a.title = 'Show my location'; a.setAttribute('role', 'button'); a.setAttribute('aria-label', 'Show my location'); a.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="12" cy="12" r="7" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="2.5" fill="currentColor"/><path d="M12 1v4M12 19v4M1 12h4M19 12h4" stroke="currentColor" stroke-width="2"/></svg>';
      L.DomEvent.on(a, 'click', e => { L.DomEvent.preventDefault(e); L.DomEvent.stopPropagation(e); map.locate({ setView: true, maxZoom: 13 }); });
      return div;
    }
  });
  new Locate().addTo(map);
  L.control.scale({ imperial: false, position: 'topleft' }).addTo(map);
  let locMarker = null;
  // Point markers get their own non-clickable pane and canvas. With preferCanvas they would otherwise
  // add a second full-size canvas on top of the roads and block hover and click on road sections.
  const markPane = map.createPane('markPane'); markPane.style.zIndex = 420; markPane.style.pointerEvents = 'none';
  markRenderer = L.canvas({ pane: 'markPane' });
  map.on('locationfound', e => { if (locMarker) map.removeLayer(locMarker); locMarker = L.circleMarker(e.latlng, { renderer: markRenderer, interactive: false, radius: 7, color: '#fff', weight: 2, fillColor: '#1f6feb', fillOpacity: 1 }).addTo(map); });
  map.on('locationerror', () => toastStatus('Your location is not available. The browser may have blocked it, or the map is embedded in a page that does not allow it.'));
  map.on('click', () => { closeSheet(); if (isMob()) $('side').classList.remove('open'); });
  map.on('moveend', writeHash);
}

// Short message at the bottom of the map, visible whether or not the filter panel is open.
let toastTimer;
function toastStatus(msg) {
  const t = $('toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 6000);
}

// ---------- details panel
// Shows one section, or a whole road chosen in the search: { features, html }.
function showSheet(choice) {
  selected = choice;
  $('side').classList.remove('open');
  $('sheetc').innerHTML = choice.html();
  $('sheet').classList.add('open'); $('sheet').scrollTop = 0;
}
const openSheet = f => showSheet({ features: [f], html: () => detailsHtml(f) });
const openRoad = g => g.features.length === 1 ? openSheet(g.features[0]) : showSheet({ features: g.features, html: () => roadHtml(roadName(g), g.features) });
function closeSheet() { $('sheet').classList.remove('open'); selected = null; }
// Moves the map so that the area is not under the filter panel or the open details.
function showArea(bounds, maxZoom) {
  const free = $('map').getBoundingClientRect(), sheet = selected && $('sheet').getBoundingClientRect(), edge = 28;
  let left = isMob() ? edge : $('side').getBoundingClientRect().right + edge, bottom = edge;
  if (sheet && !isMob() && free.right - sheet.right > 450) left = sheet.right + edge;
  else if (sheet) bottom = free.bottom - sheet.top + edge;
  map.fitBounds(bounds, { paddingTopLeft: [left, 60], paddingBottomRight: [edge, bottom], maxZoom });
}

// ---------- filters & legend
// Rating filter: four cumulative groups of the eight bands (value = highest band shown).
const RATING_GROUPS = [
  { max: 2, label: 'Calm', help: 'Calm roads only: very quiet, quiet and moderate (up to 2,000 vehicles a day).' },
  { max: 4, label: 'Busy', help: 'Calm and busy roads: adds noticeable and busy (up to 5,000 vehicles a day).' },
  { max: 6, label: 'Heavy', help: 'Everything except extremely heavy roads (up to 20,000 vehicles a day).' },
  { max: 7, label: 'All', help: 'All roads, including extremely heavy ones.' }
];
const ratingGroup = v => (RATING_GROUPS.find(g => v <= g.max) || RATING_GROUPS[3]).max;
function buildRatingFilter() {
  $('maxRating').innerHTML = RATING_GROUPS.map(g => `<label><input type="radio" name="maxRating" value="${g.max}"><span>${g.label}</span></label>`).join('');
  writeRating();
}
function writeRating() {
  document.querySelectorAll('input[name=maxRating]').forEach(x => { x.checked = Number(x.value) === state.maxRating; });
  $('ratingHelp').textContent = RATING_GROUPS.find(g => g.max === state.maxRating).help + (state.truckRisk ? ' Ratings follow the selected day and include the heavy-vehicle impact.' : ' Ratings follow the selected day, without heavy-vehicle impact.');
}

function buildLegend() {
  const bands = CYCLE_BANDS;
  $('legendTitle').textContent = 'Traffic rating for cycling';
  const cols = `grid-template-columns:repeat(${bands.length},1fr)`;
  const bar = `<div class="lg-bar" style="${cols}">${bands.map(b => `<div style="background:${b.color}"></div>`).join('')}</div>`;
  const scale = `<div class="lg-scale" style="${cols}">${bands.map(b => `<span>${b.short}<br>${esc(b.label.toLowerCase())}</span>`).join('')}</div>`;
  const extra = state.coverageMask ? '<div class="lg-row"><span class="lg-mask"></span><span>No data</span></div>' : '';
  $('legendBody').innerHTML = bar + scale + `<div class="lg-note"><span>Vehicles per day, both directions</span>${extra}</div>`;
}

function readControls() {
  state.day = document.querySelector('input[name=day]:checked')?.value || 'AVG';
  state.truckRisk = $('truckRisk').checked;
  state.maxRating = ratingGroup(Number(document.querySelector('input[name=maxRating]:checked')?.value ?? 7));
  state.coverageMask = $('coverageMask').checked;
  applyPalette($('cvdPalette').checked ? 'cvd' : 'current');
  try { localStorage.setItem('palette', paletteName); } catch (e) {}
  state.countries = new Set([...document.querySelectorAll('.country:checked')].flatMap(x => x.value.split(',')));
  state.cats = new Set([...document.querySelectorAll('.cat:checked')].map(x => x.value));
}

function writeControls() {
  document.querySelectorAll('input[name=day]').forEach(x => { x.checked = x.value === state.day; });
  $('truckRisk').checked = state.truckRisk;
  writeRating();
  $('coverageMask').checked = state.coverageMask;
  $('cvdPalette').checked = paletteName === 'cvd';
  document.querySelectorAll('.country').forEach(x => { x.checked = x.value.split(',').some(id => state.countries.has(id)); });
  document.querySelectorAll('.cat').forEach(x => { x.checked = state.cats.has(x.value); });
}

function update() {
  readControls();
  recompute(FEATURES);
  restyle();
  updateCoverage();
  loadCoverage();
  buildLegend();
  updateSummary();
  writeRating();
  if (selected) { if (selected.features.some(isVisible)) $('sheetc').innerHTML = selected.html(); else closeSheet(); }
  updateFilterCount();
  renderActiveFilters();
  renderNotice();
  writeHash();
}

// ---------- always-visible summary of what the map shows (chips at the top of the map)
// Each chip opens its setting; a chip that differs from the default has an × that resets it.
function activeChips() {
  const chips = [];
  const r = { 2: 'Calm roads only', 4: 'Up to busy roads', 6: 'Up to heavy roads', 7: 'All roads' }[state.maxRating];
  chips.push({ key: 'rating', text: r, target: 'maxRating', changed: state.maxRating !== 7, reset: () => { state.maxRating = 7; } });
  if (state.cats.size !== 3) {
    const c = ['I', 'II', 'III'].filter(x => state.cats.has(x));
    const text = !c.length ? 'No road class' : c.length === 2 && c[0] === 'I' && c[1] === 'II' ? 'Class I–II' : c.length === 2 && c[0] === 'II' ? 'Class II–III' : `Class ${c.join(', ')}${c.length === 1 ? ' only' : ''}`;
    chips.push({ key: 'cats', text, target: 'cats', changed: true, reset: () => { state.cats = new Set(['I', 'II', 'III']); } });
  }
  chips.push({ key: 'day', text: { AVG: 'Annual average', WORK: 'Workday', WEEKEND: 'Weekend' }[state.day], target: 'day', changed: state.day !== 'AVG', reset: () => { state.day = 'AVG'; } });
  if (!state.truckRisk) chips.push({ key: 'hv', text: 'Rating without heavy-vehicle impact', target: 'truckRisk', changed: true, reset: () => { state.truckRisk = true; } });
  if (state.commonHeavy) chips.push({ key: 'common', text: 'Preview: comparable heavy vehicles', target: 'truckRisk', changed: true, reset: () => { state.commonHeavy = false; } });
  return chips;
}
function renderActiveFilters() {
  const chips = activeChips(), box = $('activeFilters');
  box.innerHTML = chips.map(c => `<span class="af-chip${c.changed ? ' changed' : ''}"><button type="button" class="af-open" data-key="${c.key}" title="Change this setting">${esc(c.text)}</button>${c.changed ? `<button type="button" class="af-reset" data-key="${c.key}" aria-label="Reset: ${esc(c.text)}">×</button>` : ''}</span>`).join('');
  box._chips = chips;
}
function openSetting(target) {
  const el = $(target); if (!el) return;
  if (isMob()) { $('side').classList.add('open'); $('menu').setAttribute('aria-expanded', 'true'); }
  const block = el.matches('input') ? (el.closest('label') || el) : el; // highlight the control itself, not its heading
  block.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  block.classList.remove('flash'); void block.offsetWidth; block.classList.add('flash');
  (el.matches('input') ? el : el.querySelector('input:checked, input'))?.focus({ preventScroll: true });
}

function updateSummary() {
  let n = 0, km = 0, wsum = 0, hs = 0, ts = 0;
  for (const f of FEATURES) {
    if (!isShown(f.n)) continue;
    const v = f.n.v; n++; km += f.n.km; wsum += v.total * f.n.km;
    if (v.heavy !== null) { hs += v.heavy * f.n.km; ts += v.total * f.n.km; }
  }
  const waiting = !n && Object.values(load).some(l => l.state === 'loading');
  $('n').textContent = waiting ? '—' : n.toLocaleString('en');
  $('km').textContent = waiting ? '—' : Math.round(km).toLocaleString('en');
  $('avg').textContent = km ? Math.round(wsum / km).toLocaleString('en') : '—';
  $('share').textContent = ts ? (100 * hs / ts).toFixed(1) + '%' : '—';
}

function nonDefaultFilters() {
  let c = 0;
  if (manifest && !sameSet(state.countries, defaultCountries())) c++;
  if (state.cats.size !== 3) c++;
  if (state.day !== 'AVG') c++;
  if (!state.truckRisk) c++;
  if (state.maxRating !== 7) c++;
  return c;
}
function updateFilterCount() { const c = nonDefaultFilters(); $('menu').textContent = c ? `Filters (${c})` : 'Filters'; }

// ---------- shareable link (#map=zoom/lat/lng&day=...)
const DEFAULTS = { day: 'AVG', hv: '1', max: '7', mask: '1' };
// Austria is work in progress: off unless the person turns it on.
const isWip = id => id.startsWith('AT');
const defaultCountries = () => new Set(manifest.datasets.filter(d => !isWip(d.id)).map(d => d.id));
const sameSet = (a, b) => a.size === b.size && [...a].every(x => b.has(x));
function stateParams() {
  const c = map.getCenter();
  const p = new URLSearchParams();
  p.set('map', `${map.getZoom()}/${c.lat.toFixed(4)}/${c.lng.toFixed(4)}`);
  const vals = { day: state.day, hv: state.truckRisk ? '1' : '0', max: String(state.maxRating), mask: state.coverageMask ? '1' : '0' };
  for (const [k, v] of Object.entries(vals)) if (v !== DEFAULTS[k]) p.set(k, v);
  if (manifest && !sameSet(state.countries, defaultCountries())) p.set('c', [...state.countries].join(','));
  if (state.cats.size !== 3) p.set('cls', [...state.cats].join(','));
  if (state.commonHeavy) p.set('heavy', 'common');
  if (paletteName !== 'current') p.set('palette', paletteName);
  return p;
}
let hashReady = false;
function writeHash() {
  if (!hashReady) return;
  const s = '#' + stateParams().toString().replace(/%2F/g, '/').replace(/%2C/g, ',');
  if (location.hash !== s) history.replaceState(null, '', s);
}
// The part of Europe a link may point to. Anything else (or an unreadable position) opens the standard view.
const LINK_AREA = { south: 40, north: 58, west: 2, east: 32 };
function parseView(text) {
  const parts = text.split('/');
  if (parts.length !== 3 || parts.some(x => !x.trim())) return undefined;
  const [zoom, lat, lng] = parts.map(Number), a = LINK_AREA;
  return zoom >= 0 && zoom <= 19 && lat >= a.south && lat <= a.north && lng >= a.west && lng <= a.east ? { zoom, lat, lng } : undefined;
}
// Sets the filters from the address; returns the map position in it, if any.
// What is missing gets its standard value; so does what cannot be read, with a message.
function applyLink() {
  const p = new URLSearchParams(location.hash.slice(1));
  let unreadable = false;
  const read = (key, parse, standard) => {
    if (!p.has(key)) return standard;
    const v = parse(p.get(key));
    if (v === undefined) unreadable = true;
    return v === undefined ? standard : v;
  };
  const listOf = allowed => text => {
    const given = text.split(',').filter(Boolean), known = given.filter(x => allowed.includes(x));
    return given.length && !known.length ? undefined : new Set(known);
  };
  let saved = null; try { saved = localStorage.getItem('palette'); } catch (e) {}
  applyPalette(p.get('palette') || saved);
  state.day = read('day', v => { const d = OLD_DAY[v] || v; return DAY_CHOICES.includes(d) ? d : undefined; }, 'AVG');
  state.truckRisk = p.get('hv') !== '0';
  state.maxRating = read('max', v => /^[0-7]$/.test(v) ? ratingGroup(Number(v)) : undefined, 7);
  state.commonHeavy = p.get('heavy') === 'common';
  state.coverageMask = p.get('mask') !== '0';
  state.countries = read('c', listOf(manifest.datasets.map(d => d.id)), defaultCountries());
  state.cats = read('cls', listOf(['I', 'II', 'III']), new Set(['I', 'II', 'III']));
  const view = read('map', parseView, null);
  if (unreadable) toastStatus('Part of this link could not be read, so the map uses its standard settings for it.');
  return view;
}

// ---------- search
function chooseRoad(g) {
  clearSearchMarker();
  // Turn on what the road needs: its country and class(es); relax the rating filter.
  let changed = false;
  for (const { n } of g.features) {
    if (!state.countries.has(n.country)) { state.countries.add(n.country); changed = true; }
    if (!state.cats.has(n.cls)) { state.cats.add(n.cls); changed = true; }
    if (n.band > state.maxRating) { state.maxRating = 7; changed = true; }
  }
  if (changed) { writeControls(); update(); loadRoads(); }
  openRoad(g);
  showArea(boundsOf(g.features), 13);
  highlightFeatures(g.features);
  $('searchMsg').textContent = `Showing ${roadName(g)}${changed ? ' (filters adjusted so it is visible)' : ''}.`;
}

// Roads in the part of the map on screen come first, then the countries in the order of the switches.
function sortRoads(roads) {
  const view = map.getBounds(), order = groups.map(g => g.key);
  const seen = new Map(roads.map(g => [g, view.intersects(boundsOf(g.features)) ? 0 : 1]));
  return roads.sort((a, b) => seen.get(a) - seen.get(b) || order.indexOf(a.country) - order.indexOf(b.country) || a.name.localeCompare(b.name) || a.area.localeCompare(b.area));
}
const MAX_RESULTS = 12;
function listRoads(roads) {
  const box = $('searchResults'); box.innerHTML = '';
  for (const g of sortRoads(roads).slice(0, MAX_RESULTS)) {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'search-result';
    b.innerHTML = roadResultHtml(g, g.features.filter(f => !isShown(f.n)).length);
    b.onclick = () => chooseRoad(g);
    box.appendChild(b);
  }
}
function offerMore(text, action) {
  const b = document.createElement('button'); b.type = 'button'; b.className = 'search-more';
  b.textContent = text; b.onclick = () => { b.disabled = true; action(); };
  $('searchResults').appendChild(b);
}
function clearSearchMarker() { if (searchMarker) { map.removeLayer(searchMarker); searchMarker = null; } clearHighlight(); }

// A road number is looked up in the data. "DK19" or "75 SK" means one country's road; others with the same
// number are only offered. Countries that are switched off have no data here yet: they are loaded when
// nothing is found without them, and offered otherwise.
async function searchRoad(q, wanted, no, askedForMore) {
  const msg = $('searchMsg');
  const missing = () => wanted.motorway ? [] : groups.filter(g => (!wanted.countries || wanted.countries.includes(g.key)) && g.ids.some(id => load[id].state !== 'ok'));
  let found = findRoads(wanted, FEATURES);
  if (missing().length && (askedForMore || !found.exact.length)) {
    if (!askedForMore) $('searchResults').innerHTML = '';
    msg.textContent = `Loading ${listNames(missing().map(g => g.label))} to search there too…`;
    await loadRoads(missing().flatMap(g => g.ids), true);
    if (no !== searchNo) return; // a newer search has started
    found = findRoads(wanted, FEATURES);
  }
  const { exact, sameNumber } = found, roads = exact.length ? exact : sameNumber, more = missing();
  listRoads(roads);
  if (exact.length) {
    msg.textContent = `Found ${exact.length} matching road${exact.length === 1 ? '' : 's'}${exact.length > MAX_RESULTS ? `; showing the first ${MAX_RESULTS}` : ''}.`;
    if (sameNumber.length) offerMore(`Show other roads numbered ${wanted.number}`, () => {
      listRoads(exact.concat(sameNumber)); msg.textContent = `All roads numbered ${wanted.number}.`;
    });
  } else {
    msg.textContent = (wanted.motorway ? 'Motorways, expressways and European routes are not on this map.' : `There is no road ${q} in the ${more.length ? 'countries loaded so far' : 'data'}.`)
      + (roads.length ? ' These roads have the same number.' : '');
  }
  if (more.length) offerMore(`Search ${listNames(more.map(g => g.label))} too`, () => searchRoad(q, wanted, no, true));
}

let searchNo = 0;
async function runSearch(e) {
  e?.preventDefault();
  const q = $('mapSearch').value.trim(), box = $('searchResults'), msg = $('searchMsg'), no = ++searchNo;
  if (!q) { box.innerHTML = ''; msg.textContent = 'Enter a road number or town name.'; return; }
  if (!manifest) { msg.textContent = 'The map is still loading. Please try again in a moment.'; return; }
  const wanted = parseRoad(q);
  if (wanted) return searchRoad(q, wanted, no);
  box.innerHTML = '<div class="search-msg">Searching towns…</div>'; msg.textContent = '';
  try {
    const places = await townSearch(q);
    if (no !== searchNo) return;
    box.innerHTML = '';
    if (!places.length) { msg.textContent = 'No matching town found in Slovakia, Hungary, Poland, Czechia or Austria.'; return; }
    for (const x of places) {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'search-result';
      b.innerHTML = `${esc(x.title)}<small>${esc(x.country)}${x.state ? ' · ' + esc(x.state) : ''}</small>`;
      b.onclick = () => {
        clearSearchMarker(); closeSheet();
        searchMarker = L.circleMarker([x.lat, x.lon], { renderer: markRenderer, interactive: false, radius: 8, color: '#111', weight: 2, fillColor: '#ffe600', fillOpacity: 1 }).addTo(map);
        if (x.bbox?.length === 4) showArea(L.latLngBounds([+x.bbox[0], +x.bbox[2]], [+x.bbox[1], +x.bbox[3]]), 14);
        else map.setView([x.lat, x.lon], 13);
        msg.textContent = `Showing ${x.title}.`;
        if (isMob()) $('side').classList.remove('open');
      };
      box.appendChild(b);
    }
    msg.textContent = `Found ${places.length} place${places.length === 1 ? '' : 's'}.`;
  } catch { box.innerHTML = ''; msg.textContent = 'Town search is temporarily unavailable. Road-number search still works.'; }
}

// ---------- about panel
function buildAbout() {
  const rows = manifest.datasets.map(d => `<tr><td><b>${esc(d.label)}</b></td><td>${esc(d.year)}</td><td>${esc(d.scope)}</td><td>${esc(d.source)}</td></tr>`).join('');
  $('aboutBody').innerHTML = `
  <p>This map shows how much motor traffic official counts report on each road section, and rates it for cycling. It covers cycling-relevant public roads; motorways and expressways are left out.</p>
  <h3>What the colours mean</h3>
  <p>Each road gets one of eight bands from <b>very quiet</b> (up to 500 vehicles a day) to <b>extremely heavy</b> (over 20,000). All values count both directions together. Heavy vehicles push the rating up: 250–999 heavy vehicles a day add one band, 1,000 or more add two, and a heavy share of 30% or more adds one more (at most three bands in total). You can switch this adjustment off.</p>
  <p><b>No line does not mean no traffic.</b> It means there is no published count for that road. The grey shading ("No data" in the legend) marks areas outside the datasets; inside the clear area, a road without a line has no published count. While Austria is switched off, it is shaded too; its data is downloaded when you switch it on. Turning another country off hides its roads but not its clear area.</p>
  <h3>A road's details</h3>
  <p>Click or tap a road to see its rating, the traffic per day (motor vehicles, both directions together) and how many of them are <b>heavy vehicles</b>: trucks and buses. What the sources count under this name differs: Slovakia also includes light vans up to 3.5 t and tractors, and Lower Austria and Salzburg cars with trailers. Heavy-vehicle numbers, and the ratings they raise, are therefore not fully comparable between countries. Both the number and the share of heavy vehicles are shown, because 30% can mean 50 or 2,500 trucks. When heavy vehicles push the rating up, the details say by how many bands. The tag after the numbers says what kind of value it is: <b>estimate</b> (modelled from a weekly pattern), <b>measured</b>, or <b>annual average</b> when the source has no value for the chosen day.</p>
  <p>The bar chart shows the seven days of the week: heavy vehicles in dark grey at the bottom of each bar and the chosen days highlighted. Slovak and Hungarian bars are estimates. Hungarian bars show the same value from Monday to Friday, because the source publishes one workday average. Lower Austria's bars are measured; Tuesday to Thursday share one measured average and Sunday includes public holidays. Other countries publish no breakdown by day.</p>
  <p>A short note appears only when a value or its position is less exact: an estimate from an older count, a value scaled from an earlier count, a value taken from a neighbouring section or the nearest counter, a position on the map that is approximate, or an annual value from EU noise mapping where there is no counter. <b>Source details</b> at the bottom of the panel lists the section number, counting station, source, how the line was placed and the confidence level, for checking the data.</p>
  <h3>Workdays and weekends</h3>
  <p>Besides the annual average, the map can show a <b>workday</b> (Monday–Friday) or <b>weekend</b> (Saturday–Sunday) average. Slovak, Hungarian and Czech values are <b>estimates</b>, not separate counts on each road. Slovakia uses the official weekly profiles. Hungary uses the workday and weekend pattern that Magyar Közút measured at 200 stations in 2025, with a separate pattern for heavy vehicles: at weekends they fall to about 37% of their yearly average. The counters in Lower Austria and Salzburg measure both; Upper Austria's measure workdays. Czechia uses the values the road authority ŘSD publishes for each section; ŘSD derives them from short counts and the patterns of automatic counters, so a road with unusual weekend traffic, such as one to a popular destination, can be busier than shown. Czech weekend values leave out public holidays. Poland has a <b>measured</b> working-day average on part of its roads (GPR 2025) but no weekend value. Burgenland roads stay on the annual average.</p>
  <h3>Sources</h3>
  <div style="overflow-x:auto"><table><tr><th>Country</th><th>Year</th><th>Coverage</th><th>Source</th></tr>${rows}</table></div>
  <h3>How reliable is it?</h3>
  <p>Each section has a confidence level (high, moderate or lower), shown under Source details, and less exact sections get a short note. <b>Slovakia</b> uses the official SSC section lines. <b>Hungary</b>: most sections are scaled from earlier counts (some from 2013–2015); only about one in ten was counted in 2025. About 600 sections whose road lines are wrong or doubtful in the source are redrawn along OpenStreetMap roads with the same number; 11 sections that could not be redrawn with confidence are left out. <b>Poland</b> and <b>Czechia</b>: official traffic values are placed on OpenStreetMap road lines; sections that could not be placed with confidence are left out rather than guessed. <b>Lower Austria</b>: values come from 128 permanent counters. On B roads each counter's value is drawn along the road to halfway to the next counter, at most 15 km; on L roads only 1 km at the counter is drawn. Weekday values there are measured, not modelled. 115 km of busy Lower Austria roads with no counter (more than 3 million vehicles a year) come from the EU noise-mapping data instead; they have an annual value only, with no heavy-vehicle share and no stated count year. <b>Salzburg</b>: values come from 247 counters of the 2025 census, drawn in the same way (B roads to halfway to the next counter, L roads 1 km); most were counted for one to four weeks and extrapolated to the year by the state. <b>Burgenland</b>: the official counting sections of B and L roads, each with its latest count (most from 2023, some from 2015–2022; older counts are noted in the details). Sections are placed on GIP road lines between the junctions named in the list; 64 of 327 sections could not be placed with confidence and are left out.</p>
  <h3 id="about-credits">Credits and licences</h3>
  <p><b>Traffic data:</b> Slovenská správa ciest (SSC), Magyar Közút, GDDKiA, ŘSD, Land Niederösterreich (CC BY 4.0), Land Burgenland (CC BY 4.0), Land Oberösterreich (CC BY 4.0), Land Salzburg and EU noise mapping via Umweltbundesamt (CC BY 4.0).</p>
  <p><b>Road lines:</b> © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (Open Database Licence, ODbL), SSC, Magyar Közút, <a href="https://www.gip.gv.at/">GIP.at</a> (CC BY 4.0), Land Salzburg and Land Oberösterreich (CC BY 4.0).</p>
  <p><b>Map tiles:</b> © OpenStreetMap contributors. <b>Town search:</b> OpenStreetMap Nominatim. <b>Map software:</b> <a href="https://leafletjs.com">Leaflet</a>.</p>
  <h3 id="about-privacy">Privacy</h3>
  <p>This map has no accounts, no cookies, no advertising and no visitor statistics. Your light or dark mode and colour choice are remembered only in your browser.</p>
  <ul>
    <li><b>Map images</b> come from OpenStreetMap, so its servers see your IP address and which area you look at (<a href="https://osmfoundation.org/wiki/Privacy_Policy">OpenStreetMap privacy policy</a>).</li>
    <li><b>Search:</b> road numbers are looked up in your browser. Anything else, such as a town name, is sent to OpenStreetMap's place search (Nominatim).</li>
    <li><b>Show my location</b> is used in your browser only, to move the map. The map images for that area are then requested from OpenStreetMap.</li>
    <li><b>Hosting:</b> the page is served by GitHub Pages, which records visitors' IP addresses for security (<a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub privacy statement</a>).</li>
  </ul>
  <p class="filter-help">Map version ${esc(document.querySelector('meta[name="app-version"]').content)}.</p>`;
}
// opens About, optionally scrolled to one of its headings
function openAbout(section) {
  $('about').classList.remove('hidden'); $('aboutClose').focus();
  const box = document.querySelector('#about .modal-box'), h = section && $(`about-${section}`);
  box.scrollTop = h ? h.offsetTop - 12 : 0;
}
function closeAbout() { $('about').classList.add('hidden'); $('aboutBtn').focus(); }

// ---------- loading
const listNames = a => a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`;

// Loads the given datasets that are not there yet; without ids, those of the countries switched on.
// Failed ones are tried again only on request (again = true).
async function loadRoads(ids = [...state.countries], again = false) {
  const sets = manifest.datasets.filter(d => ids.includes(d.id));
  const open = sets.filter(d => load[d.id].state === 'idle' || (again && load[d.id].state === 'failed'));
  if (open.length) {
    for (const d of open) load[d.id] = { state: 'loading', bytes: 0 };
    const done = loadBatch(open);
    for (const d of open) load[d.id].done = done;
    showLoading();
  }
  await Promise.all(sets.map(d => load[d.id].done));
}
async function loadBatch(sets) {
  const found = await Promise.all(sets.map(async d => {
    const l = load[d.id];
    try {
      const { features, noCount, broken } = await loadDataset(d, bytes => { l.bytes = bytes; showLoading(); });
      Object.assign(l, { state: 'ok', n: features.length, noCount, broken });
      return features;
    } catch (e) {
      Object.assign(l, { state: 'failed', error: e.message });
      return [];
    } finally { showLoading(); }
  }));
  const roads = found.flat();
  recompute(roads);
  FEATURES = FEATURES.concat(roads);
  addRoads(roads, openSheet, tooltipHtml);
  update();
}

const groupStates = g => g.ids.map(id => load[id]);
const groupIs = (g, st) => groupStates(g).some(l => l.state === st);

// The list under "Visible roads" (one closed line) and the message on the map.
function showLoading() {
  const loaded = groups.filter(g => groupStates(g).every(l => l.state === 'ok'));
  const total = Object.values(load).reduce((a, l) => a + (l.n || 0), 0);
  $('statusLine').textContent = groups.some(g => groupIs(g, 'loading')) ? 'Loading traffic data…'
    : `${total.toLocaleString('en')} sections loaded from ${loaded.length} ${loaded.length === 1 ? 'country' : 'countries'}`;
  $('statusList').innerHTML = groups.map(g => {
    const st = groupStates(g), sum = k => st.reduce((a, l) => a + (l[k] || 0), 0);
    const failed = st.find(l => l.state === 'failed');
    const text = failed ? `could not be loaded (${esc(failed.error)}).`
      : groupIs(g, 'loading') ? 'loading…'
      : groupIs(g, 'idle') ? 'is downloaded when you switch it on.'
      : `${sum('n').toLocaleString('en')} sections${sum('noCount') ? ` (${sum('noCount')} without a traffic count hidden)` : ''}${sum('broken') ? ` (${sum('broken')} unusable left out)` : ''}.`;
    return `<div><b>${esc(g.label)}:</b> ${text}</div>`;
  }).join('');
  renderNotice();
}

// One message at a time in the middle of the map: a country is missing, data is loading, or nothing matches.
let noticeKey = '';
function showNotice(text, button, action) {
  const box = $('notice');
  if (text + button === noticeKey) return;
  noticeKey = text + button;
  box.innerHTML = text ? `<span>${esc(text)}</span><span class="pct" aria-hidden="true"></span>${button ? `<button type="button">${esc(button)}</button>` : ''}` : '';
  if (button) box.querySelector('button').onclick = action;
}
function renderNotice() {
  const on = groups.filter(g => g.ids.some(id => state.countries.has(id)));
  const failed = on.filter(g => groupIs(g, 'failed')), loading = groups.filter(g => groupIs(g, 'loading'));
  if (loading.length) {
    showNotice(FEATURES.length ? `Loading ${listNames(loading.map(g => g.label))}…` : 'Loading traffic data…', '');
    // Everything that started together counts, also what is there already, so the number only grows.
    const running = new Set(Object.values(load).filter(l => l.state === 'loading').map(l => l.done));
    const sets = manifest.datasets.filter(d => running.has(load[d.id].done));
    const got = sets.reduce((a, d) => a + (load[d.id].state === 'loading' ? load[d.id].bytes : d.bytes), 0);
    $('notice').querySelector('.pct').textContent = `${Math.min(99, Math.round(100 * got / sets.reduce((a, d) => a + d.bytes, 0)))}%`;
  } else if (failed.length) {
    const names = listNames(failed.map(g => groupIs(g, 'ok') ? `Part of ${g.label}` : g.label));
    const why = failed.flatMap(groupStates).find(l => l.error).error;
    showNotice(`${names} could not be loaded (${why}), so some roads are missing.`, 'Try again', () => loadRoads(failed.flatMap(g => g.ids), true));
  } else if (!FEATURES.some(f => isShown(f.n))) {
    showNotice('No roads match these filters.', 'Reset filters', () => {
      state.countries = defaultCountries(); state.cats = new Set(['I', 'II', 'III']); state.maxRating = 7;
      writeControls(); update(); loadRoads();
    });
  } else showNotice('', '');
}

// Coverage shading is optional: a failure here never affects the roads.
const coverageAsked = new Set();
function loadCoverage() {
  const kind = coverageKind(), c = manifest.coverage?.[kind];
  if (!c || !state.coverageMask || coverageAsked.has(kind)) return;
  coverageAsked.add(kind);
  fetchJson(`${DATA}${c.file}?v=${c.sha256.slice(0, 12)}`).then(g => setCoverage(kind, g)).catch(() => coverageAsked.delete(kind));
}

// ---------- start
function buildCountries() {
  for (const d of manifest.datasets) {
    load[d.id] = { state: 'idle' };
    const key = isWip(d.id) ? 'AT' : d.id, g = groups.find(x => x.key === key);
    if (g) g.ids.push(d.id); else groups.push({ key, ids: [d.id], label: key === 'AT' ? 'Austria' : d.label, wip: key === 'AT' });
  }
  const beta = ' <span class="beta" tabindex="0" role="button" aria-label="About Austria: work in progress" data-tip="Work in progress. Counters in Lower Austria, Burgenland, Upper Austria and Salzburg; elsewhere only the busiest roads, from EU noise mapping. Switched off by default.">beta</span>';
  $('countries').innerHTML = groups.map(g => `<label><input class="country" type="checkbox" value="${esc(g.ids.join(','))}"> ${esc(g.label)}${g.wip ? beta : ''}</label>`).join('');
}
let linkView = null; // the map position the address asked for
function openLink() {
  linkView = applyLink();
  writeControls();
  update();
  if (linkView) map.setView([linkView.lat, linkView.lng], linkView.zoom);
  return loadRoads();
}
async function start() {
  createMap();
  if (isMob()) $('legend').removeAttribute('open');
  buildRatingFilter();
  manifest = await loadManifest();
  buildCountries();
  buildAbout();
  await openLink();
  if (!linkView) { const b = boundsOf(FEATURES.filter(f => isShown(f.n))); if (b) map.fitBounds(b, { animate: false, ...(isMob() ? { padding: [12, 12] } : { paddingTopLeft: [372, 12], paddingBottomRight: [12, 12] }) }); }
  hashReady = true; writeHash();
  setTimeout(() => map.invalidateSize(true), 100);
}

// ---------- events
document.addEventListener('change', e => {
  if (!e.target.closest('#side')) return;
  update();
  if (e.target.matches('.country:checked')) loadRoads(e.target.value.split(','), true);
});
// Another link pasted into an open map. The map's own address changes don't trigger this.
window.addEventListener('hashchange', () => {
  if (!manifest) return;
  const mode = new URLSearchParams(location.hash.slice(1)).get('mode');
  if (/^(light|dark|auto)$/.test(mode || '')) setMode(mode);
  clearSearchMarker(); openLink();
});
$('searchForm').addEventListener('submit', runSearch);
// The "beta" mark on Austria explains itself on hover (desktop) or tap (touch) without toggling the country.
$('countries').addEventListener('click', e => {
  const t = e.target.closest('.beta'); if (!t) return;
  e.preventDefault(); e.stopPropagation(); t.classList.toggle('show');
});
$('countries').addEventListener('keydown', e => { const t = e.target.closest('.beta'); if (t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); t.classList.toggle('show'); } });
document.addEventListener('click', e => { if (!e.target.closest('.beta')) document.querySelectorAll('.beta.show').forEach(x => x.classList.remove('show')); });
$('activeFilters').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const c = ($('activeFilters')._chips || []).find(x => x.key === b.dataset.key); if (!c) return;
  if (b.classList.contains('af-reset')) { c.reset(); writeControls(); update(); }
  else openSetting(c.target);
});
$('menu').addEventListener('click', () => { const o = $('side').classList.toggle('open'); $('menu').setAttribute('aria-expanded', String(o)); setTimeout(() => map.invalidateSize(false), 220); });
$('close').addEventListener('click', closeSheet);
$('aboutBtn').addEventListener('click', () => openAbout());
document.addEventListener('click', e => { if (e.target.id === 'creditsBtn') openAbout('credits'); });
$('aboutClose').addEventListener('click', closeAbout);
$('about').addEventListener('click', e => { if (e.target === $('about')) closeAbout(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { if (!$('about').classList.contains('hidden')) closeAbout(); else closeSheet(); } });
$('legend').addEventListener('toggle', () => setTimeout(() => map.invalidateSize(false), 50));
$('copyLink').addEventListener('click', async () => {
  writeHash();
  try { await navigator.clipboard.writeText(location.href); toastStatus('Link copied. It opens the map at this view with these filters.'); }
  catch { toastStatus('Copy this address: ' + location.href); }
});
let lastMobile = isMob();
window.addEventListener('resize', () => setTimeout(() => { const now = isMob(); if (now !== lastMobile) { lastMobile = now; closeSheet(); } map.invalidateSize(false); }, 120));

// ---------- light / dark mode
function setMode(m) {
  const r = document.documentElement; r.dataset.mode = m;
  r.dataset.scheme = m === 'auto' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : m;
  try { localStorage.setItem('mode', m); } catch (e) {}
  $('modeBtn').setAttribute('aria-label', r.dataset.scheme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
  refreshTheme();
}
$('modeBtn').addEventListener('click', () => setMode(document.documentElement.dataset.scheme === 'dark' ? 'light' : 'dark'));
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (document.documentElement.dataset.mode === 'auto') setMode('auto'); });
setMode(document.documentElement.dataset.mode || 'auto');

start().catch(e => {
  console.error(e);
  $('status').classList.add('hidden');
  showNotice(`The map could not be loaded (${e.message}).`, 'Try again', () => location.reload());
});

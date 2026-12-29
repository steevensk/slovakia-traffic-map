// Start-up and user interface wiring.
import { CYCLE_BANDS, DEFAULT_VIEW, DAY_CHOICES, OLD_DAY, applyPalette, paletteName } from './config.js';
import { loadManifest, loadDataset, fetchJson, DATA } from './data.js';
import { state, recompute, isShown } from './model.js';
import { initPanes, addRoads, refreshTheme, restyle, highlightFeatures, clearHighlight, boundsOf, setCoverage, updateCoverage, coverageKind, isVisible, nearestLine, roadCanvas } from './maplayers.js';
import { addRoutes, showRoutes, restyleRoutes, routeHtml, stretchesOf, eachRoute } from './routes.js';
import { addEstimates, showEstimates, restyleEstimates, eachEstimate, estimateVisible, estimateHtml, countryOn, ESTIMATE_ZOOM } from './estimates.js';
import { detailsHtml, tooltipHtml, roadHtml, esc } from './popup.js';
import { t, fmt, fmt1, has, lang, LANGS, loadLang, listNames, translatePage } from './i18n.js';
import { parseRoad, findRoads, townSearch, roadResultHtml, roadName } from './search.js';

const $ = id => document.getElementById(id);
const isMob = () => matchMedia('(max-width:768px)').matches;
let map, manifest, FEATURES = [], searchMarker = null, selected = null, markRenderer = null;
let groups = [];  // one per country switch: { key, ids, wip }; Austria's datasets share one
const label = g => t(g.key === 'PL' ? 'switch.PL' : 'country.' + g.key);
const load = {};  // per dataset: { state: 'idle' | 'loading' | 'ok' | 'failed', bytes, n, noCount, broken, error, done }

// ---------- map
function createMap() {
  map = L.map('map', { preferCanvas: true, zoomControl: true }).setView([DEFAULT_VIEW.lat, DEFAULT_VIEW.lng], DEFAULT_VIEW.zoom);
  initPanes(map);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(map);
  // One short line on the map; the full list of sources is in About. The former five-line credit
  // covered the collapsed legend on phones, so it could not be opened.
  map.attributionControl.setPrefix(false);
  // "Show my location" button
  const Locate = L.Control.extend({
    options: { position: 'topleft' },
    onAdd() {
      const div = L.DomUtil.create('div', 'leaflet-bar locate-btn');
      const a = L.DomUtil.create('a', '', div); a.href = '#'; a.dataset.i18nAttr = 'title:map.locate;aria-label:map.locate'; a.setAttribute('role', 'button'); a.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="12" cy="12" r="7" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="2.5" fill="currentColor"/><path d="M12 1v4M12 19v4M1 12h4M19 12h4" stroke="currentColor" stroke-width="2"/></svg>';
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
  map.on('locationerror', () => toastStatus(t('map.noLocation')));
  map.on('click', () => { closeSheet(); if (isMob()) openPanel(false); });
  map.on('moveend', writeHash);
  map.on('zoomend', () => { showExtras(); if (selected?.shown && !selected.shown()) closeSheet(); });
}

// ---------- language
let credits = []; // the two credit texts now on the map
function showTexts() {
  document.documentElement.lang = lang;
  translatePage();
  document.querySelectorAll('input[name=lang]').forEach(x => { x.checked = x.value === lang; });
  $('langList').value = lang; $('langCode').textContent = lang.toUpperCase();
  for (const [cls, key] of [['in', 'map.zoomIn'], ['out', 'map.zoomOut']]) {
    const b = document.querySelector('.leaflet-control-zoom-' + cls); b.title = t(key); b.setAttribute('aria-label', t(key));
  }
  credits.forEach(x => map.attributionControl.removeAttribution(x));
  credits = [t('map.tiles', { osm: '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' }), `<button type="button" id="creditsBtn" class="credits">${t('map.credits')}</button>`];
  credits.forEach(x => map.attributionControl.addAttribution(x));
  $('searchMsg').textContent = t('search.help');
  showModeLabel();
  showStrength();
  delete document.documentElement.dataset.wait;
}
// Changes the language in place: the view, the filters and an open road stay as they are.
let langInLink = false; // a link with lang= keeps it, so a club can share the Slovak map
async function setLang(code, fromLink) {
  if (!LANGS.includes(code)) return;
  try { await loadLang(code); } catch (e) { console.error(e); toastStatus(t('load.failed', { why: t('error.offline') })); return showTexts(); }
  langInLink = !!fromLink;
  if (!fromLink) try { localStorage.setItem('lang', code); } catch (e) {}
  showTexts();
  buildRatingFilter();
  $('searchResults').innerHTML = ''; searchNo++;
  if (!manifest) return;
  showCountries(); buildAbout(); update(); showLoading();
}
document.addEventListener('change', e => { if (e.target.matches('input[name=lang], #langList')) setLang(e.target.value); });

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
  openPanel(false);
  $('sheetc').innerHTML = choice.html();
  $('sheet').classList.add('open'); $('sheet').scrollTop = 0;
}
const openSheet = f => showSheet({ features: [f], html: () => detailsHtml(f) });
// A cycling route, or several that share this stretch; the whole route is marked for a moment.
function openRoute(f) {
  showSheet({ features: [], shown: () => state.routes, html: () => routeHtml(f) });
  highlightFeatures(stretchesOf(f.properties.r));
}
// A road with an estimate instead of a count.
function openEstimate(f) {
  showSheet({ features: [], shown: () => estimateVisible(f), html: () => estimateHtml(f) });
  highlightFeatures([f]);
}
const openRoad = g => g.features.length === 1 ? openSheet(g.features[0]) : showSheet({ features: g.features, html: () => roadHtml(roadName(g), g.features) });
function closeSheet() {
  if ($('sheet').contains(document.activeElement)) $('map').focus({ preventScroll: true }); // back to where the keyboard was
  $('sheet').classList.remove('open'); selected = null;
}
// The filter panel on phones, where it slides in.
function openPanel(open) {
  $('side').classList.toggle('open', open); $('menu').setAttribute('aria-expanded', String(open));
}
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
const RATING_GROUPS = [2, 4, 6, 7]; // texts: rating.2, rating.2.help, ...
const ratingGroup = v => RATING_GROUPS.find(g => v <= g) ?? 7;
function buildRatingFilter() {
  $('maxRating').innerHTML = RATING_GROUPS.map(g => `<label><input type="radio" name="maxRating" value="${g}"><span>${t('rating.' + g)}</span></label>`).join('');
  writeRating();
}
function writeRating() {
  document.querySelectorAll('input[name=maxRating]').forEach(x => { x.checked = Number(x.value) === state.maxRating; });
  $('ratingHelp').textContent = t(`rating.${state.maxRating}.help`) + ' ' + t(state.truckRisk ? 'rating.withHeavy' : 'rating.withoutHeavy');
}

function buildLegend() {
  const last = CYCLE_BANDS.length - 1;
  const row = (b, i) => `<li><i style="background:${b.color}"></i><span>${esc(t('band.' + i))}</span><b>${t(i === last ? 'legend.over' : 'legend.upTo', { value: i === last ? CYCLE_BANDS[i - 1].max : b.max })}</b></li>`;
  const cvd = paletteName === 'cvd';
  $('legendBody').innerHTML = `<div class="lg-unit">${t('legend.unit')}</div><ul class="lg-bands">${CYCLE_BANDS.map(row).join('')}</ul>
    <div class="lg-note"><button type="button" id="legendCvd" class="link">${t(cvd ? 'legend.toStandard' : 'legend.toCvd')}</button>${state.coverageMask ? `<span class="lg-row"><span class="lg-mask"></span>${t('legend.noData')}</span>` : ''}${state.routes ? `<span class="lg-row"><span class="lg-route"></span>${t('legend.routes')}</span><span class="lg-row"><span class="lg-route unpaved"></span>${t('legend.unpaved')}</span>` : ''}${state.estimates ? `<span class="lg-row"><span class="lg-estimate"></span>${t('legend.estimates')}</span>` : ''}</div>`;
}

function readControls() {
  state.day = document.querySelector('input[name=day]:checked')?.value || 'AVG';
  state.truckRisk = $('truckRisk').checked;
  state.maxRating = ratingGroup(Number(document.querySelector('input[name=maxRating]:checked')?.value ?? 7));
  state.coverageMask = $('coverageMask').checked;
  state.routes = $('routes').checked;
  state.estimates = $('estimates').checked;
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
  $('routes').checked = state.routes;
  $('estimates').checked = state.estimates;
  $('cvdPalette').checked = paletteName === 'cvd';
  showStrength();
  document.querySelectorAll('.country').forEach(x => { x.checked = x.value.split(',').some(id => state.countries.has(id)); });
  document.querySelectorAll('.cat').forEach(x => { x.checked = state.cats.has(x.value); });
}

// The extra layers. New estimates go under everything, so the band of the routes has to be put below them again.
function showExtras() { showEstimates(); showRoutes(state.routes); }

function update() {
  readControls();
  recompute(FEATURES);
  restyle();
  updateCoverage();
  loadCoverage();
  showExtras();
  loadRoutes();
  loadEstimates();
  buildLegend();
  updateSummary();
  writeRating();
  if (selected) { if (selected.shown ? selected.shown() : selected.features.some(isVisible)) $('sheetc').innerHTML = selected.html(); else closeSheet(); }
  updateFilterCount();
  renderActiveFilters();
  renderNotice();
  writeHash();
}

// ---------- always-visible summary of what the map shows (chips at the top of the map)
// Each chip opens its setting; a chip that differs from the default has an × that resets it.
function activeChips() {
  const chips = [];
  chips.push({ key: 'rating', text: t(`rating.${state.maxRating}.chip`), target: 'maxRating', changed: state.maxRating !== 7, reset: () => { state.maxRating = 7; } });
  if (state.cats.size !== 3) {
    const c = ['I', 'II', 'III'].filter(x => state.cats.has(x));
    const text = !c.length ? t('cls.chip.none') : t(c.length === 1 ? 'cls.chip.one' : 'cls.chip.more', { list: c.join(', ') === 'I, III' ? 'I, III' : c.join('–') });
    chips.push({ key: 'cats', text, target: 'cats', changed: true, reset: () => { state.cats = new Set(['I', 'II', 'III']); } });
  }
  chips.push({ key: 'day', text: t(state.day === 'AVG' ? 'day.AVG.long' : 'day.' + state.day), target: 'day', changed: state.day !== 'AVG', reset: () => { state.day = 'AVG'; } });
  if (!state.truckRisk) chips.push({ key: 'hv', text: t('chip.noHeavy'), target: 'truckRisk', changed: true, reset: () => { state.truckRisk = true; } });
  if (state.routes) chips.push({ key: 'routes', text: t('settings.routes'), target: 'routes', changed: true, reset: () => { state.routes = false; } });
  if (state.estimates) chips.push({ key: 'estimates', text: t('settings.estimates'), target: 'estimates', changed: true, reset: () => { state.estimates = false; } });
  if (state.commonHeavy) chips.push({ key: 'common', text: t('chip.preview'), target: 'truckRisk', changed: true, reset: () => { state.commonHeavy = false; } });
  return chips;
}
function renderActiveFilters() {
  const chips = activeChips(), box = $('activeFilters');
  box.innerHTML = chips.map(c => `<span class="af-chip${c.changed ? ' changed' : ''}"><button type="button" class="af-open" data-key="${c.key}" title="${esc(t('chip.change'))}">${esc(c.text)}</button>${c.changed ? `<button type="button" class="af-reset" data-key="${c.key}" aria-label="${esc(t('chip.reset', { name: c.text }))}">×</button>` : ''}</span>`).join('');
  box._chips = chips;
}
function openSetting(target) {
  const el = $(target); if (!el) return;
  if (isMob()) openPanel(true);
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
  $('n').textContent = waiting ? '—' : fmt(n);
  $('km').textContent = waiting ? '—' : fmt(km);
  $('avg').textContent = km ? fmt(wsum / km) : '—';
  $('share').textContent = ts ? fmt1(100 * hs / ts) + (lang === 'sk' ? ' %' : '%') : '—';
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
function updateFilterCount() { const c = nonDefaultFilters(); $('menu').textContent = t('head.filters') + (c ? ` (${c})` : ''); }

// ---------- shareable link (#map=zoom/lat/lng&day=...)
const DEFAULTS = { day: 'AVG', hv: '1', max: '7', mask: '1', routes: '0', est: '0' };
// Austria is work in progress: off unless the person turns it on.
const isWip = id => id.startsWith('AT');
const defaultCountries = () => new Set(manifest.datasets.filter(d => !isWip(d.id)).map(d => d.id));
const sameSet = (a, b) => a.size === b.size && [...a].every(x => b.has(x));
function stateParams() {
  const c = map.getCenter();
  const p = new URLSearchParams();
  p.set('map', `${map.getZoom()}/${c.lat.toFixed(4)}/${c.lng.toFixed(4)}`);
  const vals = { day: state.day, hv: state.truckRisk ? '1' : '0', max: String(state.maxRating), mask: state.coverageMask ? '1' : '0', routes: state.routes ? '1' : '0', est: state.estimates ? '1' : '0' };
  for (const [k, v] of Object.entries(vals)) if (v !== DEFAULTS[k]) p.set(k, v);
  if (manifest && !sameSet(state.countries, defaultCountries())) p.set('c', [...state.countries].join(','));
  if (state.cats.size !== 3) p.set('cls', [...state.cats].join(','));
  if (state.commonHeavy) p.set('heavy', 'common');
  if (paletteName !== 'current') p.set('palette', paletteName);
  if (langInLink) p.set('lang', lang);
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
  let strength = 0; try { strength = Number(localStorage.getItem('strength')); } catch (e) {}
  if (strength >= 30 && strength <= 100) state.strength = strength;
  state.day = read('day', v => { const d = OLD_DAY[v] || v; return DAY_CHOICES.includes(d) ? d : undefined; }, 'AVG');
  state.truckRisk = p.get('hv') !== '0';
  state.maxRating = read('max', v => /^[0-7]$/.test(v) ? ratingGroup(Number(v)) : undefined, 7);
  state.commonHeavy = p.get('heavy') === 'common';
  state.coverageMask = p.get('mask') !== '0';
  state.routes = p.get('routes') === '1';
  state.estimates = p.get('est') === '1';
  state.countries = read('c', listOf(manifest.datasets.map(d => d.id)), defaultCountries());
  state.cats = read('cls', listOf(['I', 'II', 'III']), new Set(['I', 'II', 'III']));
  const view = read('map', parseView, null);
  if (unreadable) toastStatus(t('link.unreadable'));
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
  $('searchMsg').textContent = t(changed ? 'search.showingAdjusted' : 'search.showing', { name: roadName(g) });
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
    msg.textContent = t('search.loading', { names: listNames(missing().map(label)) });
    await loadRoads(missing().flatMap(g => g.ids), true);
    if (no !== searchNo) return; // a newer search has started
    found = findRoads(wanted, FEATURES);
  }
  const { exact, sameNumber } = found, roads = exact.length ? exact : sameNumber, more = missing();
  listRoads(roads);
  if (exact.length) {
    msg.textContent = t(exact.length > MAX_RESULTS ? 'search.foundMany' : 'search.found', { n: exact.length, max: MAX_RESULTS });
    if (sameNumber.length) offerMore(t('search.offerSame', { number: wanted.number }), () => {
      listRoads(exact.concat(sameNumber)); msg.textContent = t('search.allSame', { number: wanted.number });
    });
  } else {
    msg.textContent = (wanted.motorway ? t('search.motorway') : t(more.length ? 'search.noneLoaded' : 'search.none', { road: q }))
      + (roads.length ? ' ' + t('search.sameNumber') : '');
  }
  if (more.length) offerMore(t('search.more', { names: listNames(more.map(label)) }), () => searchRoad(q, wanted, no, true));
}

let searchNo = 0;
async function runSearch(e) {
  e?.preventDefault();
  const q = $('mapSearch').value.trim(), box = $('searchResults'), msg = $('searchMsg'), no = ++searchNo;
  if (!q) { box.innerHTML = ''; msg.textContent = t('search.empty'); return; }
  if (!manifest) { msg.textContent = t('search.notReady'); return; }
  const wanted = parseRoad(q);
  if (wanted) return searchRoad(q, wanted, no);
  box.innerHTML = `<div class="search-msg">${t('search.towns')}</div>`; msg.textContent = '';
  try {
    const places = await townSearch(q);
    if (no !== searchNo) return;
    box.innerHTML = '';
    if (!places.length) { msg.textContent = t('search.noTown'); return; }
    for (const x of places) {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'search-result';
      b.innerHTML = `${esc(x.title)}<small>${esc(x.country)}${x.state ? ' · ' + esc(x.state) : ''}</small>`;
      b.onclick = () => {
        clearSearchMarker(); closeSheet();
        searchMarker = L.circleMarker([x.lat, x.lon], { renderer: markRenderer, interactive: false, radius: 8, color: '#111', weight: 2, fillColor: '#ffe600', fillOpacity: 1 }).addTo(map);
        if (x.bbox?.length === 4) showArea(L.latLngBounds([+x.bbox[0], +x.bbox[2]], [+x.bbox[1], +x.bbox[3]]), 14);
        else map.setView([x.lat, x.lon], 13);
        msg.textContent = t('search.showing', { name: x.title });
        if (isMob()) openPanel(false);
      };
      box.appendChild(b);
    }
    msg.textContent = t('search.foundTowns', { n: places.length });
  } catch { if (no === searchNo) { box.innerHTML = ''; msg.textContent = t('search.townsDown'); } }
}

// ---------- about panel
function buildAbout() {
  const text = (d, k) => esc(has(`ds.${d.id}.${k}`) ? t(`ds.${d.id}.${k}`) : d[k]);
  const rows = manifest.datasets.map(d => `<tr><td><b>${text(d, 'label')}</b></td><td>${text(d, 'year')}</td><td>${text(d, 'scope')}</td><td>${text(d, 'source')}</td></tr>`).join('');
  $('aboutBody').innerHTML = t('about.body', { rows, version: esc(document.querySelector('meta[name="app-version"]').content) });
}
// opens About, optionally scrolled to one of its headings
const behind = () => document.querySelectorAll('header, .app, #skip');
let aboutFrom = null;
function openAbout(section) {
  aboutFrom = document.activeElement;
  $('about').classList.remove('hidden'); $('aboutClose').focus();
  behind().forEach(e => { e.inert = true; }); // Tab stays inside the dialog
  const box = document.querySelector('#about .modal-box'), h = section && $(`about-${section}`);
  box.scrollTop = h ? h.offsetTop - 12 : 0;
}
function closeAbout() {
  $('about').classList.add('hidden'); behind().forEach(e => { e.inert = false; });
  (aboutFrom?.isConnected && aboutFrom !== document.body ? aboutFrom : $('aboutBtn')).focus();
}

// ---------- loading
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
      Object.assign(l, { state: 'failed', error: e.text || e.message });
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
  $('statusLine').textContent = groups.some(g => groupIs(g, 'loading')) ? t('load.data')
    : t('load.done', { sections: total, n: loaded.length });
  $('statusList').innerHTML = groups.map(g => {
    const st = groupStates(g), sum = k => st.reduce((a, l) => a + (l[k] || 0), 0);
    const failed = st.find(l => l.state === 'failed');
    const text = failed ? esc(t('load.failed', { why: failed.error }))
      : groupIs(g, 'loading') ? t('load.loading')
      : groupIs(g, 'idle') ? t('load.idle')
      : [t('load.sections', { n: sum('n') }), sum('noCount') && t('load.noCount', { n: sum('noCount') }), sum('broken') && t('load.broken', { n: sum('broken') })].filter(Boolean).join(' ') + '.';
    return `<div><b>${esc(label(g))}:</b> ${text}</div>`;
  }).join('');
  renderNotice();
}

// One message at a time in the middle of the map: a country is missing, data is loading, or nothing matches.
// With a close button it can be put away; it stays away until there is something else to say.
let noticeKey = '';
function showNotice(text, button, action, canClose = false) {
  const box = $('notice');
  if (text + button === noticeKey) return;
  noticeKey = text + button;
  box.innerHTML = text ? `${canClose ? `<button type="button" class="x" aria-label="${esc(t('close'))}" title="${esc(t('close'))}">×</button>` : ''}<span>${esc(text)}</span><span class="pct" aria-hidden="true"></span>${button ? `<button type="button" class="act">${esc(button)}</button>` : ''}` : '';
  box.classList.toggle('closable', !!text && canClose);
  if (button) box.querySelector('.act').onclick = action;
  if (text && canClose) box.querySelector('.x').onclick = () => { box.innerHTML = ''; $('map').focus({ preventScroll: true }); };
}
function renderNotice() {
  const on = groups.filter(g => g.ids.some(id => state.countries.has(id)));
  const failed = on.filter(g => groupIs(g, 'failed')), loading = groups.filter(g => groupIs(g, 'loading'));
  if (loading.length) {
    showNotice(FEATURES.length ? t('load.some', { names: listNames(loading.map(label)) }) : t('load.data'), '');
    // Everything that started together counts, also what is there already, so the number only grows.
    const running = new Set(Object.values(load).filter(l => l.state === 'loading').map(l => l.done));
    const sets = manifest.datasets.filter(d => running.has(load[d.id].done));
    const got = sets.reduce((a, d) => a + (load[d.id].state === 'loading' ? load[d.id].bytes : d.bytes), 0);
    $('notice').querySelector('.pct').textContent = `${Math.min(99, Math.round(100 * got / sets.reduce((a, d) => a + d.bytes, 0)))}%`;
  } else if (failed.length) {
    const names = listNames(failed.map(g => groupIs(g, 'ok') ? t('load.partOf', { name: label(g) }) : label(g)));
    const why = failed.flatMap(groupStates).find(l => l.error).error;
    showNotice(t('load.missing', { names, why }), t('load.again'), () => loadRoads(failed.flatMap(g => g.ids), true), true);
  } else if (state.countries.size && !FEATURES.some(f => isShown(f.n))) {
    showNotice(t('load.noMatch'), t('load.reset'), () => {
      state.countries = defaultCountries(); state.cats = new Set(['I', 'II', 'III']); state.maxRating = 7;
      writeControls(); update(); loadRoads();
    }, true);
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

// Cycling routes are downloaded when they are first switched on. If that fails, the switch goes off again.
let routesAsked = false;
async function loadRoutes() {
  const c = manifest?.cycling;
  if (!state.routes || routesAsked || !c) return;
  routesAsked = true;
  try {
    const data = await fetchJson(`${DATA}${c.file}?v=${c.sha256.slice(0, 12)}`);
    addRoutes(map, roadCanvas(), data, openRoute);
    showRoutes(state.routes);
  } catch (e) {
    console.error(e);
    routesAsked = false; state.routes = false; writeControls(); update();
    toastStatus(`${t('settings.routes')}: ${t('load.failed', { why: e.text || e.message })}`);
  }
}

// The estimates come the same way, one file for Slovakia and Czechia, one for Austria and one for Poland, each when its country is on.
const estimatesAsked = new Set();
// The first file keeps its own place in the manifest: a browser may still run an older copy of this script, which reads only that one.
const estimateFiles = () => [manifest?.estimates, manifest?.estimatesMore].flat().filter(Boolean);
const loadEstimates = () => { for (const c of estimateFiles()) if (state.estimates && !estimatesAsked.has(c.file) && c.countries.some(countryOn)) loadEstimateFile(c); };
async function loadEstimateFile(c) {
  estimatesAsked.add(c.file);
  try {
    const data = await fetchJson(`${DATA}${c.file}?v=${c.sha256.slice(0, 12)}`);
    addEstimates(map, roadCanvas(), data, openEstimate);
    showExtras();
  } catch (e) {
    console.error(e);
    estimatesAsked.delete(c.file); state.estimates = false; writeControls(); update();
    toastStatus(`${t('settings.estimates')}: ${t('load.failed', { why: e.text || e.message })}`);
  }
}

// ---------- start
function buildCountries() {
  for (const d of manifest.datasets) {
    load[d.id] = { state: 'idle' };
    const key = isWip(d.id) ? 'AT' : d.id, g = groups.find(x => x.key === key);
    if (g) g.ids.push(d.id); else groups.push({ key, ids: [d.id], wip: key === 'AT' });
  }
  showCountries();
}
function showCountries() {
  const beta = ` <span class="beta" tabindex="0" role="button" aria-label="${esc(t('beta.label'))}" aria-describedby="betaTip" data-tip="${esc(t('beta.tip'))}">${t('beta.tag')}</span><span id="betaTip" hidden>${esc(t('beta.tip'))}</span>`;
  $('countries').innerHTML = groups.map(g => `<label><input class="country" type="checkbox" value="${esc(g.ids.join(','))}"${g.ids.some(id => state.countries.has(id)) ? ' checked' : ''}> <span>${esc(label(g))}</span>${g.wip ? beta : ''}</label>`).join('');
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
  const code = document.documentElement.lang;
  if (code !== 'en') await loadLang(code).catch(e => console.error(e)); // English if the file is missing
  langInLink = new URLSearchParams(location.hash.slice(1)).get('lang') === lang;
  showTexts();
  showNotice(t('load.start'), '');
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
  if (e.target.matches('#estimates:checked') && map.getZoom() < ESTIMATE_ZOOM) toastStatus(t('estimate.zoom'));
  if (e.target.matches('.country:checked')) loadRoads(e.target.value.split(','), true);
});
// Another link pasted into an open map. The map's own address changes don't trigger this.
window.addEventListener('hashchange', () => {
  if (!manifest) return;
  const p = new URLSearchParams(location.hash.slice(1)), mode = p.get('mode');
  if (/^(light|dark|auto)$/.test(mode || '')) setMode(mode);
  clearSearchMarker(); openLink();
  if (LANGS.includes(p.get('lang'))) setLang(p.get('lang'), true); else langInLink = false;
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
$('menu').addEventListener('click', () => { openPanel(!$('side').classList.contains('open')); setTimeout(() => map.invalidateSize(false), 220); });
$('close').addEventListener('click', closeSheet);
$('aboutBtn').addEventListener('click', () => openAbout());
document.addEventListener('click', e => { if (e.target.id === 'creditsBtn') openAbout('credits'); });
$('aboutClose').addEventListener('click', closeAbout);
$('about').addEventListener('click', e => { if (e.target === $('about')) closeAbout(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') {
  if (!$('about').classList.contains('hidden')) closeAbout();
  else if (isMob() && $('side').classList.contains('open')) { openPanel(false); $('menu').focus(); }
  else closeSheet();
} });
// Strength of the traffic lines: follows the slider at once, redraws at most every 60 ms and is remembered on this device.
let strengthTimer = 0;
function showStrength() {
  $('strength').value = state.strength;
  $('strengthOut').textContent = state.strength + (lang === 'sk' ? ' %' : '%');
}
$('strength').addEventListener('input', e => {
  state.strength = Number(e.target.value);
  showStrength();
  try { localStorage.setItem('strength', state.strength); } catch (e) {}
  strengthTimer ||= setTimeout(() => { strengthTimer = 0; restyle(); restyleEstimates(); }, 60);
});

// Legend: the shortcut to the colours for colour vision deficiency.
document.addEventListener('click', e => {
  if (e.target.id !== 'legendCvd') return;
  $('cvdPalette').checked = !$('cvdPalette').checked; update(); $('legendCvd').focus();
});

// ---------- keyboard on the map: Leaflet moves and zooms it, Enter opens the road nearest to the cross
// The cross stands in the part of the map that neither the filter panel nor the open details cover.
function crossPoint() {
  const w = $('map').clientWidth, h = $('map').clientHeight, side = isMob() ? 0 : $('side').getBoundingClientRect().right;
  const withSheet = side + 12 + 400 + 24;
  return L.point(((w - withSheet > 320 ? withSheet : side) + w) / 2, h * (w - withSheet > 320 ? .45 : .3)).round();
}
function placeCross() { const p = crossPoint(); $('cross').style.left = p.x + 'px'; $('cross').style.top = p.y + 'px'; }
// Leaflet focuses the map on a click too, so the cross appears only once a key was used last.
document.addEventListener('keydown', () => { document.documentElement.dataset.keys = ''; }, true);
document.addEventListener('pointerdown', () => { delete document.documentElement.dataset.keys; }, true);
$('map').addEventListener('focus', placeCross);
window.addEventListener('resize', placeCross);
$('map').addEventListener('keydown', e => {
  if (e.target !== $('map') || e.key !== 'Enter') return;
  e.preventDefault();
  const near = nearestLine(crossPoint(), { route: eachRoute, estimate: eachEstimate });
  if (!near) return toastStatus(t('map.noRoad'));
  if (near.kind === 'route') openRoute(near.feature); else if (near.kind) openEstimate(near.feature); else { openSheet(near.feature); highlightFeatures([near.feature]); }
  $('close').focus();
});
$('skip').addEventListener('click', e => { e.preventDefault(); $('map').focus(); });
$('legend').addEventListener('toggle', () => setTimeout(() => map.invalidateSize(false), 50));
$('copyLink').addEventListener('click', async () => {
  writeHash();
  try { await navigator.clipboard.writeText(location.href); toastStatus(t('link.copied')); }
  catch { toastStatus(t('link.address', { address: location.href })); }
});
let lastMobile = isMob();
window.addEventListener('resize', () => setTimeout(() => { const now = isMob(); if (now !== lastMobile) { lastMobile = now; closeSheet(); } map.invalidateSize(false); }, 120));

// ---------- light / dark mode
function setMode(m) {
  const r = document.documentElement; r.dataset.mode = m;
  r.dataset.scheme = m === 'auto' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : m;
  try { localStorage.setItem('mode', m); } catch (e) {}
  showModeLabel();
  refreshTheme(); restyleRoutes(); restyleEstimates();
}
function showModeLabel() {
  const text = t(document.documentElement.dataset.scheme === 'dark' ? 'head.toLight' : 'head.toDark');
  $('modeBtn').setAttribute('aria-label', text); $('modeBtn').title = text;
}
$('modeBtn').addEventListener('click', () => setMode(document.documentElement.dataset.scheme === 'dark' ? 'light' : 'dark'));
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (document.documentElement.dataset.mode === 'auto') setMode('auto'); });
setMode(document.documentElement.dataset.mode || 'auto');

start().catch(e => {
  console.error(e);
  $('status').classList.add('hidden');
  showNotice(t('load.mapFailed', { why: e.text || e.message }), t('load.again'), () => location.reload());
});

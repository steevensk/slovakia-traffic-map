// Road-number search (in the loaded data) and town search (OpenStreetMap Nominatim).
import { NOMINATIM_COUNTRIES } from './config.js';
import { esc, countryName } from './popup.js';
import { t, lang } from './i18n.js';

const norm = s => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// The countries a prefix belongs to. LR: Carinthia's second class of L roads, L on signs and maps; "L 61" finds LR 61 too. Hungarian roads have none; Slovak and Czech ones carry their class.
const PREFIX = { dk: ['PL'], dw: ['PL'], b: ['AT'], l: ['AT'], lr: ['AT'], p: ['AT'], i: ['SK', 'CZ'], ii: ['SK', 'CZ'], iii: ['SK', 'CZ'] };
// Motorways, expressways and European routes: only a few stretches are in the data.
const MOTORWAY = ['a', 'd', 'e', 'm', 'r', 's'];
const COUNTRY_WORD = { sk: 'SK', slovakia: 'SK', slovensko: 'SK', szlovakia: 'SK', hu: 'HU', hungary: 'HU', magyarorszag: 'HU', madarsko: 'HU',
  pl: 'PL', poland: 'PL', polska: 'PL', polsko: 'PL', lengyelorszag: 'PL', cz: 'CZ', czechia: 'CZ', cesko: 'CZ', csehorszag: 'CZ',
  at: 'AT', austria: 'AT', osterreich: 'AT', rakusko: 'AT', ausztria: 'AT' };
const ROAD_WORD = /\b(road|route|cesta|silnice|droga|strasse|ut)\b/g;
const countryOf = n => n.country.startsWith('AT') ? 'AT' : n.country;

// Reads "DK19", "I/75", "II/500", "B 50", "75 SK" or "road 8". Returns null if it is not a road number (then it is a town).
export function parseRoad(text) {
  let country = null;
  const rest = norm(text).replace(ROAD_WORD, ' ').replace(/[a-z]+/g, w => COUNTRY_WORD[w] ? (country = COUNTRY_WORD[w], ' ') : w);
  const m = rest.replace(/[.\s_/-]+/g, '').match(/^([a-z]*)(\d+[a-z]?)$/);
  if (!m || (m[1] && !PREFIX[m[1]] && !MOTORWAY.includes(m[1]))) return null;
  return { prefix: m[1], number: m[2], motorway: MOTORWAY.includes(m[1]), countries: country ? [country] : PREFIX[m[1]] || null };
}

// Prefix and number of a road in the data. Slovak and some Czech roads are listed without their class.
function nameParts(n) {
  const m = norm(n.road).replace(/[\s/]+/g, '').match(/^([a-z]*)(\d+[a-z]?)$/);
  return m ? { prefix: m[1] || (n.country === 'SK' || n.country === 'CZ' ? n.cls.toLowerCase() : ''), number: m[2] } : {};
}

// Austrian B roads run through several states; L numbers are given out by each state for itself.
function groupOf(n) {
  const c = countryOf(n);
  const area = c === 'AT' && /^L/.test(n.road) ? n.region : '';
  return { key: [c, area, n.road.toLowerCase()].join('|'), country: c, area, name: n.road, features: [] };
}

// Returns the roads that fit what was typed, and those that only share the number.
export function findRoads(wanted, features) {
  const exact = new Map(), sameNumber = new Map();
  const unpadded = wanted.number.replace(/^0+(?=\d)/, '');
  for (const f of features) {
    const { prefix, number } = nameParts(f.n), c = countryOf(f.n);
    if (number !== wanted.number && !(c === 'SK' && number === unpadded)) continue;
    const fits = (!wanted.prefix || prefix === wanted.prefix || (wanted.prefix === 'l' && prefix === 'lr')) && (!wanted.countries || wanted.countries.includes(c));
    const list = fits ? exact : sameNumber, g = groupOf(f.n);
    if (!list.has(g.key)) list.set(g.key, g);
    list.get(g.key).features.push(f);
  }
  return { exact: [...exact.values()], sameNumber: [...sameNumber.values()] };
}

export async function townSearch(q) {
  const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&limit=6&countrycodes=${NOMINATIM_COUNTRIES}&addressdetails=1&namedetails=1&accept-language=${lang}&q=${encodeURIComponent(q)}`;
  const r = await fetch(url, { headers: { Accept: 'application/json' } });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  const data = await r.json();
  const local = { sk: 'name:sk', hu: 'name:hu', pl: 'name:pl', cz: 'name:cs', at: 'name:de' };
  return data.filter(x => x.lat && x.lon).map(x => {
    const a = x.address || {}, cc = String(a.country_code || '').toLowerCase(), nd = x.namedetails || {};
    const title = (local[cc] && nd[local[cc]]) || nd.name || x.name || a.city || a.town || a.village || String(x.display_name).split(',')[0];
    return { title, country: local[cc] ? countryName(cc.toUpperCase()) : a.country || '', state: a.state || '', lat: Number(x.lat), lon: Number(x.lon), bbox: x.boundingbox };
  });
}

export const roadName = g => `${countryName(g.country)}${g.area ? ', ' + t('region.' + g.area) : ''} · ${g.name}`;
export function roadResultHtml(g, hiddenCount) {
  const total = g.features.length;
  const hid = hiddenCount ? `<small class="hid">${hiddenCount === total ? t('search.hiddenAll') : t('search.hiddenSome', { hidden: hiddenCount, n: total })}</small>` : '';
  return `${esc(roadName(g))}<small>${t('search.sections', { n: total })}</small>${hid}`;
}

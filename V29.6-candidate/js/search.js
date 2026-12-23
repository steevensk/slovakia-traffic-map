// Road-number search (local) and town search (OpenStreetMap Nominatim).
// The road-number normalisation is the V29.1 production logic: Slovak SSC
// numbers are zero-padded (000075), so leading zeros are ignored when comparing.
import { NOMINATIM_COUNTRIES } from './config.js';
import { esc, countryName } from './popup.js';

export function norm(s) { return String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); }
export function roadKey(s) { return norm(s).replace(/\b(road|route|cesta|ut|út)\b/g, '').replace(/[.\s_-]+/g, '').replace(/^([ivx]+)\//, '$1').trim(); }
export function roadNumberKey(s) {
  const token = String(s).match(/\d+[a-z]?/i)?.[0]?.toLowerCase() || '';
  return token.replace(/^0+(?=\d)/, '');
}

export function roadSearchGroups(q, features) {
  const k = roadKey(q); if (!k) return [];
  const by = new Map();
  const qdigits = roadNumberKey(q);
  for (const f of features) {
    const name = f.n.road; if (!name) continue;
    const nk = roadKey(name), digits = roadNumberKey(name);
    const exact = nk === k || (qdigits && digits === qdigits && (k === qdigits || nk.endsWith(qdigits) || roadNumberKey(nk) === qdigits));
    if (!exact) continue;
    const id = f.n.country + '|' + name;
    if (!by.has(id)) by.set(id, { country: f.n.country, name, features: [] });
    by.get(id).features.push(f);
  }
  return [...by.values()].sort((a, b) => a.country.localeCompare(b.country) || a.name.localeCompare(b.name));
}

export async function townSearch(q) {
  const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&limit=6&countrycodes=${NOMINATIM_COUNTRIES}&addressdetails=1&namedetails=1&q=${encodeURIComponent(q)}`;
  const r = await fetch(url, { headers: { Accept: 'application/json' } });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  const data = await r.json();
  const local = { sk: 'name:sk', hu: 'name:hu', pl: 'name:pl', cz: 'name:cs', at: 'name:de' };
  const names = { sk: 'Slovakia', hu: 'Hungary', pl: 'Poland', cz: 'Czechia', at: 'Austria' };
  return data.filter(x => x.lat && x.lon).map(x => {
    const a = x.address || {}, cc = String(a.country_code || '').toLowerCase(), nd = x.namedetails || {};
    const title = (local[cc] && nd[local[cc]]) || nd.name || x.name || a.city || a.town || a.village || String(x.display_name).split(',')[0];
    return { title, country: names[cc] || a.country || '', state: a.state || '', lat: Number(x.lat), lon: Number(x.lon), bbox: x.boundingbox };
  });
}

export function roadResultHtml(g, hiddenCount) {
  const total = g.features.length;
  const hid = hiddenCount ? `<small class="hid">${hiddenCount === total ? 'Hidden by your filters: selecting it turns them on' : `${hiddenCount} of ${total} hidden by your filters`}</small>` : '';
  return `${esc(countryName(g.country))} · ${esc(g.name)}<small>${total.toLocaleString('en')} traffic section${total === 1 ? '' : 's'}</small>${hid}`;
}

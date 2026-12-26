// Every language must have the same texts, with the same {placeholders} and links, and nothing the code asks for may be missing.
// Usage: node tests/languages_test.mjs
import { readFileSync, readdirSync } from 'node:fs';
import { loadLang, t, dataNote, lang, LANGS } from '../js/i18n.js';

const js = new URL('../js/', import.meta.url), read = f => readFileSync(new URL(f, js), 'utf8');
const texts = {};
for (const l of LANGS) texts[l] = (await import(`../js/lang/${l}.js`)).default;
let errors = 0; const fail = m => { errors++; console.log('FAIL ' + m); };
const forms = v => typeof v === 'object' ? Object.values(v) : [v];
const holes = s => [...new Set(s.match(/\{\w+\}/g) || [])].sort().join();
const links = s => (s.match(/href="[^"]+"|id="[^"]+"/g) || []).sort().join();

for (const l of LANGS.slice(1)) {
  for (const k of Object.keys(texts.en)) if (!(k in texts[l])) fail(`${l}: no text for ${k}`);
  for (const [k, v] of Object.entries(texts[l])) {
    if (k.startsWith('ds.')) continue; // English takes these from data/manifest.json
    if (!(k in texts.en)) { fail(`${l}: ${k} is not in English`); continue; }
    for (const s of forms(v)) {
      if (!s.trim()) fail(`${l}: ${k} is empty`);
      if (holes(s) !== holes(forms(texts.en[k])[0])) fail(`${l}: ${k} has other placeholders: ${holes(s)}`);
      if (links(s) !== links(forms(texts.en[k])[0])) fail(`${l}: ${k} has other links`);
    }
    if (typeof v === 'object') for (const form of new Intl.PluralRules(l).resolvedOptions().pluralCategories) if (!(form in v) && !('other' in v)) fail(`${l}: ${k} lacks "${form}"`);
  }
}

// keys written out in the code and the page
const source = readdirSync(js).filter(f => f.endsWith('.js')).map(read).join('\n') + readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const used = new Set([...source.matchAll(/\b(?:t|later)\('([\w.]+)'[,)]/g), ...source.matchAll(/data-i18n="([\w.]+)"/g)].map(m => m[1]));
for (const m of source.matchAll(/(?:data-i18n-attr="|i18nAttr = ')([^"']+)/g)) for (const p of m[1].split(';')) used.add(p.split(':')[1]);
for (const k of used) if (!(k in texts.en)) fail(`the code asks for ${k}, which has no text`);

// every English note in the data files is translated (Polish ones quote the source)
const notes = new Set();
for (const f of ['czech_traffic_2025', 'austria_burgenland_traffic_2023', 'austria_lower_traffic_2025', 'austria_noise_roads'])
  for (const x of JSON.parse(readFileSync(new URL(`../data/${f}.geojson`, js), 'utf8')).features) if (x.properties.note) notes.add(x.properties.note);
await loadLang('sk');
for (const n of notes) if (String(dataNote(n)) === n) fail('data note without a translation: ' + n);

// plural forms
const plural = [1, 3, 5].map(n => t('road.sections', { n })).join('|');
if (plural !== '1 úsek|3 úseky|5 úsekov') fail('Slovak plural forms: ' + plural);
if (lang !== 'sk') fail('language not set');

console.log(`${Object.keys(texts.en).length} texts in ${LANGS.length} languages, ${used.size} keys in the code, ${notes.size} data notes: ${errors} problems`);
process.exit(errors ? 1 : 0);

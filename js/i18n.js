// Languages of the page. Every text shown to visitors is in js/lang/<code>.js; English fills any gap.
// js/boot.js picks the language before the page is drawn: #lang=, the last choice, then the browser's.
import en from './lang/en.js';

export const LANGS = ['en', 'sk', 'hu'];
export let lang = 'en';
let strings = en, plural = new Intl.PluralRules('en'), numbers = new Intl.NumberFormat('en');

export async function loadLang(code) {
  strings = code === 'en' ? en : (await import(`./lang/${code}.js`)).default;
  lang = code;
  plural = new Intl.PluralRules(code);
  numbers = new Intl.NumberFormat(code, { maximumFractionDigits: 0 });
}

export const fmt = v => numbers.format(Math.round(v));
export const fmt1 = v => v.toLocaleString(lang, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
// en-GB: "a, b and c" without a comma before "and"
export const listNames = a => new Intl.ListFormat(lang === 'en' ? 'en-GB' : lang, { type: 'conjunction' }).format(a.map(String));

// Text for a key. {name} is replaced by p.name; numbers get the language's own spacing, so pass years and
// road numbers as text. A text with several forms ({ one, few, other }) follows the number p.n.
export function t(key, p = {}) {
  let s = strings[key] ?? en[key];
  if (s === undefined) { console.warn('no text for ' + key); return key; }
  if (typeof s === 'object') s = s[plural.select(p.n)] ?? s.other;
  return s.replace(/\{(\w+)\}/g, (_, k) => typeof p[k] === 'number' ? fmt(p[k]) : String(p[k] ?? ''));
}
export const has = key => key in strings || key in en;

// A text that is looked up only when it is shown. Road records keep these, so they follow a change of language.
export const later = (key, p) => ({ toString: () => t(key, p) });
export const joined = (separator, parts) => ({ toString: () => parts.map(String).filter(Boolean).join(separator) });

// Notes inside the data files are written in English (Polish ones quote the source and stay as they are).
const DATA_NOTES = [
  [/^Not counted in (\d+); ŘSD uses the value of section (.+?)\.$/, 'note.czNeighbour', ['year', 'section']],
  [/^Last counted in (\d+)\.$/, 'note.lastCounted', ['year']],
  [/^Annual traffic from EU noise mapping; the count year is not stated\.$/, 'note.noise', []],
  [/^The source gives one value for (\d+) km of this road\.$/, 'note.noiseLong', ['km']],
  [/^The source gives a rounded value\.$/, 'note.rounded', []],
  [/^Counted as (B \d+) in the data sheet; now (L \d+)\.$/, 'note.renumbered', ['old', 'now']],
  [/^Values from (\d+) counting days\.$/, 'note.days', ['days']]
];
export function dataNote(text) {
  const whole = DATA_NOTES.find(([re]) => re.test(text));
  const parts = whole ? [text] : text.split(/(?<=\.) (?=The source)/);
  const found = parts.map(x => { const d = DATA_NOTES.find(([re]) => re.test(x)); return d && [d, x.match(d[0])]; });
  if (!found.every(Boolean)) return text;
  return joined(' ', found.map(([[, key, names], m]) => later(key, Object.fromEntries(names.map((n, i) => [n, m[i + 1]])))));
}

// Fills the texts of the page itself: data-i18n names the text for the content, data-i18n-attr those for attributes ("title:head.about").
export function translatePage(root = document) {
  for (const e of root.querySelectorAll('[data-i18n]')) e.textContent = t(e.dataset.i18n);
  for (const e of root.querySelectorAll('[data-i18n-attr]')) for (const pair of e.dataset.i18nAttr.split(';')) {
    const [name, key] = pair.split(':'); e.setAttribute(name, t(key));
  }
}

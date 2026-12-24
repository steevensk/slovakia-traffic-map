// Runs before the page is drawn. A separate file, not inline, so the page's security policy
// can refuse every inline script.
// 1. Light or dark: #mode=light|dark|auto, else the last choice, else the system setting.
(function () {
  var m = new URLSearchParams(location.hash.slice(1)).get('mode'), r = document.documentElement;
  if (!m) { try { m = localStorage.getItem('mode'); } catch (e) {} }
  if (!/^(light|dark|auto)$/.test(m || '')) m = 'auto';
  r.dataset.theme = 'warm'; r.dataset.mode = m;
  r.dataset.scheme = m === 'auto' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : m;
})();
// 2. Language: #lang=en|sk|hu, else the last choice, else the first of the browser's languages the page has, else English.
(function () {
  var known = /^(en|sk|hu)$/, r = document.documentElement;
  var l = new URLSearchParams(location.hash.slice(1)).get('lang');
  if (!known.test(l || '')) { l = null; try { l = localStorage.getItem('lang'); } catch (e) {} }
  if (!known.test(l || '')) l = (navigator.languages || [navigator.language || '']).map(function (x) { return x.slice(0, 2).toLowerCase(); }).find(function (x) { return known.test(x); });
  r.lang = l || 'en';
  if (r.lang !== 'en') r.dataset.wait = ''; // hides the English page until js/main.js has filled in the other language
})();
// 3. If one of the map's own scripts cannot be downloaded, nothing else can say so.
addEventListener('error', function (e) {
  if (!e.target || e.target.tagName !== 'SCRIPT') return;
  delete document.documentElement.dataset.wait;
  document.getElementById('notice').textContent = {
    en: 'The map could not be loaded. Check your connection and reload the page.',
    sk: 'Mapu sa nepodarilo načítať. Skontrolujte pripojenie a obnovte stránku.',
    hu: 'A térképet nem sikerült betölteni. Ellenőrizze a kapcsolatot, és töltse be újra az oldalt.'
  }[document.documentElement.lang];
}, true);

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
// 2. If one of the map's own scripts cannot be downloaded, nothing else can say so.
addEventListener('error', function (e) {
  if (!e.target || e.target.tagName !== 'SCRIPT') return;
  document.getElementById('notice').textContent = 'The map could not be loaded. Check your connection and reload the page.';
}, true);

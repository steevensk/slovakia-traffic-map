// An old link can carry a place and filters after the #. Keep them when the visitor opens the current map.
if (new URLSearchParams(location.hash.slice(1)).has('map')) {
  const link = document.getElementById('open');
  link.href += location.hash;
  link.textContent = 'Open this place on the current map';
}

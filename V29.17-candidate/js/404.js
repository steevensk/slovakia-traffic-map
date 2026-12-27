// The page's language, chosen by boot.js as on the map. The English texts are in 404.html.
const TEXTS = {
  sk: {
    title: 'Stránka sa nenašla · Mapa dopravy pre cyklistov', h1: 'Žiadna premávka. A ani cesta.', open: 'Otvoriť mapu dopravy', place: 'Otvoriť toto miesto na aktuálnej mape',
    p: 'Táto stránka neexistuje (chyba 404). Ak ste prišli cez odkaz na staršiu testovaciu verziu mapy, táto verzia už nie je dostupná.',
    svg: '404 nakreslené ako cesty: prvá štvorka je plná áut, nula je koleso bicykla a posledná štvorka je prázdna cesta s jedným cyklistom.'
  },
  hu: {
    title: 'Az oldal nem található · Forgalmi térkép kerékpárosoknak', h1: 'Itt nincs forgalom. Út sincs.', open: 'A forgalmi térkép megnyitása', place: 'A hely megnyitása az aktuális térképen',
    p: 'Ez az oldal nem létezik (404-es hiba). Ha a térkép egy régebbi tesztváltozatának hivatkozását követte, az a változat már nem érhető el.',
    svg: 'Utakként megrajzolt 404: az első négyes tele van autókkal, a nulla egy kerékpárkerék, az utolsó négyes üres út egyetlen kerékpárossal.'
  }
};
const text = TEXTS[document.documentElement.lang], link = document.getElementById('open');
if (text) {
  document.title = text.title;
  document.querySelector('h1').textContent = text.h1;
  document.querySelector('main p').textContent = text.p;
  document.querySelector('svg').setAttribute('aria-label', text.svg);
  link.textContent = text.open;
}
// An old link can carry a place and filters after the #. Keep them when the visitor opens the current map.
if (new URLSearchParams(location.hash.slice(1)).has('map')) {
  link.href += location.hash;
  link.textContent = text ? text.place : 'Open this place on the current map';
}

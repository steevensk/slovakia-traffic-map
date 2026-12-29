// Hungarian. Same keys as js/lang/en.js, plus ds.* for the sources table.
// Names and numbers from the data stand apart from suffixes ("Megjelenítve: {name}"), because the suffix depends on the word.
export default {
  'page.title': 'Forgalmi térkép kerékpárosoknak · Szlovákia, Magyarország, Lengyelország, Csehország, Ausztria',
  'page.skip': 'Ugrás a térképre',
  'head.title': 'Forgalmi térkép kerékpárosoknak',
  'head.about': 'Infó',
  'head.filters': 'Szűrők',
  'head.toDark': 'Váltás sötét módra',
  'head.toLight': 'Váltás világos módra',
  'head.language': 'Nyelv',
  'close': 'Bezárás',

  'rating.heading': 'Utak megjelenítése eddig a forgalomig',
  'rating.2': 'Csendes', 'rating.4': 'Élénk', 'rating.6': 'Erős', 'rating.7': 'Összes',
  'rating.2.help': 'Csak a csendes utak: nagyon csendes, csendes és mérsékelt forgalom (legfeljebb napi 2000 jármű).',
  'rating.4.help': 'Csendes és élénk utak: az érezhető és az élénk forgalmúak is (legfeljebb napi 5000 jármű).',
  'rating.6.help': 'Minden út a rendkívül erős forgalmúak kivételével (legfeljebb napi 20 000 jármű).',
  'rating.7.help': 'Minden út, a rendkívül erős forgalmúak is.',
  'rating.withHeavy': 'Az értékelés a kiválasztott napra vonatkozik, és figyelembe veszi a nehézgépjárműveket.',
  'rating.withoutHeavy': 'Az értékelés a kiválasztott napra vonatkozik, a nehézgépjárművek hatása nélkül.',
  'rating.2.chip': 'Csak csendes utak', 'rating.4.chip': 'Legfeljebb élénk forgalom', 'rating.6.chip': 'Legfeljebb erős forgalom', 'rating.7.chip': 'Összes út',

  'band.0': 'Nagyon csendes', 'band.1': 'Csendes', 'band.2': 'Mérsékelt', 'band.3': 'Érezhető',
  'band.4': 'Élénk', 'band.5': 'Erős', 'band.6': 'Nagyon erős', 'band.7': 'Rendkívül erős',
  'comfort.0': 'Kiváló kerékpározásra', 'comfort.1': 'Kényelmes', 'comfort.2': 'Általában megfelelő', 'comfort.3': 'Többnyire elfogadható',
  'comfort.4': 'Óvatosság ajánlott', 'comfort.5': 'Többnyire kellemetlen', 'comfort.6': 'Inkább kerülendő', 'comfort.7': 'Kerülendő',

  'filters.panel': 'Keresés és szűrők',
  'filters.country': 'Ország',
  'filters.category': 'Útkategória',
  'filters.day': 'Forgalom ekkor',
  'cls.I': 'I. rendű', 'cls.II': 'II. rendű', 'cls.III': 'III. rendű',
  'cls.I.tip': 'Elsőrendű főút', 'cls.II.tip': 'Másodrendű főút', 'cls.III.tip': 'Mellékút',
  'cls.chip.none': 'Nincs útkategória', 'cls.chip.one': 'Csak ez a kategória: {list}', 'cls.chip.more': 'Útkategória: {list}',
  'day.AVG': 'Éves átlag', 'day.WORK': 'Munkanap', 'day.WEEKEND': 'Hétvége',
  'day.AVG.long': 'Éves átlag', 'day.WORK.long': 'Munkanapi átlag (H–P)', 'day.WEEKEND.long': 'Hétvégi átlag (Szo–V)',
  'day.help': 'A munkanap a hétfőtől péntekig, a hétvége a szombat–vasárnap átlaga. Szlovákiában, Magyarországon és Csehországban becslés; Alsó-Ausztriában, Salzburgban és Tirolban mért érték, munkanapokon Felső-Ausztriában és Lengyelország egy részén is. A többi útnál az éves átlag marad.',
  'day.Mon': 'H', 'day.Tue': 'K', 'day.Wed': 'Sze', 'day.Thu': 'Cs', 'day.Fri': 'P', 'day.Sat': 'Szo', 'day.Sun': 'V',

  'settings.heading': 'Térképbeállítások',
  'settings.strength': 'Forgalmi vonalak erőssége',
  'settings.routes': 'Kerékpáros útvonalak',
  'settings.routes.help': 'Kézzel válogatva. Folytonos vonal: burkolt. Szaggatott: burkolatlan.',
  'settings.estimates': 'Valószínűleg nem forgalmas',
  'settings.estimates.help': 'Számlálás nélküli utak, Magyarország kivételével. Becslés, nagyításkor látszik.',
  'settings.heavy': 'Nehézgépjárművek hatása az értékelésre',
  'settings.shade': 'Adat nélküli területek árnyékolása',
  'settings.cvd': 'Színtévesztőbarát színek',
  'settings.cvd.help': 'Színtévesztés esetén könnyebben megkülönböztethetők.',
  'chip.noHeavy': 'Értékelés a nehézgépjárművek hatása nélkül',
  'chip.preview': 'Előnézet: összehasonlítható nehézgépjárművek',
  'chip.change': 'Beállítás módosítása',
  'chip.reset': 'Visszaállítás: {name}',
  'chip.all': 'Aktív szűrők és beállítások',

  'summary.heading': 'Látható utak',
  'summary.sections': 'szakasz', 'summary.km': 'km út', 'summary.average': 'átlagos jármű/nap (km-re súlyozva)', 'summary.share': 'nehézgépjárművek aránya',
  'summary.help': 'Az átlagok az út hosszával súlyozottak.',
  'link.copy': 'A nézet hivatkozásának másolása',
  'link.copied': 'Hivatkozás másolva. Ebben a nézetben, ezekkel a szűrőkkel nyitja meg a térképet.',
  'link.address': 'Másolja ki ezt a címet: {address}',
  'link.unreadable': 'A hivatkozás egy része nem olvasható, ezért a térkép ott az alapbeállításokat használja.',

  'search.heading': 'Út vagy település keresése',
  'search.placeholder': 'pl. I/63, DK19, B50, Brno',
  'search.label': 'Útszám vagy település',
  'search.button': 'Keresés',
  'search.help': 'Az útszámokat a térkép adataiban, a településneveket az OpenStreetMap helykeresőjével keressük.',
  'search.empty': 'Írjon be egy útszámot vagy településnevet.',
  'search.notReady': 'A térkép még töltődik. Próbálja újra egy pillanat múlva.',
  'search.loading': 'További országok betöltése a kereséshez: {names}…',
  'search.found': '{n} találat.',
  'search.foundMany': '{n} találat, ebből az első {max} látható.',
  'search.offerSame': 'További utak ezzel a számmal: {number}',
  'search.allSame': 'Minden út ezzel a számmal: {number}.',
  'search.motorway': 'Autópályák, autóutak és európai utak nem szerepelnek ezen a térképen.',
  'search.none': 'Az adatokban nincs ilyen út: {road}.',
  'search.noneLoaded': 'Az eddig betöltött országokban nincs ilyen út: {road}.',
  'search.sameNumber': 'Ezeknek az utaknak ugyanez a számuk.',
  'search.more': 'Keresés itt is: {names}',
  'search.towns': 'Települések keresése…',
  'search.noTown': 'Nincs ilyen település Szlovákiában, Magyarországon, Lengyelországban, Csehországban vagy Ausztriában.',
  'search.foundTowns': '{n} hely található.',
  'search.townsDown': 'A településkeresés átmenetileg nem érhető el. Az útszám szerinti keresés működik.',
  'search.showing': 'Megjelenítve: {name}.',
  'search.showingAdjusted': 'Megjelenítve: {name} (a szűrők módosultak, hogy látható legyen).',
  'search.sections': '{n} forgalmi szakasz',
  'search.hiddenAll': 'A szűrők elrejtik: kiválasztáskor bekapcsolódik',
  'search.hiddenSome': 'A szűrők által elrejtve: {hidden} / {n}',

  'map.label': 'Térkép',
  'map.keys': 'Térkép. A nyilak mozgatják, a plusz és a mínusz nagyít és kicsinyít, az Enter megnyitja a kereszthez legközelebbi utat.',
  'map.keysShort': 'Nyilak: mozgatás · + −: nagyítás · Enter: út adatai',
  'map.noRoad': 'Nincs út a kereszt közelében. Mozgassa vagy nagyítsa a térképet.',
  'map.zoomIn': 'Nagyítás', 'map.zoomOut': 'Kicsinyítés',
  'map.locate': 'Saját helyzet megjelenítése',
  'map.noLocation': 'Az Ön helyzete nem elérhető. Lehet, hogy a böngésző letiltotta, vagy a térképet beágyazó oldal nem engedélyezi.',
  'map.tiles': '© {osm} közreműködők',
  'map.credits': 'Források és licencek',
  'legend.heading': 'A forgalom értékelése kerékpárosoknak',
  'legend.unit': 'Jármű naponta, mindkét irányban',
  'legend.noData': 'Nincs adat',
  'legend.routes': 'Kerékpáros útvonal', 'legend.unpaved': 'Burkolatlan szakasz',
  'legend.estimates': 'Valószínűleg nem forgalmas (becslés)',
  'legend.upTo': '≤ {value}', 'legend.over': '> {value}',
  'legend.toCvd': 'Színtévesztőbarát színek', 'legend.toStandard': 'Alapszínek',

  'load.start': 'A térkép betöltése…',
  'load.data': 'Forgalmi adatok betöltése…',
  'load.some': 'Betöltés: {names}…',
  'load.done': '{sections} szakasz betöltve {n} országból',
  'load.failed': 'nem sikerült betölteni ({why}).',
  'load.loading': 'betöltés…',
  'load.idle': 'bekapcsoláskor töltődik le.',
  'load.sections': '{n} szakasz', 'load.noCount': '({n} forgalmi adat nélkül, elrejtve)', 'load.broken': '({n} használhatatlan, kihagyva)',
  'load.missing': 'Nem sikerült betölteni: {names} ({why}), ezért néhány út hiányzik.',
  'load.partOf': '{name} egy része',
  'load.again': 'Újra',
  'load.mapFailed': 'A térképet nem sikerült betölteni ({why}).',
  'load.noMatch': 'Egy út sem felel meg ezeknek a szűrőknek.',
  'load.reset': 'Szűrők visszaállítása',
  'error.http': 'hibakód: {code}', 'error.silent': 'a kiszolgáló nem válaszol', 'error.damaged': 'a fájl sérült', 'error.offline': 'nincs kapcsolat',

  'country.SK': 'Szlovákia', 'country.HU': 'Magyarország', 'country.PL': 'Lengyelország', 'country.CZ': 'Csehország', 'country.AT': 'Ausztria',
  'switch.PL': 'Lengyelország', // "Dél-Lengyelország" does not fit its button; the sources table says it is the south
  'beta.tag': 'béta',
  'beta.label': 'Ausztriáról: készülőben',
  'beta.tip': 'Készülőben. Számlálások Bécs kivételével minden tartományban, Stájerországban csak kevés; ott főként a legforgalmasabb utak láthatók, az uniós zajtérképezésből. Alapból kikapcsolva.',
  'region.Kärnten': 'Karintia', 'region.Steiermark': 'Stájerország', 'region.Tirol': 'Tirol', 'region.Wien': 'Bécs', 'region.Vorarlberg': 'Vorarlberg',
  'region.Oberösterreich': 'Felső-Ausztria', 'region.Niederösterreich': 'Alsó-Ausztria', 'region.Salzburg': 'Salzburg', 'region.Burgenland': 'Burgenland',

  'road.details': 'Az út adatai',
  'road.road': 'Út',
  'road.perDay': 'jármű/nap',
  'road.heavy': '{n} nehézgépjármű ({pct}%)',
  'road.noHeavy': 'nehézgépjárművek: nincs adat',
  'road.bump': 'A nehézgépjárművek {n} fokozattal rontják az értékelést',
  'road.annual': 'éves átlag', 'road.estimate': 'becslés', 'road.measured': 'mért',
  'road.byDay': 'Forgalom naponként', 'road.heavyKey': 'nehéz',
  'road.noDays': 'Ehhez az úthoz nincs napi bontás.',
  'road.range': '{from} – {to}',
  'road.sections': '{n} szakasz',
  'road.under1': '1 km alatt',
  'road.someHeavy': 'Néhány értékelést a nehézgépjárművek rontanak.',
  'road.choose': 'Egy szakasz saját adataihoz válassza ki azt a térképen.',
  'caveat.older': 'Becslés korábbi számlálásból', 'caveat.olderYear': 'Becslés korábbi számlálásból ({year})',
  'caveat.scaled': 'Közelmúltbeli számlálásból felszorozva', 'caveat.scaledYear': 'Korábbi számlálásból felszorozva ({year})',
  'caveat.noise': 'Itt nincs számlálóállomás: éves érték az uniós zajtérképezésből',
  'caveat.noiseLong': 'Egyetlen érték az út {km} km-es szakaszára',
  'caveat.nearest': 'A legközelebbi, legfeljebb 15 km-re lévő számlálóállomás értéke',
  'caveat.sampled': 'Éves átlag 1–4 hetes mintaszámlálásból',
  'caveat.position': 'A térképi helyzet hozzávetőleges',
  'caveat.neighbour': '2025-ben itt nem számláltak: a szomszédos szakasz értéke',
  'caveat.counted': 'Számlálás éve: {year}',
  'caveat.stretch': 'Egy ponton számlálták; hogy hol kezdődik a következő érték, az a mi becslésünk',
  'caveat.junction': 'Egy ponton számlálták, legfeljebb {km} km távolságig rajzolva',
  'caveat.border': 'A szomszédos tartományban számlálták ({state}, {road}), legfeljebb {km} km-re innen',
  'caveat.covid': '2020-ban számlálták, amikor kisebb volt a forgalom (Covid19)',
  'caveat.sourceNote': 'A számláláshoz megjegyzés tartozik (lásd a forrás részleteit)',

  // cycling routes: their names come with the data (pipeline/cycling_routes.json)
  'route.kind.long': 'Távolsági útvonal', 'route.kind.quiet': 'Csendes összekötő útvonal', 'route.kind.short': 'Önálló kerékpárút', 'route.kind.forest': 'Aszfaltozott erdei út',
  'route.paved': '{pct}% burkolt',
  'route.apart': '{pct}% nem közönséges közúton: kerékpárút, mezei, lezárt vagy szervizút',
  'route.busy': 'Körülbelül {km} km forgalmas úton, napi 5000 járműnél több',
  'route.noBusy': 'Nem halad napi 5000 járműnél forgalmasabb, számlált úton',
  'route.note.gap': 'Az útvonal megszakad: a hiányzó rész még nincs kijelölve.',
  'route.note.part': 'Az útvonalnak egyelőre csak egy része van a térképen.',
  'route.note.back': 'Az út a végén véget ér, visszafelé ugyanarra kell menni.',
  'route.note.train': 'Böckstein és Mallnitz között a hegyen vonattal lehet átjutni kerékpárral.',
  'route.note.bavaria': 'Kufstein és Braunau között az útvonal Bajorországon át vezet. Ez a szakasz nincs a térképen.',
  'route.source': 'Útvonal és burkolat: © OpenStreetMap közreműködők (ODbL), 2026. december. Forgalom: a térkép forgalomszámlálásai. Sok kis úton nem volt számlálás.',
  'route.source.gip': 'Útvonal: © GIP.at (CC BY 4.0), 2026. április. Burkolat: GIP.at, ahol pedig ott nincs adat, © OpenStreetMap közreműködők (ODbL), 2026. december. Forgalom: a térkép forgalomszámlálásai. Sok kis úton nem volt számlálás. A burkolat az útvonal {pct}%-án ismert, a többit burkoltnak vettük. A forrás nem jelzi, mely utak vannak lezárva az autók elől, ezért a közönséges utakon kívüli arány nagyobb lehet.',
  'route.relation': 'Útvonal az OpenStreetMapen',

  // roads without a count that are probably not busy
  'estimate.limit': 'Valószínűleg kevesebb mint napi 3000 jármű',
  'estimate.basis': 'Becslés, nem számlálás. Számlált utakon végzett próbán 100 ilyen becslésből körülbelül 98 helyes volt.',
  'estimate.basis.pl': 'Becslés, nem számlálás. Lengyelországban nincs országos számlálás a járási utakon. A Krakkói járás és a regionális utak számlálásaival összevetve 100 ilyen becslésből körülbelül 98 helyes volt.',
  'estimate.county': 'Járási út',
  'estimate.remote': 'Ez az út félreesőbb a számláltaknál, ezért a becslése kevésbé volt ellenőrizhető.',
  'estimate.misses': 'A becslés nem tud kőbányáról, terelésről vagy nyári forgalomról, és nem mond semmit a sebességről vagy az út szélességéről.',
  'estimate.zoom': 'A valószínűleg nem forgalmas utak nagyításkor látszanak.',

  'src.heading': 'A forrás részletei',
  'src.high': 'Nagy megbízhatóság', 'src.medium': 'Közepes megbízhatóság', 'src.low': 'Kisebb megbízhatóság',
  'src.year': 'adatok éve: {year}', 'src.yearUnknown': 'nincs megadva', 'src.preliminary': '{year} (előzetes)',
  'src.note': 'Megjegyzés: {text}',
  'src.section': 'szakasz: {id}', 'src.sectionKm': 'szakasz: {from}–{to} km', 'src.station': 'állomás: {id}', 'src.profile': 'forgalmi jelleg: {id}',
  'src.counter': 'számlálóállomás: {id} {name}', 'src.gpr': 'GPR-szakasz: {id}', 'src.csd': 'CSD-szakasz: {id}',
  'src.geometry': 'vonalvezetés: {name}', 'src.noiseLine': 'vonalvezetés a zajtérképezésből', 'src.lines': 'útvonalak: {name}',
  'src.noise': 'uniós zajtérképezés ({name}), CC BY 4.0', 'src.noise2025': 'uniós zajtérképezés 2025 ({name}), CC BY 4.0',
  'src.shortCount': 'rövid idejű számlálás éves értékre felszorozva', 'src.permanent': 'állandó számlálóállomás', 'src.sideRadar': 'oldalradar (SDR)', 'src.permanentAut': 'állandó számlálóállomás (AUT)',
  'conf.sk': 'Az SSC hivatalos szakaszvonalai',
  'conf.measured': 'Mért', 'conf.scaled': 'Korábbi számlálásból felszorozva', 'conf.derived': 'Képzett', 'conf.estimated': 'Becsült', 'conf.unknown': 'Ismeretlen',
  'conf.lastCounted': 'utolsó számlálás: {year}', 'conf.noYear': 'a számlálás éve nincs megadva', 'conf.accuracy': 'pontosság: ±{pct}%',
  'conf.pl': 'Vonalvezetés fokozata: {tier} (OpenStreetMap-utakra illesztve, automatikus ellenőrzéssel)',
  'conf.czLoose': 'A vonalvezetés lazább ellenőrzéssel pótolva ({tier})', 'conf.czStrict': 'A vonalvezetés szigorú ellenőrzéssel illesztve ({tier})',
  'conf.noiseLower': 'Éves forgalom az uniós zajtérképezésből (évi 3 milliónál több járművet viselő utak); ezen a szakaszon nincs számlálóállomás',
  'conf.noise': 'Éves forgalom az uniós zajtérképezésből (évi 3 milliónál több járművet viselő utak); számlálóállomási adat nem áll rendelkezésre',
  'conf.counterB': 'Mért érték, számlálóállomás: {id} ({name}); az út mentén a következő állomásig tartó távolság feléig rajzolva (legfeljebb 15 km)',
  'conf.counterL': 'Mért érték, számlálóállomás: {id} ({name}); a vonal az állomásnál 1 km utat jelöl',
  'conf.counterJunction': 'Mért érték, számlálóállomás: {id} ({name}); az út mentén a következő számozott útkereszteződésig vagy településig rajzolva (irányonként legfeljebb 5 km)',
  'conf.counterQuiet': 'Mért érték, számlálóállomás: {id} ({name}); az út mentén a következő városig vagy fő-, illetve forgalmas úttal való kereszteződésig rajzolva. Ilyen messzire csak a napi legfeljebb 3000 járművet mérő állomások értéke ér',
  'conf.border': 'Mért érték, számlálóállomás: {id} ({name}), {road} ({state}). Az útnak itt nincs saját számlálása, ezért az érték a tartományhatáron túl is folytatódik a következő városig vagy fő-, illetve forgalmas úttal való kereszteződésig',
  'conf.countPoint': 'Az út hivatalos értéke itt: {name} ({id}). A forrás csak ezt a pontot adja meg, ezért az érték a két számlálás közötti felezőponthoz legközelebbi számozott kereszteződésig van megrajzolva',
  'conf.section': 'Hivatalos számlálási szakasz, km {km}, a kilométertáblák alapján elhelyezve',
  'conf.gipLoose': 'Hivatalos szakaszkilométerek a GIP útjaira illesztve, lazább ellenőrzéssel ({tier})',
  'conf.gip': 'Hivatalos szakaszkilométerek a GIP útjaira illesztve, a jegyzékben megnevezett csomópontok között ({tier})',
  'note.shareApplied': 'Nehézgépjárművek: a közzétett nehézforgalmi arány a járműszámra vetítve.',
  'note.carinthia': 'Karintia nem közli, mikor számláltak utoljára az egyes utakon; az értékek egy része valószínűleg korábbi számlálásból van továbbvezetve.',
  'note.hours': 'A közzétett óránkénti adatokból számított átlag, 2025. október – 2026. szeptember.',
  'note.sampled': 'Az éves átlagot a tartomány számította ki 2025-ös, egy–négy hetes mintaszámlálásokból.',
  'note.czNeighbour': 'Ebben az évben itt nem számláltak: {year}. A ŘSD ennek a szakasznak az értékét használja: {section}.',
  'note.lastCounted': 'Utolsó számlálás: {year}.',
  'note.noise': 'Éves forgalom az uniós zajtérképezésből; a számlálás éve nincs megadva.',
  'note.noiseLong': 'A forrás egyetlen értéket ad meg az út {km} km-es szakaszára.',
  'note.rounded': 'A forrás kerekített értéket ad meg.',
  'note.renumbered': 'Az adatlapon szereplő útszám: {old}; mai útszám: {now}.',
  'note.days': 'Számlálási napok: {days}.',

  'ds.SK.label': 'Szlovákia', 'ds.SK.scope': 'országos, I–III. rendű utak',
  'ds.HU.label': 'Magyarország', 'ds.HU.scope': 'országos, számozott utak',
  'ds.PL.label': 'Dél-Lengyelország',
  'ds.CZ.label': 'Csehország', 'ds.CZ.scope': 'a számlálásban szereplő mind a 13 kerület (Prága városi útjai nem szerepelnek benne), I–III. rendű utak', 'ds.CZ.source': 'ŘSD, Celostátní sčítání dopravy 2025 (V2, előzetes)',
  'ds.AT.label': 'Ausztria · Burgenland', 'ds.AT.scope': 'B és L utak, a 327 hivatalos számlálási szakaszból 263', 'ds.AT.year': '2008–2023 (szakaszonként a legutóbbi számlálás, többnyire 2023)', 'ds.AT.source': 'Land Burgenland, Verkehrszählung Dauerzählstellen und Zählabschnitte 2008–2023 (CC BY 4.0, data.gv.at); vonalvezetés: GIP',
  'ds.ATN.label': 'Ausztria · Alsó-Ausztria', 'ds.ATN.scope': 'B utak 110 állandó számlálóállomás alapján, 18 állomás L utakon, 113 km forgalmas út az uniós zajtérképezésből', 'ds.ATN.year': '2025 (a zajtérképezési szakaszoknál nincs megadva)', 'ds.ATN.source': 'Land Niederösterreich, automatische Dauerzählstellen 2025 (CC BY 4.0); uniós zajtérképezés, fő közutak (CC BY 4.0); vonalvezetés: GIP',
  'ds.ATO.label': 'Ausztria · Felső-Ausztria', 'ds.ATO.scope': 'B utak 107 állandó számlálóállomás alapján, 27 állomás L utakon', 'ds.ATO.year': '2015–2025 (állomásonként a legutóbbi teljes év, többnyire 2025)', 'ds.ATO.source': 'Land Oberösterreich, Punktuelle Verkehrszählungsdaten (CC BY 4.0, data.gv.at); útvonalak: Land Oberösterreich, Landesstraßen L + B (CC BY 4.0)',
  'ds.ATS.label': 'Ausztria · Salzburg', 'ds.ATS.scope': 'B utak 112 számlálóállomás alapján, 135 állomás L utakon', 'ds.ATS.source': 'Land Salzburg, Verkehrsstärken 2025; kilométertáblák: Land Salzburg (data.gv.at); útvonalak: GIP.at (CC BY 4.0)',
  'ds.ATR.label': 'Ausztria · Karintia, Tirol, Vorarlberg és 2020-as szakaszok', 'ds.ATR.scope': 'Karintia: B és L utak, 950 érték; Tirol: 162 állomás; Vorarlberg: 113 állomás; újabb állomás nélküli B utak Felső-Ausztriában (124 szakasz) és Stájerországban (10 szakasz)', 'ds.ATR.year': 'Karintia 2024, Tirol 2025 (9 állomás: 2025. október – 2026. szeptember), a többi 2020', 'ds.ATR.source': 'Land Kärnten, Verkehrsdaten 2024; Land Tirol, Automatische Straßenverkehrszählung 2025 és Stundendaten; BMIMI, Straßenverkehrszählung 2020; kilométertáblák: GIP.at (CC BY 4.0); útvonalak: OpenStreetMap (ODbL)',
  'ds.ATM.label': 'Ausztria · forgalmas utak, többi tartomány', 'ds.ATM.scope': 'évi mintegy 3 milliónál több járművet viselő B, L és P utak, ahol nincs számlálóállomási adat: főként Bécs és Stájerország, valamint hiányzó részek a többi tartományban', 'ds.ATM.year': 'nincs megadva (uniós zajtérképezés, 2025-ös kör)', 'ds.ATM.source': 'Az EU környezeti zajról szóló irányelve, fő közutak, 2025-ös kör (Umweltbundesamt / BMIMI, CC BY 4.0, data.gv.at)',

  'about.heading': 'Az adatokról',
  'about.body': `
  <p>A térkép azt mutatja, hogy a hivatalos forgalomszámlálások szerint mekkora a gépjárműforgalom az egyes útszakaszokon, és ezt a kerékpárosok szempontjából értékeli. A kerékpározás szempontjából fontos közutakat tartalmazza; az autópályák és autóutak kimaradtak.</p>
  <h3>Mit jelentenek a színek?</h3>
  <p>Minden út nyolc fokozat egyikébe kerül a <b>nagyon csendes</b> forgalomtól (legfeljebb napi 500 jármű) a <b>rendkívül erősig</b> (20 000 felett). Minden érték a két irányt együtt tartalmazza. A nehézgépjárművek rontják az értékelést: napi 250–999 nehézgépjármű egy, 1000 vagy több két fokozattal, a 30%-os vagy nagyobb arány pedig további eggyel (összesen legfeljebb hárommal). Ez a módosítás kikapcsolható.</p>
  <p><b>Színtévesztés</b> esetén egyes alapszínek hasonlónak látszhatnak, főleg az „érezhető” és az „erős”. Kapcsolja be a „Színtévesztőbarát színek” beállítást a jelmagyarázatban vagy a térképbeállításoknál.</p>
  <p><b>Ha egy úton nincs vonal, az nem azt jelenti, hogy nincs rajta forgalom.</b> Azt jelenti, hogy az útról nincs közzétett számlálás. A szürke árnyékolás (a jelmagyarázatban „Nincs adat”) az adatkészleteken kívüli területeket jelöli; az árnyékolatlan területen a vonal nélküli útról nincs közzétett számlálás. Ausztria kikapcsolt állapotban szintén árnyékolt; adatai bekapcsoláskor töltődnek le. Más ország kikapcsolása elrejti az utakat, de a területet nem árnyékolja.</p>
  <h3>Egy út adatai</h3>
  <p>Kattintson vagy koppintson egy útra: megjelenik az értékelése, a napi forgalma (gépjárművek, a két irány együtt), és az, hogy ebből mennyi a <b>nehézgépjármű</b>, vagyis a teherautó és az autóbusz. A források ezen nem ugyanazt értik: Szlovákia a 3,5 tonnáig terjedő kisteherautókat és a traktorokat, Alsó-Ausztria és Salzburg az utánfutós személyautókat is ide számítja. A nehézgépjárművek száma és az általuk rontott értékelés ezért országok között nem teljesen összehasonlítható. A szám és az arány is látható, mert a 30% jelenthet 50 vagy 2500 teherautót is. Ha a nehézgépjárművek rontják az értékelést, az adatlap megmutatja, hány fokozattal. A számok utáni jelölés az érték fajtáját adja meg: <b>becslés</b> (heti lefutásból számított), <b>mért</b>, vagy <b>éves átlag</b>, ha a forrásnak nincs értéke a kiválasztott napra.</p>
  <p>Az oszlopdiagram a hét hét napját mutatja: a nehézgépjárművek sötétebb árnyalattal az oszlopok alján, a kiválasztott napok kiemelve láthatók. A szlovák és a magyar oszlopok becslések. A magyar oszlopok hétfőtől péntekig azonosak, mert a forrás egyetlen munkanapi átlagot közöl. Alsó-Ausztria oszlopai mért értékek; a kedd–csütörtök közös mért átlag, a vasárnap az ünnepnapokat is tartalmazza. A többi ország nem közöl napi bontást.</p>
  <p>Rövid megjegyzés csak akkor jelenik meg, ha az érték vagy a helyzete kevésbé pontos: korábbi számláláson alapuló becslés, korábbi számlálásból felszorzott érték, szomszédos szakasz vagy a legközelebbi számlálóállomás értéke, hozzávetőleges térképi helyzet, illetve számlálóállomás hiányában az uniós zajtérképezés éves értéke. Az adatlap alján <b>A forrás részletei</b> az ellenőrzéshez megadja a szakasz számát, a számlálóállomást, a forrást, a vonal elhelyezésének módját és a megbízhatóságot.</p>
  <p><b>Billentyűzettel:</b> a térképre a Tab billentyűvel léphet. A nyilak mozgatják, a plusz és a mínusz nagyít és kicsinyít, az Enter megnyitja a kereszthez legközelebbi utat. Az Escape bezárja az adatlapot.</p>
  <h3>Munkanapok és hétvégék</h3>
  <p>Az éves átlag mellett a térkép <b>munkanapi</b> (hétfő–péntek) és <b>hétvégi</b> (szombat–vasárnap) átlagot is tud mutatni. A szlovák, a magyar és a cseh értékek <b>becslések</b>, nem utankénti külön számlálások. Szlovákia a hivatalos heti lefutásokat használja. Magyarországon a Magyar Közút által 2025-ben 200 állomáson mért munkanapi és hétvégi arányokat használjuk, a nehézgépjárművekre külön: hétvégén az éves átlaguk mintegy 37%-ára csökkennek. Alsó-Ausztria, Salzburg és Tirol számlálóállomásai mindkettőt mérik, Felső-Ausztriáéi a munkanapokat. Csehországban a ŘSD szakaszonként közzétett értékeit használjuk; ezeket rövid számlálásokból és automata állomások lefutásaiból származtatják, ezért egy szokatlan hétvégi forgalmú, például népszerű úti célhoz vezető út forgalmasabb lehet a jelzettnél. A cseh hétvégi értékek nem tartalmazzák az ünnepnapokat. Lengyelországban az utak egy részén van <b>mért</b> munkanapi átlag (GPR 2025), hétvégi érték nincs. Burgenland, Karintia és Vorarlberg útjainál, valamint a 2020-ban számlált szakaszoknál az éves átlag marad.</p>
  <h3>Kerékpáros útvonalak</h3>
  <p>Az országok alatt bekapcsolhatók a <b>kerékpáros útvonalak</b>, amelyeket lila vonal jelöl: folytonos, ahol burkoltak, szaggatott, ahol egy szakasz több mint 100 m hosszan burkolatlan. Ez kézzel összeállított válogatás, nem az összes kijelölt útvonal: távolsági útvonalak, csendes összekötések, önálló kerékpárutak és aszfaltozott erdei utak, amelyek segítenek elkerülni a forgalmat. A legtöbb legalább 95%-ban burkolt, néhány ismert útvonal jóval kevésbé, de legalább körülbelül háromnegyed részben. Ausztriában egy kis rész burkolata nincs rögzítve; az ilyen szakaszok burkoltként szerepelnek. Az útvonalra koppintva látható a hossza, a burkolata és a forgalmas utakon megtett távolság. Ahol az útvonal közúton halad, mindkettő látszik, és a koppintás az út forgalmát nyitja meg. Az útvonalak és a burkolat adatai az OpenStreetMapből, Ausztriában a GIP.at-ból származnak; a kijelölés, a lezárások és a burkolat változhat. A burkolt útvonal nem mindig autómentes.</p>
  <h3>Valószínűleg nem forgalmas</h3>
  <p>Szlovákiában, Csehországban, Ausztriában és Lengyelországban a legtöbb kis útról nincs számlálás. Az országok alatt bekapcsolhatók azok, amelyek <b>valószínűleg nem forgalmasak</b>: valószínűleg kevesebb mint napi 3000 jármű halad rajtuk. Vékony, szaggatott szürke vonal jelöli őket, szám nélkül, mert ez <b>becslés, nem számlálás</b>. A becslés alapja az út által összekötött települések mérete, az, hogy átmenő út, rövidítés vagy zsákutca-e, az út környezete és a közeli főutak számlálásai. Egy próbán 2409 harmadosztályú szakasz számlálását rejtettük el, mindig egész területeket egyszerre: a megjelölt hossz körülbelül 98%-a helyes volt, és napi 5000 járműnél több szinte sehol nem fordult elő. Ugyanez a próba 1049 osztrák L úti szakaszon 98–99%-ot adott. <b>Lengyelországban</b> nincs országos számlálás a járási utakon, ezért ott a becslés a másik három országból származik; a Krakkói járás 488 számlálásával (99% helyes) és a regionális utak 1048 szakaszával (98%) vetettük össze. Alsó-Ausztriában kevés L úton van számlálás, ezért ott a becslés bizonytalanabb. A számláltaknál félreesőbb utak becslése kevésbé volt ellenőrizhető, ezt az adatlapjuk jelzi. Az a kis út, amelyen nincs ilyen vonal, nem ment át a próbán, vagy Szlovákiában és Csehországban nincs harmadosztályú száma; nem biztos, hogy forgalmas.</p>
  <h3>Források</h3>
  <div class="scroll" tabindex="0"><table><tr><th>Ország</th><th>Év</th><th>Lefedettség</th><th>Forrás</th></tr>{rows}</table></div>
  <h3>Mennyire megbízható?</h3>
  <p>Minden szakasznak van megbízhatósági szintje (nagy, közepes vagy kisebb), ez a forrás részleteinél látható; a kevésbé pontos szakaszokhoz rövid megjegyzés tartozik. <b>Szlovákia</b> az SSC hivatalos szakaszvonalait használja. <b>Magyarország</b>: a legtöbb szakasz értéke korábbi számlálásból felszorzott (némelyik 2013–2015-ből), 2025-ben csak nagyjából minden tizediken számláltak. Mintegy 600 szakaszt, amelynek vonala a forrásban hibás vagy kétes, az OpenStreetMap azonos számú útjai mentén újrarajzoltunk; 11 megbízhatóan nem újrarajzolható szakasz kimaradt. <b>Lengyelország</b> és <b>Csehország</b>: a hivatalos forgalmi értékek az OpenStreetMap útvonalaira kerültek; a megbízhatóan el nem helyezhető szakaszok találgatás helyett kimaradtak. <b>Alsó-Ausztria</b>: az értékek 128 állandó számlálóállomásról származnak. A B utakon az állomás értéke az út mentén a következő állomásig tartó távolság feléig, legfeljebb 15 km-ig van megrajzolva, az L utakon a hossz a forgalomtól függ. A napi legfeljebb 3000 járművet mérő állomás értéke a következő városig vagy fő-, illetve forgalmas úttal való kereszteződésig ér, bármilyen messze van, a tartományhatáron túl is, ha ott az útnak nincs saját számlálása. Próbánk több számlálással rendelkező utakon: az így hozzáadott hossz 87%-án valóban legfeljebb napi 3000 jármű halad. A forgalmasabb állomás értéke a következő számozott útkereszteződésig vagy településig ér, irányonként legfeljebb 5 km-ig. Ahol ez nem volt megállapítható, a vonal 1 km. A napi értékek itt mértek, nem becsültek. További 113 km forgalmas, számlálóállomás nélküli út (évi 3 milliónál több jármű) az uniós zajtérképezésből származik; ezeknek csak éves értékük van, nehézgépjármű-arány és számlálási év nélkül. <b>Salzburg</b>: az értékek a 2025-ös számlálás 247 állomásáról származnak, ugyanígy megrajzolva (B utak a következő állomásig tartó távolság feléig, L utak a fenti szabály szerint); a legtöbb helyen egy–négy hétig számláltak, és a tartomány számította át éves értékre. <b>Karintia</b>: 2024-es hivatalos értékek a B és L utak 950 pontján. A forrás nem adja meg a szakaszhatárokat, ezért becslésünk, hogy hol ér véget az egyik érték és hol kezdődik a következő; az értékek egy része valószínűleg korábbi számlálásból van továbbvezetve. <b>Tirol</b>: 162 számlálóállomás, szinte mind 2025-ös átlaggal, Alsó-Ausztriához hasonlóan megrajzolva. <b>Vorarlberg</b>: a 2020-as országos számlálás 115 állomása. <b>Felső-Ausztria</b>: 134 állomás; ahol állomás nélküli B úton van a 2020-as számlálásnak szakasza, ott az látható a távoli állomás értéke helyett. <b>Stájerország</b>: a 2020-as számlálás 10 szakasza. A forgalom 2020-ban a Covid19 miatt mintegy tizedével kisebb volt a mainál, ezt az adatlap jelzi. <b>Burgenland</b>: a B és L utak hivatalos számlálási szakaszai, mindegyik a legutóbbi számlálással (többnyire 2023, néhány 2015–2022; a régebbieket az adatlap jelzi). A szakaszok a GIP útvonalaira kerültek a jegyzékben megnevezett csomópontok között; a 327 szakaszból 64 nem volt megbízhatóan elhelyezhető, ezért kimaradt.</p>
  <h3 id="about-credits">Források és licencek</h3>
  <p><b>Forgalmi adatok:</b> Slovenská správa ciest (SSC), Magyar Közút, GDDKiA, ŘSD, Land Niederösterreich (CC BY 4.0), Land Burgenland (CC BY 4.0), Land Oberösterreich (CC BY 4.0), Land Salzburg, Land Kärnten, Land Tirol, BMIMI (2020-as országos számlálás), valamint az uniós zajtérképezés az Umweltbundesamt közzétételében (CC BY 4.0).</p>
  <p><b>Útvonalak:</b> © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> közreműködők (Open Database Licence, ODbL), SSC, Magyar Közút, <a href="https://www.gip.gv.at/">GIP.at</a> (CC BY 4.0), Land Salzburg és Land Oberösterreich (CC BY 4.0).</p>
  <p><b>Alaptérkép:</b> © OpenStreetMap közreműködők. <b>Településkeresés:</b> OpenStreetMap Nominatim. <b>Térképszoftver:</b> <a href="https://leafletjs.com">Leaflet</a>.</p>
  <h3 id="about-privacy">Adatvédelem</h3>
  <p>A térképen nincs felhasználói fiók, süti, hirdetés és látogatottsági statisztika. A választott nyelvet, a világos vagy sötét módot, a színeket és a vonalak erősségét csak az Ön böngészője jegyzi meg.</p>
  <ul>
    <li><b>A térképképek</b> az OpenStreetMaptől érkeznek, így annak kiszolgálói látják az Ön IP-címét és a megtekintett területet (<a href="https://osmfoundation.org/wiki/Privacy_Policy">az OpenStreetMap adatvédelmi szabályzata</a>, angolul).</li>
    <li><b>Keresés:</b> az útszámokat az Ön böngészője keresi meg. Minden mást, például a településneveket, a választott nyelvvel együtt az OpenStreetMap helykeresője (Nominatim) kapja meg.</li>
    <li><b>Az Ön helyzetét</b> csak a böngészője használja a térkép mozgatásához. Az adott terület térképképeit ezután az OpenStreetMaptől kéri le.</li>
    <li><b>Tárhely:</b> az oldalt a GitHub Pages szolgálja ki, amely biztonsági okból rögzíti a látogatók IP-címét (<a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">a GitHub adatvédelmi nyilatkozata</a>, angolul).</li>
  </ul>
  <p class="filter-help">A térkép verziója: {version}.</p>`
};

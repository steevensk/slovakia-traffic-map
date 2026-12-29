// English: the reference. js/lang/sk.js and hu.js have the same keys (tests/languages_test.mjs checks that).
export default {
  'page.title': 'Traffic map for cyclists · Slovakia, Hungary, Poland, Czechia, Austria',
  'page.skip': 'Skip to the map',
  'head.title': 'Traffic map for cyclists',
  'head.about': 'About',
  'head.filters': 'Filters',
  'head.toDark': 'Switch to dark mode',
  'head.toLight': 'Switch to light mode',
  'head.language': 'Language',
  'close': 'Close',

  'rating.heading': 'Show roads up to',
  'rating.2': 'Calm', 'rating.4': 'Busy', 'rating.6': 'Heavy', 'rating.7': 'All',
  'rating.2.help': 'Calm roads only: very quiet, quiet and moderate (up to 2,000 vehicles a day).',
  'rating.4.help': 'Calm and busy roads: adds noticeable and busy (up to 5,000 vehicles a day).',
  'rating.6.help': 'Everything except extremely heavy roads (up to 20,000 vehicles a day).',
  'rating.7.help': 'All roads, including extremely heavy ones.',
  'rating.withHeavy': 'Ratings follow the selected day and include the heavy-vehicle impact.',
  'rating.withoutHeavy': 'Ratings follow the selected day, without heavy-vehicle impact.',
  'rating.2.chip': 'Calm roads only', 'rating.4.chip': 'Up to busy roads', 'rating.6.chip': 'Up to heavy roads', 'rating.7.chip': 'All roads',

  'band.0': 'Very quiet', 'band.1': 'Quiet', 'band.2': 'Moderate', 'band.3': 'Noticeable',
  'band.4': 'Busy', 'band.5': 'Heavy', 'band.6': 'Very heavy', 'band.7': 'Extremely heavy',
  'comfort.0': 'Excellent', 'comfort.1': 'Comfortable', 'comfort.2': 'Generally suitable', 'comfort.3': 'Usually acceptable',
  'comfort.4': 'Caution advised', 'comfort.5': 'Usually unattractive', 'comfort.6': 'Generally avoid', 'comfort.7': 'Avoid',

  'filters.panel': 'Search and filters',
  'filters.country': 'Country',
  'filters.category': 'Road category',
  'filters.day': 'Traffic on',
  'cls.I': 'Class I', 'cls.II': 'Class II', 'cls.III': 'Class III',
  'cls.I.tip': 'Primary road', 'cls.II.tip': 'Secondary road', 'cls.III.tip': 'Minor road',
  'cls.chip.none': 'No road class', 'cls.chip.one': 'Class {list} only', 'cls.chip.more': 'Class {list}',
  'day.AVG': 'Annual avg', 'day.WORK': 'Workday', 'day.WEEKEND': 'Weekend',
  'day.AVG.long': 'Annual average', 'day.WORK.long': 'Workday average (Mon–Fri)', 'day.WEEKEND.long': 'Weekend average (Sat–Sun)',
  'day.help': 'Workday is the Monday–Friday average, weekend the Saturday–Sunday average. Modelled for Slovakia, Hungary and Czechia, measured for Lower Austria, Salzburg and Tyrol and, on workdays, Upper Austria and part of Poland. Other roads stay on the annual average.',
  'day.Mon': 'Mon', 'day.Tue': 'Tue', 'day.Wed': 'Wed', 'day.Thu': 'Thu', 'day.Fri': 'Fri', 'day.Sat': 'Sat', 'day.Sun': 'Sun',

  'settings.heading': 'Map settings',
  'settings.strength': 'Strength of the traffic lines',
  'settings.routes': 'Cycling routes',
  'settings.routes.help': 'Hand-picked. Full line: paved. Dashed line: unpaved.',
  'settings.estimates': 'Probably not busy',
  'settings.estimates.help': 'Roads without a count, except in Hungary. An estimate, shown when you zoom in.',
  'settings.heavy': 'Heavy-vehicle impact on rating',
  'settings.shade': 'Shade areas without data',
  'settings.cvd': 'CVD-friendly colours',
  'settings.cvd.help': 'Easier to tell apart with colour vision deficiency.',
  'chip.noHeavy': 'Rating without heavy-vehicle impact',
  'chip.preview': 'Preview: comparable heavy vehicles',
  'chip.change': 'Change this setting',
  'chip.reset': 'Reset: {name}',
  'chip.all': 'Active filters and settings',

  'summary.heading': 'Visible roads',
  'summary.sections': 'sections', 'summary.km': 'km of road', 'summary.average': 'average veh/day (per km)', 'summary.share': 'heavy-vehicle share',
  'summary.help': 'Averages are weighted by road length.',
  'link.copy': 'Copy link to this view',
  'link.copied': 'Link copied. It opens the map at this view with these filters.',
  'link.address': 'Copy this address: {address}',
  'link.unreadable': 'Part of this link could not be read, so the map uses its standard settings for it.',

  'search.heading': 'Find road or town',
  'search.placeholder': 'e.g. I/63, DK19, B50, Brno',
  'search.label': 'Road number or town',
  'search.button': 'Search',
  'search.help': 'Road numbers are searched in the map data. Town names use OpenStreetMap place search.',
  'search.empty': 'Enter a road number or town name.',
  'search.notReady': 'The map is still loading. Please try again in a moment.',
  'search.loading': 'Loading {names} to search there too…',
  'search.found': { one: 'Found {n} matching road.', other: 'Found {n} matching roads.' },
  'search.foundMany': 'Found {n} matching roads; showing the first {max}.',
  'search.offerSame': 'Show other roads numbered {number}',
  'search.allSame': 'All roads numbered {number}.',
  'search.motorway': 'Motorways, expressways and European routes are not on this map.',
  'search.none': 'There is no road {road} in the data.',
  'search.noneLoaded': 'There is no road {road} in the countries loaded so far.',
  'search.sameNumber': 'These roads have the same number.',
  'search.more': 'Search {names} too',
  'search.towns': 'Searching towns…',
  'search.noTown': 'No matching town found in Slovakia, Hungary, Poland, Czechia or Austria.',
  'search.foundTowns': { one: 'Found {n} place.', other: 'Found {n} places.' },
  'search.townsDown': 'Town search is temporarily unavailable. Road-number search still works.',
  'search.showing': 'Showing {name}.',
  'search.showingAdjusted': 'Showing {name} (filters adjusted so it is visible).',
  'search.sections': { one: '{n} traffic section', other: '{n} traffic sections' },
  'search.hiddenAll': 'Hidden by your filters: selecting it turns them on',
  'search.hiddenSome': '{hidden} of {n} hidden by your filters',

  'map.label': 'Map',
  'map.keys': 'Map. Arrow keys move it, plus and minus zoom, Enter opens the road nearest to the cross.',
  'map.keysShort': 'Arrows: move · + −: zoom · Enter: road details',
  'map.noRoad': 'No road near the cross. Move the map or zoom in.',
  'map.zoomIn': 'Zoom in', 'map.zoomOut': 'Zoom out',
  'map.locate': 'Show my location',
  'map.noLocation': 'Your location is not available. The browser may have blocked it, or the map is embedded in a page that does not allow it.',
  'map.tiles': '© {osm} contributors',
  'map.credits': 'Data sources and licences',
  'legend.heading': 'Traffic rating for cycling',
  'legend.unit': 'Vehicles per day, both directions',
  'legend.noData': 'No data',
  'legend.routes': 'Cycling route', 'legend.unpaved': 'Unpaved part',
  'legend.estimates': 'Probably not busy (estimate)',
  'legend.upTo': 'up to {value}', 'legend.over': 'over {value}',
  'legend.toCvd': 'CVD-friendly colours', 'legend.toStandard': 'Standard colours',

  'load.start': 'Loading the map…',
  'load.data': 'Loading traffic data…',
  'load.some': 'Loading {names}…',
  'load.done': { one: '{sections} sections loaded from {n} country', other: '{sections} sections loaded from {n} countries' },
  'load.failed': 'could not be loaded ({why}).',
  'load.loading': 'loading…',
  'load.idle': 'is downloaded when you switch it on.',
  'load.sections': '{n} sections', 'load.noCount': '({n} without a traffic count hidden)', 'load.broken': '({n} unusable left out)',
  'load.missing': '{names} could not be loaded ({why}), so some roads are missing.',
  'load.partOf': 'Part of {name}',
  'load.again': 'Try again',
  'load.mapFailed': 'The map could not be loaded ({why}).',
  'load.noMatch': 'No roads match these filters.',
  'load.reset': 'Reset filters',
  'error.http': 'error {code}', 'error.silent': 'no answer from the server', 'error.damaged': 'the file is damaged', 'error.offline': 'no connection',

  'country.SK': 'Slovakia', 'country.HU': 'Hungary', 'country.PL': 'Poland', 'country.CZ': 'Czechia', 'country.AT': 'Austria',
  'switch.PL': 'Poland · South',
  'beta.tag': 'beta',
  'beta.label': 'About Austria: work in progress',
  'beta.tip': 'Work in progress. Counts in every state except Vienna, few of them in Styria; there mostly the busiest roads, from EU noise mapping. Switched off by default.',
  'region.Kärnten': 'Carinthia', 'region.Steiermark': 'Styria', 'region.Tirol': 'Tyrol', 'region.Wien': 'Vienna', 'region.Vorarlberg': 'Vorarlberg',
  'region.Oberösterreich': 'Upper Austria', 'region.Niederösterreich': 'Lower Austria', 'region.Salzburg': 'Salzburg', 'region.Burgenland': 'Burgenland',

  'road.details': 'Road details',
  'road.road': 'Road',
  'road.perDay': 'vehicles/day',
  'road.heavy': '{n} heavy ({pct}%)',
  'road.noHeavy': 'heavy vehicles: no data',
  'road.bump': { one: 'Heavy vehicles raise the rating by {n} band', other: 'Heavy vehicles raise the rating by {n} bands' },
  'road.annual': 'annual average', 'road.estimate': 'estimate', 'road.measured': 'measured',
  'road.byDay': 'Traffic by day', 'road.heavyKey': 'heavy',
  'road.noDays': 'No breakdown by day for this road.',
  'road.range': '{from} to {to}',
  'road.sections': { one: '{n} section', other: '{n} sections' },
  'road.under1': 'under 1 km',
  'road.someHeavy': 'Heavy vehicles raise some of these ratings.',
  'road.choose': 'Choose a section on the map for its own numbers.',
  'caveat.older': 'Estimate from an older count', 'caveat.olderYear': 'Estimate from an older count ({year})',
  'caveat.scaled': 'Scaled from a recent count', 'caveat.scaledYear': 'Scaled from a {year} count',
  'caveat.noise': 'No counter here: annual value from EU noise mapping',
  'caveat.noiseLong': 'One value for {km} km of this road',
  'caveat.nearest': 'Value from the nearest counter, up to 15 km away',
  'caveat.sampled': 'Yearly average from sample counts of 1 to 4 weeks',
  'caveat.position': 'Position on the map is approximate',
  'caveat.neighbour': 'Not counted in 2025: value of a neighbouring section',
  'caveat.counted': 'Counted in {year}',
  'caveat.stretch': 'Counted at one point; where the next value begins is our estimate',
  'caveat.junction': 'Counted at one point, shown up to {km} km away',
  'caveat.border': 'Counted in the next state ({state}, {road}), up to {km} km away',
  'caveat.covid': 'Counted in 2020, a year with less traffic (Covid-19)',
  'caveat.sourceNote': 'The count has a source note (see source details)',

  // cycling routes: their names come with the data (pipeline/cycling_routes.json)
  'route.kind.long': 'Long-distance route', 'route.kind.quiet': 'Quiet connecting route', 'route.kind.short': 'Separate cycle path', 'route.kind.forest': 'Paved forest road',
  'route.paved': '{pct}% paved',
  'route.apart': '{pct}% off ordinary roads: cycle paths, tracks, closed or service roads',
  'route.busy': 'About {km} km on busy roads, over 5,000 vehicles a day',
  'route.noBusy': 'On no counted road with over 5,000 vehicles a day',
  'route.note.gap': 'The route has a gap where nothing is marked yet.',
  'route.note.part': 'Only a part of this route is on the map so far.',
  'route.note.back': 'This road ends at the far end: you ride back the same way.',
  'route.note.train': 'Between Böckstein and Mallnitz, bicycles go through the mountain by train.',
  'route.note.bavaria': 'Between Kufstein and Braunau the route runs through Bavaria. That part is not on this map.',
  'route.source': 'Route and surface: © OpenStreetMap contributors (ODbL), December 2026. Traffic: the counts on this map. Many small roads have no count.',
  'route.source.gip': 'Route: © GIP.at (CC BY 4.0), April 2026. Surface: GIP.at and, where it has none, © OpenStreetMap contributors (ODbL), December 2026. Traffic: the counts on this map. Many small roads have no count. The surface is recorded for {pct}% of this route; the rest is assumed to be paved. The source does not say which roads are closed to cars, so the share off ordinary roads can be higher.',
  'route.relation': 'Route in OpenStreetMap',

  // roads without a count that are probably not busy
  'estimate.limit': 'Likely less than 3,000 vehicles a day',
  'estimate.basis': 'Estimate, not counted. In a test on counted roads, about 98 of 100 such estimates were right.',
  'estimate.basis.pl': 'Estimate, not counted. Poland has no national count of county roads. Compared with the counts of Kraków county and of regional roads, about 98 of 100 such estimates were right.',
  'estimate.county': 'County road',
  'estimate.remote': 'This road is more remote than the counted ones, so its estimate could not be tested as well.',
  'estimate.misses': 'It cannot know about a quarry, a detour or summer traffic, and it says nothing about speed or road width.',
  'estimate.zoom': 'Zoom in to see the roads that are probably not busy.',

  'src.heading': 'Source details',
  'src.high': 'High confidence', 'src.medium': 'Moderate confidence', 'src.low': 'Lower confidence',
  'src.year': 'data year {year}', 'src.yearUnknown': 'not stated', 'src.preliminary': '{year} (preliminary)',
  'src.note': 'Note: {text}',
  'src.section': 'section {id}', 'src.sectionKm': 'section {from}–{to} km', 'src.station': 'station {id}', 'src.profile': 'profile {id}',
  'src.counter': 'counter {id} {name}', 'src.gpr': 'GPR section {id}', 'src.csd': 'CSD section {id}',
  'src.geometry': '{name} geometry', 'src.noiseLine': 'noise-mapping road line', 'src.lines': 'road lines: {name}',
  'src.noise': 'EU noise mapping ({name}), CC BY 4.0', 'src.noise2025': 'EU noise mapping 2025 ({name}), CC BY 4.0',
  'src.shortCount': 'short-term count scaled to a year', 'src.permanent': 'permanent counter', 'src.sideRadar': 'side radar (SDR)', 'src.permanentAut': 'permanent counter (AUT)',
  'conf.sk': 'Official SSC section geometry',
  'conf.measured': 'Measured', 'conf.scaled': 'Scaled from an earlier count', 'conf.derived': 'Derived', 'conf.estimated': 'Estimated', 'conf.unknown': 'Unknown',
  'conf.lastCounted': 'last counted {year}', 'conf.noYear': 'count year not stated', 'conf.accuracy': 'accuracy ±{pct}%',
  'conf.pl': 'Geometry tier {tier} (placed on OpenStreetMap roads, automated checks)',
  'conf.czLoose': 'Geometry recovered with looser checks ({tier})', 'conf.czStrict': 'Geometry matched with strict checks ({tier})',
  'conf.noiseLower': 'Annual traffic from EU noise mapping (roads with more than 3 million vehicles a year); no counter on this stretch',
  'conf.noise': 'Annual traffic from EU noise mapping (roads with more than 3 million vehicles a year); no counter data available',
  'conf.counterB': 'Value measured at counter {id} ({name}), drawn along the road to halfway to the next counter (at most 15 km)',
  'conf.counterL': 'Value measured at counter {id} ({name}); the line marks 1 km of road at the counter',
  'conf.counterJunction': 'Value measured at counter {id} ({name}), drawn along the road to the next junction with a numbered road or the next town or village (at most 5 km each way)',
  'conf.counterQuiet': 'Value measured at counter {id} ({name}), drawn along the road to the next town or junction with a main or busy road. Only counters with at most 3,000 vehicles a day are drawn this far',
  'conf.border': 'Value measured at counter {id} ({name}) on the {road} ({state}). The road has no count of its own here, so the value is drawn on across the state border to the next town or junction with a main or busy road',
  'conf.countPoint': 'Official value for the road at {name} ({id}). The source gives only this point, so the value is drawn to the numbered junction nearest the middle between two counts',
  'conf.section': 'Official counting section, km {km}, placed by the kilometre posts',
  'conf.gipLoose': 'Official section km placed on GIP roads with looser checks ({tier})',
  'conf.gip': 'Official section km placed on GIP roads between the junctions named in the list ({tier})',
  'note.shareApplied': 'Heavy vehicles: published heavy-traffic share applied to the vehicle count.',
  'note.carinthia': 'Carinthia does not say when each road was last counted; part of the values seem to be carried forward from earlier counts.',
  'note.hours': 'Average worked out from the published hourly counts, October 2025 to September 2026.',
  'note.sampled': 'The yearly average was calculated by the state from sample counts of one to four weeks in 2025.',
  'note.czNeighbour': 'Not counted in {year}; ŘSD uses the value of section {section}.',
  'note.lastCounted': 'Last counted in {year}.',
  'note.noise': 'Annual traffic from EU noise mapping; the count year is not stated.',
  'note.noiseLong': 'The source gives one value for {km} km of this road.',
  'note.rounded': 'The source gives a rounded value.',
  'note.renumbered': 'Counted as {old} in the data sheet; now {now}.',
  'note.days': 'Values from {days} counting days.',

  'about.heading': 'About the data',
  'about.body': `
  <p>This map shows how much motor traffic official counts report on each road section, and rates it for cycling. It covers cycling-relevant public roads; motorways and expressways are left out.</p>
  <h3>What the colours mean</h3>
  <p>Each road gets one of eight bands from <b>very quiet</b> (up to 500 vehicles a day) to <b>extremely heavy</b> (over 20,000). All values count both directions together. Heavy vehicles push the rating up: 250–999 heavy vehicles a day add one band, 1,000 or more add two, and a heavy share of 30% or more adds one more (at most three bands in total). You can switch this adjustment off.</p>
  <p>If you have <b>colour vision deficiency (CVD)</b>, some of the standard colours can look alike, above all "noticeable" and "heavy". Switch on "CVD-friendly colours" in the legend or under Map settings.</p>
  <p><b>No line does not mean no traffic.</b> It means there is no published count for that road. The grey shading ("No data" in the legend) marks areas outside the datasets; inside the clear area, a road without a line has no published count. While Austria is switched off, it is shaded too; its data is downloaded when you switch it on. Turning another country off hides its roads but not its clear area.</p>
  <h3>A road's details</h3>
  <p>Click or tap a road to see its rating, the traffic per day (motor vehicles, both directions together) and how many of them are <b>heavy vehicles</b>: trucks and buses. What the sources count under this name differs: Slovakia also includes light vans up to 3.5 t and tractors, and Lower Austria and Salzburg cars with trailers. Heavy-vehicle numbers, and the ratings they raise, are therefore not fully comparable between countries. Both the number and the share of heavy vehicles are shown, because 30% can mean 50 or 2,500 trucks. When heavy vehicles push the rating up, the details say by how many bands. The tag after the numbers says what kind of value it is: <b>estimate</b> (modelled from a weekly pattern), <b>measured</b>, or <b>annual average</b> when the source has no value for the chosen day.</p>
  <p>The bar chart shows the seven days of the week: heavy vehicles in a darker tone at the bottom of each bar and the chosen days highlighted. Slovak and Hungarian bars are estimates. Hungarian bars show the same value from Monday to Friday, because the source publishes one workday average. Lower Austria's bars are measured; Tuesday to Thursday share one measured average and Sunday includes public holidays. Other countries publish no breakdown by day.</p>
  <p>A short note appears only when a value or its position is less exact: an estimate from an older count, a value scaled from an earlier count, a value taken from a neighbouring section or the nearest counter, a position on the map that is approximate, or an annual value from EU noise mapping where there is no counter. <b>Source details</b> at the bottom of the panel lists the section number, counting station, source, how the line was placed and the confidence level, for checking the data.</p>
  <p><b>With a keyboard:</b> move to the map with Tab. The arrow keys move it, plus and minus zoom, and Enter opens the road nearest to the cross. Escape closes the details.</p>
  <h3>Workdays and weekends</h3>
  <p>Besides the annual average, the map can show a <b>workday</b> (Monday–Friday) or <b>weekend</b> (Saturday–Sunday) average. Slovak, Hungarian and Czech values are <b>estimates</b>, not separate counts on each road. Slovakia uses the official weekly profiles. Hungary uses the workday and weekend pattern that Magyar Közút measured at 200 stations in 2025, with a separate pattern for heavy vehicles: at weekends they fall to about 37% of their yearly average. The counters in Lower Austria, Salzburg and Tyrol measure both; Upper Austria's measure workdays. Czechia uses the values the road authority ŘSD publishes for each section; ŘSD derives them from short counts and the patterns of automatic counters, so a road with unusual weekend traffic, such as one to a popular destination, can be busier than shown. Czech weekend values leave out public holidays. Poland has a <b>measured</b> working-day average on part of its roads (GPR 2025) but no weekend value. Roads in Burgenland, Carinthia and Vorarlberg stay on the annual average, and so do the sections counted in 2020.</p>
  <h3>Cycling routes</h3>
  <p>Under the countries you can switch on <b>cycling routes</b>, drawn as violet lines: a full line where they are paved, a dashed one where a section of more than 100 m is not. They are a hand-picked selection, not every marked route: long-distance routes, quiet connections, separate cycle paths and paved forest roads that help to avoid traffic. Most are at least 95% paved; some well-known ones have clearly less, at least about three quarters. In Austria a small part has no recorded surface and is drawn as paved. Tap a route for its length, surface and the distance on busy roads. Where a route follows a road, you see both, and a tap opens the road's traffic. Routes and surfaces come from OpenStreetMap, in Austria from GIP.at; signs, closures and surfaces can change. A paved route is not always free of cars.</p>
  <h3>Probably not busy</h3>
  <p>Most small roads in Slovakia, Czechia, Austria and Poland have no count. Under the countries you can switch on those that are <b>probably not busy</b>: likely less than 3,000 vehicles a day. They are thin dashed grey lines without a number, because this is <b>an estimate, not a count</b>. It is worked out from the size of the villages a road connects, whether it is a through road, a shortcut or a dead end, what lies beside it, and the counts on the main roads nearby. In a test the counts of 2,409 class III sections were hidden, whole areas at a time: about 98% of the marked length was right, and hardly any had more than 5,000 vehicles a day. The same test on 1,049 Austrian L road sections gave 98 to 99%. <b>Poland</b> has no national count of its county roads, so there the estimate comes from the other three countries; it was compared with 488 counts of Kraków county (99% right) and 1,048 sections of regional roads (98%). In Lower Austria few L roads are counted, so there the estimate is less certain. Roads more remote than the counted ones could not be tested as well, and their details say so. A small road without this line did not pass the test or, in Slovakia and Czechia, has no class III number; it is not necessarily busy.</p>
  <h3>Sources</h3>
  <div class="scroll" tabindex="0"><table><tr><th>Country</th><th>Year</th><th>Coverage</th><th>Source</th></tr>{rows}</table></div>
  <h3>How reliable is it?</h3>
  <p>Each section has a confidence level (high, moderate or lower), shown under Source details, and less exact sections get a short note. <b>Slovakia</b> uses the official SSC section lines. <b>Hungary</b>: most sections are scaled from earlier counts (some from 2013–2015); only about one in ten was counted in 2025. About 600 sections whose road lines are wrong or doubtful in the source are redrawn along OpenStreetMap roads with the same number; 11 sections that could not be redrawn with confidence are left out. <b>Poland</b> and <b>Czechia</b>: official traffic values are placed on OpenStreetMap road lines; sections that could not be placed with confidence are left out rather than guessed. <b>Lower Austria</b>: values come from 128 permanent counters. On B roads each counter's value is drawn along the road to halfway to the next counter, at most 15 km; on L roads the line depends on the traffic. A counter with at most 3,000 vehicles a day is drawn to the next town or junction with a main or busy road, however far, also across a state border where the next state has no count. Our test on roads with several counts: 87% of the length added this way really has at most 3,000 vehicles a day. A busier counter is drawn to the next junction with a numbered road or the next town or village, at most 5 km each way. Where that could not be found, the line is 1 km. Weekday values there are measured, not modelled. 113 km of busy Lower Austria roads with no counter (more than 3 million vehicles a year) come from the EU noise-mapping data instead; they have an annual value only, with no heavy-vehicle share and no stated count year. <b>Salzburg</b>: values come from 247 counters of the 2025 census, drawn in the same way (B roads to halfway to the next counter, L roads by the rule above); most were counted for one to four weeks and extrapolated to the year by the state. <b>Carinthia</b>: official values for 2024 at 950 points on B and L roads. The source gives no section limits, so the place where one value ends and the next begins is our estimate; part of the values seem to be carried forward from earlier counts. <b>Tyrol</b>: 162 counters, nearly all with their 2025 average, drawn like those in Lower Austria. <b>Vorarlberg</b>: 115 counters of the national count in 2020. <b>Upper Austria</b>: 134 counters; where a section of the 2020 count lies on a B road without a counter, it is shown instead of a distant counter's value. <b>Styria</b>: 10 sections of the 2020 count. Traffic in 2020 was about a tenth lower than today because of Covid-19, and the details say so. <b>Burgenland</b>: the official counting sections of B and L roads, each with its latest count (most from 2023, some from 2015–2022; older counts are noted in the details). Sections are placed on GIP road lines between the junctions named in the list; 64 of 327 sections could not be placed with confidence and are left out.</p>
  <h3 id="about-credits">Credits and licences</h3>
  <p><b>Traffic data:</b> Slovenská správa ciest (SSC), Magyar Közút, GDDKiA, ŘSD, Land Niederösterreich (CC BY 4.0), Land Burgenland (CC BY 4.0), Land Oberösterreich (CC BY 4.0), Land Salzburg, Land Kärnten, Land Tirol, BMIMI (national count 2020) and EU noise mapping via Umweltbundesamt (CC BY 4.0).</p>
  <p><b>Road lines:</b> © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (Open Database Licence, ODbL), SSC, Magyar Közút, <a href="https://www.gip.gv.at/">GIP.at</a> (CC BY 4.0), Land Salzburg and Land Oberösterreich (CC BY 4.0).</p>
  <p><b>Map tiles:</b> © OpenStreetMap contributors. <b>Town search:</b> OpenStreetMap Nominatim. <b>Map software:</b> <a href="https://leafletjs.com">Leaflet</a>.</p>
  <h3 id="about-privacy">Privacy</h3>
  <p>This map has no accounts, no cookies, no advertising and no visitor statistics. Your language, light or dark mode, colour choice and line strength are remembered only in your browser.</p>
  <ul>
    <li><b>Map images</b> come from OpenStreetMap, so its servers see your IP address and which area you look at (<a href="https://osmfoundation.org/wiki/Privacy_Policy">OpenStreetMap privacy policy</a>).</li>
    <li><b>Search:</b> road numbers are looked up in your browser. Anything else, such as a town name, is sent to OpenStreetMap's place search (Nominatim) with your chosen language.</li>
    <li><b>Show my location</b> is used in your browser only, to move the map. The map images for that area are then requested from OpenStreetMap.</li>
    <li><b>Hosting:</b> the page is served by GitHub Pages, which records visitors' IP addresses for security (<a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub privacy statement</a>).</li>
  </ul>
  <p class="filter-help">Map version {version}.</p>`
  // The sources table takes its English texts from data/manifest.json; other languages add ds.<id>.label, .scope, .year and .source.
};

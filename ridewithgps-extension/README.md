# Traffic Map for Cyclists: extension for Ride with GPS (1.0.0)

Shows the traffic of the [map](https://steevensk.github.io/slovakia-traffic-map/) and its hand-picked cycling routes as layers on ridewithgps.com: Slovakia, Czechia, Hungary, southern Poland and Austria (incomplete, off at first, as on the map). Google base maps are left out (Stefan, 26 December 2026): Ride with GPS draws layers of extensions only on its other maps.

- **1.0.0** (1 January 2027): first version for the Chrome Web Store. Link "Help" (guide and privacy policy) in the settings window, icons in four sizes, and a short description within Chrome's limit of 132 characters. The user guide and the privacy policy are in `extension/` of the map. The layers, ratings and functions are those of 0.11.0.
- **0.11.0** (29 December 2026): the new Austrian counts (Carinthia, Tyrol, Vorarlberg, sections of 2020) and "Probably not busy" for Austria and southern Poland. The route summary now also covers the west of Dolnośląskie, which it had left out. Needs V29.17 of the map.
- **0.10.0** (27 December 2026): layer "Probably not busy (estimate)" for class III roads in Slovakia and Czechia without a count, off at first, thin grey dashes from zoom 11 (12 on the map). Shift says "Likely less than 3,000 vehicles a day. Estimate, not counted". In the route summary these roads have a row of their own, whether the layer is on or not, and "No count" is only what is left (Stefan). Needs V29.16 of the map.
- **0.9.0** (26 December 2026): "Paths and tracks" comes first in the route summary; a click on one of the busiest stretches zooms in on it.
- **0.8.2** (26 December 2026): orange roads count as "Heavy" in the route summary, as in the colour list; "Busy" is yellow only. Stefan would not ride long stretches with 8,000 to 10,000 vehicles a day.
- **0.8.1** (26 December 2026): the third level of the route summary is called "Heavy" (Stefan).
- **0.8.0** (26 December 2026): the route summary has three traffic levels (calm: blue and green; busy: yellow and orange; very busy: red) instead of eight colours, and says that it describes the last saved version; in edit mode also that unsaved changes are not included.
- **0.7.0** (26 December 2026): Shift also describes cycling routes: name, length and paved share. Where a route and a counted road lie together, both are shown.
- **0.6.0** (26 December 2026, trial): "Route summary" in the settings window of a saved route: kilometres per colour, on paths and without a count, and the busiest stretches, for the chosen day. "Busy roads only" became "Highlight busy roads": calm roads stay thin and faint instead of vanishing, because a hidden road looked like a missing one (Stefan, I/13 at the weekend).
- **0.5.0** (26 December 2026): hold Shift and point at a road for its number, rating, vehicles and heavy vehicles, for the chosen day. The window shows only the controls, the colours and one link; explanations are tooltips, the sources are in the map's own credit line and on the full map.
- **0.4.0** (26 December 2026): average, workday or weekend traffic; "Busy roads only", from the band Busy (yellow) up; the button "Traffic is on / off" hides all layers and brings the same ones back.
- **0.3.0** (26 December 2026): line strength 45% at first; the button is called "Traffic settings" and closes its window on the second click.
- **0.2.0** (26 December 2026): all five countries; slider "Line strength" behind the button "Traffic", 65% at first; thinner lines; from zoom 12 a road is two coloured edges with an open middle, so the road and the rider's route stay visible.
- **0.1.0** (26 December 2026): trial with Slovakia, Czechia and the routes. Stefan tested it on the real planner.

## Try it

1. Unpack the folder to a place where it can stay.
2. In Chrome open `chrome://extensions` and switch on "Developer mode" (top right).
3. Choose "Load unpacked" and pick this folder.
4. Open or reload the [route planner](https://ridewithgps.com/routes/new). The layers are in the Layers menu; the day, the busy roads, the line strength and the legend are behind the button "Traffic settings".

To update, replace the files in the folder, press the reload arrow of the extension in `chrome://extensions`, and reload the planner.

## How it works

- `content.js` uses the official [Browser Extension Map API](https://ridewithgps.com/api/v1/doc/browser_extensions/overview), version 1; only the route summary goes beyond it. With any other version it switches itself off.
- Roads and routes come from `data/` of the live map. Changing the file names or their fields there breaks the extension.
- The rating is the map's own, for the yearly average, workdays and weekends, written as a map expression. The factors for Slovakia and Hungary are copied from `js/config.js`; if they change there, `tests/ratings_test.mjs` fails.
- Road details: the interface reports no clicks or pointer on the map, and a click in the planner adds a route point. So the place under the pointer is worked out from `getViewport()` and the size of the map's canvas, and the roads near it are looked up in the same data files. It works on turned maps, not on tilted ones. The only thing used outside the official interface is where the largest `<canvas>` under the pointer lies.
- Route summary: Ride with GPS offers extensions no official way to read a route. The page's own file `/routes/<number>.json` is asked, with the rider's own sign-in; it is undocumented and may change. It holds the route as last saved, not changes since. If it fails, the window says so, and an exported GPX file is the planned replacement. The route is compared with the road lines every 25 m: at most 25 m away (10 m on streets) and less than 30 degrees apart; points that Ride with GPS marks as paths are never counted as road; less than 100 m on a road is ignored. Roads with an estimate are looked up in the same way, only where no counted road was found, and never added to the counted levels. Measured on OpenStreetMap ways over 500 m in Slovakia: 96% of the length of counted roads is found, 99% of it under the right number.
- Zooming in on a stretch: the interface only reads the position of the map. So the extension turns the mouse wheel over the map's canvas by itself (`moveTo`), in the small steps of a touchpad. Zooming around a chosen point also shifts the map; nothing is dragged, so the route cannot change. It stops when the rider turns the wheel or presses the mouse, and says so when the map does not follow.
- The extension asks for no permissions and sends the route nowhere. It keeps the switches and settings in the browser.

## Package for the Chrome Web Store

Raise `version` in `manifest.json` first; the store refuses a number it has already seen. Then, in this folder:

`zip -X traffic-map-for-cyclists-<version>.zip manifest.json content.js icon16.png icon32.png icon48.png icon128.png`

If the extension starts to read or send anything new, update `extension/privacy.html` and the Privacy tab of the store before publishing.

## Tests

- `node tests/ratings_test.mjs <node_modules/@maplibre/maplibre-gl-style-spec/dist/index.mjs>`: every colour equals the map's rating; the layers are valid.
- `CHROME=<path> python tests/browser_test.py <node_modules/maplibre-gl/dist> [folder for pictures]`: the extension in Chromium, on a stand-in for the planner.

For a version of the map that is not live yet, set `MAP` to its folder, for example `MAP=V29.17-candidate`; the browser test then takes the map's data from there.

Both need `npm install maplibre-gl` in a folder outside the repository.

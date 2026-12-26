# Traffic Map for Cyclists: extension for Ride with GPS (0.5.0)

Shows the traffic of the [map](https://steevensk.github.io/slovakia-traffic-map/) and its hand-picked cycling routes as layers on ridewithgps.com: Slovakia, Czechia, Hungary, southern Poland and Austria (incomplete, off at first, as on the map). Google base maps are left out (Stefan, 26 December 2026): Ride with GPS draws layers of extensions only on its other maps.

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

- `content.js` uses only the official [Browser Extension Map API](https://ridewithgps.com/api/v1/doc/browser_extensions/overview), version 1. With any other version it switches itself off.
- Roads and routes come from `data/` of the live map. Changing the file names or their fields there breaks the extension.
- The rating is the map's own, for the yearly average, workdays and weekends, written as a map expression. The factors for Slovakia and Hungary are copied from `js/config.js`; if they change there, `tests/ratings_test.mjs` fails.
- Road details: the interface reports no clicks or pointer on the map, and a click in the planner adds a route point. So the place under the pointer is worked out from `getViewport()` and the size of the map's canvas, and the roads near it are looked up in the same data files. It works on turned maps, not on tilted ones. The only thing used outside the official interface is where the largest `<canvas>` under the pointer lies.
- The extension asks for no permissions and sends nothing. It keeps the switches and settings in the browser.

## Tests

- `node tests/ratings_test.mjs <node_modules/@maplibre/maplibre-gl-style-spec/dist/index.mjs>`: every colour equals the map's rating; the layers are valid.
- `CHROME=<path> python tests/browser_test.py <node_modules/maplibre-gl/dist> [folder for pictures]`: the extension in Chromium, on a stand-in for the planner.

Both need `npm install maplibre-gl` in a folder outside the repository.

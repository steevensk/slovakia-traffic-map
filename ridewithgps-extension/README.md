# Traffic Map for Cyclists: extension for Ride with GPS (trial 0.1.0)

Shows the traffic of the [map](https://steevensk.github.io/slovakia-traffic-map/) and its hand-picked cycling routes as layers on ridewithgps.com. The trial has Slovakia, Czechia as a speed test, and the routes of all countries. Google base maps are left out (Stefan, 26 December 2026): Ride with GPS draws layers of extensions only on its other maps.

## Try it

1. Unpack the folder to a place where it can stay.
2. In Chrome open `chrome://extensions` and switch on "Developer mode" (top right).
3. Choose "Load unpacked" and pick this folder.
4. Open or reload the [route planner](https://ridewithgps.com/routes/new). The layers are in the Layers menu, the legend is behind the button "Traffic".

## How it works

- `content.js` uses only the official [Browser Extension Map API](https://ridewithgps.com/api/v1/doc/browser_extensions/overview), version 1. With any other version it switches itself off.
- Roads and routes come from `data/` of the live map. Changing the file names or their fields there breaks the extension.
- The rating is the map's own, yearly average, written as a map expression.
- The extension asks for no permissions and sends nothing. It keeps the state of the switches in the browser.

## Tests

- `node tests/ratings_test.mjs <node_modules/@maplibre/maplibre-gl-style-spec/dist/index.mjs>`: every colour equals the map's rating; the layers are valid.
- `CHROME=<path> python tests/browser_test.py <node_modules/maplibre-gl/dist> [folder for pictures]`: the extension in Chromium, on a stand-in for the planner.

Both need `npm install maplibre-gl` in a folder outside the repository.

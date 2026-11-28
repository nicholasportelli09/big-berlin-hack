# Terrain page (`terrain/`)

The Three.js 3D map that runs inside the iOS app's WKWebView and in a desktop browser (Plan B, testing).
Driven by `window.summit.apply(cmd)` with the models' tool calls (CONTRACT section 2).

```sh
cd terrain
npm install
npm run dev        # http://localhost:5173, debug panel with fake tool calls bottom right
npm run build      # dist/ = what the iOS app bundles (relative paths, one classic script, no CDN)
```

URL flags: `?demo` plays the BRIEF demo with fake calls · `?cmd=fly_to Hörnli hut` runs a command on load ·
`?nodebug` hides the debug panel · `?debug` shows it inside the app · `?bare` hides the HTML HUD (map only, for a
native SwiftUI HUD on top).

## Tool calls handled (CONTRACT section 1)

| Call | What the page does |
|---|---|
| `fly_to(place)` | arc flight to the place, picks a view direction with a clear line of sight |
| `set_layer(layer, visible)` | `slope`, `avalanche` (SLF regions + the bulletin's aspect/elevation zone on slopes ≥ 30°), `routes` (swisstopo trails + ski touring), `satellite` / `topo` |
| `set_view(mode)` | `overview`, `top_down`, `first_person`, `follow_me`, `zoom_in`, `zoom_out` |
| `show_route(route)` | one of the 4 enum routes from `routes.geojson`, spoken summary from its properties |
| `trace_route(to, from?, avoid_marked_hazards?, max_slope_deg?)` | A* over a 20 m grid: up to 3 options (most direct, gentlest, alternative), each with length, ascent, time, steepest slope and metres inside the bulletin's zone |
| `get_avalanche_forecast(place)` | spoken answer from `slf_zermatt.json`, with its issue time and whether the place's aspect/elevation is in the bulletin's zone |
| `get_terrain_info(place)` | elevation, slope, aspect |

The model never gives coordinates: it picks the goal and limits; this page computes the path (DECISIONS 28 Nov).

## Page-only commands (for the app, not model tools)

- `select_route({ option })`: pick one of the traced options (also by tapping its card).
- `mark_hazard({ hazard, label?, lat?, lon?, distance_m = 150, heading_deg?, radius_m = 120 })`: after
  `assess_hazards`, marks a hazard ahead of the user along the compass heading. `trace_route(avoid_marked_hazards: true)`
  routes around marked hazards.
- `clear_hazards`, `clear_route`.
- `window.summit.setPosition({ lat, lon, heading?, accuracy_m? })`: GPS + compass from Swift. Until then the
  position is Schwarzsee.
- `window.summit.applyAll([calls])`: a specialist's 1 or 2 calls in order.

Every result is `{ ok, say?, error? }` and is also posted to `window.webkit.messageHandlers.summit` as
`{ type: "result", ... }`; tapping the terrain posts `{ type: "picked", lat, lon, elevation_m }`.

## Honesty

Nothing the page says contains "safe". The avalanche badge always shows the SLF issue time and flags an out-of-date
bulletin. Traced lines say they come from steepness only and don't know glaciers, crevasses or rockfall.

## Files

`src/geo.js` coordinates (WGS84 ↔ LV95 ↔ scene) and height sampling · `src/terrain.js` mesh + layer shader ·
`src/avalanche.js` avalanche textures · `src/camera.js` camera flights · `src/planner.js` route planner ·
`src/markers.js` labels, position, hazards, route lines · `src/summit.js` tool calls · `src/fake.js` fake calls ·
`src/main.js` wiring + HUD.

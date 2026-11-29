# Terrain page (`terrain/`)

The Summit app page: a Three.js 3D map with the whole UI floating on it. It runs inside the iOS app's WKWebView,
alone in a desktop browser, or inside the iPhone simulator page. Driven by `window.summit.apply(cmd)` with the
models' tool calls (CONTRACT section 2). Look and components: [`DESIGN.md`](DESIGN.md).

```sh
cd terrain
npm install        # once
npm run sim        # iPhone 15 simulator: http://localhost:5173/simulator.html
npm run dev        # the app page alone: http://localhost:5173
npm run build      # dist/ = what the iOS app bundles (relative paths, one classic script, no CDN)
```

Two pages, kept apart on purpose:

- `index.html` is the app page. It knows nothing about the simulator. The iOS shell loads this file alone.
- `public/simulator.html` is laptop-only: an iPhone 15 frame (393 x 852, Dynamic Island, status bar, home
  indicator) around `index.html?inset=59,34` in an iframe, plus buttons that jump to each screen, preset tool
  calls, a JSON box and a log of the page's results and events.

Trees: every tree swisstopo's lidar saw on the map, at its real place, height and crown width, coloured from the
aerial photo (`src/trees.js`, data and format in `public/data/trees/README.md`); `?trees=0` turns them off.

Fully offline: no CDN, no web fonts, no icon fonts, nothing fetched from the network at runtime. Fonts are the
system's, icons are inline SVG, data is in `public/data/`.

URL flags for `index.html`: `?inset=top,bottom` safe-area insets in px (the phone uses `env()` itself) ·
`?screen=home|listening|answer|bulletin|routes|first-person|emergency|camera|camera-result` opens a screen ·
`?reduced=1` forces reduced motion · `?mem=low|full` the low-memory profile (on by default in the app) · `?tts=1` reads answers with the browser's voice (desktop only).

In a desktop browser the voice and the camera answer are scripted (`src/ui/voice.js`, `src/ui/hazcam.js`):
holding the talk button steps through sample commands in the exact tool-call format. In the app the on-device
models send the same calls.

## Tool calls handled (CONTRACT section 1)

| Call | What the page does |
|---|---|
| `fly_to(place)` | arc flight to the place, picks a view direction with a clear line of sight |
| `set_layer(layer, visible)` | `slope`, `avalanche` (SLF regions + the bulletin's aspect/elevation zone on slopes ≥ 30°), `routes` (swisstopo trails + ski touring), `satellite` / `topo`. A layer that is switched on is revealed by its own animation (`src/fx.js`): slope = a scan whose front climbs from the lowest ground in view to the highest, with a readout of hectares per class; avalanche = a ring in the danger colour, then the bulletin's zone pulses, with a readout of level, named slopes and hectares; routes = a white ring. A tap on the map sends a ripple in the colour of what is under the finger. `?fx=0` turns these off; reduced motion skips them |
| `set_view(mode)` | `overview`, `top_down`, `first_person` (stands at your position along your heading; a drag looks around; also the eye button on the map), `follow_me`, `zoom_in`, `zoom_out` |
| `show_route(route)` | one of the 4 enum routes from `routes.geojson`; the line draws itself, then a light runs along it once; details in the Routes pane |
| `trace_route(to, from?, avoid_marked_hazards?, max_slope_deg?)` | A* over a 20 m grid: up to 3 coloured, numbered lines (most direct, gentlest, alternative), each with distance, climb, time, steepest slope and metres on slopes the bulletin names |
| `get_avalanche_forecast(place)` | spoken answer from `slf_zermatt.json` with its issue time; opens the Bulletin pane |
| `get_terrain_info(place)` | elevation, slope, aspect |
| `create_emergency_report(...)` | builds the `RescueReport` of CONTRACT section 4 from the call + position and opens the red emergency screen. Fields nobody said show "Not stated" |
| `assess_hazards(hazard, level, action, reroute_to?)` | marks the hazard about 150 m ahead along the heading, reroutes on `go_around` / `turn_back`, shows the camera result card |
| `analyze_camera()` | opens the camera screen |

The model never gives coordinates: it picks the goal and limits; this page computes the path (DECISIONS 28 Nov).
Every result is `{ ok, say?, error? }`. Results may also carry `show` (a shorter line for the screen).

## Page-side extras (in CONTRACT section 2 since 28 Nov, except the page-only commands and the simulator helpers)

Calls into the page:

- `select_route({ option })`, `mark_hazard({ hazard, label?, lat?, lon?, distance_m = 150, heading_deg?, radius_m = 120 })`,
  `clear_hazards`, `clear_route`: page-only commands through `apply`.
- `summit.applyAll([calls])`: a specialist's 1 or 2 calls in order.
- `summit.setPosition({ lat, lon, heading?, accuracy_m? })`: GPS + compass from Swift. Until then: Schwarzsee.
- `summit.voice({ state: 'listening' | 'thinking' | 'idle', transcript?, level? })`: Swift drives the listening
  screen (live transcript, microphone level 0 to 1 for the waveform).
- `summit.ui.show(screen)`, `summit.ui.sheet(state, tab?)`, `summit.ui.photo(url)` (the camera frame),
  `summit.ui.reducedMotion(bool)`.
- `summit.ui.away(true | false)` (page-side, 29 Nov, not yet in CONTRACT): the app covers the map with a full-screen
  screen (camera, emergency) or shows it again. A SwiftUI `fullScreenCover` does not hide the page, so without this
  the map keeps drawing under the camera screen. While away the map draws nothing; the low-memory profile also frees
  its drawing buffer and close-up tiles. `summit._mem()` reports what the map holds (see the low-memory profile).

Events from the page (same `postMessage` channel as `ready` / `result` / `picked`):

- `{ type: 'talk', state: 'start' | 'end' }` the talk button
- `{ type: 'sos' }` the SOS button (the page opens the report screen itself)
- `{ type: 'camera', state: 'open' | 'shutter' | 'close' }`
- `{ type: 'call', number }`, `{ type: 'sms', body }`, `{ type: 'speak', text }` from the emergency screen

## Look around, and a spoken command for every touch (CONTRACT section 2 since 28 Nov, 16:57)

- **Look around**: the phone button on the map (or `window.summit.ui.look(true | false)`) puts the camera at the
  user's position, 12 m above the ground, and turns it with the phone. The app sends the phone's orientation with
  `window.summit.ui.orient({ heading, pitch, roll })` (degrees; heading clockwise from north, pitch up, roll
  clockwise); `ios/Summit/Map/Motion.swift` does that from CoreMotion. Without readings a drag turns the view. The
  simulator has a "Phone orientation" box (drag pad, arrow keys, roll slider) that sends the same call. The `view`
  event's `mode` is then `"look_around"`. Labels behind a ridge are hidden in this mode and in first person.
- **`ui_action`**: one tool for everything a finger can do that the model tools do not cover:
  `{ "name": "ui_action", "arguments": { "action": "...", "option": 2 } }`. Actions: `north_up`, `look_around`,
  `map_view`, `turn_left`, `turn_right`, `tilt_up`, `tilt_down`, `move_left`, `move_right`, `move_forward`,
  `move_back`, `open_layers`, `open_routes`, `expand_panel`, `close`, `select_route` (option 1 to 3),
  `clear_route`, `contours_on`, `contours_off`, `call_rescue` (option 144, 1414 or 112), `read_report`,
  `text_report`, `open_camera`, `take_photo`, `retake_photo`, `stop_speaking`. In map-only mode the page does the
  map ones and passes the rest to the app as `{ type: "ui", what: "action", data: { action, option } }`.
- **Fixed phrases** (`src/phrases.js`): short commands in English, German, French and Italian, matched without a
  model. `window.summit.match(text)` returns the `ui_action` call or `null`; `window.summit.say(text)` also runs
  it. The app checks every transcript there first; anything that does not match goes to the router. Sentences
  over eight words are never matched, except a call for rescue.
- The talk button stays on the emergency and camera screens, so those can be worked by voice alone.
- Not built: listening without pressing the talk button.

## Navigation (CONTRACT section 2 since 28 Nov, 17:30)

- The **navigation button** on the map (it replaced the person and locate buttons) opens "Where to?" in the Routes
  tab: To, Through, Keep away, Steepest (any, 25°, 30°, 35°). "Show possible lines" sends one `trace_route` call
  with `via`, `avoid` and `max_slope_deg`; up to three lines come back (1 white, 2 blue, 3 violet, dashed).
- **Go with line N** (or "let's go": `ui_action` `start_route`) keeps the chosen line and folds the panel. The
  line stays on the map in every view, so look-around and navigation work together. **Change** reopens the
  picker, **End** (or "end navigation") clears the line.
- `via` and `avoid` take a place name or a list. A place to keep away from is a 400 m circle the planner will not
  enter (`AVOID_RADIUS` in `src/summit.js`); a route through a place is planned leg by leg (`planVia` in
  `src/planner.js`).
- Stored routes each have their own colour (`KNOWN_COLORS`): Hörnli ridge white, Breithorn normal route light
  blue, Monte Rosa hut trail violet, Gornergrat to Riffelsee blue. No green and nothing from the danger scale.
- By voice today: destination and steepest slope (the Controller's `trace_route`), option one to three, go,
  change, end. "Through" and "keep away" by voice need the Controller to learn `via` and `avoid` (TASKS, model
  lane); the demo voice in the browser and the app's scripted pipeline already show it.

## Close-up detail (`src/detail.js`, data in `public/data/detail/`)

- A 6 x 5 km patch around Schwarzsee, the Hörnli hut and the Matterhorn has 2 m heights and 0.5 m photos (0.24 m
  along the Hörnli trail) in 1 km tiles; `public/data/detail/README.md` is the format. Outside it nothing changes.
- When it shows: in look-around and first person, and on the map when the camera is within 3 km of the ground it
  looks at. The 3 x 3 tiles around the view are kept (about 75 MB of compressed textures), everything else is
  dropped again. One tile is put on screen per frame.
- The 10 m mesh is cut out under the tiles that are drawn (`uHoleMask`, one texel per tile) and keeps a 4 m rim;
  each tile has a 6 m skirt, so the seam does not open.
- A tile's vertices are a shared grid plus one height per vertex (`aH`); the tile under the camera uses every 2 m
  post while standing on it, the others every second post. Normals and the baked ambient occlusion are one
  texture per tile, so the shading is 2 m everywhere. The fragment shader is the terrain's own (`DETAIL` define),
  so layers, contours, sweeps and fog behave the same.
- Look-around stands at **1.7 m** above the fine ground once its tile is drawn (12 m on the 10 m map), with a
  0.6 m near plane. Route lines are seated 2.2 m above the fine ground (9 m above the coarse mesh elsewhere).
- Photos are KTX2 (Basis). The transcoder (`public/basis/`, a copy from three) runs from the bundle; on the
  iPhone the textures stay compressed (ASTC). `vite.config.js` removes the loader's default transcoder address,
  which needs `import.meta` and would stop a classic script.
- `index.html?detail=0` switches it off. With the folder missing the page works as before.
- The default position is now the shore of the Schwarzsee on the hut's side, not the middle of the lake.
- Checked in headless Chromium only: about 1.4 million triangles in look-around (0.56 million without), no
  texture growth over repeated use. **Not measured on an iPhone.**

## Standing on the ground: horizon, real ground, lines (28 Nov, evening)

- **Horizon** (`src/horizon.js`, data in `public/data/horizon/`): 100 x 100 km of coarse terrain around the map, a
  200 m mesh in 25 pieces with the earth's curvature and blue haze, so a ground view ends in the real skyline. It
  is cut out under the map. `?horizon=0` switches it off. About 490,000 triangles before culling.
- **Photographed ground** (`src/ground.js`, data in `public/data/ground/`, Poly Haven CC0): within 300 m the ground
  takes its detail from four real materials (grass, scree, rock, snow) and their normal maps, on the **whole** map,
  not only the detail tiles. The aerial photo picks the material (green = grass, steep = rock, bright and grey =
  snow, else scree) and keeps the colour. It is generated detail: the kind of ground, not the real stones.
  `?ground=0` switches it off. Fetched the first time the view comes down to the ground.
- **Contour lines** fade out in look-around and first person (they are a map's lines, not the ground's).
- **Resolution**: a still picture is drawn at the screen's full pixel ratio (up to 3), look-around at 2, a moving
  map at 1.5 as before.
- **Route lines** sit on the ground as drawn: a point every 6 m, 1 m above a detail tile or 2.5 m above the 10 m
  map's own 30 m triangles (`geo.meshAt`), instead of 9 m up. They draw from start to finish in 1.4 to 3.2 s.

- **Buildings** (`src/buildings.js`): swisstopo's real 3D buildings (swissBUILDINGS3D 3.0, open data, "© swisstopo"),
  baked by `data/build_houses.py` into `public/data/houses/` (`houses.bin` one indexed mesh, `houses.json` layout,
  `roofs.ktx2` roof photo atlas): 2,179 buildings of 20 m² or more with their true roof shapes (ridges, hips, dormers,
  overhangs, the church tower), about 236,000 triangles in one draw call. Every roof is textured with its own cut-out
  of the aerial photo (SWISSIMAGE, about 0.3 m a pixel in the atlas), shifted to undo the photo's lean, so roofs show
  their real colour, snow, skylights and chimneys. Walls are drawn in the shader: stone plinth, plastered ground floor,
  timber above (all plaster for big hotels and chapels, stone for huts above 2,400 m), framed windows with a cross and
  shutters, one row per storey. The CPU copy of the mesh is freed once it is on the GPU. Fallback (file missing, or
  `?houses=osm`): the OpenStreetMap outlines in `public/data/buildings.json` as estimated houses with a ridge and an
  overhanging roof. `?buildings=0` switches them off. Raw inputs are downloaded on a Mac by `data/fetch_houses_raw.py`
  (swisstopo hosts are blocked from cloud workspaces).
- **Grass and stones** (`src/scatter.js`): in look-around and first person, up to 12,000 tufts of grass (within 34 m)
  and 600 stones (within 60 m) stand around the user as real shapes, two instanced meshes. Where they go follows the
  aerial photo's colour and the slope: green and gentle grows grass, grey and bare gets stones, snow, water and
  walls get nothing. Colours come from the photo. About 600,000 triangles while standing. `?scatter=0` switches
  them off.
- **Standing on the line** (`Summit.stand()`): a traced line starts exactly at the position, and when the position
  is within 60 m of the line being followed, look-around and first person stand on the line and face along it.
- **Arrows** (`src/guide.js`): from the ground the line being followed is a narrow band of dark glass on the ground
  with a row of separate arrows on it that point the way (within about 100 m; further off the plain line). They are
  drawn on the same strip of ground as the band, so they lie flat on it, and that strip is nearly level from side
  to side, like a path. They move, so the map keeps drawing while standing with a route on; not with reduced
  motion. `?arrowstyle=1..4` picks the look while one is chosen (1 chevron with a swell, 2 two slim chevrons
  sliding, 3 road arrow sliding, 4 chevrons without the band); `?arrows=0` switches them off.

## The route search, live (`src/search.js`)

`trace_route` shows how it is worked out before it shows the result: the planner's own A* searches (one per
candidate line: most direct, gentlest, alternative) are replayed on the map in the order the cells were examined.
Ground it reached lights up behind a bright front, ground it met and had to leave out (too steep, a marked hazard)
turns red, and a small readout shows the tool call, the slope limit, cells examined and ruled out, and each line's
length and climb. Nothing in it is made up; it is the real search slowed to about 8 s, each
search a wave of 1.5 to 2.6 s that rolls outward at an even pace. The map shows that ground close up
and from an angle (30° above the horizon, looking from the start towards the goal). The tool result arrives
after it. Reduced motion or `?search=0` skips it. It shows in map-only mode too (the page draws it).

## Low-memory profile (`src/lowmem.js`, on by default inside the iOS app)

The map shares the iPhone with the on-device models, and the whole app has to stay well under ~3 GB. Inside the app
(the page sees its message handler) the page runs a lighter profile; a desktop browser gets the full one. Nothing to
change in Swift. `?mem=low` turns it on anywhere, `?mem=full` turns it off in the app.

- Pixel ratio 2 for a still picture instead of 3 (a third fewer pixels, and smaller 4x MSAA buffers: about 59 MB
  instead of 133 MB for the drawing buffer). Moving map 1.5 and look-around 2 as before. `?aa=0` drops MSAA too.
- The aerial photo is `data/texture.ktx2` (UASTC, ASTC 4x4 on the phone): about 17 MB on the GPU instead of 66 MB for
  `texture.jpg` as RGBA with mips, and no 50 MB decoded copy in the web process. Without the file the page loads
  `texture.jpg` as before. Rebuild: `cd data/ktx2 && npm ci && node encode_base.mjs` (also writes `texture_px.jpg`,
  the 1024 px copy the grass and stones read their colours from).
- Textures uploaded once (photo, relief, horizon normals, ground materials, detail tiles) drop their JS-side copy as
  soon as the GPU has them (`freeAfterUpload`).
- Topo, slope and routes textures (66 MB each for topo, trails and ski touring) are released once their layer has
  faded out, and loaded again when asked for. Avalanche stays (small, slow to rebuild).
- Photographed ground materials at 512 px (256 px normals) instead of 1024 / 512; half the grass tufts and stones.
- The 0.24 m photo quarters only in look-around and first person, not on the map within 3 km.
- Look-around draws 30 frames a second instead of every frame, so the models keep the GPU.
- The Basis transcoder runs in one worker, stopped when idle (its wasm heap held ~40 MB after the 4000 px photo).
- While the app says the map is covered (`summit.ui.away(true)`, or the page is hidden) nothing is drawn, and the drawing
  buffer and the detail tiles are freed (look-around: about 140 MB); they come back with `away(false)`.
- `window.summit._mem()` lists what the map holds: drawing buffer, every texture with its GPU and JS size, geometry.

**iOS simulator:** WebKit's GPU process crashes uploading ETC2 textures there (ANGLE emulates ETC2), and each crash takes
the whole simulator down a few seconds later (SimLaunchHost). The page detects the simulator (an iPhone with 8+ cores)
and transcodes the KTX2 photos to ASTC instead, in both profiles. On a real iPhone ETC2 is native and nothing changes.
`?sim=1` / `?sim=0` overrides the detection.

## Opening animation (`src/ui/intro.js`, 29 Nov)

The name in black on white, the orange dot of its i glides to where the Matterhorn's summit will be, a scan drops from it
and draws the mountain in orange lines; then the white fades, the lines lie on the real mountain of the first view, and
they fade too. Every load, a tap skips it, `?intro=0` turns it off; it does not run inside the iOS app (which plays the
same picture in SwiftUI, `ios/Summit/UI/IntroView.swift`) nor with `?shot` or `?screen`. The lines are projected through
the first camera (`homePose` in `src/main.js`), so they only match while that pose stays as it is: after changing it,
make them again with `docs/intro-lines.cjs` and paste them into both files.

## Honesty

Nothing the page shows or says contains "safe". The avalanche level and its SLF issue time are on screen at all
times, and an out-of-date bulletin is flagged. Hazard and route text says "possible" and tells the user to check
it themselves. The map marks the slopes the bulletin names; it is not our own assessment.

## Files

`index.html` the app page · `public/simulator.html` the iPhone frame · `src/main.js` wiring, render loop, public API ·
`src/summit.js` tool calls · `src/lowmem.js` the low-memory profile · `src/terrain.js` mesh + layer shader (overlays, contours, sweep) · `src/camera.js`
flights, cover-aware framing, crosshair probe · `src/markers.js` labels, position, hazards, route lines ·
`src/planner.js` route planner · `src/avalanche.js` bulletin textures · `src/geo.js` coordinates ·
`src/ui/app.css` tokens + components · `src/ui/hud.js` top bar, legend, compass, readout, scale ·
`src/ui/sheet.js` bottom sheet and panes · `src/ui/voice.js` talk button, waveform, scripted commands ·
`src/ui/emergency.js` · `src/ui/hazcam.js` · `src/ui/icons.js`.

Sample photo in the camera screen: "Crevasse in the Gorner Glacier, Switzerland" by Thomas Guthruf,
CC BY-SA 4.0 (Wikimedia Commons). It is only shown in a desktop browser.

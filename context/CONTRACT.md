# Contract between lanes

Change it only in a small commit to `main`, and note the change in `context/DECISIONS.md`.

## 1. Models and tools (model <-> app). Source of truth: `shared/tools.json`, `shared/specialists.json`

The architecture is in `context/ARCHITECTURE.md`: a **task router** and **specialist models**, all on one
Qwen3.5-2B base on the phone. Per request:

1. The app sends the transcript to the **router** with `shared/prompts/router.txt`. It answers one label, or two
   separated by one space in the order said: `controller`, `emergency`, `knowledge`, `vision`, `none`.
   A photo taken with the camera always goes to `vision` (app code, no router call).
2. For each label, the app runs that specialist with its prompt (`shared/prompts/<label>.txt`) and only its tools
   (`shared/specialists.json`), and executes the calls in order. `none` -> the app says the fixed sentence
   "I can help with the map, the avalanche bulletin, terrain and emergencies." A specialist that finds nothing
   for it in the message replies that same sentence instead of a call.

| Specialist | Tools | Calls per turn |
|---|---|---|
| controller | `fly_to`, `set_layer`, `set_view`, `show_route`, `trace_route` | 1 or 2, in order |
| emergency | `create_emergency_report` | exactly 1 |
| knowledge | `get_avalanche_forecast`, `get_terrain_info`, `get_hazard_advice`, `get_first_aid`, `get_gear_fix`, `get_my_position`, `get_alpine_info` | 1 or 2, in order |
| vision | `vision` label without a photo: the app opens the camera. With a photo: describer text -> `assess_hazards` | exactly 1 |

A call looks like this (OpenAI tool-call format, `arguments` as an object):

```json
{"name": "set_layer", "arguments": {"layer": "slope", "visible": true}}
```

Places and routes are **enums** (canonical names in `shared/tools.json`; the models map "hornli hut" ->
"Hörnli hut", "Cervino" -> "Matterhorn", "here" -> "my_position", in English, German, French and Italian).
The app looks them up in `terrain/public/data/places.json` by `name`. Enums keep distil's
`tool_call_equivalence` score honest.

`create_emergency_report` fields: `incident_type` (required enum), optional `casualties` (people hurt/caught),
`group_size`, `injury` (enum: head, back_or_neck, arm, leg, chest, bleeding, hypothermia, buried,
altitude_sickness, other), `conscious`, `breathing`. Only fields the user states are filled.

Lookups read saved, sourced text from `data/content/` (on `lane/content`) and the app reads it aloud:
`get_hazard_advice` (`hazard`), `get_first_aid` (`condition`), `get_gear_fix` (`item`, optional `problem`),
`get_alpine_info` (`topic`); `get_my_position` (`info`: location, coordinates, heading) reads GPS and compass.

`trace_route` (`to`, optional `from` default my_position, `avoid_marked_hazards` default false,
`max_slope_deg` 25/30/35): the **terrain page** computes the walking path on the height grid; the model never
gives coordinates. `assess_hazards` (`hazard`, `level`, `action`, optional `reroute_to`): the app reads the hazard
card, marks the hazard ahead of the user, and on `go_around` / `turn_back` calls `trace_route` itself. Details:
`context/ARCHITECTURE.md`. `analyze_camera` stays in the schema for older code; no specialist calls it.

## 1b. Tool routing: model -> handler -> who speaks (added 28 Nov 19:50). Source of truth: `shared/tool-routing.json`

Every tool's path end to end. `python3 scripts/check_routing.py` fails when `shared/tools.json`,
`shared/specialists.json`, `terrain/src/summit.js` (`get tools()`) or the backend's ToolHandlers disagree with it.
**Adding or renaming a tool or a page handler: update `shared/tool-routing.json` in the same commit and run the check.**

| Tool | Chosen by | Runs on | Page (`summit.js`) | Backend (`SummitTools`) | Speaks |
|---|---|---|---|---|---|
| `fly_to`, `set_layer`, `set_view`, `show_route`, `trace_route` | controller | page | `flyTo`, `setLayer`, `setView`, `showRoute`, `traceRoute` | `MapTools` (pass-through) | page `say` |
| `get_terrain_info` | knowledge | page | `terrainInfo` | `PageTools` (pass-through) | page `say` |
| `get_avalanche_forecast` | knowledge | both | `avalancheForecast` (draws zones) | `AvalancheTools` (bulletin speech + card) | backend |
| `get_hazard_advice`, `get_first_aid`, `get_gear_fix`, `get_alpine_info` | knowledge | backend | none | `KnowledgeTools` (`data/content`, card) | backend |
| `get_my_position` | knowledge | backend | none | `PositionTools` (GPS, compass, LV95, card) | backend |
| `create_emergency_report` | emergency | both | `emergencyReport` (screen) | `EmergencyTools` (report, section 4) | app |
| `assess_hazards` | vision | both | `assessHazards` (mark + reroute) | `HazardTools` (card, `reroute_to`) | page |
| `analyze_camera` | pipeline (router says vision, no photo yet) | page | `openCamera` | `PageTools` (pass-through) | none |

Page-only commands (no model writes them; buttons and fixed phrases in `terrain/src/phrases.js`): `mark_hazard`,
`clear_hazards`, `clear_route`, `select_route`, `ui_action`.

Known gaps (listed in the JSON, printed by the check): `trace_route` `via` / `avoid` are used by the page and the app
but not yet in `shared/tools.json` or the trained controller. (The app runs `SummitPipeline` on the phone since
the merge, 29 Nov; `ScriptedPipeline` stays as the fallback and the Simulator preview.)

## 2. Swift <-> terrain page bridge

Swift -> page (map commands), after `window.summit` exists:

```js
window.summit.apply({ name: "fly_to", arguments: { place: "Hörnli hut" } })   // returns Promise<Result>
// Result = { ok: true, say?: string } | { ok: false, error: string }
```

Swift -> page, other calls (added 28 Nov, nothing above is renamed):

```js
window.summit.applyAll([cmd, cmd])        // a specialist's 1 or 2 calls, run in order; returns Promise<Result[]>
window.summit.setPosition({ lat, lon, heading?, accuracy_m? })   // GPS + compass; until the first call: Schwarzsee
window.summit.voice({ state?, transcript?, level? })             // drives the listening screen
//   state: "listening" | "thinking" | "idle" · transcript: live text · level: microphone level 0 to 1
window.summit.ui.photo(url)               // the camera frame to show on the camera screen
window.summit.ui.reducedMotion(true)      // force reduced motion (the page also follows the system setting)
```

`say` is the full sentence for Phonon. A Result may also carry `show`, a shorter line the page puts on screen.
The page shows the emergency screen on `create_emergency_report` and the camera result on `assess_hazards`.

Page -> Swift (events), via `window.webkit.messageHandlers.summit.postMessage(msg)`:

```ts
type PageEvent =
  | { type: "ready" }
  | { type: "result"; ok: boolean; say?: string; error?: string }
  | { type: "picked"; lat: number; lon: number; elevation_m: number }   // user tapped the terrain
  // added 28 Nov:
  | { type: "talk"; state: "start" | "end" }               // talk button: start / stop the microphone
  | { type: "sos" }                                        // SOS tapped; the page opens the report screen itself
  | { type: "camera"; state: "open" | "shutter" | "close" } // camera screen; on "shutter" run the vision models
  | { type: "call"; number: string }                       // emergency screen: 144, 1414 or 112
  | { type: "sms"; body: string }                          // emergency screen: text message draft
  | { type: "speak"; text: string }                        // emergency screen: read the report aloud
```

### Map-only mode for the SwiftUI app (added 28 Nov, 16:25, Wiktor's OK; nothing above is renamed)

The iOS app loads `index.html?chrome=0`. The page then draws only the map and its markers; every button, card and
screen is SwiftUI (`ios/`). The page does not speak and does not open its own emergency or camera screen.

```js
window.summit.ui.cover(top, bottom)   // px of the screen hidden by native controls: the map frames what is visible
window.summit.ui.northUp()            // compass button
window.summit.ui.home()               // locate button: fly to my position (also leaves first-person view)
window.summit.ui.zoom(factor)         // 0.5 = closer, 2 = further
window.summit.ui.pin(false)           // remove the tapped-point marker
window.summit.ui.away(on)             // true while a full-screen native screen (camera, emergency) covers the map:
                                      // the page stops drawing and frees its drawing buffer and close-up tiles; false
                                      // brings them back in about a second (added 29 Nov, app-slim / merge)
```

Extra events in this mode, and extra fields on two existing ones:

```ts
type PageEvent =
  | { type: "ready"; bulletin?: Bulletin; layers?: Layers }           // extra fields
  | { type: "result"; ok: boolean; say?: string; show?: string; error?: string }   // `show` added
  | { type: "picked"; lat; lon; elevation_m;                          // extra fields from here on
      slope_deg: number; aspect: string; lv95: [number, number]; near: string | null; in_bulletin_zone: boolean }
  | { type: "view"; bearing: number; scale_m: number; scale_px: number; mode: "map" | "first_person" }
  | { type: "ui"; what: "layers"; data: Layers }                      // { satellite, topo, slope, routes, avalanche, contours }
  | { type: "ui"; what: "route"; data: Route | null }                 // traced: { kind, title, options[] }; known: { kind, title, difficulty, time, ... }
  | { type: "ui"; what: "bulletin"; data: { here: PointInfo; bulletin: Bulletin } }
  | { type: "ui"; what: "emergency"; data: { report: RescueReport; incident; injury; near; positionSource; readout } }
  | { type: "ui"; what: "hazard"; data: { none; level; hazard?; title; action?; rerouted?; say } }
  | { type: "ui"; what: "camera"; data: null }                        // open_camera was called
```

The Swift side of these shapes is `ios/Summit/Map/Models.swift`; the page side is `terrain/src/main.js` (`tell`).

### Look around, and a spoken command for every touch (added 28 Nov, 16:57, Wiktor's OK; nothing above is renamed)

Everything a finger can do on the screen can also be said. These commands are **fixed phrases matched in the
app, not model tools**: nothing here goes into `shared/tools.json` and no specialist is trained on it.

```js
window.summit.match(text)    // a transcript that is a fixed command -> { name: "ui_action", arguments } ; else null
window.summit.say(text)      // the same, and runs it: -> { call, result } | null
window.summit.ui.look(on)    // look-around mode on / off: the camera stands at my position
window.summit.ui.orient({ heading, pitch, roll })   // the phone's orientation, degrees: heading clockwise from
                             // north, pitch above the horizon, roll clockwise. Send while look-around is on.
```

Per transcript the app calls `match` **before the router**. A match runs through `window.summit.apply` like any
call; no match means the router and the specialists get the transcript as before. The phrases (English, German,
French, Italian) are in `terrain/src/phrases.js`; a sentence over eight words never matches, except a call for
rescue.

```json
{"name": "ui_action", "arguments": {"action": "select_route", "option": 2}}
```

`action`: `north_up`, `look_around`, `map_view`, `turn_left`, `turn_right`, `tilt_up`, `tilt_down`, `move_left`,
`move_right`, `move_forward`, `move_back`, `open_layers`, `open_routes`, `expand_panel`, `close`, `select_route`
(`option` 1 to 3), `clear_route`, `contours_on`, `contours_off`, `call_rescue` (`option` 144, 1414 or 112; default
144), `read_report`, `text_report`, `open_camera`, `take_photo`, `retake_photo`, `stop_speaking`.

In map-only mode the page does the map actions itself and passes the ones that belong to native screens on:

```ts
type PageEvent =
  | { type: "ui"; what: "action"; data: { action: string; option: number | null } }
  // open_layers, open_routes, expand_panel, close, call_rescue, read_report, text_report, open_camera,
  // take_photo, retake_photo, stop_speaking
  | { type: "view"; bearing; scale_m; scale_px; mode: "map" | "first_person" | "look_around" }   // new mode value
  // 28 Nov 21:30, optional: `view` also carries `altitude_m`, the position's altitude on the map in metres
  // (the app shows it under the compass). Older pages leave it out.
```

`call_rescue` opens the phone's call prompt; iOS still asks the user to confirm. Listening without pressing the
talk button is not part of this.

The page must also work in a desktop browser (no `webkit` object): then it logs events to the console, the voice
and the camera answer are scripted, and `terrain/public/simulator.html` (`npm run sim`) sends tool calls to it
(Plan B demo, and how the terrain lane tests without Xcode).

### Navigation: where to, through where, how steep (added 28 Nov, 17:30, Wiktor's OK; nothing above is renamed)

The map's navigation button opens "Where to?": a destination, an optional place to go through, an optional place
to keep away from, and the steepest slope allowed. It ends in one `trace_route` call, the same call a spoken
request ends in. "Go" keeps the chosen line; it stays on the map in every view, look-around included.

```json
{"name": "trace_route", "arguments": {"to": "Gandegg hut", "via": "Trockener Steg", "avoid": "Riffelberg", "max_slope_deg": 25}}
{"name": "ui_action", "arguments": {"action": "start_route"}}
```

- `via`: a place from the place enum (or a list of them, in order) the line must pass. `avoid`: a place (or a
  list) the line keeps 400 m away from. Both optional. **The terrain page accepts them today** and the picker
  sends them. They are **not in `shared/tools.json` yet**: Wiktor chose (28 Nov, 17:16) to teach them to the
  Controller model, and that schema change lands in its own pull request together with the retrained Controller,
  because the tool schema is part of the prompt the Controller was trained on. Until then a spoken request gets
  `to` and `max_slope_deg` only.
- New fixed spoken commands (`ui_action`, matched in the app like the others): `start_route` ("let's go",
  "start", "take this one"), `open_routes` also for "navigation" and "change destination", `clear_route` also for
  "end navigation". With no route on the map, `start_route` opens "Where to?".
- The `ready` event in map-only mode also carries `places` (the 18 place names) and `routes` (the 4 stored route
  names) for the native picker.
- The `route` event: a traced route has `going: true` after "Go" (one option left); a stored route has `color`.
  Stored routes each have their own line colour; traced options stay 1 white, 2 blue, 3 violet.
- In map-only mode the page passes `start_route` on to the app (`ui` / `action` event) after it has kept the
  line, so the app can fold its panel.

## 3. Local data files (written by `data/`, read by `terrain/` and `ios/`)

All in `terrain/public/data/` (bundled into the app, no network):

| File | What |
|---|---|
| `heightmap_u16.bin` | **use this in the browser**: raw little-endian Uint16, width x height, row 0 = north. Elevation m = `min_m + value/65535 * (max_m - min_m)` |
| `heightmap.png` | same grid as a 16-bit PNG (for tools; browsers decode it to 8 bit = ~12 m steps) |
| `terrain.json` | `{ bbox_lv95: [e0,n0,e1,n1], bbox_wgs84: [lon0,lat0,lon1,lat1], width, height, min_m, max_m, cell_m }` |
| `texture.jpg` | SWISSIMAGE orthophoto, same bbox, north up |
| `topo.jpg` | swisstopo national map (WMS `ch.swisstopo.pixelkarte-farbe`), 4000x3111, same bbox, north up |
| `slope.png` | RGBA overlay 1800x1400, transparent below 30°, yellow 30-35°, orange 35-40°, red 40-45°, purple > 45° |
| `trails.png` | RGBA overlay 4000x3111, swisstopo hiking trails (WMS `ch.swisstopo.swisstlm3d-wanderwege`) |
| `skitouring.png` | RGBA overlay 4000x3111, swisstopo ski-touring routes (WMS `ch.swisstopo-karto.skitouren`) |
| `places.json` | `[{ name, aliases: string[], lat, lon, elevation_m, kind: "peak"|"hut"|"village"|"lift"|"pass"|"lake" }]` |
| `routes.geojson` | LineStrings of `[lon, lat, elevation_m]` for the 4 enum routes, `properties: { name, length_km, ascent_m, difficulty }` plus `descent_m`, `spoken_summary`, `time`, `requires`, `dangers`, `hazard_ids`, `from`, `to`, `sources` (built by `data/routes/build_routes.py`) |
| `slf_bulletin.json` | raw SLF CAAML JSON as downloaded, plus `fetched_at` |
| `slf_regions.geojson` | SLF warning regions (149 polygons, names in de/fr/it/en) |
| `slf_bulletin.geojson` | the bulletin on region polygons (with fill colour per danger level) |
| `slf_zermatt.json` | `{ fetched_at, sector, bulletin }`: the bulletin covering the Matterhorn (sector 4222 Zermatt) |

**Detail patch** `terrain/public/data/detail/` (2 m heights, 0.24-0.49 m photos as KTX2, baked ambient occlusion,
1 km tiles over LV95 2616000,1090000 - 2622000,1095000 = Matterhorn, Hörnli hut, Schwarzsee). Optional layer on top
of the files above for close-up and first-person views; format and loading rules in that folder's `README.md`.
**Horizon ring** `terrain/public/data/horizon/` (100 x 100 km at 100 m, Copernicus GLO-30, painted colour as KTX2):
the far skyline for first-person views. **Buildings** `terrain/public/data/buildings.json` (OSM, ODbL):
`{ attribution, count, buildings: [{ ring: [[e,n],...] LV95, base_m, height_m, kind, name? }] }`, to extrude.

## 4. Emergency report (ios)

```ts
type RescueReport = {
  created_at: string;            // ISO 8601
  lat: number; lon: number; elevation_m: number | null; accuracy_m: number | null;
  lv95?: [number, number];       // Swiss coordinates, what Rega asks for
  incident_type: string; casualties?: number; group_size?: number; injury?: string;
  conscious?: boolean; breathing?: boolean;
  transcript: string;            // what the user said, verbatim
};
```

## 6. Online extras (backend, `ios/SummitCore`; only with signal, never needed offline)

**Tavily pre-trip briefing** `SummitAssets/research/trip-briefing.json` (fetched on the Mac before departure with
`summit-models research`; the phone can refresh it with signal into Application Support):

```ts
type TripBriefing = {
  region: string; created_at: string /* ISO 8601 */; valid_hours: number /* at most 72 */;
  items: { id: string; title: string; query: string; fetched_at?: string;
           unread?: string[] /* official pages that could not be read */;
           notes: { title: string; url: string; snippet: string; published?: string; score?: number;
                    label?: string /* subject, shown before the quote */; places?: string[] /* tools.json names */ }[] }[];
  errors: { id: string; message: string }[];
};
```

Snippets are quoted web text with their source, never a model-written answer; sentences with "safe"/all-clear
wording or page boilerplate are dropped; results must mention the region (`region_terms`) and not another one
(`exclude_terms`). Cards say "Web research from <date>, not checked by the team." and a briefing older than
`valid_hours` is shown as out of date. Queries: `ios/SummitCore/Config/trip-research.json`.

**Vonage report sharing**: after the user confirms, the app enqueues the `EmergencyReport` (section 4) for the
trusted contacts (`Application Support/Summit/trusted-contacts.json`, `[{name, number}]`); the outbox
(`report-outbox.json`) keeps it through restarts and sends its `sms` text by SMS when signal returns, once per
number.

## 5. Environment variables

Names only (values in `.env.local`, never in git). Keep `.env.example` in sync.

| Name | Used by | Where to get it |
|---|---|---|
| `DISTIL_API_KEY` | model | distillabs.ai dashboard (if the CLI does not store its own login) |
| `GRADIUM_API_KEY` | ios | gradium.ai dashboard / sponsor booth |

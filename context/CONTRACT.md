# Contract between lanes

Change it only in a small commit to `main`, and note the change in `context/DECISIONS.md`.

## 1. Tool schema (model <-> app). Source of truth: `shared/tools.json`

Thirteen tools. App actions: `fly_to`, `set_layer`, `set_view`, `show_route`, `get_avalanche_forecast`,
`get_terrain_info`, `analyze_camera`, `create_emergency_report`. Lookups that read saved, sourced advice from
`data/content/` (PR #2): `get_hazard_advice` (`hazard`), `get_first_aid` (`condition`), `get_gear_fix` (`item`,
optional `problem`); the app reads the card's `spoken_summary` aloud (see `data/content/SCHEMA.md`).
Two more: `get_my_position` (`info`: location, coordinates, heading) reads the phone's GPS and compass aloud;
`get_alpine_info` (`topic`) reads a card from `data/content/avalanche/` (danger levels, problems, concepts) or
`data/content/emergency/` (distress signal, helicopter signals, rescue numbers); `avalanche_transceiver` and
`glacier_travel_gear` have no card yet.

The model's output for one utterance is ONE tool call, or TWO when the user asks for two separate things in one
sentence ("fly to the hörnli hut and show the steep slopes"). Run them in order. An emergency is always alone.

```json
{"name": "set_layer", "arguments": {"layer": "slope", "visible": true}}
```

Places and routes are **enums** (canonical names in `shared/tools.json`; the model maps "hornli hut" ->
"Hörnli hut", "Cervino" -> "Matterhorn", "here" -> "my_position"). The app looks them up in
`terrain/public/data/places.json` by `name`. Enums keep distil's `tool_call_equivalence` score honest.

If nothing fits (small talk, out of scope), the model calls no tool and replies exactly
"I can help with the map, the avalanche bulletin, terrain and emergencies."

`create_emergency_report` fields: `incident_type` (required enum), optional `casualties` (people hurt/caught),
`group_size`, `injury` (enum: head, back_or_neck, arm, leg, chest, bleeding, hypothermia, buried,
altitude_sickness, other), `conscious`, `breathing`. Only fields the user states are filled.

## 2. Swift <-> terrain page bridge

Swift -> page (map commands), after `window.summit` exists:

```js
window.summit.apply({ name: "fly_to", arguments: { place: "Hörnli hut" } })   // returns Promise<Result>
// Result = { ok: true, say?: string } | { ok: false, error: string }
```

Page -> Swift (events), via `window.webkit.messageHandlers.summit.postMessage(msg)`:

```ts
type PageEvent =
  | { type: "ready" }
  | { type: "result"; ok: boolean; say?: string; error?: string }
  | { type: "picked"; lat: number; lon: number; elevation_m: number }   // user tapped the terrain
```

The page must also work in a desktop browser (no `webkit` object): then it logs events to the console and a
debug text box calls `summit.apply` (Plan B demo, and how the terrain lane tests without Xcode).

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

## 5. Environment variables

Names only (values in `.env.local`, never in git). Keep `.env.example` in sync.

| Name | Used by | Where to get it |
|---|---|---|
| `DISTIL_API_KEY` | model | distillabs.ai dashboard (if the CLI does not store its own login) |
| `GRADIUM_API_KEY` | ios | gradium.ai dashboard / sponsor booth |

# Contract between lanes

Change it only in a small commit to `main`, and note the change in `context/DECISIONS.md`.

## 1. Tool schema (model <-> app). Source of truth: `shared/tools.json`

Eight tools: `fly_to`, `set_layer`, `set_view`, `show_route`, `get_avalanche_forecast`, `get_terrain_info`,
`analyze_camera`, `create_emergency_report`. The model's whole output for one utterance is ONE tool call:

```json
{"name": "set_layer", "arguments": {"layer": "slope", "visible": true}}
```

If nothing fits (small talk, out of scope), the app answers with a fixed line ("I can help with the map,
avalanche forecast, terrain and emergencies"). Place names are passed through as spoken; the app resolves them
with `terrain/public/data/places.json` (fuzzy match).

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
| `heightmap.png` | 16-bit grayscale PNG, row 0 = north. Elevation m = `min + value/65535 * (max - min)` |
| `terrain.json` | `{ bbox_lv95: [e0,n0,e1,n1], bbox_wgs84: [lon0,lat0,lon1,lat1], width, height, min_m, max_m, cell_m }` |
| `texture.jpg` | SWISSIMAGE orthophoto, same bbox, north up |
| `slope.png` | RGBA overlay, transparent below 30°, yellow 30-35°, orange 35-40°, red > 40° (SLF/swisstopo classes) |
| `places.json` | `[{ name, aliases: string[], lat, lon, elevation_m, kind: "peak"|"hut"|"village"|"lift"|"pass"|"lake" }]` |
| `routes.geojson` | LineStrings with `properties: { name, aliases, length_km, ascent_m, difficulty }` |
| `slf_bulletin.json` | raw SLF CAAML JSON as downloaded, plus `fetched_at` |
| `slf_regions.geojson` | SLF warning regions (polygons with region id) |

## 4. Emergency report (ios)

```ts
type RescueReport = {
  created_at: string;            // ISO 8601
  lat: number; lon: number; elevation_m: number | null; accuracy_m: number | null;
  lv95?: [number, number];       // Swiss coordinates, what Rega asks for
  incident_type: string; people_involved?: number; injuries?: string;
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

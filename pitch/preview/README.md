# SUMMIT pitch preview (3D, HTML)

Self-contained web pages that play the SUMMIT demo story on the real Zermatt terrain. Use them on the pitch screen,
as the background for the demo video, or as the laptop Plan B if the phone fails. They need no network:
three.js, terrain, imagery, bulletin and scores are all inside each HTML file.

| Page | Status | Output |
|---|---|---|
| Desktop preview | done, checked 28 Nov at 1440 and 402 px wide | `dist/summit-preview.html` (12.7 MB) |
| Mobile version | **in progress**: phone-native UI, iPhone frame + live pipeline panel on a laptop (spec below) | `dist/summit-mobile.html` (built once `src/mobile/main.js` exists) |

**Honest framing (say this if asked):** the voice exchanges are scripted. The terrain, the imagery, the
avalanche bulletin and the model scores are real data. Relief is exaggerated ×1.3 (the slope and elevation maths
undo this, and the footer says so). The real app does the same steps live: WhisperKit -> fine-tuned model ->
tool call -> map / Phonon voice.

## Build and open

```sh
cd pitch/preview
npm install                 # once: three 0.187.0 + esbuild 0.25.12 (exact versions, package-lock.json)
python3 build.py            # all pages; or: python3 build.py preview | mobile
open dist/summit-preview.html
```

`dist/` is gitignored: every laptop builds its own copy. `build.py` needs only the Python standard library plus
`sips` (macOS) to recompress the imagery; elsewhere it embeds the source JPEG as is. Rebuild after:
- refreshing the SLF bulletin (`python3 data/fetch_slf.py`): the card, reply and footer pick it up;
- a new eval row in `model/results.jsonl`: rows labelled `tuned-*` replace the "Measured tonight" bar on the
  results slide. Only `base-*` and `tuned-*` rows are shown (the rehearsal row is skipped).

To check it in a browser automation tool, serve it (`python3 -m http.server 8772 --bind 127.0.0.1` inside
`dist/`; Playwright blocks `file://`). Background tabs throttle animation frames, so a timed screenshot can look
stuck: wait inside the page with `requestAnimationFrame` instead of a fixed sleep.

## Controls

| Input | Action |
|---|---|
| Space or the round button | pause / play (all animation stops on the director's own clock) |
| 1 to 6, or the chapter buttons | jump to a chapter (its start state is set instantly) |
| Left / right arrows | previous / next chapter |
| Drag | rotate the view |
| Scroll / pinch | zoom |

After a drag or zoom the slow camera drift resumes by itself after 4 s. The sequence loops forever.

## The six chapters

Every voice step uses the exact tool call format the model is trained on (`shared/tools.json`).

| # | Heard (scripted) | Tool call | What the map does |
|---|---|---|---|
| 1 Intro | none | none | Title "SUMMIT: Talk to the mountain. No signal needed."; glowing contour map, aerial imagery sweeps out from the Matterhorn, place labels appear |
| 2 Slopes | "Show me the slopes steeper than thirty degrees" | `set_layer({ layer: "slope", visible: true })` | Slope colours (30/35/40/45°) sweep across the terrain; legend appears |
| 3 Fly to | "Fly to the Hörnli hut" | `fly_to({ place: "Hörnli hut" })` | Camera arcs to the hut; its label highlights |
| 4 Avalanche | "What's the avalanche danger here?" | `get_avalanche_forecast({ place: "my_position" })` | SLF card (level, problems, aspect rose, elevation, valid from/to); orange hatching on slopes ≥30° on the bulletin's aspects above its elevation; spoken reply built from the bulletin |
| 5 Rescue | "Emergency. My friend fell, he's conscious but his leg is broken, there are two of us" | `create_emergency_report({ incident_type: "fall", casualties: 1, group_size: 2, injury: "leg", conscious: true })` | Red beacon and light beam on the Hörnli ridge; rescue card with GPS, LV95, altitude, "Call 1414 · Rega" / 112, SMS-when-signal note; "Breathing: not stated" (it was not said) |
| 6 Results | none | none | Camera pulls back; held-out results slide with animated bars |

The rescue position is a fixed point 30% of the way from the Hörnli hut to the summit. Its coordinates and
altitude are computed from the terrain, so they are real for that point. More use cases (51, mapped to tools):
`context/USE_CASES.md`.

## What is real

| Shown | Source |
|---|---|
| Terrain, 18 × 14 km (252 km²) | swisstopo swissALTI3D 10 m grid, `terrain/public/data/heightmap_u16.bin` (1800 × 1400) |
| Imagery | swisstopo SWISSIMAGE, `terrain/public/data/texture.jpg`, 4000 × 3111 px (about 4.5 m per pixel) |
| Place names and heights | `terrain/public/data/places.json` (8 of them are labelled) |
| Avalanche card and hatching | SLF bulletin for the Zermatt region, `terrain/public/data/slf_zermatt.json`, read at build time |
| Results slide | `model/results.jsonl`: base Qwen3.5-2B 78% exact match (emergency reports 4/9), base Qwen3.5-0.8B 50% (0/9), on the 50 frozen held-out commands, run offline on a laptop |
| Results note | The base 2B model invents rescue details nobody said ("0 casualties", "breathing: yes"), seen in our eval runs |

Not real: the voice (scripted text and timing), the "Airplane mode / No signal" pills (it is a web page), the
sun position (chosen for the look), and the fine-tuned bar until a `tuned-*` row exists. Footer credits:
© swisstopo, avalanche bulletin © SLF.

## How it works (enough to rebuild it)

### Data payload (`build.py`)

One JSON blob in `<script id="summit-data" type="application/json">`, with `</` escaped:

| Key | Content | Size in the page |
|---|---|---|
| `terrain` | `bbox_lv95`, `width` 1800, `height` 1400, `min_m`, `max_m`, `cell_m` 10 | tiny |
| `heights` | the 10 m grid as uint16 (`h = min_m + v * (max_m - min_m) / 65535`), **delta-coded per row** (each value minus its left neighbour, wrapping at 65536), gzip, base64 | 4.3 MB |
| `texture` | SWISSIMAGE as a JPEG data URL, 4000 px wide, quality 86 | 7.8 MB |
| `places` | `places.json` as is | tiny |
| `slf` | sector, level, subdivision (minus/plus), problems, aspects, lower elevation, core text, valid from/to | tiny |
| `results` | `base-*` / `tuned-*` rows of `results.jsonl` | tiny |

The page decodes `heights` with `DecompressionStream('gzip')` and a running sum per row (`decodeHeights`). The
JS (esbuild IIFE bundle, minified) and CSS are inlined in place of `/*__JS__*/` and `/*__CSS__*/`.

### Map scale and coordinates

- 1 world unit = 10 m; y = 0 is 1400 m; vertical exaggeration `EXAG` = 1.3 (view only).
- Grid row 0 is north at z = -SZ/2; x grows east, z grows south. Imagery uv: u = x/SX + 0.5, v = 0.5 - z/SZ.
- WGS84 -> LV95 uses swisstopo's approximate formulas (about 1 m); `toWorld(lat, lon)` places a point on the
  terrain, `elevationAt(x, z)` returns real metres.

### Renderer (`src/terrain.js`)

1. **GPU bake, once at start-up.** The full 10 m grid goes to the GPU as an RGBA8 texture (high byte, low
   byte). One full-screen pass writes a 1800 × 1400 RGBA8 render target with mipmaps:
   R, G = true surface normal x and z; B = ambient occlusion (highest horizon in 8 directions out to ~600 m);
   A = soft sun visibility (march toward the sun, 44 growing steps, penumbra from the smallest clearance angle).
   Sun: azimuth 135° (south-east), elevation 33°.
2. **Mesh.** 10 m on the desktop page (`meshStep: 1`, 2.5 M vertices), 20 m on phones (`meshStep: 2`). Only
   positions; uv is computed in the vertex shader. Shading always uses the 10 m bake, so a 20 m mesh keeps the
   10 m detail.
3. **Terrain shader**, linear colour, then three's tone mapping (`NeutralToneMapping`, exposure 1.05) and sRGB
   output:
   - imagery × (sky light with AO + warm sun × visibility); a small specular glint on snow and ice;
   - true slope `acos(n.y)` and aspect from the bake normal (exaggeration undone; drawn normal re-exaggerated);
   - contour "hologram" (50 m and 250 m lines) with a ring sweep that reveals the imagery (`uReveal`);
   - slope layer 30/35/40/45° (`uSlope`, sweep `uSlopeR` from `uSlopeC`);
   - SLF layer: slope ≥30°, aspect inside the bulletin's arc (`uAspLo`/`uAspHi`, wraps through north), above
     `uAvalMinM`, hatched orange (`uAval`, sweep `uAvalR`);
   - rescue beacon rings (`uBeacon`, `uBeaconOn`) plus an additive light beam mesh (`buildBeam`);
   - distance fog toward the page background colour.
4. **Walls** under the map edge: dark cut face with faint 100 m strata and a glowing cyan rim, so the map reads
   as a physical tile.

### Story engine (`src/director.js`)

- `CHAPTERS` names and `STEPS`: one async function per chapter. `setState(k)` applies the end state of chapter
  k, so any chapter can be entered directly.
- `tween(obj, to, seconds)`, `wait(s)`, `flyTo(point, { dist, az, pol, dur, bump })` all run on the director's
  own clock (paused by space). Changing chapter aborts every running tween (`runId`, `Abort`).
- Voice helpers: `hear(text, sos)` types the transcript word by word, `call(name, args)` shows the tool call,
  `say(text)` shows the spoken reply. The avalanche reply is built from the `slf` data, never typed by hand.
- Camera rig: orbit `{ tx, ty, tz, dist, az, pol }` around a target; drag rotates, wheel zooms, idle drift.
- To add a chapter: add its name to `CHAPTERS`, an async step to `STEPS`, its end state to `setState`, and keep
  the tool call identical to a row the model is trained on.

### UI (`src/ui.js`, `src/template.html`, `src/style.css`)

Voice capsule with waveform, tool-call chip (syntax coloured), spoken reply, avalanche card (level badge, aspect
rose, facts, valid times in Europe/Zurich), rescue card (GPS, LV95, altitude), slope legend, results slide, place
labels (projected each frame, hidden behind ridges by marching the view ray, no overlaps), chapter nav, footer.
Phone layout below 900 px.

## Mobile version: spec (in progress)

Goal: the same story as it would look in the iPhone app, at higher rendering quality. The real app's front end is SwiftUI
and the demo is phone only (DECISIONS, 28 Nov); this page is pitch material that shows the same flow, not the app.
The pipeline panel follows `context/ARCHITECTURE.md`: WhisperKit -> task router -> specialist -> tool runs on
stored data -> Phonon.

- **Two modes, one page.** On a phone: full screen, safe-area aware, height held at its opening value (in-app
  browsers resize the view). On a laptop: the app inside an iPhone 16 Pro frame (402 × 874 pt), with the chapter
  list on the left and a live pipeline panel on the right that lights up the stage each step is in. Scripted, and labelled so.
- **App UI:** status bar (frame mode), app bar with "Offline" pill, story progress segments (tap to jump) and
  pause, context chip with the user's place and altitude, conversation bubbles (you, tool call, Summit's reply),
  bottom sheets for the avalanche bulletin, rescue report and results, a dock with layers / push-to-talk mic
  (tap = next command) / centre-on-me, and a blue "you are here" dot.
- **Camera:** portrait framing; when a sheet is open the view shifts up (`camera.setViewOffset`) so the place
  stays visible above it. One-finger drag rotates, pinch zooms (`touch-action: none` on the canvas).
- **Quality on phones:** the full scene (20 m mesh + 10 m bake), drawn at 2 device pixels per point; step the
  resolution down to 1.5 only if frames run long, and give the pixels back if fewer did not help (Low Power Mode
  caps an iPhone at 30 fps whatever is asked). No full-screen blur, blend or filter layers. Resize and redraw in
  the same frame.
- Files: `src/mobile/{template.html, style.css, main.js, ui.js, director.js}`, sharing `src/terrain.js`.

## Files

| File | What it does |
|---|---|
| `build.py` | Packs data + bundled JS/CSS into one HTML file per page |
| `src/terrain.js` | Shared renderer: GPU bake, mesh, terrain and wall shaders, beam, WGS84 -> LV95, tone-mapping setup, imagery loader |
| `src/main.js` | Desktop page: renderer, camera rig, drag/zoom, label placement |
| `src/director.js` | Desktop story: chapters, shots, tweens, jump-to-chapter states |
| `src/ui.js` | Desktop overlays: voice capsule, tool-call chip, reply, cards, results, labels, nav, footer |
| `src/template.html`, `src/style.css` | Desktop page skeleton and styles (dark glass UI) |
| `src/mobile/` | Mobile page (in progress) |

## Checked

- 28 Nov, Chrome via Playwright: desktop preview, all six chapters at 1440 × 900 and 402 × 874, 60 fps on this
  Mac, no horizontal scroll, no console errors.
- 28 Nov, after the renderer upgrade (10 m bake, full imagery, tone mapping): desktop overview and fly-to
  chapters render with no console errors. Known issue: at 10 m the slope layer shows far more ≥45° ground than
  the old 20 m version (real, but visually heavy); its opacity is being tuned.
- Not tested on a real phone or the venue projector.

## Ideas not built

- Show the real fine-tuned model's numbers (automatic once the `tuned-*` row lands; rebuild).
- Record the sequence as the 2-minute demo video background.
- Live mode: drive the page from the real model through `window.summit.apply(cmd)` (the terrain lane's page).
- A camera chapter ("Is that a crevasse?" -> `analyze_camera()`), once the vision flow in
  `context/CAMERA-HAZARDS.md` has measured results.

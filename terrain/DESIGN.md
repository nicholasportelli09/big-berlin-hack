# Summit UI: design note

Starting point: `summit-preview.html` (lane/pitch): dark panels on real terrain, one ice-blue accent, tracked
small caps, mono numbers. Pushed toward a phone instrument: thin type, hairlines, outlines instead of fills,
and controls sized for gloves.

Screens: [`docs/screens/`](docs/screens/). Code: `src/ui/app.css` (tokens at the top), `src/ui/*.js`.

## Principles

1. **One glance.** Three things never leave the screen while the map is up: the avalanche level with its issue
   time, SOS, and the talk button.
2. **The map is the screen.** Everything floats on the terrain. Chrome is dark, quiet and thin so the relief reads.
3. **Detail on demand.** One bottom sheet (peek, half, full) holds the answer, the bulletin, routes and layers.
   Nothing is deeper than one tap.
4. **Calm, then loud.** One accent colour in normal use. Red is reserved for SOS and the emergency screen.
5. **Honest.** "Possible", "check it yourself", the bulletin's issue time, "Not stated" for facts nobody said.
   Never "safe".

## Colour tokens

| Token | Value | Use |
|---|---|---|
| `--ink` | `#04070c` | loading screen, deepest background |
| `--panel` | `rgba(6,10,15,.8)` | floating panels on the map (no blur: cheap on the GPU) |
| `--panel-solid` | `#0a1119` | sheet, dock |
| `--panel-2` | `#121c27` | chips |
| `--line` / `--line-2` | white 11% / 24% | hairline borders, grab handle |
| `--fg` / `--fg-2` / `--fg-3` | `#eef3f8` / `#b6c3cf` / `#93a4b5` | text, secondary, labels |
| `--accent` / `--accent-ink` | `#7fe3ff` / `#05090f` | the one accent: talk ring, selection, sweep ring, north |
| `--sos` / `--sos-bg` | `#e2231a` / `#140504` | SOS button, emergency screen only |
| `--d1` … `--d5` | `#ccff66` `#ffff00` `#ff9900` `#ff0000` `#a00000` | official avalanche danger scale (EAWS) |
| `--warn` | `#ffb020` | cautions (out-of-date bulletin, "slopes the bulletin names") |

Route lines: `#7fe3ff`, `#ffd60a`, `#ff7ad9`, each also numbered 1 to 3. Slope layer: 30° `#f5e400`,
35° `#ff9800`, 40° `#f02020`, 45°+ `#a020f0`. Colour is never the only signal: danger has its number and word,
the aspect rose is hatched, routes are numbered, hazard cards carry a word badge and an icon.

Contrast (WCAG): text `--fg` on `--panel-solid` 16:1, `--fg-3` labels 7:1, accent on dark 12:1, white on
`--sos` 4.6:1, dark numeral on danger orange 9:1.

## Type

System fonts only (San Francisco on the phone), nothing downloaded.

| Token | Size | Use |
|---|---|---|
| `--t-micro` | 10 to 11 px, caps, +0.14em, weight 500 | labels |
| `--t-small` | 13 px | notes |
| `--t-body` | 15 px | pane text |
| `--t-lead` | 18 px, weight 400 | the answer |
| `--t-title` | 22 to 26 px, weight 300 | headings |
| `--t-display` | 28 to 32 px, weight 300 | transcript, emergency title, grid position |

Numbers (elevation, slope, coordinates, times, phone numbers) use `--mono` (`ui-monospace`, SF Mono) with
tabular figures. Thousands are split with a thin space: `2 618 468`.

## Spacing and shape

Spacing steps 4, 8, 12, 16, 24 (`--s1` … `--s5`). Radii 10, 16, 22 (`--r-s`, `--r-m`, `--r-l`). Side margin 12 px.
`--tap: 56px` is the smallest control; the talk button is 80 px, SOS and compass 60 px, call buttons 68 px.
Safe areas come from `--sat` / `--sab` (`env()` on the phone, `?inset=` in the simulator).

## Layout (393 x 852)

| Zone | Content |
|---|---|
| Top bar | avalanche chip (level number, word, "SLF · issued …") opens the bulletin · SOS |
| Under it | legend rows for the overlays that are on (left) · compass with bearing, tap = north up (right) |
| Centre | crosshair with elevation · slope · aspect, Swiss grid, nearest place, "slope the bulletin names" |
| Right edge, thumb zone | locate, zoom in, zoom out |
| Bottom left | scale bar |
| Sheet | peek: what you said, the answer, the tool call. Half / full: Bulletin, Routes, Layers |
| Dock | Layers · talk · Camera |

The camera knows what the top bar and the sheet cover: the optical centre and the crosshair sit in the middle
of the free map area, and route fits use only that area.

## Components

- **Avalanche chip**: danger square in the official colour with the number, level word, issue time in mono.
  Turns amber and says "Out of date" after the bulletin's valid time.
- **Talk button**: 80 px thin ring. Hold to talk, or tap once and tap again to send (gloves). Fills while listening.
- **Sheet**: drag the head or tap it. Tabs are 56 px. In half and full the answer shrinks to two lines.
- **Route card**: number in the line's colour, label, four mono stats (distance, climb, time, steepest), amber
  line when it crosses slopes the bulletin names. Tap selects the line.
- **Layer row**: icon, name, legend swatches, outlined switch. Aerial / Topo is a two-way segment.
- **Aspect rose**: 8 sectors, named ones filled in the danger colour and hatched.
- **Emergency screen**: red header, Swiss grid position in large mono, four facts, call buttons 144 (rescue,
  Valais) · 1414 (Rega) · 112, read aloud, text draft. Nothing is sent by itself.
- **Camera card**: word badge (CAUTION / AVOID / NOTHING RECOGNISED), "Possible … ahead", the action,
  "The camera can miss things. Check it yourself."

## Motion

| What | How | Cost |
|---|---|---|
| Camera flights | arc with ease in-out, 1.2 to 3.5 s by distance, never through terrain | redraw only while moving |
| Layer on | spreads from the crosshair behind a thin accent ring, 2.6 s; opacity cross-fade 0.5 s | two uniforms in the terrain shader |
| Route line | draws itself in 1.1 s | `setDrawRange` on one tube |
| Waveform | 44 bars from the microphone level | small 2D canvas, runs only while listening |
| Sheet, overlays | transform / opacity, 0.2 to 0.32 s | compositor only |

The scene is drawn on demand: when nothing moves, nothing is rendered. No backdrop blur over the WebGL canvas.
With reduced motion (`prefers-reduced-motion`, or `summit.ui.reducedMotion(true)`) flights cut, layers and
lines appear at once, and the waveform is still.

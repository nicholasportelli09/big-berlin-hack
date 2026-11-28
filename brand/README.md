# Summit brand kit

![preview](preview.jpg)

Main colour **liquid glass / white**, secondary **orange**, third **black** (Wiktor, 28 Nov).
Files: [`tokens.css`](tokens.css) (web page in `terrain/`), [`SummitTheme.swift`](SummitTheme.swift) (SwiftUI app),
[`fonts/`](fonts/) (bundled, offline), [`preview/index.html`](preview/index.html) (source of `preview.jpg`).

## 1. Colour

| Role | Token | Value | Use |
|---|---|---|---|
| Main | `--white` | `#FFFFFF` | glass tint, map labels |
| Main | `--glass` | white 24 %, blur 22 px, saturate 180 % | floating buttons (layers, camera, mic, locate, zoom, compass) |
| Main | `--glass-panel` | white 58 %, blur 30 px | avalanche chip, sheet peek, cards |
| Main | `--glass-strong` | white 82 %, blur 30 px | full sheet, long text |
| Main | `--glass-edge` | white 62 %, 1 px | rim on every glass shape, plus a 1 px inner top highlight |
| Main | `--snow` | `#F4F6F8` | solid fallback when Reduce Transparency is on |
| Secondary | `--orange` | `#FF5A1F` | talk ring, active button, selection, focus. One accent per screen |
| Secondary | `--orange-ink` | `#C2410C` | orange **text** on white or glass (5.2:1) |
| Third | `--ink` | `#0A0A0B` | text and icons on glass (19:1 on white) |
| Third | `--ink-2` / `--ink-3` | black 64 % / 46 % | secondary text / labels |
| Third | `--hairline` | black 10 % | dividers inside glass |
| Third | `--glass-dark` | black 55 % + blur | listening overlay, camera view |

Map labels and the crosshair readout sit straight on the terrain: white text with a dark halo, no plate.

### Kept apart from the brand

| Group | Values | Rule |
|---|---|---|
| Avalanche danger (EAWS, official) | 1 `#CCFF66` · 2 `#FFFF00` · 3 `#FF9900` · 4 `#FF0000` · 5 `#A00000` | Only inside the danger square, always with the number and the word. Numeral black, white on 5 |
| Caution | `--warn` `#FFB020` | stale bulletin, "slopes the bulletin names" |
| Slope layer | 30° `#F5E400` · 35° `#FF9800` · 40° `#F02020` · 45°+ `#A020F0` | unchanged |
| Emergency | `--sos` `#E2231A`, ink white (4.7:1), screen `#140504` | SOS button and emergency screen only. Red never means anything else |
| Route lines | 1 white with 1.5 px black casing · 2 `#4CC9FF` · 3 `#C86BFF` | chosen to clash with neither the danger/slope hues nor the orange; still numbered 1 to 3 |

Summit orange (`#FF5A1F`, hue 16°) is far enough from danger 3 (`#FF9900`, hue 36°) and SOS red (hue 3°) to tell apart, and
it is never a filled area larger than the talk button, so it can't be read as a danger level.

## 2. Type

**Geist** (sans) and **Geist Mono**, by Vercel with basement.studio. Licence: **SIL Open Font License 1.1** (free to bundle
and embed in an app, including commercial use; keep [`fonts/OFL.txt`](fonts/OFL.txt) with the files; don't sell the font
on its own). Thin, geometric, technical, with a matching mono, which fits the instrument look.

Bundled weights: Geist ExtraLight 200, Light 300, Regular 400, Medium 500, SemiBold 600; Geist Mono Regular 400, Medium 500.
`fonts/ios/*.ttf` for the app (add to `UIAppFonts`), `fonts/web/*.woff2` for the page. About 1.3 MB total.

| Token | Size / weight | Use |
|---|---|---|
| `--t-display` | 34 / 200 | transcript while listening, big numbers |
| `--t-title` | 24 / 300 | headings, emergency title |
| `--t-lead` | 19 / 400 | the answer |
| `--t-body` | 15 / 400 | pane text |
| `--t-small` | 13 / 400 | notes |
| `--t-micro` | 11 / 500, caps, +0.12 em | labels, tabs |
| `--t-readout` | Geist Mono 13 / 400 | numbers |

**Every number is Geist Mono**: elevation, slope, aspect, bearing, Swiss grid, times, distances, phone numbers, the tool
call line. Thousands split with a thin space: `2 619 010`. Danger level numeral is Geist Medium.

## 3. Floating buttons: no plate

The fix Wiktor asked for: layers, camera and microphone float on the map with **no black dock and no dark backing**.

- **Map buttons** (layers, camera, locate, zoom, compass): 56 pt glass circle, white rim, black 1.5-stroke icon. On: icon
  and rim turn orange. No label under them (accessibility label only).
- **Talk**: 84 pt glass circle with a 1.5 px orange ring and an orange mic. Listening: fills orange, white icon, the
  existing ring pulse in orange.
- No crosshair on the map (Wiktor, 28 Nov), and no tool-call line in the answer card.
- The bottom dock bar is removed; the three buttons sit on the map 30 pt above the home indicator. The sheet peek becomes
  a floating glass card above them.
- In Swift use `SummitMapButton` / `SummitTalkButton`: they use the native Liquid Glass `.glassEffect` on iOS 26 and
  `.ultraThinMaterial` + white rim before that.

## 4. Shape, space, icons

- **Space**: 4 pt grid, steps 4 · 8 · 12 · 16 · 24 · 32. Screen margin 16.
- **Radii** (continuous corners in Swift): 8 swatches · 12 chips, legend rows · 20 cards, avalanche chip, SOS ·
  32 sheet top · full for round buttons and pills.
- **Sizes**: tap target 56 (gloves), talk 84, icon 24, hairline 1, icon stroke 1.5.
- **Shadow**: `0 6 24` black 16 %, a soft lift only.
- **Icons**: outline only, 24 pt grid, 1.5 stroke, round caps and joins, no fills except the "on" state. In Swift use
  SF Symbols at weight Light: `square.3.layers.3d`, `camera`, `mic`, `location`, `plus`, `minus`, `location.north.line`.

## 5. Cost of glass on the web page

`terrain/DESIGN.md` avoided blur over the WebGL canvas for GPU cost. The scene renders on demand, and these blurs cover
only small shapes (buttons, the chip, the peek card), so the cost is paid only while the map moves. If it stutters on the
phone, keep the blur on the buttons and set panels to `--glass-strong` without blur. The final app uses native glass.

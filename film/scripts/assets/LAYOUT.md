# World layout (world-builder) — glacier set + crest set

Metres, Z up, Blender world = set frame. Look: physical sky (`MULTIPLE_SCATTERING`, no sun disc) + one Sun
lamp on the same angles (`common.world_sky` / `common.sun_lamp`), AgX 'Medium High Contrast', exposure −3.
Final engine Cycles. Scripts: `film/scripts/assets/terrain.py`, `glacier.py`, `crest.py` (shared helpers in
`worldkit.py`). Shot packages built by `film/scripts/shots/shot10.py` (and `shot14.py`).

## 1. Glacier set — `~/summit-assets/film/blend/glacier.blend` (shots 01, 02, 05, 07–10)

**Origin = centre of the small triangular stone at snow level.** Rust walks uphill along **+Y**.
Real place: origin = LV95 E 2627833 / N 1096740 (shoulder of the Rothorn above Zermatt), altitude 3030 m;
local +Y points to azimuth 222° (SW). The Matterhorn is 11.9 km away, ~23° right of +Y (camera looking +Y
sees it centre-right); sea of clouds at 2950 m (80 m below the set) fills the Zermatt valley.

### Collections (append, don't link; then `scene.world = bpy.data.worlds["WK_GlacierSky"]`)
| Collection | Contents | Use in |
| --- | --- | --- |
| `Glacier` | `Snow_Ground` (643 k verts, 2 cm grid within x −3…6, y −7.5…4.5, coarser out to ±700 m), `Snow_DetourClean` / `Snow_DetourPrints` (same patch, without / with the detour footprints), `Stone`, `Rock_*` | every glacier shot |
| `BridgeIntact` | `Bridge_Static`: the intact snow bridge (the faint sag), static | 01, 02, 05, 07, 08, 09 |
| `Bridge` | `Bridge_Intact` (visible frames 1–6 only), `Bridge_Piece_00..49` (collapse baked to keyframes, visible from frame 7), `Powder_*` (Cycles volume puffs, keyframed), `Spray` (falling snow grains, geometry nodes driven by the frame) | **10 only** |
| `Crevasse` | `Ice_Near`, `Ice_Far` (blue ice walls, 25 m deep), `Snow_Rim` (cut snow around the hole), `Snow_CoverUnder`, `Icicles` | 10 (harmless elsewhere: all below the snow) |
| `GlacierBG` | `Terrain`, `TerrainFar` (real Zermatt heightmap, placed + pushed under the clouds within 1.3 km), `CloudDeck`, `Sun_Glacier` | every glacier shot |
| `GlacierCams` | `CAM_s01`, `CAM_s02`, `CAM_s09`, `CAM_s10` recommendations (don't append, copy the numbers) | — |

**Do not append `Bridge` for shots other than 10** (its objects are animated: the bridge collapses at frame 7).
Footprints: show `Snow_DetourClean` (default) up to shot 08; from shot 09 (after the step back) hide it and show
`Snow_DetourPrints` (set both `hide_render` and `hide_viewport`). Approach prints (1.2, −6 → −1.3) are always there.

### Marks (x, y; z = snow, ray-cast down onto Snow_Ground / Snow_Detour* for exact contact)
| What | Where |
| --- | --- |
| Stone | (0, 0); ~0.33 m across, apex 0.215 m above snow level (snow banked ~3.5 cm around its foot, drift tail toward −X) |
| Snow bridge / dip | centred (1.2, 0.3); jagged outline 2.3 m (X) × 1.3 m (Y): x 0.05…2.35, y −0.34…0.94. The dip is ~3 cm deep, starts ~0.18 m outside the outline (near edge of the dip ≈ y −0.5) and only reads in grazing light |
| Crevasse | slot along X from x −4.5 to 6.5, centre line y ≈ 0.30, 1.4 m wide at the top of the ice, ≥ 25 m deep; snow cover 26 cm (near side) / 12 cm (far side), overhanging the slot as cornices |
| Rust approach | from (1.2, −6.0) up +Y; prints to (1.2, −1.3) |
| Shot 01 | Rust at (1.2, −1.0) facing +Y; front crampon hovers at y ≈ −0.7 over the edge of the dip, rear boot planted at y ≈ −1.15 |
| Shot 09 | steps back to (1.3, −1.6), turns right (+X) |
| Detour | (1.75, −1.52) → (3.6, −0.95) → (4.0, 1.6) → uphill (+Y); prints in `Snow_DetourPrints` |
| Shot 10 | Rust walks (3.92, 0.92) → (3.99, 1.78) over frames 1–36, stops, glances back at the hole (≈ 2.6 m clear of the lip) |

### Sun / sky
`sun_elev 13°, sun_rot 71°` (toward +X +0.35Y: camera right when looking +Y), Sun lamp strength 45, #FFD9A8,
angle 0.6°. World `WK_GlacierSky` = `common.world_sky(13, 71)`. Real azimuth of the sun 293° (summer evening).

### Shot 10 collapse timeline (frame = shot frame, 1..60)
1–6 intact (faint sag) · 7 the near lip lets go (slabs hinge down over the near lip) · 9–15 the span cracks and
folds in, far slabs hinge over the far lip · 12–40 powder puffs rise out of the slot and drift toward −X, grains
pour over the lips · ~30 onward the hole shows the blue lip glow and the dark slot · dust hangs in the sun to 60.

### Recommended cameras (location → target, lens)
| Shot | Lens | Location | Target | Notes |
| --- | --- | --- | --- | --- |
| 01 | 50 mm | (2.25, −2.05, 0.13) | (0.75, −0.20, 0.02) | boot height, behind-right of Rust; the sun rakes from the right across the dip |
| 02 | 28 mm | (2.45, −2.95, 0.78) | (0.20, 1.40, 0.05) | rear ¾, patch + stone + uphill |
| 09 | 50 mm | (−1.35, −3.60, 0.48) | (0.95, −0.55, 0.28) | knee height, Rust + stone in frame |
| 10 | 40 mm | (−0.36, −3.78, 1.24) → (−0.12, −3.22, 1.18) | (1.80, 0.78, 0.36) → (1.86, 0.82, 0.28) | as built in `shot10.py`: push-in + rumble from frame 8; stone on the left lip, hole centre-left, Rust right, Matterhorn centre |

## 2. Crest set — `~/summit-assets/film/blend/crest.blend` (shots 11–14)

Built by `film/scripts/assets/crest.py` on **the layout layout-crest already blocked 11–13 on**
(`film/scripts/shots/crest_common.py`): same crest line (`spine()`, identical numbers), same vantage, sun and
flag point, so foot placements, path coordinates and cameras carry over.

- **Origin = the summit pad at snow level** (Rust stands there in 13/14, facing −Y toward the camera).
  Local +Y = azimuth 222° (same Rothorn vantage + AZ as the glacier set): the Matterhorn ~23° right of +Y,
  11.9 km away. Summit at 2990 m; **sea of clouds at 2950 m = local z −40** (billowy SSS deck + thin volume
  wisps where the flanks meet it).
- **Sun: elevation 13°, sun_rot 62°** (toward +X +0.53Y = camera right for cameras looking ~+Y), lamp 45, #FFD9A8.
  World `WK_CrestSky` = `common.world_sky(13, 62)`.
- **Crest line**: climbs from −Y and bends right into the summit (uphill heading 0° below s = 2.8 m, 34° on top),
  slope ~23–30° over Rust's last steps (shot 11). Left flank (−X) falls to the clouds with a wind/cornice lip;
  right flank (+X) carries granite steps and big half-buried blocks. `crest.spine()` / `crest.crest_coords()`
  give (s, d, z) exactly like `crest_common`.
- **Flag point FLAG_XY = (0.50, 0.06)** (ferrule 0.11 m below the snow), the flag flies toward +X.

### Collections (append, don't link; then `scene.world = bpy.data.worlds["WK_CrestSky"]`)
| Collection | Contents |
| --- | --- |
| `Crest` | `Crest_Snow` (the ground: 2.2 cm grid around the summit and the last 6 m of the climb, coarser out to ±100 m; snow on the crest + ledges, granite on steep risers; ray-cast onto it for feet), `Crest_Rock.00..14` |
| `Clouds` | `CloudDeck` (random-walk SSS surface, fine near the crest), `CloudWisp_*` (thin Cycles volumes) |
| `CrestBG` | `Terrain`, `TerrainFar` (real Zermatt heightmap, real terrain within 1.3 km pushed under the clouds), `Sun_Crest` |
| `CrestCams` | `CAM_s14`, `CAM_s14_end`, `CAM_s12`, `CAM_wide_overview` (recommendations, copy the numbers) |

### Shot 14 (world-builder, `film/scripts/shots/shot14.py`)
24 mm, continues 13's pullback along −Y and up, settles: Rust ~0.08 of the frame height at the summit, flag on his
left (+X, frame right), the Matterhorn right of centre, horizon a little below the middle, clean sky above.

## 3. Gotchas (Cycles)
- **Never hide things with zero scale in Cycles** (keyed scale 0, or zero-scale geometry-nodes instances): the
  singular instance transforms corrupt the BVH and punch see-through holes in nearby surfaces (found on the
  glacier: a falling-grain system at scale 0 made the snow bridge transparent). Key `hide_render` instead, or
  delete the points (geometry nodes Delete Geometry). This also applies to keyed snow-spray clumps.
- The collapse objects (`Bridge` collection) are animated from frame 1; they belong to shot 10 only.
- Aerial perspective is in the materials (`WK_Haze` group: camera rays only); keep the cameras' clip end ≥ 120 km.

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

(in progress — see `~/summit-assets/film/status/world.md`)

# Detail patch: sharp terrain for close-up views

1 km tiles listed in `index.json` (`tiles_sparse: true`, so **check the list; neighbours may not exist**): a full
6 x 5 km block around the demo walk (Matterhorn summit, Hörnli hut, Schwarzsee, LV95 `2616000,1090000` to
`2622000,1095000`) plus corridors along the other bundled routes (Breithorn, Gornergrat - Riffelsee, Monte Rosa hut).
Tile lists live in `data/detail_tiles.py`. It sits **on top of** the normal 10 m map (`../heightmap_u16.bin`,
`../texture.jpg`), which stays as the far field and the fallback. Nothing outside this folder changed.

Built by `data/fetch_detail_raw.py` (download) -> `data/build_detail.py` (tiles) -> `data/ktx2/encode.mjs` (KTX2).
Licence: swisstopo open data, credit "© swisstopo (swissALTI3D, SWISSIMAGE)".

| | Now (whole map) | Detail patch |
|---|---|---|
| Height | 10 m grid | 2 m grid (swissALTI3D 2024) |
| Photo | 4.5 m per pixel | 0.49 m per pixel everywhere, 0.24 m along the Hörnli trail, 0.1 m at Schwarzsee and the Hörnli hut |
| Shading | computed from 10 m normals | plus baked ambient occlusion at 2 m |

## Files

`index.json` describes everything: `bbox_lv95`, `tile_m` (1000), `grid` (501), `cell_m` (2), `min_m`, `max_m`,
path patterns, and `tiles: [{ id, bbox_lv95: [e0,n0,e1,n1], hi }]`. Tile id = `<e0 km>_<n0 km>` (south-west corner).

| Path | Format |
|---|---|
| `height/{id}.bin` | raw little-endian Uint16, 501 x 501, **row 0 = north**, column 0 = west. Samples are posts every 2 m from the tile's north-west corner to its south-east corner inclusive, so edges are shared with the neighbour (no cracks). Elevation m = `min_m + v/65535 * (max_m - min_m)` with the patch-wide `min_m`/`max_m` from `index.json` (~4 cm steps). 490 KB each |
| `ao/{id}.png` | 8-bit grey, 501 x 501, same posts as the height tile. 255 = open sky, darker in gullies and at the foot of walls (16 horizons out to 160 m). Normals are not baked: compute them from the height tile (cheap) |
| `photo/{id}.ktx2` | SWISSIMAGE, 2048 x 2048, covers the tile edge to edge, north up. KTX2 Basis ETC1S, sRGB, full mip chain |
| `photo_xhi/{id}_{i}_{j}.ktx2` | only for tiles with `xhi: true` (Schwarzsee `2620_1093`, Hörnli hut `2618_1092`): SWISSIMAGE at its full 10 cm, 4 x 4 pieces of 250 m, 2500 x 2500 each. `i` = 0..3 west to east, `j` = 0..3 north to south. Used instead of `photo_hi` when the camera is on the tile (the tile then draws every post, in 16 groups). From `data/fetch_photo10.py`; the KTX2 encoder takes ~12.5 Mpx at most, hence 250 m pieces |
| `photo_hi/{id}_{i}_{j}.ktx2` | only for tiles with `hi: true` (Hörnli trail and ridge, Riffelsee/Gornergrat): four quarters of 500 m, 2048 x 2048 each (0.24 m). `i` = 0 west / 1 east, `j` = 0 north / 1 south |

| (ground grain) | replaced by the photographed CC0 materials in `../ground/` (see terrain/README.md); `data/build_ground_detail.py` can rebuild the old procedural one |

## Close-up ground grain (`ground_detail.png`)

For the last ~50 m in front of the camera, where even 0.24 m blurs. Procedural, built by `data/build_ground_detail.py`.
In the detail shader, with `xz` in metres:
```glsl
vec4 g = texture2D(uGround, xz / 4.0) * 0.6 + texture2D(uGround, xz / 17.0) * 0.4;  // two scales hide the repeat
float lum = dot(photo, vec3(0.299, 0.587, 0.114));
float chroma = max(photo.r, max(photo.g, photo.b)) - min(photo.r, min(photo.g, photo.b));
float snowW = smoothstep(0.62, 0.8, lum) * (1.0 - smoothstep(0.08, 0.2, chroma));  // bright and grey
float grassW = smoothstep(0.02, 0.08, photo.g - max(photo.r, photo.b));            // greenish
float steep = smoothstep(35.0, 50.0, slopeDeg);                                     // rock on steep ground, scree elsewhere
vec4 w = vec4(steep, 1.0 - steep, grassW, snowW); w /= max(dot(w, vec4(1.0)), 1e-3);
float k = (1.0 - smoothstep(15.0, 60.0, vDist));
col *= mix(1.0, 2.0 * dot(g, w), k);
```
It adds no colour, only grain, so it never fights the photo.

## Loading (Three.js)

- Photos: `KTX2Loader` from `three/examples/jsm/loaders/KTX2Loader.js`, with `setTranscoderPath()` pointing at a
  **bundled** copy of `three/examples/jsm/libs/basis/` (`basis_transcoder.js` + `.wasm`; no CDN, the app is offline)
  and `detectSupport(renderer)`. On iPhone it transcodes to ASTC 4x4, on a Mac browser to BC7 or ETC2, so the photo
  stays compressed on the GPU: ~5.6 MB per tile with mips instead of ~22 MB for the same tile as a JPEG.
  The files are tagged sRGB, so Three.js uploads them as sRGB formats and the GPU hands the shader **linear** values.
  The current terrain shader works on raw sRGB values (`texture.jpg` has no colour space), so either set
  `tex.colorSpace = THREE.NoColorSpace` before the first render (raw values, matches the existing look) or convert in
  the shader. Checked in headless Chromium with three 0.187: orientation and colour match the source.
- UV inside a tile: `u = (e - e0) / 1000`. KTX2 textures are not flipped (`flipY` false), so the first image row
  (north) is at v = 0: `v = (n1 - n) / 1000`. The AO PNG through `TextureLoader` is flipped as usual (north at v = 1),
  like `../texture.jpg`; or load it with `flipY = false` and use the same v as the photo.

## Budget

- 10 cm pieces: see `photo_xhi/` (two tiles). GPU: 16 x 2500² ASTC 4x4 with mips ≈ 133 MB while the camera is on one of them.
- On disk: 97 MB for 43 tiles: 21 MB heights, 6 MB AO, 37 MB photos (0.49 m), 30 MB hi photos (0.24 m), 3 MB grain. Dropping
  `photo_hi/` saves 30 MB, and the 13 route tiles about 25 MB, if the bundle gets tight.
- GPU, if the app keeps at most the 3 x 3 tiles around the camera plus up to 4 hi quarters: ~9 x 5.6 + 4 x 5.6 ≈ 75 MB
  of textures, plus one detail mesh. Everything else stays on the existing 10 m map.

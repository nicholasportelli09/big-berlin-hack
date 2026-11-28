# Detail patch: sharp terrain for close-up views

A 6 x 5 km patch around the demo walk (Matterhorn summit, Hörnli hut, Schwarzsee), LV95 `2616000,1090000` to
`2622000,1095000`, in 30 tiles of 1 km. It sits **on top of** the normal 10 m map (`../heightmap_u16.bin`,
`../texture.jpg`), which stays as the far field and the fallback. Nothing outside this folder changed.

Built by `data/fetch_detail_raw.py` (download) -> `data/build_detail.py` (tiles) -> `data/ktx2/encode.mjs` (KTX2).
Licence: swisstopo open data, credit "© swisstopo (swissALTI3D, SWISSIMAGE)".

| | Now (whole map) | Detail patch |
|---|---|---|
| Height | 10 m grid | 2 m grid (swissALTI3D 2024) |
| Photo | 4.5 m per pixel | 0.49 m per pixel everywhere, 0.24 m along the Hörnli trail |
| Shading | computed from 10 m normals | plus baked ambient occlusion at 2 m |

## Files

`index.json` describes everything: `bbox_lv95`, `tile_m` (1000), `grid` (501), `cell_m` (2), `min_m`, `max_m`,
path patterns, and `tiles: [{ id, bbox_lv95: [e0,n0,e1,n1], hi }]`. Tile id = `<e0 km>_<n0 km>` (south-west corner).

| Path | Format |
|---|---|
| `height/{id}.bin` | raw little-endian Uint16, 501 x 501, **row 0 = north**, column 0 = west. Samples are posts every 2 m from the tile's north-west corner to its south-east corner inclusive, so edges are shared with the neighbour (no cracks). Elevation m = `min_m + v/65535 * (max_m - min_m)` with the patch-wide `min_m`/`max_m` from `index.json` (~4 cm steps). 490 KB each |
| `ao/{id}.png` | 8-bit grey, 501 x 501, same posts as the height tile. 255 = open sky, darker in gullies and at the foot of walls (16 horizons out to 160 m). Normals are not baked: compute them from the height tile (cheap) |
| `photo/{id}.ktx2` | SWISSIMAGE, 2048 x 2048, covers the tile edge to edge, north up. KTX2 Basis ETC1S, sRGB, full mip chain |
| `photo_hi/{id}_{i}_{j}.ktx2` | only for tiles with `hi: true` (6 tiles on the Hörnli trail): four quarters of 500 m, 2048 x 2048 each (0.24 m). `i` = 0 west / 1 east, `j` = 0 north / 1 south |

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

- On disk: 66 MB in all: 15 MB heights, 4 MB AO, 26 MB photos (0.49 m), 21 MB hi photos (0.24 m). Dropping
  `photo_hi/` saves 21 MB if the bundle gets tight.
- GPU, if the app keeps at most the 3 x 3 tiles around the camera plus up to 4 hi quarters: ~9 x 5.6 + 4 x 5.6 ≈ 75 MB
  of textures, plus one detail mesh. Everything else stays on the existing 10 m map.

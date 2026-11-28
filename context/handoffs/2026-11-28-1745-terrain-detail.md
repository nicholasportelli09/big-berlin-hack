# terrain detail — 2026-11-28 17:45 — Wiktor / Claude

**Branch:** claude/project-thread-qypq4l
**Done:** `terrain/public/data/detail/`: 30 tiles of 1 km over Matterhorn, Hörnli hut, Schwarzsee with 2 m heights
(Uint16 .bin), baked ambient occlusion (PNG) and SWISSIMAGE photos as KTX2 ETC1S (0.49 m everywhere, 0.24 m in 500 m
quarters along the Hörnli trail). Format and loading rules in that folder's README. Scripts: `data/fetch_detail_raw.py`
(stdlib download, ~170 MB raw), `data/build_detail.py`, `data/ktx2/encode.mjs`. Comparison image:
project files `terrain-detail/before-after-hornli.jpg`.
**Not done:** nothing renders it yet. The terrain page needs a tile loader (KTX2Loader with a bundled basis
transcoder), a detail mesh around the camera, a hole in the base mesh under it, and the eye height from the 2 m grid.
**Next step:** terrain lane wires the loader into `terrain/src/terrain.js` / `camera.js` (see the README's Loading part).
**Gotchas:** swisstopo hosts are blocked from the cloud containers; download on a laptop. The wasm KTX2 encoder
refuses images over ~12 Mpx, hence 2048 px quarters for the hi tier. Encoding takes ~25 s per tile per core.

## Update 18:15
**Done:** frontend wiring applied from the frontend thread (5d3e13b). Detail tiles extended along the other routes
(43 tiles, sparse; `data/detail_tiles.py`). New data: `horizon/` (100 km ring), `detail/ground_detail.png`
(close-up grain), `buildings.json` (2715 OSM buildings). Scripts: `data/build_horizon.py`,
`data/build_ground_detail.py`, `data/build_buildings.py`.
**Not done:** horizon ring, ground grain and buildings are data only; the page does not draw them yet. Nothing run on
an iPhone. Overpass main server refuses Wiktor's Mac; maps.mail.ru mirror worked.

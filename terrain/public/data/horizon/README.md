# Horizon ring

A coarse 100 x 100 km terrain centred on the demo map (LV95 `2573000,1043000` to `2673000,1143000`), so the
first-person view shows the real skyline (Weisshorn, Dom, Monte Rosa, the Italian valleys) instead of the map's edge.
Built by `data/build_horizon.py` from Copernicus GLO-30 (credit in `horizon.json`).

| File | Format |
|---|---|
| `horizon.json` | `bbox_lv95`, `width`/`height` (1000), `cell_m` (100), `min_m`, `max_m`, attribution |
| `horizon_u16.bin` | Uint16 LE, 1000 x 1000, row 0 north, cell centres. Elevation = `min_m + v/65535*(max_m-min_m)` |
| `horizon.ktx2` | 2048 px colour (ETC1S, sRGB, mips): summer colours painted from height and slope, no photo. North at v = 0 |

Rendering notes:
- One mesh at stride 2 (200 m, 250k triangles) or stride 4 (62k) is plenty. Draw it **before** the main map and
  discard its fragments inside the main map's `bbox_lv95` (or drop those vertices 50 m), so it never fights the map.
- Earth curvature matters out here: at 40 km the ground sits ~125 m lower. In the vertex shader:
  `y -= d*d / (2.0 * 6371000.0) * 0.87` (d = horizontal distance to the camera; 0.87 includes refraction).
- Same fog as the main map but reaching further (fog far ~60 km), and a slightly bluer haze for depth.
- Normals from the heights in JS (cheap at 1000 x 1000).

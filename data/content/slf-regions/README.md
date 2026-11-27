# `zermatt_box_regions.geojson`: the SLF warning regions in the Zermatt box

The terrain lane's `terrain/public/data/slf_regions.geojson` on `main` has all 149 SLF regions. This file keeps
only the three that overlap the map box, with the share of the box each one covers, so the forecast handler
knows which bulletin entries matter.

- **What:** the SLF avalanche warning regions (EAWS micro-regions for Switzerland) that overlap Summit's map box,
  LV95 E 2'614'000 to 2'628'000, N 1'086'000 to 1'100'000 (WGS84 about 7.619 to 7.800 E, 45.925 to 46.051 N; this was the box on `lane/prep`, check it against `terrain/public/data/terrain.json` on `main`).
- **Source:** EAWS regions, `public/micro-regions/CH_micro-regions.geojson.json` and
  `public/micro-regions_names/{en,de}.json` from https://gitlab.com/eaws/eaws-regions (fetched 2026-11-27, 22:00 UTC).
- **Licence:** CC0 1.0 (public domain).
- **Regions kept:** 3. `share_of_bbox` is the share of a 21 × 21 point grid over the box that falls inside each region.

| id | Name | Share of the box |
| --- | --- | --- |
| CH-4222 | Zermatt | 0.517 |
| CH-4224 | Monte Rosa | 0.243 |
| CH-4125 | Mountet | 0.057 |

The other ~18% of the box lies south of the border in Italy. The SLF bulletin doesn't cover it, so the
avalanche layer and `get_avalanche_forecast` have no answer there and should say so.

The bulletin itself is on `main` (`terrain/public/data/slf_bulletin.json` and `slf_zermatt.json`, issued
27 Nov 16:00). Refresh it on Saturday morning with `python3 data/fetch_slf.py`, and read the entries for the
region ids above.

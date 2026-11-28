# `zermatt_box_regions.geojson`: the SLF warning regions in the Zermatt box

The terrain lane's `terrain/public/data/slf_regions.geojson` on `main` has all 149 SLF regions. This file keeps
only the three that overlap the map box, with the share of the box each one covers, so the forecast handler
knows which bulletin entries matter.

- **What:** the SLF avalanche warning regions (EAWS micro-regions for Switzerland) that overlap Summit's map box
  in `terrain/public/data/terrain.json`: LV95 E 2'614'000 to 2'632'000, N 1'086'000 to 1'100'000 (WGS84 about
  7.619 to 7.852 E, 45.925 to 46.051 N). The ids match `sector_id` in `terrain/public/data/slf_regions.geojson`
  (`CH-4222` here is sector `4222` there).
- **Source:** EAWS regions, `public/micro-regions/CH_micro-regions.geojson.json` and
  `public/micro-regions_names/{en,de}.json` from https://gitlab.com/eaws/eaws-regions (fetched 2026-11-27, 22:00 UTC).
- **Licence:** CC0 1.0 (public domain).
- **Regions kept:** 3. `share_of_bbox` is the share of a 41 × 41 point grid over the box that falls inside each region
  (recomputed on 2026-11-28 for the wider box, from `slf_regions.geojson`).

| id | Name | Share of the box |
| --- | --- | --- |
| CH-4222 | Zermatt | 0.507 |
| CH-4224 | Monte Rosa | 0.323 |
| CH-4125 | Mountet | 0.035 |

The other ~13.5% of the box lies south of the border in Italy. The SLF bulletin doesn't cover it, so the
avalanche layer and `get_avalanche_forecast` have no answer there and should say so.

The bulletin itself is on `main` (`terrain/public/data/slf_bulletin.json` and `slf_zermatt.json`, issued
27 Nov 16:00). Refresh it on Saturday morning with `python3 data/fetch_slf.py`, and read the entries for the
region ids above.

## Which bulletin to read for each place

`place_regions.json` gives the warning region of every place in `places.json`. Ten of the 18 places (Gornergrat,
Breithorn, Monte Rosa hut, Klein Matterhorn, Theodul pass, Riffelsee, Trockener Steg, Gandegg hut, Furggsattel,
Kleiner Pollux) are in **CH-4224 Monte Rosa**, not CH-4222 Zermatt, and SLF issued a separate bulletin for it on
27 Nov (both "considerable" that day, but the problems and aspects can differ). `slf_zermatt.json` keeps only the
CH-4222 bulletin, so `get_avalanche_forecast` should find the place's region here and read that region's entry in
`slf_bulletin.json`, which has every region.

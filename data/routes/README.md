# Routes for `show_route` and the 3D route view

`terrain/public/data/routes.geojson` holds the four routes in the `show_route` enum (`shared/tools.json`), one
LineString each, with the facts the app shows and reads aloud. Rebuild it after any change here:

```sh
python3 data/routes/build_routes.py     # from the repo root; standard library only
```

| Route | From → to | Length | Up / down | Difficulty | Time |
| --- | --- | --- | --- | --- | --- |
| Hörnli ridge | Hörnli hut → Matterhorn | 1.9 km | 1240 / 30 m | AD III- (BMC), ZS+ (Zermatt Tourism) | 8 to 12 h up and down |
| Breithorn normal route | Klein Matterhorn → Breithorn | 2.8 km | 370 / 40 m | F, I (SAC); F/PD (BMC) | 1:45 to 2:15 h up |
| Monte Rosa hut trail | Rotenboden → Monte Rosa hut | 6.8 km | 510 / 440 m | T4, glacier part L (SAC) | 3:30 to 4 h one way |
| Gornergrat to Riffelsee | Gornergrat → Riffelsee | 2.1 km | 0 / 330 m | T2 | about 40 min |

## What each feature has

- `geometry`: LineString of `[lon, lat, elevation_m]` (WGS84, like `places.json`), start to end in the direction
  people usually go. Heights are swissALTI3D; on `main`'s 10 m height grid the lines sit within a few metres
  (median 1 to 7 m; the Matterhorn ridge differs most, as a 10 m grid smooths the ridge).
- The contract fields: `name` (exactly the enum value), `length_km`, `ascent_m`, `difficulty` (short screen text).
- For the voice answer: `spoken_summary`, at most two sentences and 40 words, no abbreviations or symbols. Read
  this aloud; show `difficulty`, `time`, `length_km`, `ascent_m` / `descent_m`, `requires`, `dangers` and the
  sources with their date on screen.
- `from` / `to`: names in `places.json`, for framing the camera at the start and the end.
- `start_elevation_m`, `end_elevation_m`, `highest_m`, `lowest_m`, `descent_m`.
- `hazard_ids`: ids in `data/content/hazards/hazards.json` (on `lane/content`) for "what are the dangers here".
- `aliases`: other names people use, for a fuzzy fallback next to the model.
- `sources` (title, publisher, url, accessed), `osm_way_ids`, `gaps_bridged_m`, `reviewed_by_expert` (false).

## Where it comes from

- Lines: `osm_lines.geojson`, from `lane/prep` (27 Nov, `data/area/scripts/05_route.py`): OpenStreetMap path
  ways joined end to end, with heights from swisstopo swissALTI3D. Short straight connectors bridge gaps
  between ways (`gaps_bridged_m`, 1 to 9 % of a route). Only the Hörnli ridge name changed, from
  "Hörnli ridge (Matterhorn)" to the enum value.
- Length, ascent and descent are computed from the line: horizontal length, and height changes under 3 m are
  ignored. They agree with the sources: Hörnli ridge 1218 m up (Zermatt Tourism) and "1,200 metres" (BMC);
  Breithorn 370 m (SAC); Monte Rosa hut 540 m up and 470 m down (SAC) or 474 and 415 m (Zermatt Tourism).
  Tourism pages give longer distances (Hörnli ridge 3.9 km, Monte Rosa hut 8 km) because they count other
  things, such as the way back or a different path.
- Every fact in `route_facts.json` is paraphrased from the two pages listed for that route, opened on
  28 Nov 2026. The SAC page for the Hörnli ridge is for members only, so that route uses Zermatt Tourism and
  the BMC. Facts no page stated were left out.

## Caveats

- Not checked by a mountain guide. Grades and times are what the sources say, for good summer conditions.
- The Monte Rosa hut way onto and across the Gorner glacier changes every year (SAC); since 2019 there is also a
  newer "Panoramaweg". The line is OpenStreetMap's path as of 27 Nov 2026.
- The Riffelseeweg page showed "Closed" on 28 Nov (probably the winter closure; the summer path is usually open
  July to October). The demo runs in late November, so don't say a route is open.
- OpenStreetMap data is ODbL: keep the credit line (`credit` in the file) wherever the lines are shown.

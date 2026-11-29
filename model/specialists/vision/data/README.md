# Mountain-hazard photo collection (camera feature training data)

Openly licensed photos of mountain hazards and hazard-free mountain scenes, collected through official APIs,
labelled locally (no cloud vision API) and split by source. Images and manifests live **outside git** in
`~/summit-assets/vision-data/` (override with `VISION_DATA`); only these scripts and the counts in
`SUMMARY.md` / `summary.json` are committed.

## Output (in `~/summit-assets/vision-data/`)

| File | What |
|---|---|
| `images/<id>.jpg` | the photo, EXIF-rotated, metadata stripped, at most 1024 px on the long side, JPEG q88 |
| `manifest.csv` | kept photos, the model lane's columns: `file, class, title, author, licence, licence_url, source_page_url, notes, source` (`source` = source group: one photographer, merged with anyone holding a near-duplicate) |
| `manifest_train.csv`, `manifest_test.csv` | the same rows split ~85/15 by `source` (no source in both) |
| `manifest.jsonl` | kept photos with every field: source/page/licence URLs, creator, title, description, categories/tags, the category or query it came from, SHA-256 (stored file and source bytes), pHash/dHash, label + confidence + why, season/weather/visibility/viewpoint with confidence and origin, split |
| `all_photos.jsonl` | every stored photo with its status (`keep`, `unclear`, `dropped`, `unlabelled`) and the reason |
| `downloads.jsonl`, `rejects.jsonl`, `vlm.jsonl`, `candidates/` | raw records of each step |

Classes (one per photo, its main hazard): `crevasse, serac_icefall, cornice, avalanche_debris, rockfall,
glacier_stream, whiteout_fog, loose_moraine, wet_snow_glide, slip_hard_snow_ice, none` (`none` = no hazard in
view, the negatives). `taxonomy.ASSESS` maps them to the `assess_hazards` ids in `shared/tools.json`.

## Pipeline

1. `collect_commons.py`: Wikimedia Commons Action API, category trees (`deepcat:`) and searches in English,
   German, French and Italian, 50 files a request with author, licence, date, GPS and categories. One request
   at a time, ~9 a minute, Retry-After honoured, 5 s pause after slow requests.
2. `collect_openverse.py`: Openverse API, Flickr + Geograph only (no stock sites), anonymous limits read from
   the response headers (stops with a reserve of the 1,000 requests a day).
3. `download.py`: text filters (maps, drawings, satellite images, portraits), exact duplicates (title, Commons
   SHA-1, Flickr id, SHA-256) and perceptual duplicates (pHash, Hamming <= 6) against everything stored and
   against the team's photos (`vision/hazard-photos`, `~/summit-assets/hazard-photos`: none of those reappear).
   Wikimedia media at most 2 connections, standard thumbnail sizes only. Pauses below 8 GB free disk or at
   6 GB of images.
4. `label_vlm.py`: the local 0.8B describer and the 2B base on llama-server answer yes/no and multiple-choice
   questions (logprobs). Measured on the team's eye-checked photos, they verify a class well (AUC 0.81-0.98)
   but classify badly (53-68 % argmax), so they *confirm or reject* the label a photo was collected under.
5. `finalize.py`: filters, class confidence (source prior x calibrated model likelihood ratio x keyword
   ratio), conditions, the source-grouped split, the manifests and the summary.

Licences: public domain, CC0, CC BY, CC BY-SA only (no NC, ND, GFDL-only or unclear). Credit the author and
licence with a link whenever a photo is shown, and say it was resized; CC BY-SA adaptations stay CC BY-SA.

Run order (each step resumes where it stopped):
```
V=~/summit-assets/tools/venv/bin/python
$V -I model/specialists/vision/data/collect_commons.py & $V -I model/specialists/vision/data/collect_openverse.py &
$V -I model/specialists/vision/data/download.py --follow &
$V -I model/specialists/vision/data/label_vlm.py --follow &     # needs the two llama-servers, see its docstring
$V -I model/specialists/vision/data/finalize.py                  # rerun any time for fresh manifests
```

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
6. `contact_sheet.py` + `eye_check.csv`: the eye check (12 numbered thumbnails per sheet, one claimed class per
   sheet; verdict `agree | disagree | unsure | relabel:<class>` per photo). finalize applies the verdicts
   (only `agree` / `relabel` stay) and reports precision per class. The coordinator allowed 300 photos (29 Nov).
7. `export_distil.py`: train/test JSONL in distil labs' vision format, optionally merged with the team's set.

Rules the eye check added (29 Nov): crevasse only when the title, description or tags name it (the models cannot
tell a crevasse from a glacier view, and Commons' crevasse category tree is mostly glacier views); old prints
(date before 1960, sepia tint, "historic" words), views from the air or from a plane, penitentes (not seracs),
"Moraine Lake" (a place name), a watermarking Flickr account and the `zermatt` query for `none` (mostly town
streets and hotels) are left out.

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

## Status when labelling stopped (29 Nov, ~08:30; Wiktor stopped the photo retrain for the day)

The GPU was needed for the app; labelling stopped, downloading ran until ~10:00. `SUMMARY.md` / `summary.json`
have the final counts. In short: about 7,000 photos stored (deduplicated), ~1,450 labelled, 257 kept, 174 of
them confirmed by eye. Eye-check precision of kept photos (agree / judged): rockfall 1.0, cornice 1.0,
avalanche_debris 0.94, glacier_stream 0.93, serac_icefall 0.87, loose_moraine 0.82, none 0.78 (before the
`zermatt` rule), whiteout_fog 0.71; crevasse 0.62 under the first rule, 6 of 6 under the title rule. Photos the
rules left out were checked too: 0 of 48 avalanche/rockfall ones were right after all. `wet_snow_glide` and
`slip_hard_snow_ice` have no usable photos yet.

## Resume after the hackathon

1. Start the two servers (commands in `label_vlm.py`), then:
   `label_vlm.py --follow --phase verify` and `label_vlm.py --follow --calibrate 0 --phase conditions --workers 2`.
   ~2,000-2,300 photos an hour on the M5 Pro when the GPU is shared, ~25-35 % are kept. Photos whose text names
   their class go first; the text rules skip hopeless ones without GPU time.
2. `collect_openverse.py` (1,000 anonymous requests a day; the queries in `taxonomy.py` are done, add new ones),
   `collect_commons.py` (searches, then category trees; ~5 requests a minute without a contact in the
   User-Agent) and `download.py --follow` resume where they stopped.
3. `finalize.py` after each labelling session; eye-check new kept photos with `contact_sheet.py` before training
   (sheets in `eyecheck/`, verdicts appended to `eye_check.csv`).
4. Still missing: `wet_snow_glide` (Commons "Gleitschnee"/"Fischmaul" searches return little; try avalanche
   bulletins' open photo archives with a free licence), `slip_hard_snow_ice` (the queries return ice rinks;
   needs better queries), more `crevasse` with the hazard named in the title, and more spring/autumn, rain, snowfall,
   storm and dusk/night photos for every class.

## Train on distil labs

1. `python3 -I model/specialists/vision/data/export_distil.py --with-team --min-conf 0.8` writes
   `~/summit-assets/vision-data/distil/{train,test}.jsonl` (+ traces): one question per photo with the photo id in
   the text, the image as a data URI, the class as the answer. `--with-team` adds the team's 321 eye-checked
   photos (`vision/hazard-photos`); finalize already puts a creator of ours on the side the team set uses.
2. Task `question-answering`, `base.visual_task: true`, teacher and judge `zai.glm-5.3-flash-low-thinking`
   (vision-capable, DECISIONS 28 Nov); synthetic data is refused for visual tasks, so train = these rows (SFT).
   distil recommends a test set of 100-1,000 rows: the merged export has ~110.
3. Drop classes with fewer than ~20 photos from the answer list (or merge them into `none` / another class)
   before training, and keep the 25 photos in `~/summit-assets/hazard-photos` as an untouched final test.
4. Credit author and licence (with links, "resized") wherever a photo is shown; CC BY-SA adaptations stay CC BY-SA.

## Fast track (29 Nov, 09:20-09:50): the shipped 0.8B as a calibrated yes/no classifier

`yesno_classify.py`: the shipped 0.8B describer (llama.cpp Q8 + projector, 512 px) answers one yes/no question
per class that has train photos (crevasse, serac_icefall, cornice, avalanche_debris, rockfall, glacier_stream,
whiteout_fog, loose_moraine) plus "no hazard". The nine logits are calibrated jointly on TRAIN photos only
(manifest_train.csv + the team set's train split, 466 photos; multinomial logistic regression, chosen over
per-class Platt by 5-fold CV on train: 0.735 vs 0.628), "none" only when P(none) >= 0.5 (also chosen on train),
and the best class becomes a describer-style answer with the interpreter's sign words. It goes to the tuned
interpreter (2B Q4_K_M + vision-it1) through main's `camera_path.py` (lane/model 7fcd2fa).

| held-out set | right class | camera path exact | action | hazard rows with no warning | hazard-free rows warned |
|---|---|---|---|---|---|
| 25 test photos (today's describer: 9/25, 21/50, 48/50, 2/50) | 15/25 | 30/50 | 48/50 | 2/50 | - |
| 114 test rows of distil/test.jsonl (team val + my test) | 87/114 | 174/228 | 206/228 | 6/156 | 10/72 |
| eye-confirmed subset of those 114 | 70/93 | 140/186 | 170/186 | 6/146 | 4/40 |

Hazard-free photos (22, eye-confirmed): 3 false alarms; team val alone 49/67. Main confusions: crevasse vs
serac_icefall (both ways), avalanche_debris vs none. Time: 9 questions take ~0.8 s per photo on an idle M5 Pro
(0.07-0.15 s per question) and 3.2 s median with the GPU shared; the interpreter adds ~0.6 s. Per-class Platt
alone was much worse (7/25, 14/50, 20/50 with no warning): `yesno_results_*.json` has all three runs.
Run (0.8B on port 8097, interpreter on 8093 with --lora 0):
`python3 -I model/specialists/vision/data/yesno_classify.py --camera-path <lane/model>/model/specialists/vision/camera_path.py`

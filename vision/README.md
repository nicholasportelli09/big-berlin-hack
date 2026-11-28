# Vision: hazard photo set

321 openly licensed photos from Wikimedia Commons, each checked by eye, in 6 classes, for the distil vision
model (`visual_task: true`) and for scoring any describer against its base.

| Class (folder) | `assess_hazards` id | train | val |
|---|---|---|---|
| crevasse | crevasse | 56 | 14 |
| cornice | cornice | 37 | 11 |
| serac_icefall | icefall_serac | 34 | 10 |
| avalanche_debris | avalanche | 31 | 8 |
| rockfall_debris | rockfall | 40 | 10 |
| no_hazard (about half look-alikes: ski tracks, sastrugi, rocks in snow, old scree, pistes) | none | 56 | 14 |

- `hazard-photos/<split>/<class>/<id>.jpg`: ImageFolder layout, at most 1024 px on the long side.
- `hazard-photos/manifest.csv` / `.jsonl`: one row per photo with split, class, hazard id, Commons title, author,
  licence, licence URL and source page. **Credit author + licence whenever a photo is shown**, and say it was resized.
- Split: about 80/20 per class, grouped by author and place, so near-duplicates never cross train and val.
- `RESEARCH.md`: what visually marks each hazard, labelling rules, a describer checklist and distil's format.

## Rebuild

1. `collect_commons.py search` then `download` (needs a Wikimedia-friendly network; the cloud is throttled,
   so this ran on a laptop). `download_extra.py` + `extra.jsonl` fetched the second crevasse/serac batch.
2. Check by eye with `contact_sheet.py`; decisions go into `review.csv` (`keep` + optional new `label`).
3. `build_split.py` writes `hazard-photos/` from `raw/`, `candidates.jsonl`, `review.csv` and `legacy/`
   (the first 25 photos). `raw/` and `candidates.jsonl` are not committed; they live on branch `lane/vision-raw`
   under `vision-transfer/`.
4. `export_distil.py` writes `distil/{train,test,train-traces,test-traces}.jsonl` (base64 images, about 160 MB,
   not committed). Teacher and judge: `zai.glm-5.3-flash-low-thinking` (DECISIONS, 28 Nov).

Not every photo is from the Alps; a few show the same hazard elsewhere (the look matters, not the place).

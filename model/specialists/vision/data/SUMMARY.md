# Mountain-hazard photo set: summary (2026-11-29T08:53:00Z)

Manifest: `~/summit-assets/vision-data/manifest.csv` (images in `images/`, outside git). 257 photos kept of 18482 stored; status {'unclear': 756, 'keep': 257, 'dropped': 1239, 'unlabelled': 16230}.

| class | train | test |
|---|---|---|
| crevasse | 8 | 2 |
| serac_icefall | 39 | 8 |
| cornice | 12 | 3 |
| avalanche_debris | 14 | 3 |
| rockfall | 22 | 4 |
| glacier_stream | 11 | 2 |
| whiteout_fog | 4 | 1 |
| loose_moraine | 7 | 2 |
| wet_snow_glide | 0 | 0 |
| slip_hard_snow_ice | 0 | 0 |
| none | 97 | 18 |

Split: {'train': 214, 'test': 43, 'source_groups_train': 126, 'source_groups_test': 33, 'groups_in_both': 0}

- **season**: summer 109, winter 82, unknown 41, spring 15, autumn 10
- **weather**: clear 131, unknown 61, overcast 47, fog 10, wind_blown_snow 3, snowfall 3, storm 2
- **visibility**: good 162, unknown 59, dusk_night 13, fog 9, flat_light 8, whiteout 6
- **viewpoint**: distant 153, unknown 64, ground_level 22, aerial 11, close_up 7
- **licence**: by-sa 116, by 106, pdm 22, cc0 13
- **source**: flickr 181, wikimedia 71, geographorguk 5
- **found_by**: openverse 186, deepcat 71

Confidence: {'median': 1.0, '>=0.8': 257}

Calibration on the team's eye-checked photos:

```
{
 "photos": 180,
 "classes": {
  "crevasse": {
   "eye_checked": true,
   "threshold": 0.636,
   "keeps_positives": 0.88,
   "passes_negatives": 0.21
  },
  "serac_icefall": {
   "eye_checked": true,
   "threshold": 0.604,
   "keeps_positives": 0.88,
   "passes_negatives": 0.19
  },
  "cornice": {
   "eye_checked": true,
   "threshold": 0.738,
   "keeps_positives": 0.88,
   "passes_negatives": 0.09
  },
  "avalanche_debris": {
   "eye_checked": true,
   "threshold": 0.425,
   "keeps_positives": 0.88,
   "passes_negatives": 0.36
  },
  "rockfall": {
   "eye_checked": true,
   "threshold": 0.824,
   "keeps_positives": 0.88,
   "passes_negatives": 0.03
  },
  "glacier_stream": {
   "eye_checked": false,
   "threshold": 0.604,
   "keeps_positives": null,
   "passes_negatives": 0.04
  },
  "whiteout_fog": {
   "eye_checked": false,
   "threshold": 0.604,
   "keeps_positives": null,
   "passes_negatives": 0.01
  },
  "loose_moraine": {
   "eye_checked": false,
   "threshold": 0.604,
   "keeps_positives": null,
   "passes_negatives": 0.22
  },
  "wet_snow_glide": {
   "eye_checked": false,
   "threshold": 0.604,
   "keeps_positives": null,
   "passes_negatives": 0.04
  },
  "slip_hard_snow_ice": {
   "eye_checked": false,
   "threshold": 0.604,
   "keeps_positives": null,
   "passes_negatives": 0.62
  }
 },
 "none_check": {
  "threshold": 2.463,
  "keeps_no_hazard": 0.88,
  "passes_hazard_photos": 0.14
 }
}
```

Eye check (sample of kept photos; precision = agree / judged, strict also counts unsure as wrong):

```
{
 "crevasse": {
  "checked": 18,
  "agree": 10,
  "disagree": 4,
  "relabel": 2,
  "unsure": 2,
  "precision": 0.62,
  "strict": 0.56
 },
 "serac_icefall": {
  "checked": 41,
  "agree": 33,
  "disagree": 5,
  "unsure": 3,
  "precision": 0.87,
  "strict": 0.8
 },
 "cornice": {
  "checked": 22,
  "agree": 15,
  "unsure": 7,
  "precision": 1.0,
  "strict": 0.68
 },
 "avalanche_debris": {
  "checked": 23,
  "agree": 17,
  "unsure": 5,
  "disagree": 1,
  "precision": 0.94,
  "strict": 0.74
 },
 "rockfall": {
  "checked": 24,
  "agree": 20,
  "unsure": 4,
  "precision": 1.0,
  "strict": 0.83
 },
 "glacier_stream": {
  "checked": 15,
  "agree": 13,
  "disagree": 1,
  "unsure": 1,
  "precision": 0.93,
  "strict": 0.87
 },
 "whiteout_fog": {
  "checked": 8,
  "agree": 5,
  "disagree": 2,
  "unsure": 1,
  "precision": 0.71,
  "strict": 0.62
 },
 "loose_moraine": {
  "checked": 15,
  "agree": 9,
  "disagree": 2,
  "unsure": 4,
  "precision": 0.82,
  "strict": 0.6
 },
 "slip_hard_snow_ice": {
  "checked": 2,
  "disagree": 2,
  "precision": 0.0,
  "strict": 0.0
 },
 "none": {
  "checked": 72,
  "agree": 50,
  "unsure": 8,
  "disagree": 14,
  "precision": 0.78,
  "strict": 0.69
 },
 "avalanche_debris (left out by the rules)": {
  "checked": 24,
  "disagree": 22,
  "unsure": 2,
  "right_after_all": 0.0
 },
 "rockfall (left out by the rules)": {
  "checked": 24,
  "disagree": 19,
  "unsure": 5,
  "right_after_all": 0.0
 },
 "none (left out by the rules)": {
  "checked": 12,
  "agree": 8,
  "disagree": 3,
  "unsure": 1,
  "right_after_all": 0.67
 }
}
```

Waiting for labelling (stored, not yet asked): {'crevasse': {'photos': 278, 'named': 278}, 'serac_icefall': {'photos': 646, 'named': 287}, 'cornice': {'photos': 1116, 'named': 411}, 'avalanche_debris': {'photos': 993, 'named': 441}, 'rockfall': {'photos': 1539, 'named': 614}, 'glacier_stream': {'photos': 1401, 'named': 301}, 'whiteout_fog': {'photos': 2199, 'named': 1849}, 'loose_moraine': {'photos': 1903, 'named': 1122}, 'wet_snow_glide': {'photos': 88, 'named': 12}, 'slip_hard_snow_ice': {'photos': 1649, 'named': 348}, 'none': {'photos': 4418, 'named': 4414}}

Not kept (after storing): {'no model answers yet': 16230, 'crevasse not named in title, description or tags': 447, 'view from the air': 294, 'no mountain terrain': 243, 'historic print': 236, "the 'zermatt' query is mostly town streets and hotels": 173, 'text says it is not loose_moraine': 115, 'models do not confirm avalanche_debris': 97, 'models do not confirm rockfall': 53, 'models do not confirm serac_icefall': 45, 'no-hazard check failed': 42, 'models do not confirm glacier_stream': 35}

Skipped before storing: {'not_photo_text': 617, 'grayscale': 450, 'too_small': 247, 'duplicate_image': 174, 'bad_category': 134, 'person_text': 103, 'duplicate_title': 71, 'panorama_strip': 23, 'duplicate_flickr_id': 23, 'download_0': 11}

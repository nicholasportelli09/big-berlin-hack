# Camera hazard check: how Summit "detects" hazards

> **Update 28 Nov (Nicholas, after talking to distil labs):** we now DO train a distil vision model for crevasse / glacier
> hazard recognition, as one of 3-4 specialist models. See `context/BRIEF.md` (Models) and `context/DECISIONS.md`.
> Where this file says otherwise, those win.

Status: plan, stretch goal (after the voice model). Nothing here is built yet. The distil model's training plan is
in `context/MODEL-TRAINING.md`.

## The idea in one paragraph

Two different models work one after the other. Our distil model only reads text: it hears "is that a crevasse?" and
answers with the tool call `analyze_camera()`. It never sees a photo. The app then takes a photo and gives it to a
**ready-made open-source vision model** (a model that reads images and answers in words), which names the hazard it
might see. The app looks that name up in our **stored hazard cards** and reads out the precautions. No model writes
advice: the vision model only names what it may see, and every precaution is text we wrote, sourced and checked.

## Step by step

1. **Voice → distil model.** "is that cornice going to hold, have a look" → `analyze_camera()`.
2. **Camera.** The app opens the camera; the user points and taps (or it takes the frame automatically).
3. **Vision model.** The app sends the photo with a fixed instruction and asks for short JSON only:
   ```json
   {"hazard": "crevasse", "confidence": "medium", "seen": "dark crack across the snow ahead, possible snow bridge"}
   ```
   `hazard` must be one value from a fixed list (below), or `none`. The instruction is built from the
   `vision_prompt` and `camera_signs` of each card in `data/content/hazards/hazards.json`, so the model looks for
   the same signs the cards describe.
4. **Card lookup.** The app maps `hazard` to the card with the same `id` in `hazards.json` (17 cards). If the JSON
   is broken or the label isn't on the list, it uses the `other` card.
5. **Speech and screen.** The app says what the camera saw, then the card's `spoken_summary`, then a fixed line:
   "Possible hazard only. The camera can miss things; check it yourself." The screen shows the card's `steps`,
   `do_not`, `call_for_help_if`, `photo_cannot_show`, source and date. With `none`, it says no hazard was
   recognised and reads the same fixed line, never an all-clear.

## The label list

Start with the classes we can test with photos: `crevasse`, `cornice`, `icefall_serac`, `avalanche`
(debris or fresh slides), `rockfall`, `none`. Later, if the photo test shows they work: `wet_snow_glide`,
`loose_moraine`, `glacier_stream`, `whiteout_fog`, `lightning`. `snow_bridge` stays out: too few photos to test,
and a photo often can't show it.

## Which vision model

| Where | Model | Notes |
|---|---|---|
| Laptop demo | Qwen2.5-VL 3B (`qwen2.5vl:3b` in Ollama) | installed on Wiktor's Mac; about 15 s per photo |
| iPhone 15 (6 GB) | Apple FastVLM, SmolVLM (256M–500M) or Moondream | none tested on a phone yet; load it only when the camera opens so it doesn't compete with the voice model for memory |

All run offline. We use them as they are, with no training. In the pitch: "an open-source vision model on the
device", never "a model we trained".

## Measuring it (before showing any number)

- Test photos: `data/content/hazard-photos/` on `lane/content` (PR #2): 25 Wikimedia Commons photos with free
  licences (crevasse 8, serac 6, cornice 6, avalanche debris 5), credits in `manifest.csv`, scorer
  `eval_vision.py`.
- Missing: **no-hazard photos** (needed to count false alarms; on a quick try the model "saw" crevasses in a random
  desktop picture) and rockfall. About 55 candidates are listed in `pending_candidates.csv`. Wikimedia blocks
  downloads without a contact in the User-Agent; the team has to agree which contact (an email or the repo URL).
- Report hit rate per class and false alarms on the no-hazard photos, from real runs only.

## Could we train our own vision model with distil?

distil has a vision mode (`visual_task: true`: photo plus question in, text answer out), but it has no synthetic
data for images, so every training example is a real labelled photo: about 50–100 per class, roughly 400–600 in
total plus a held-back test set. Wikimedia Commons has enough for crevasse, serac, cornice and no-hazard; avalanche
debris and rockfall are tight. That is a few hours of collecting and checking labels, and it takes time and credits
from the voice model the track is judged on. Plan: only a Sunday bonus, if the voice model is done. Otherwise it is
the pitch's "next step".

## Open decisions

1. Which contact to put in the Wikimedia User-Agent, so the missing test photos can be downloaded.
2. Whether `data/content/` (PR #2) is merged: the camera flow needs `hazards.json` from it, but not the three
   lookup tools in PR #3.
3. Which phone vision model, after a test on the iPhone.

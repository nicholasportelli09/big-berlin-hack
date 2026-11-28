# How Summit detects hazards in the mountains

TL;DR:
- Two models, one stored card.
- The **distil model** (ours, fine-tuned) only decides that the user wants a camera check.
- A **ready-made vision model** looks at the photo and names a possible hazard.
- The app then reads a **stored, checked precautions card** for that hazard.
- No model ever writes safety advice, and the app never says "safe".
- This is scope item 5, the stretch goal. The track is judged on the distil model.

## The flow

```
"is that a crevasse?"
   │  WhisperKit (speech -> text, offline)
   ▼
distil model ──► analyze_camera()                      # our fine-tuned model: picks the action only
   │
   ▼
camera opens, user takes a photo
   │
   ▼
vision model (photo + fixed instruction) ──► {"hazard": "crevasse", "seen": "dark crack across the snow ahead"}
   │
   ▼
app looks up the card data/content/hazards/hazards.json → entry "crevasse"
   │
   ▼
spoken answer: what the camera saw + the card's spoken_summary + safety line
   "Possible hazard: a dark crack across the snow ahead, consistent with a crevasse. On snow-covered glacier,
    rope up, keep the rope taut and carry crevasse rescue gear. This is a possible hazard only; it can't
    confirm the terrain is safe."
```

## The pieces

| Piece | What it is | Trained by us? |
|---|---|---|
| WhisperKit | speech → text, on the phone | no |
| distil model | text → one tool call (`analyze_camera()` for camera questions) | **yes** (see `MODEL_TRAINING.md`) |
| vision model | photo + instruction → hazard label + short description | no, used as-is |
| hazard cards | `data/content/hazards/hazards.json` on `lane/content`: 17 entries such as crevasse, snow_bridge, cornice, avalanche, wet_snow_glide, rockfall, icefall_serac, whiteout_fog, lightning, loose_moraine, glacier_stream, other. Each has a `spoken_summary` and `steps`, sourced from SLF/SAC material and reviewed | written, not trained |
| Phonon / AVSpeech | text → speech | no |

### The vision model

A vision-language model, pre-trained by its makers on millions of image–caption pairs, so it already knows what
glaciers, cracks, snow lips and debris look like.

- **Laptop (demo / Plan B):** Qwen2.5-VL 3B via Ollama (`qwen2.5vl:3b`, 3.2 GB). It ran on Wiktor's Mac in
  about 15 s per photo.
- **iPhone:** it needs a small one, loaded only when the camera opens so it doesn't compete with the voice model
  for memory. Candidates: Apple **FastVLM**, **SmolVLM** (256M–500M), **Moondream**. **None tested on a phone
  yet.**

**Instruction** (fixed, not generated):

> You are helping a mountaineer. Look at the photo. Answer only with JSON
> `{"hazard": <one of: crevasse, snow_bridge, cornice, avalanche, wet_snow_glide, rockfall, icefall_serac,
> loose_moraine, glacier_stream, whiteout_fog, none, other>, "seen": <under 20 words: what is visible>}`.
> Never say anything is safe. If unsure, use "other".

The app checks the JSON. If `hazard` is not on the list, or the output is broken, the app treats it as `other`.

## Wording rules (always)

- Say "possible hazard visible", never "safe", "clear" or "no danger".
- If the label is `none`, say: "I can't see an obvious hazard in this photo. That doesn't mean the terrain is
  safe."
- Always end with the safety line.
- The advice is always the stored card. The vision model's text is only the short "what I see" part.

## How we test it (before showing any numbers)

- **Test photos:** `data/content/hazard-photos/` on `lane/content`. There are 25 Wikimedia Commons photos with
  free licences:
  - crevasse 8, serac/icefall 6, cornice 6, avalanche debris 5;
  - credits are in `manifest.csv`;
  - the script is `eval_vision.py`.
- **Missing:** rockfall and, most importantly, **no-hazard** photos (normal glaciers, ridges, paths). Without
  them we can't show the false-alarm rate. In a first try, Qwen "saw" crevasses in an unrelated desktop picture.
  Shortlisted candidates are in `pending_candidates.csv`.
- **Report:**
  - hits per class
  - false alarms on no-hazard photos
  - seconds per photo on the laptop (and on the phone, if it runs)
- Only measured numbers go on a slide.

## Why not a distil-trained vision model this weekend

- distil supports vision fine-tuning (`visual_task: true`), but only for question-answering, with no tools.
- **Synthetic data is switched off for images**, so every training example must be a real labelled photo.
  - A useful model needs a few hundred photos per class, plus a separate test set.
  - Wikimedia has enough for crevasse, serac, cornice and no-hazard, but is thin on avalanche debris and rockfall.
  - Labelling and checking takes several hours.
- It would take time and credits from the voice model the track is judged on.
- **Pitch line (next step):** "A distil-tuned hazard spotter, trained on a few hundred labelled Alpine photos
  from SLF and mountain guides."

## Open decision

Should `get_hazard_advice` / `get_first_aid` / `get_gear_fix` (lane/content) become tools of the voice model?
- **If yes:** they must be in `shared/tools.json` before the first distil upload.
- **If no:** the camera flow still uses the hazard cards directly, and no new tools are needed.

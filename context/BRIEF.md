# Brief

## SUMMIT: offline AI for alpine exploration

- **Track:** distil labs "Going Offline" (EUR 2,500). Requirement: fine-tune a small model with distil labs for a
  focused task, run it locally with **no internet**, and **show it beats the base model on held-out examples**.
- **Problem (one sentence):** in the mountains there is no signal exactly when you need terrain, avalanche and
  rescue information, and you cannot type with gloves on.
- **Who it is for:** ski tourers, alpinists and hikers in the Swiss Alps.
- **Product:** a voice-first, fully offline mountain assistant, running on the **iPhone** (phone only, no laptop in
  the demo). You talk; a team of small fine-tuned models, each trained for one narrow job, turns what you said or
  what the camera sees into an app action (fly the 3D map, show a layer, read the avalanche forecast, check a
  photo for crevasses, start a rescue report).

## Models (changed 28 Nov after talking to distil labs: several small specialists, not one model)

Each model is trained on distil labs, run locally with no internet, and **scored against its own base model on
its own held-out test set**. Every model gets its own row on the results slide.

| # | Model | In -> out | Data | Status |
|---|---|---|---|---|
| 1 | **Command router** | spoken command (text) -> tool call(s) from `shared/tools.json` | synthetic from seed rows (`model/`) | in progress, model lane; plan in `context/MODEL-TRAINING.md` |
| 2 | **Crevasse / glacier hazard vision** | photo + fixed question -> one label (`crevasse`, ..., `none`) | **real photos only**: distil cannot generate images. ~50-100 per class, test set split by source | new, decided |
| 3 | _candidate_: emergency report extractor | emergency transcript -> `RescueReport` JSON | synthetic | to confirm with the team |
| 4 | _candidate_: bulletin answerer | SLF bulletin excerpt + question -> short spoken answer | synthetic | to confirm with the team |

Vision students on distil: Qwen3.5-0.8B / 2B / 4B, gemma-4-E2B-it / E4B-it (teacher: Kimi K3). Vision tasks are
`question-answering` only, so model 2 answers with a label, not a tool call. Start with `crevasse` vs `none`; add
classes (serac, cornice, avalanche debris) only if there are enough photos.

## The demo (what judges see, in order, airplane mode on the iPhone the whole time)
1. Wi-Fi off (or airplane mode), shown to the judges. App opens on a 3D Matterhorn / Zermatt terrain.
2. "Show me the slopes steeper than thirty degrees" -> slope overlay appears.
3. "Fly to the Hörnli hut" -> camera flies there. "What's the avalanche danger here?" -> spoken answer from the
   stored official SLF bulletin (danger level, aspects, elevations, issue date).
4. "Emergency. My friend fell, he's conscious but his leg is broken, we're two people" -> structured rescue
   report with GPS coordinates, ready to read out to 1414 (Rega) / 112 or send by SMS when any signal returns.
5. "Is that a crevasse?" + a glacier photo -> the vision model says "possible crevasse" and the app reads the
   stored precautions. Wording: "possible hazard visible", never "safe".
6. Slide: each fine-tuned model vs its base model on its held-out set (one row per model). This is what wins the track.

## Scope (in priority order; cut from the bottom)
1. Command router (distil labs) + eval vs base. **Must ship.**
2. Crevasse vision model (distil labs) + eval vs base. Photo collection starts now; it is the slow part.
3. iPhone app: SwiftUI + 3D terrain page (Three.js in a WKWebView) + on-device models + voice in/out, airplane mode on.
4. Emergency report screen.
5. Models 3 and 4, if the team confirms them and there is time and credit.

## Honesty rules for the pitch and UI
- Never claim the app establishes that terrain is safe. Avalanche info is the official SLF bulletin with its issue
  time, shown as "as of <time>". The app is an aid, not a replacement for training, a guide or the bulletin.
- Only show model numbers we actually measured on our held-out set.

## Stack
- **iPhone only** (Wiktor, 28 Nov; confirmed by Nicholas): SwiftUI shell, WKWebView with the bundled terrain page,
  llama.cpp on device (one Qwen3.5-2B base + LoRA adapters), Rive for UI motion. The Mac is for building and
  testing only. Models: a task router + specialist models, see `context/ARCHITECTURE.md`.
- Speech recognition: **Kroko ASR** if it runs on iOS; WhisperKit `openai_whisper-base` stays the fallback
  (already tested offline).
- Voice out: Gradium (Phonon offline; Gradium API when there is signal); system TTS as fallback.
- Data: swisstopo swissALTI3D (elevation) + SWISSIMAGE (imagery) for one region, SLF avalanche bulletin (CAAML).
- Crevasse photos: openly licensed images (e.g. Wikimedia Commons), with each licence and credit recorded.

## Demo region
Zermatt / Matterhorn / Monte Rosa hut, LV95 bbox E 2'614'000 to 2'632'000, N 1'086'000 to 1'100'000 (18 x 14 km).

## Links
- distil labs docs: https://www.distillabs.ai/docs/getting-started/overview/ (demos: https://www.distillabs.ai/demos/)
- Setup, status and Saturday steps: `context/SETUP.md` (read first)
- Model training plan, end to end: `context/MODEL-TRAINING.md`
- How hazard detection works (camera flow): `context/CAMERA-HAZARDS.md`
- Every use case, its tool call and the gaps (plus the architecture diagram): `context/USE_CASES.md`
- 3D pitch preview pages (desktop done, mobile in progress), how to build and how they work: `pitch/preview/README.md`
- Schedule: Sat 28 Nov 10:00 start, **Sun 29 Nov 14:00 submission**, 15:30 finalist pitches. Judging: confirm on site.

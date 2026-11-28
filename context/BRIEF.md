# Brief

## SUMMIT: offline AI for alpine exploration

- **Track:** distil labs "Going Offline" (EUR 2,500). Requirement: fine-tune a small model with distil labs for a
  focused task, run it locally with **no internet**, and **show it beats the base model on held-out examples**.
- **Problem (one sentence):** in the mountains there is no signal exactly when you need terrain, avalanche and
  rescue information, and you cannot type with gloves on.
- **Who it is for:** ski tourers, alpinists and hikers in the Swiss Alps.
- **Product:** a voice-first, fully offline iPhone assistant. You talk; a fine-tuned on-device model turns what
  you said into an app action (fly the 3D map, show a layer, read the avalanche forecast, start a rescue report).

## The demo (what judges see, in order, phone in airplane mode the whole time)
1. Airplane mode on, shown to the judges. App opens on a 3D Matterhorn / Zermatt terrain.
2. "Show me the slopes steeper than thirty degrees" -> slope overlay appears.
3. "Fly to the Hörnli hut" -> camera flies there. "What's the avalanche danger here?" -> spoken answer from the
   stored official SLF bulletin (danger level, aspects, elevations, issue date).
4. "Emergency. My friend fell, he's conscious but his leg is broken, we're two people" -> structured rescue
   report with GPS coordinates, ready to read out to 1414 (Rega) / 112 or send by SMS when any signal returns.
5. Slide: our fine-tuned model vs the base model on held-out commands (accuracy table). This is what wins the track.

## Scope (in priority order; cut from the bottom)
1. Fine-tuned tool-calling model (distil labs) + eval vs base. **Must ship.**
2. 3D terrain view (Three.js) of one region with slope + avalanche overlays, controlled by tool calls.
3. Voice in (WhisperKit, offline, tested) and voice out (Gradium Phonon offline; AVSpeechSynthesizer fallback).
4. Emergency report screen.
5. Camera hazard view (stretch). Wording: "possible hazards visible", never "safe".

## Honesty rules for the pitch and UI
- Never claim the app establishes that terrain is safe. Avalanche info is the official SLF bulletin with its issue
  time, shown as "as of <time>". The app is an aid, not a replacement for training, a guide or the bulletin.
- Only show model numbers we actually measured on our held-out set.

## Stack
- iOS app: SwiftUI shell, WKWebView with a bundled Three.js terrain page (works offline), Rive for UI motion.
- On-device AI: distil labs fine-tuned small model (GGUF via llama.cpp), WhisperKit for speech
  recognition, Gradium Phonon for offline speech, Gradium API for online voice when there is signal.
- Data: swisstopo swissALTI3D (elevation) + SWISSIMAGE (imagery) for one region, SLF avalanche bulletin (CAAML).
- Phone only (Wiktor, 28 Nov): no laptop demo. Models: a task router + specialist models on one base, see `context/ARCHITECTURE.md`.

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

# Tasks and lanes

Claim a row before you start (edit, commit, push to `main` straight away so others see it).
Status: `todo` · `doing` · `review` · `done` · `blocked`.

## Lanes (who owns which paths)

| Lane | Person + agent | Branch | Owns (paths) |
|---|---|---|---|
| model | _name / agent_ | `lane/model` | `model/` (distil labs data, training config, eval scripts, exported GGUF stays out of git) |
| terrain | _name / agent_ | `lane/terrain` | `terrain/` (Three.js page that runs in the WKWebView and in a desktop browser) |
| ios | _name / agent_ | `lane/ios` | `ios/` (SwiftUI app, audio, whisper, llama.cpp, TTS, JS bridge) |
| data | _name / agent_ | `lane/data` | `data/` (fetch + preprocess scripts; outputs go to `terrain/public/data/` via the script, see CONTRACT) |
| pitch | _name / agent_ | `lane/pitch` | `pitch/` (slides, demo script, video) |
| prep | Wiktor / Claude Code | `lane/prep` | overnight prep only: `context/research/`, `model/distil/` seed data, `data/area/`, `terrain/public/data/` (generated) |

Shared, main-session only: `shared/tools.json` (the tool schema), `context/CONTRACT.md`, root config.

## Board

| Task | Lane | Owner | Status | Notes |
|---|---|---|---|---|
| Everyone: finish `context/SETUP.md` before Saturday | all | everyone | todo | Xcode, accounts, API keys |
| Upload seed data + start first distil labs training run (Sat morning, first thing) | model | | todo | seed data ready on `lane/prep` in `model/distil/`, uploaded as dataset `b01c48d5…` (not trained yet) |
| Eval script: fine-tuned vs base on `model/distil/test.jsonl` | model | | todo | numbers go on the final slide |
| Run the exported model locally with llama.cpp, Wi-Fi off | model | | todo | |
| Terrain page: load heightmap + texture, orbit camera | terrain | | todo | |
| Terrain: overlays (slope > 30°, avalanche region colour, routes) + `window.summit.apply(cmd)` | terrain | | todo | see CONTRACT |
| iOS shell: WKWebView loading bundled `terrain/dist`, bridge | ios | | todo | |
| iOS: push-to-talk -> whisper -> model -> tool call -> webview / answer | ios | | todo | |
| iOS: TTS (Phonon offline, AVSpeechSynthesizer fallback) | ios | | todo | |
| iOS: emergency report screen (coords, copy, SMS draft to 112) | ios | | todo | |
| Data: refresh SLF bulletin on Saturday morning | data | | todo | `data/fetch_slf.py`; endpoint in `context/research/terrain-overlays.md` |
| Data: terrain + places + routes for the 14×14 km box | data | Wiktor / Claude | review | on `lane/prep` in `terrain/public/data/` |
| Pitch: 3-minute demo script + model-vs-base slide | pitch | | todo | |

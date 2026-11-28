# Tasks and lanes

Claim a row before you start (edit, commit, push to `main` straight away so others see it).
Status: `todo` · `doing` · `review` · `done` · `blocked`.

## Lanes (who owns which paths)

| Lane | Person + agent | Branch | Owns (paths) |
|---|---|---|---|
| model | Aristé (Wiktor approves paid jobs) | `lane/model` | `model/` (distil labs data, training config, eval scripts, exported GGUF stays out of git) |
| terrain | _name / agent_ | `lane/terrain` | `terrain/` (Three.js page that runs in the WKWebView and in a desktop browser) |
| backend | Nicholas + Claude Code | `lane/backend` | `ios/SummitCore/` (Swift package under the app: both inference engines, model store, router/specialist runner, voice in/out, local tools, partners). Read `ios/SummitCore/README.md` |
| ios | _name / agent_ | `lane/ios` | `ios/` except `ios/SummitCore/` (SwiftUI app, screens, mic + audio playback, JS bridge); imports `SummitCore` |
| data | _name / agent_ | `lane/data` | `data/` (fetch + preprocess scripts; outputs go to `terrain/public/data/` via the script, see CONTRACT) |
| pitch | _name / agent_ | `lane/pitch` | `pitch/` (slides, demo script, video) |
| vision | _name / agent_ | `lane/vision` | `vision/` (crevasse photos + manifest with licences, distil vision config, eval vs base) |
| online | _name / agent_ | `lane/online` | `online/` (Tavily pre-trip research + cache format, Vonage incident sharing) |

Shared, main-session only: `shared/tools.json` (the tool schema), `context/CONTRACT.md`, root config.

## Board

| Task | Lane | Owner | Status | Notes |
|---|---|---|---|---|
| **New 28 Nov:** collect crevasse / no-hazard photos (open licence, credit per photo, test and train split by source) | vision | | todo | start now, it is the slow part; ~50-100 per class. 25 hazard photos already on `lane/content` (`data/content/hazard-photos/`) |
| **New:** crevasse vision model on distil (`visual_task: true`, Qwen3.5 vision student, Kimi K3 teacher) + eval vs base | vision | | todo | distil-cli `references/visual-tasks.md`; label output, start `crevasse` vs `none` |
| Decide the specialist models | all | Nicholas | done | 16:00: Controller, Emergency, Vision, Knowledge (`context/img/system-overview.png`) |
| **New:** Tavily pre-trip research: fetch for the demo region, cache as a local file the Knowledge path can read offline | online | | todo | API key in `.env.local` as `TAVILY_API_KEY`; cache format goes in CONTRACT |
| **New:** Vonage: send the incident report to trusted contacts when signal returns | online | | todo | `VONAGE_API_KEY` / `VONAGE_API_SECRET` in `.env.local`; never needed offline |
| Detail patch for close-up / first-person terrain (2 m heights, 0.24-0.49 m photos, KTX2, AO) | data | Wiktor + Claude | review | branch `claude/project-thread-qypq4l`; data in `terrain/public/data/detail/`; frontend loader still to do (terrain lane) |
| Pre-event setup (data, dataset, baselines, assets) | all | Claude (prep) | done | see `context/SETUP.md` |
| distil login + Slack credits | model | Nicholas | todo | needs a browser, before 10:00 |
| Install Xcode after macOS update, Apple ID, iPhone Developer Mode | ios | Nicholas | todo | Xcode 27.2 needs macOS 26.6+ |
| Gradium API key into `.env.local` | ios | Nicholas + Claude | done | in the main checkout's `.env.local`; tested 28 Nov (credits + one TTS call). Keys now start `gsk_` |
| Upload `model/distil` + teacher eval + first training run (2B and 0.8B) | model | Aristé | replaced | replaced by the router + specialists rows below (13:30); teacher check done (0.99, run log `model/summit-voice/log.md`), restart needed for the new tools; full plan in `context/MODEL-TRAINING.md` |
| Import first trained model, `model/eval_local.py` vs base | model | Aristé | todo | Saturday evening; commands in SETUP.md |
| Stage 1 on Wiktor's account: task router, emergency, controller (teacher check -> smoke -> 1,500 rows -> train) | model | Aristé (Claude Code) | doing | branch `lane/model`, `model/specialists/`; architecture in `context/ARCHITECTURE.md` |
| Knowledge specialist on a second distil account (about $76) | model | Aristé (Claude Code) | todo | needs a teammate's distil sign-in in a profile on Wiktor's Mac (they approve a code on their phone) |
| Vision interpreter: run the 0.8B describer on the hazard test photos, build the `assess_hazards` dataset | model | | todo | photos in `data/content/hazard-photos/` (`lane/content`); third account |
| Test LoRA adapters for Qwen3.5 in llama.cpp (one base, adapter per model) | model | | todo | with the first trained adapter; fallback: one merged GGUF per model |
| Import trained models, score each against its base model | model | | todo | per-model test sets in `model/specialists/<name>/upload/test.jsonl` |
| Backend 1: inference: llama.cpp + MLX engines behind one interface, model manager (adapter per role), router + specialist runner, model download/import (`summit-models`), tested on base models | backend | Nicholas + Claude Code | done | `ios/SummitCore/`; engine is config only (`Config/summit-models.json`, default llama.cpp); 34 tests incl. real models, offline |
| Backend 2: voice: WhisperKit in, Phonon offline out, Gradium API online out with fallback | backend | Nicholas + Claude Code | doing | `SummitWhisper`, `SummitPhonon`, `SummitGradium`; Phonon -> WhisperKit round trip passes offline |
| Backend 3-5: local tools (GPS, terrain, SLF, knowledge, emergency, vision), Tavily + Vonage, integration | backend | Nicholas + Claude Code | todo | interfaces already in `SummitTools`, `SummitVision`, `SummitPartners` |
| iOS pipeline: transcript -> router -> specialist(s) -> tool executor, adapters per request | ios | | todo | the backend pieces exist: `ModelManager`, `TaskRouter`, `SpecialistRunner`, `ToolRegistry` in `ios/SummitCore` |
| Terrain: `trace_route` path planner on the height grid + hazard markers | terrain | Wiktor + Claude (cloud) | doing | CONTRACT section 1, `context/ARCHITECTURE.md` |
| `routes.geojson` for the 4 enum routes | data | Claude (cloud, for Wiktor) | review | branch `lane/routes`: OpenStreetMap lines from `lane/prep` plus sourced grade, time, gear and dangers; see `data/routes/README.md` |
| Terrain page: grid + texture + overlays + `window.summit.apply(cmd)` | terrain | Wiktor + Claude (cloud) | doing | reference render: `~/summit-assets/web/render-test/` |
| iOS shell: WKWebView via WKURLSchemeHandler, bridge | ios | | todo | see CONTRACT section 2 |
| iOS: push-to-talk -> WhisperKit -> llama.cpp -> tool call -> webview / Phonon | ios | | todo | |
| iOS: emergency report screen (coords, LV95, SMS draft to 112) | ios | | todo | |
| Topographic map for `set_layer` topo (`topo.jpg`) | data | Claude (Wiktor's Mac) | review | branch `lane/topo` |
| Refresh SLF bulletin Saturday morning and before the demo | data | | todo | `python3 data/fetch_slf.py` |
| Content packs read aloud by lookup tools (hazards, first aid, gear fixes, avalanche levels, emergency signals), proposed tools `get_hazard_advice` / `get_first_aid` / `get_gear_fix`, SLF warning regions | data | Wiktor + Claude (cloud) | doing | branch `lane/content`, files in `data/content/`. New tools must be added to `shared/tools.json` + seed rows BEFORE the first distil upload (`python3 model/build_distil.py`) |
| Pitch: 3D preview pages (desktop done; mobile version in progress; renderer upgraded to 10 m bake + full imagery) | pitch | Nicholas + Claude | doing | `lane/pitch`; everything needed to rebuild it: `pitch/preview/README.md` |
| Decide the uncovered use cases in `context/USE_CASES.md` (route progress, nearby huts, border-case rules) BEFORE the new root Dataset | model | Wiktor | todo | any tool change restarts the teacher check |
| Confirm demo phone model (iPhone 16 Pro, 8 GB?) | ios | Nicholas | todo | phone only is decided (Wiktor, DECISIONS 28 Nov); ARCHITECTURE.md assumes iPhone 15 Pro or newer |
| Pitch: 2-min demo video + model-vs-base slide | pitch | | todo | numbers from `model/results.jsonl` only |

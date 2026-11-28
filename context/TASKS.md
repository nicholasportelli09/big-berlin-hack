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
| vision | Wiktor + Claude (cloud) | `claude/project-thread-g2pxdq` | `vision/` (crevasse photos + manifest with licences, distil vision config, eval vs base) |
| online | _name / agent_ | `lane/online` | `online/` (Tavily pre-trip research + cache format, Vonage incident sharing) |

Shared, main-session only: `shared/tools.json` (the tool schema), `context/CONTRACT.md`, root config.

## Board

| Task | Lane | Owner | Status | Notes |
|---|---|---|---|---|
| **New 28 Nov:** collect crevasse / no-hazard photos (open licence, credit per photo, test and train split by source) | vision | Wiktor + Claude | done | start now, it is the slow part; ~50-100 per class. 25 hazard photos already on `lane/content` (`data/content/hazard-photos/`) |
| **New:** crevasse vision model on distil (`visual_task: true`, Qwen3.5 vision student, Kimi K3 teacher) + eval vs base | vision | | todo | distil-cli `references/visual-tasks.md`; label output, start `crevasse` vs `none` |
| Decide the specialist models | all | Nicholas | done | 16:00: Controller, Emergency, Vision, Knowledge (`context/img/system-overview.png`) |
| **New:** Tavily pre-trip research: fetch for the demo region, cache as a local file the Knowledge path can read offline | online | | todo | API key in `.env.local` as `TAVILY_API_KEY`; cache format goes in CONTRACT |
| **New:** Vonage: send the incident report to trusted contacts when signal returns | online | | todo | `VONAGE_API_KEY` / `VONAGE_API_SECRET` in `.env.local`; never needed offline |
| Detail patch for close-up / first-person terrain (2 m heights, 0.24-0.49 m photos, KTX2, AO), horizon ring, ground grain, OSM buildings | data | Wiktor + Claude | review | PR #11; detail tiles drawn (loader in); horizon, grain, buildings are data only, page wiring to do |
| Pre-event setup (data, dataset, baselines, assets) | all | Claude (prep) | done | see `context/SETUP.md` |
| distil login + Slack credits | model | Nicholas | todo | needs a browser, before 10:00 |
| Install Xcode after macOS update, Apple ID, iPhone Developer Mode | ios | Nicholas | todo | Xcode 27.2 needs macOS 26.6+ |
| Gradium API key into `.env.local` | ios | Nicholas + Claude | done | in the main checkout's `.env.local`; tested 28 Nov (credits + one TTS call). Keys now start `gsk_` |
| Upload `model/distil` + teacher eval + first training run (2B and 0.8B) | model | Aristé | replaced | replaced by the router + specialists rows below (13:30); teacher check done (0.99, run log `model/summit-voice/log.md`), restart needed for the new tools; full plan in `context/MODEL-TRAINING.md` |
| Import first trained model, `model/eval_local.py` vs base | model | Aristé | todo | Saturday evening; commands in SETUP.md |
| Stage 1 on Wiktor's account: task router, emergency, controller (teacher check -> smoke -> 1,500 rows -> train) | model | Aristé (Claude Code) | done | branch `lane/model`, `model/specialists/`; architecture in `context/ARCHITECTURE.md` |
| Knowledge specialist on a second distil account (about $76) | model | Aristé (Claude Code) | done | needs a teammate's distil sign-in in a profile on Wiktor's Mac (they approve a code on their phone) |
| Vision interpreter: run the 0.8B describer on the hazard test photos, build the `assess_hazards` dataset | model | Aristé (Claude Code) | done | photos in `data/content/hazard-photos/` (`lane/content`); third account |
| Test LoRA adapters for Qwen3.5 in llama.cpp (one base, adapter per model) | model | Aristé (Claude Code) | done | with the first trained adapter; fallback: one merged GGUF per model |
| Import trained models, score each against its base model | model | Aristé (Claude Code) | done | per-model test sets in `model/specialists/<name>/upload/test.jsonl` |
| Keep `shared/prompts/` equal to the frozen `TASK` prompts: `python3 scripts/sync_prompts.py` after every prompt change, push to main (synced 17:40 for router, controller, emergency, knowledge, vision v2) | model | Aristé | todo | see AGENTS.md section 2 and handoff 2026-11-28-1740-backend |
| Backend 1: inference: llama.cpp + MLX engines behind one interface, model manager (adapter per role), router + specialist runner, model download/import (`summit-models`), tested on base models | backend | Nicholas + Claude Code | done | `ios/SummitCore/`; engine is config only (`Config/summit-models.json`, default llama.cpp); 34 tests incl. real models, offline |
| Backend 2: voice: WhisperKit in, Phonon offline out, Gradium API online out with fallback | backend | Nicholas + Claude Code | done | `SummitWhisper`, `SummitPhonon`, `SummitGradium`, `FallbackSpeech`; offline round trip + live Gradium tested on the Mac; review fixes in (short clips, shared loads, 24 kHz Gradium, fallback race, cooldown); 51 tests offline |
| Backend: ship everything inside the app (`SummitAssets/`: models, WhisperKit, Phonon, data, API keys from `.env.local`), `SummitApp.fromBundle()` | backend | Nicholas + Claude Code | done | `summit-models bundle llama.cpp --out ios/App` + `summit-models secrets --env .env.local --out ios/App/SummitAssets`; tested read-only + offline; keys never in git |
| Backend 3: local tools (GPS + compass, knowledge packs, SLF bulletin speech, emergency report, hazard cards) + `SummitPipeline` (one turn for the app's `CommandPipeline`) | backend | Nicholas + Claude Code | done | `ios/SummitCore` README "One turn"; end to end on the base 2B model |
| Backend 4-5: Tavily + Vonage, wire `SummitPipeline` into `ios/Summit` | backend | Nicholas + Claude Code | todo | |
| Terrain page's avalanche sentence (`summit.js` `avalancheForecast`) does not follow `avalanche/README.md` (can say "Avalanche danger ?, unknown", ignores the Italian side, no expired-bulletin wording) | terrain | | todo | the backend now speaks this answer (`AvalancheTools`); the page's own `say` should be fixed or dropped |
| iOS pipeline: transcript -> router -> specialist(s) -> tool executor, adapters per request | ios | | todo | the backend pieces exist: `ModelManager`, `TaskRouter`, `SpecialistRunner`, `ToolRegistry` in `ios/SummitCore`; `shared/specialists.json`, `shared/prompts/`, CONTRACT section 1 |
| Terrain: `trace_route` path planner on the height grid + hazard markers | terrain | Wiktor + Claude (cloud) | review | PR #6, branch `claude/project-thread-1ksvzn`; up to 3 lines, hazards from `assess_hazards` are routed around |
| Terrain from the ground: houses in 3D, grass and stones, standing on the line, arrows that show the way | terrain | Wiktor + Claude (cloud) | review | patch handed to the terrain-detail thread for a PR; browser-tested only, not yet on an iPhone; see `context/handoffs/2026-11-28-1930-terrain.md` |
| `routes.geojson` for the 4 enum routes | data | Claude (cloud, for Wiktor) | review | branch `lane/routes`: OpenStreetMap lines from `lane/prep` plus sourced grade, time, gear and dangers; see `data/routes/README.md` |
| Terrain page: grid + texture + overlays + `window.summit.apply(cmd)` | terrain | Wiktor + Claude (cloud) | review | PR #6, branch `claude/project-thread-1ksvzn`: full app UI on the map (all 7 screens) + iPhone simulator, `cd terrain && npm run sim`; see `terrain/README.md`, `terrain/DESIGN.md`. **Shared file changed 28 Nov 15:45 (Wiktor's OK): CONTRACT section 2 gained `applyAll`, `setPosition`, `voice`, `ui.*` and the events `talk`, `sos`, `camera`, `call`, `sms`, `speak`; nothing renamed** 28 Nov evening: horizon ring, photographed ground on the whole map (Poly Haven CC0, `terrain/public/data/ground/`), route lines on the ground, live route search view, see `terrain/README.md`. Buildings not drawn yet. |
| iOS shell: WKWebView via WKURLSchemeHandler, bridge | ios | Wiktor + Claude (cloud) | review | PR #6, `ios/`: builds and launches in the simulator (Xcode 27, 28 Nov 16:31), not yet on a real iPhone; open `ios/Summit.xcodeproj`, see `ios/README.md`. Shared file: CONTRACT section 2 gained "map-only mode" (28 Nov 16:25, Wiktor's OK) |
| iOS front end in SwiftUI over the map (brand kit): top bar, floating buttons, answer sheet, bulletin, routes, layers, listening, camera check | ios | Wiktor + Claude (cloud) | review | 28 Nov 17:35: navigation button with "Where to?" (to, through, keep away, steepest), Go / Change / End, a colour per stored route; the person and locate buttons are gone. Shared file: CONTRACT section 2 gained "Navigation" (Wiktor's OK 17:16). 28 Nov 17:00: look-around (CoreMotion, `Map/Motion.swift`), spoken button presses (`ui_action`), talk button on the emergency and camera screens; builds, look-around not yet tried on a real iPhone. Shared file: CONTRACT section 2 gained "Look around, and a spoken command for every touch" (Wiktor's OK 16:57). PR #6, `ios/Summit/UI/`; speech and models are scripted behind `CommandPipeline` until the pipeline row below is done |
| iOS: push-to-talk -> WhisperKit -> llama.cpp -> tool call -> webview / Phonon | ios | | todo | call `bridge.match(transcript)` first (fixed spoken commands, CONTRACT section 2; `AppState.talkUp` already does); implement `CommandPipeline` in `ios/Summit/Voice/Pipeline.swift` and set `AppState.pipeline`; the talk button, map bridge and speaking are already wired to it |
| iOS: emergency report screen (coords, LV95, SMS draft to 112) | ios | Wiktor + Claude (cloud) | review | PR #6, `ios/Summit/UI/EmergencyView.swift` (144, 1414, 112, read aloud, text draft); compiles, screen not exercised yet |
| Controller: learn `via` and `avoid` on `trace_route` ("find a route to X through Y", "keep away from Z"): add seed rows in the four languages, add both fields to `shared/tools.json` and rule 4 of `shared/prompts/controller.txt`, retrain, refresh `ios/SummitCore` prompt fixtures | model | | todo | Wiktor's decision 28 Nov 17:16 (DECISIONS). The page and the app already accept both fields (CONTRACT section 2, "Navigation"). Merge the schema change only together with the retrained Controller |
| Topographic map for `set_layer` topo (`topo.jpg`) | data | Claude (Wiktor's Mac) | review | branch `lane/topo` |
| Refresh SLF bulletin Saturday morning and before the demo | data | | todo | `python3 data/fetch_slf.py` |
| Content packs read aloud by lookup tools (hazards, first aid, gear fixes, avalanche levels, emergency signals), proposed tools `get_hazard_advice` / `get_first_aid` / `get_gear_fix`, SLF warning regions | data | Wiktor + Claude (cloud) | packs on main (28 Nov 18:45) | the five packs, `SCHEMA.md`, `check_packs.py` and `router-extension/tools_extension.json` are in `data/content/` on main; dataset B, SLF regions, STT notes and the 25 test photos stay on `lane/content` (PR #2), the three tools on PR #3. New tools must be added to `shared/tools.json` + seed rows BEFORE the first distil upload (`python3 model/build_distil.py`) |
| Pitch: 3D preview pages (desktop done; mobile version in progress; renderer upgraded to 10 m bake + full imagery) | pitch | Nicholas + Claude | doing | `lane/pitch`; everything needed to rebuild it: `pitch/preview/README.md` |
| Decide the uncovered use cases in `context/USE_CASES.md` (route progress, nearby huts, border-case rules) BEFORE the new root Dataset | model | Wiktor | todo | any tool change restarts the teacher check |
| Confirm demo phone model (iPhone 16 Pro, 8 GB?) | ios | Nicholas | todo | phone only is decided (Wiktor, DECISIONS 28 Nov); ARCHITECTURE.md assumes iPhone 15 Pro or newer |
| Pitch: 2-min demo video + model-vs-base slide | pitch | | todo | numbers from `model/results.jsonl` only |

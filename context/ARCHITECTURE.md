# Architecture: a task router and small specialist models, all on the iPhone

**As built (29 Nov):** five trained models (the router is one of them); photos go straight to the photo check (nine yes/no questions) and the
trained interpreter, not through the router. The text below is the plan of 28 Nov.

![How SUMMIT works, as built](../docs/architecture/architecture.png)

> **Update 28 Nov, 16:00 (Nicholas):** the team's overview diagram is `context/img/system-overview.png`. It adds a
> trained **Vision SLM for crevasse recognition** (the describer + interpreter below is the stand-in until it is
> trained), and two online-only extras: **Tavily** (pre-trip research, cached for offline) and **Vonage** (share
> incident reports with trusted contacts when signal returns). ASR is WhisperKit; Kroko is dropped.

Decided 28 Nov, 13:30 (Wiktor). Replaces the "one model, one tool call" plan. `context/MODEL-TRAINING.md` still
holds the how-to (settings, languages, two-command sentences, real recordings); its 13 tools and seed rows are
reused here, split across the specialists. Phone only: no laptop in the demo. The front end is SwiftUI.

## The flow

```
 🎤 voice ──► ASR (WhisperKit, on device) ──┐            📷 camera ──► photo
                                            ▼                            │
                        ┌──────────────────────────────┐                 │
                        │ TASK ROUTER  (trained)       │  photo taken? ──┘ (app code: always "vision")
                        │ transcript -> label(s)       │
                        └──┬────────┬────────┬──────┬──┴──────┐
                    controller  emergency  knowledge  vision    none
                           ▼        ▼        ▼          ▼          ▼
                  CONTROLLER  EMERGENCY  KNOWLEDGE   VISION      fixed sentence:
                  (trained)   (trained)  (trained)   describer   "I can help with the map, the
                  map tools   rescue     lookups     + interpreter  avalanche bulletin, terrain
                              report                 (trained)      and emergencies."
                           ▼        ▼        ▼          ▼
                  LOCAL TOOLS AND DATA (app code, offline): GPS + compass, SLF bulletin, 3D map,
                  route planner, knowledge packs (data/content/), hazard cards
                           ▼
                  RESPONSE: Gradium Phonon speaks · the map and screens update
```

Two-part sentences: the router answers two labels in the order said ("controller knowledge"); the app runs both
specialists in that order, and each does only its own part. An emergency is always alone.

## The models

| Model | Input | Output | Base | Trained? |
|---|---|---|---|---|
| Task router | transcript | one label, or two: `controller`, `emergency`, `knowledge`, `vision`, `none` | Qwen3.5-2B | yes (label task) |
| Controller | transcript | 1–2 calls: `fly_to`, `set_layer`, `set_view`, `show_route`, `trace_route` | Qwen3.5-2B | yes |
| Emergency | transcript | exactly 1 call: `create_emergency_report` | Qwen3.5-2B | yes |
| Knowledge | transcript | 1–2 calls: `get_avalanche_forecast`, `get_terrain_info`, `get_hazard_advice`, `get_first_aid`, `get_gear_fix`, `get_my_position`, `get_alpine_info` | Qwen3.5-2B | yes |
| Vision describer | photo | three lines: ground, shapes, people (`shared/prompts/vision_describer.txt`) | Qwen3.5-0.8B (sees images); the 2B base is next to test | no, used as is. Measured on the 25 test photos: names the right hazard shape in 9/25 (`model/specialists/LOG.md`), so it is the weak link |
| Vision interpreter | transcript + description + context | 1 call: `assess_hazards` | Qwen3.5-2B | yes (text only) |
| ASR | audio | transcript | WhisperKit `openai_whisper-base` (tested offline) | no |
| Voice out | text | speech | Gradium Phonon (on device) | no |

Every trained model answers with an enum label or enum tool arguments, never free advice: the app reads stored,
checked text (`data/content/`) aloud. Nothing the app says contains "safe", "safely" or "safety".

## On the phone

- **One base model in memory.** All trained models share one Qwen3.5-2B Q4_K_M (about 1.3 GB). Each trained
  model is a small LoRA adapter on it (tens of MB), switched per request in llama.cpp. If adapters don't load for
  Qwen3.5 in llama.cpp, the fallback is one merged GGUF per model, loaded when needed (slower to switch, bigger
  app). The model lane tests this with the first trained adapter and reports in a handoff.
- **Works before training.** A model that isn't trained yet runs as the plain base model with its trained system
  prompt (`shared/prompts/<model>.txt`). The app works end to end from the start, and each adapter drops in when
  it is ready.
- The vision describer (0.8B + its image projector) is loaded only when the camera opens.
- Peak memory about 3 GB (base 1.3, describer about 1, WhisperKit, Phonon). iPhone 15 Pro or newer.
- Always send the model's exact system prompt from `shared/prompts/`; the tool list per model is in
  `shared/specialists.json`.

## The two new tools

- `trace_route(to, from?, avoid_marked_hazards?, max_slope_deg?)` (Controller): a new walking route. The **app**
  computes the path over the terrain grid (`heightmap_u16.bin`): slopes at or below `max_slope_deg` when given,
  around the hazard markers when `avoid_marked_hazards` is true. The model only picks the goal and the limits; it
  never writes coordinates. The four known routes stay `show_route`; moving the camera stays `fly_to`.
- `assess_hazards(hazard, level, action, reroute_to?)` (Vision interpreter): the main possible hazard in the
  description (ids of `data/content/hazards/hazards.json`, or `none`), `level` none_seen / caution / avoid,
  `action` continue_with_care / go_around / turn_back / wait. The app then reads the hazard card, marks the hazard
  on the map about 100–200 m ahead along the compass heading (a photo can't give a position), and on go_around or
  turn_back calls `trace_route(to: reroute_to, avoid_marked_hazards: true)` itself. `none_seen` is never an
  all-clear: the app says "No hazard recognised in this photo. The camera can miss things; check it yourself."
- Interpreter input (built by the app): `said: <transcript>` / `photo: <describer text>` / `near: <nearest
  place>; goal: <place or none>; came from: <place or none>` / `avalanche danger today: <level>`.

## Training plan and credits

Each model is independent: its own Dataset, test set, teacher check, score against its base model, and adapter.
Adding credits means running the next model, or topping up the weakest one. Nothing restarts.

| Model | Account | Price, all jobs (dry runs, 28 Nov) | Status |
|---|---|---|---|
| Task router | Wiktor (stage 1, $45) | about $2.40 | teacher check running |
| Emergency | Wiktor (stage 1) | about $9.60 | teacher check running |
| Controller | Wiktor (stage 1) | about $28 | teacher check running |
| Knowledge | a second account ($200) | about $76 | waiting for a login |
| Vision interpreter | a third account ($200) | priced when its test set exists | needs describer outputs on the test photos |
| Top-ups and 0.8B versions | whatever is left of the $600 | 300–700 rows each, priced before | after the first scores |

Each distil account runs one job at a time, so three accounts train three models at once. The model lane drives
all of them from one laptop: each login lives in its own profile (`XDG_CONFIG_HOME=~/.config/distil-profiles/<name>
distil auth`; the owner approves the sign-in code on their phone). Build, prices and runs:
`model/specialists/` on `lane/model` (`build.py`, `price.sh`, `queue_teacher.sh`).

## Who builds what

| Lane | Builds |
|---|---|
| model | the router and specialists, their prompts (`shared/prompts/`), adapters, scores against the base model |
| ios | SwiftUI, WhisperKit, the pipeline (router -> specialist -> tool executor), llama.cpp with adapters, camera + describer, Phonon |
| terrain | the map page, `trace_route` path planner on the height grid, hazard markers |
| data / content | knowledge packs and hazard cards (`data/content/`), SLF bulletin |
| pitch | the flow diagram, the per-model scores (measured only) |

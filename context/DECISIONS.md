# Decisions

Append-only. One line each, newest at the bottom. Agents: follow these, don't reopen them; if you think one is
wrong, ask a human.

| When | Who | Decision | Why |
|---|---|---|---|
| setup | team | Every agent works in its own git worktree on a `lane/<name>` branch; `main` always runs | Parallel agents without stepping on each other |
| setup | team | Shared context lives in `context/` and is committed, so every agent and clone sees it | One source of truth |
| 2026-11-27 | Nicholas + Claude | Target the distil labs "Going Offline" track; the fine-tuned model + its eval vs base is the must-ship core | Track prize requires it; everything else is the stage it performs on |
| 2026-11-27 | Nicholas + Claude | The model does ONE job: spoken command -> one tool call from `shared/tools.json` | A focused task is what distil labs asks for and is easy to evaluate on held-out examples |
| 2026-11-27 | Nicholas + Claude | 3D terrain is a Three.js page in `terrain/`, bundled into the iOS app's WKWebView; it also runs in a desktop browser | Terrain lane can build and test without Xcode; laptop Plan B demo for free |
| 2026-11-27 | Nicholas + Claude | One demo region only: Zermatt / Matterhorn, preprocessed to a heightmap + texture before the event | 3D tiles streaming is out of scope; offline means bundled data |
| 2026-11-27 | Nicholas + Claude | Never say "safe"; avalanche info is always the official SLF bulletin with its issue time | Honesty + liability; judges will ask |
| 2026-11-27 | Claude (prep) | Places, routes and injuries are enums in `shared/tools.json`; emergency fields are `casualties`, `group_size`, `injury`, `conscious`, `breathing` | distil's `tool_call_equivalence` is exact; free text would fail correct answers |
| 2026-11-27 | Claude (prep) | Student plan: Qwen3.5-2B (accuracy, base 0.78) and Qwen3.5-0.8B (phone speed, base 0.50) trained in parallel on the same Dataset | distil recommends Qwen3.5 2B-4B for tool calls; 4B is too heavy to merge on an 8 GB Mac |
| 2026-11-27 | Claude (prep) | Speech recognition: WhisperKit `openai_whisper-base` (Core ML), tested offline. whisper.cpp not set up | WhisperKit worked end to end on the Mac; Core ML runs on the Neural Engine |
| 2026-11-27 | Claude (prep) | The test set (`model/seed/test.jsonl`, 50 rows) is hand-written and frozen; never train on it | It is the "beats the base model" proof |
| 2026-11-27 | Claude (prep) | Web view loads `heightmap_u16.bin`, not the 16-bit PNG | Browsers decode PNG to 8 bit (~12 m terraces) |
| 2026-11-28 | Wiktor + Claude (model) | The first distil upload uses `main`'s 8 tools and `model/distil/` (100 train / 50 test); `lane/content`'s lookup tools (`get_hazard_advice`, `get_first_aid`, `get_gear_fix`) stay out of the model for now | Training starts now on a measured baseline and the frozen test set; adding tools after the teacher check means a restart |
| 2026-11-28 | Wiktor + Claude (Mac) | Upgrades 3 and 4 built on `lane/model-lang` (on top of `lane/model-upgrade`): German, French and Italian seed rows (group `lang`), multilingual rule 1, `language` mutator, and the real-recordings test (`model/real_speech/`, group `recorded`). Italian added at Wiktor's request | Switzerland is multilingual; real recordings prove the model on mountain speech |
| 2026-11-28 | Wiktor + Claude (model) | Architecture: a task router plus specialist models (controller, emergency, knowledge, vision), all LoRA adapters on one Qwen3.5-2B base on the iPhone; vision = Qwen3.5-0.8B describer used as is + a trained text interpreter (`assess_hazards`). Supersedes "the model does ONE job" and the single 13-tool model; its tools, seed rows, languages and recordings test are reused, split by specialist. See `context/ARCHITECTURE.md` | Small task-specific models score higher on their own job, each gets its own score against its base model, and new specialists can be added as credits allow |
| 2026-11-28 | Wiktor | Phone only: the demo runs on the iPhone, no laptop. Front end in SwiftUI | Wiktor's call |
| 2026-11-28 | Wiktor + Claude (model) | `trace_route` paths are computed by the app on the height grid; models only pick the goal and limits (`max_slope_deg`, `avoid_marked_hazards`). A hazard from a photo is placed ahead of the user along the compass heading | A small model can't draw a path over terrain; a photo has no position |
| 2026-11-28 | Wiktor | Credits: about $600 across the team's distil accounts. Stage 1 on Wiktor's $45 (router, emergency, controller); knowledge and vision on other accounts, in parallel | One job at a time per account; several accounts train at once without losing time |
| 2026-11-28 | Nicholas + Claude (pitch) | The pitch preview (`pitch/preview/`) is presented as a scripted sequence on real data; relief ×1.3 is labelled; its results slide reads only `base-*` / `tuned-*` rows of `model/results.jsonl` | Judges may ask what is live; the honest line is ready, and no number is typed by hand |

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
| 2026-11-28 | Wiktor + Claude (model) | Replaces the line above: the first distil upload uses 11 tools (the 8 plus `get_hazard_advice`, `get_first_aid`, `get_gear_fix`) and allows up to two tool calls per sentence. `model/build_distil.py` builds `model/distil/` from `model/seed/{,lookup_,multi_}<split>.jsonl`; `model/seed/test.jsonl` (the team's 50) stays frozen and is reported on its own | A harder task shows a bigger tuned-vs-base gap, and the lookup and two-command answers make the demo richer; nothing was uploaded yet, so no restart |
| 2026-11-28 | Wiktor + Claude (model) | Two more tools before the restart: `get_my_position` (location, coordinates, heading) and `get_alpine_info` (general avalanche and emergency knowledge), 13 in total. No `topic` on `get_avalanche_forecast`: the frozen test answers bulletin-detail questions without one, so the app's spoken bulletin answer always covers level, aspects, elevations, problems and issue time | Covers about 50 of the 56 use cases in Wiktor's list; route progress needs live GPS navigation in the app and is left out |

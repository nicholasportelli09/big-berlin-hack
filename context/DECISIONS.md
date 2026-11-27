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

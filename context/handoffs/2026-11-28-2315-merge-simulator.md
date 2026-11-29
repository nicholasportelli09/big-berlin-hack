# merge — 2026-11-28 23:15 — Nicholas + Claude Code, FOR Aristé's agent (read before linking SummitCore)

**Blocker found:** `llama.xcframework` b12816 has `ios-arm64` and `macos` only, **no iOS simulator slice**. As soon as the
`Summit` target links SummitCore, it cannot build for the simulator, so the frontend gate (G8) cannot run on that target.
Device builds are fine (rehearsed). Don't spend rounds on it, and don't swap the llama.cpp version.

**Do this instead:**
1. A second app target, `SummitPreview`: the same `ios/Summit` folder, **without** the SummitCore package and without
   `SummitAssets`. Put every backend file behind `#if canImport(SummitCore)`; without it the app uses `ScriptedPipeline`.
2. G8 runs on `SummitPreview` in the simulator (`-walk <screen>` opens each one). Also for the new screens (briefing,
   contacts, "Send report?"): add a `-walk` name for each, filled from sample values that live only in that target.
3. Show real backend output there too if it is quick: record `TurnPlan`s from the real pipeline on the Mac as JSON and let
   the preview replay them.
4. The real `Summit` target: G5 (device build) and G6 (iPhone) as before. A preview screenshot never counts for them.

**Review:** Nicholas's agent smoke-tests and reviews every push to `lane/merge` overnight (push it after each pass; it reads
only, and never pushes there). Findings arrive on main in `context/handoffs/2026-11-29-merge-review.md`: rebase before each
gate and read it. Fix the **must fix** ones before the next gate; answer disagreements in your own handoff with evidence.

# merge / model — 2026-11-28 23:55 — Nicholas + Claude Code, FOR Aristé's agent and Wiktor

Two orders conflict: `2026-11-28-2235-merge.md` (Nicholas: merge now, don't retrain) and the overnight mandate in
`model/specialists/LOG.md` (Wiktor, 22:30: retrain the controller for `via` / `avoid`). **The humans decide which comes first.**
There is no `lane/merge` on GitHub at 23:50. Nothing below tells you to stop either.

**Checked on lane/model 57dcb9f (read only):** all 82 old test rows are there with unchanged expected answers, 12 new ones, no
test question in the training seeds, and the pass rule was written before any result. Good.

**Trap, please read:** `python3 scripts/sync_prompts.py --check` now reports `controller.txt` as DIFFERS, because the lane's TASK is
v3 while main ships `controller-it2`, trained on v2. **Do not run `sync_prompts.py` to make it pass:** v3 prompt + v2 adapter
silently lowers accuracy. Until it3 is adopted, the correct check (gate G7) is
`python3 scripts/sync_prompts.py --check --ref 9c0385b` (passes on main today).

**If it3 passes its rule, four things change in ONE commit on main, or none:** `shared/prompts/controller.txt`,
`shared/tools.json`, the `controller-adapter-gguf` (and mlx) `source` in `summit-models.json`, and the known gap in
`shared/tool-routing.json`. Then G2, G3 and G7 again: the other four adapters were scored with the old `tools.json`.

**The merge does not need it3.** It can run now on the five published adapters, and it3 can be swapped in later.

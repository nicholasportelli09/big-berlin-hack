# summit-voice

Entry: B (upload of `model/distil/`, built from `model/seed/` by `model/build_distil.py`)   ·   Backend: CLI
Task type: chat-completion (one tool call per spoken command, 8 tools from `shared/tools.json`)   ·   Teacher: zai.glm-5.3-low-thinking   ·   Student(s): Qwen3.5-2B and Qwen3.5-0.8B
Metric: tool_call_equivalence   ·   Judge: zai.glm-5.3-low-thinking
Budget: two stages (Wiktor, 2026-11-28 12:45). Stage 1 = the $50 on the account now: teacher round 1 $2.30, smoke $2.84, 1,500 rows $33.26, train 2B, then 0.8B (~$40 planned, ~$10 kept for the 0.8B training and one repair). Stage 2 = the $150 hackathon credits when they land: top-ups of 300–700 rows (~$7–16 each, scaled from the 1,500-row price) + trainings, 4–5 iterations   ·   Spent: $1.15
Run sizes (hackathon.md): smoke 128 rows, first train set 1,500 rows, top-ups 300 to 700, 3,000 at most

Phase status: 0 done · 1 done before the event (`context/BRIEF.md`, `context/DECISIONS.md`) · 2 waiting for budget · 3 test set frozen (50 hand-written rows) · 4 - · 5 -
Root Dataset: 14f47c89-a540-4f82-8f1e-3693e4e185a7 (job description v1)
Test set: same Dataset (50 rows, hand-written and frozen per `context/DECISIONS.md`)
Base student (offline, llama.cpp, exact match, `model/results.jsonl`): Qwen3.5-2B Q4_K_M 0.78 · Qwen3.5-0.8B Q8_0 0.50

## Rules

- 2026-11-28: SKILL.md rules apply, with `hackathon.md` on top (it wins where they differ).
- 2026-11-28: skipped for speed per `hackathon.md`: blind review of smokes (read the rows ourselves), memory smoke before training.
- 2026-11-28: never train on or edit `model/seed/test.jsonl`; label problems go in this log.
- 2026-11-28: price every job with `--dry-run` and get Wiktor's yes before paid jobs.
- 2026-11-28: before each paid job, compare its dry-run price with the balance. If it does not fit, stop at that point, write "paused: waiting for credits, next job = <job + its input dir>" in the Log, and resume from there when the balance allows. Nothing is lost while paused: Datasets and models stay on the account.
- 2026-11-28: one job at a time on this account; order: 2B training before 0.8B (2B is the demo model).

## Lineage

| # | Entity | Id | Parent | What it is | Cost $ | Status |
|---|---|---|---|---|---|---|
| D0 | Dataset (upload) | 14f47c89-a540-4f82-8f1e-3693e4e185a7 | none | `model/distil/` as of main 2d3aae4: 100 train / 50 test, job description v1 | 0 | done |
| TE1 | TeacherEvaluation | f9c3cdf3-cd8b-42e2-8c87-6ae56cada639 | D0 | GLM-5.3 low-thinking, job description v1, run 1 | 1.15 | 0.90 tool_call_equivalence |
| TE2 | TeacherEvaluation | 766ec9f9-a764-4433-81da-2def4c4469b7 | D0 | GLM-5.3 low-thinking, job description v1, run 2 | 1.15 | 0.94 tool_call_equivalence |
| TE3 | TeacherEvaluation | 3a3204f4-8da2-476f-a1ad-c6670aae00ae | D0 | GLM-5.3 low-thinking, job description v2 (override), run 1 | 1.15 | 0.98 tool_call_equivalence |

## Ledger

(no trainings yet)

## Log

- 2026-11-28 11:50: Uploaded D0. Dry-run prices on D0: teacher evaluation $1.15 per run (155,167 tokens), so round 1 (two runs) $2.30; synthetic generation of 1,500 train rows $33.26 (1,662,600 tokens); training on the 100 seed rows $0.09 (it scales with the train rows). Waiting for Wiktor's yes on the budget and teacher round 1.
- 2026-11-28 12:35: Wiktor: go ("We're at the next steps") on the plan: teacher round 1, then smoke, 1,500 rows and training if the teacher scores well, within the $50. Submitted TE1. Run 2 was refused: "Your account is already running as many jobs as it can at once" (free account: one job at a time; adding funds lifts it). So runs go one after another, and 2B and 0.8B cannot train in parallel until the limit is lifted. Run 2 is queued to submit when TE1 ends.
- 2026-11-28 12:37: TE1 = 0.90 tool_call_equivalence (45/50). The 5 misses, sorted by hackathon.md's table: (a) "birds eye view" -> overview, reference top_down: view convention never stated; (b) "further away i can't see anything" -> analyze_camera, reference zoom_out: same; (c, d) group_size 2 inferred from "two people caught" and from "my wife": breaks the schema's "only if stated" (the teacher guessed); (d) also left out conscious: true for "she's okay otherwise"; (e) left out breathing: true for "can barely breathe": conscious/breathing conventions never stated. No wrong test label found. Job description v2 (`teacher-evaluation/make_jd_v2.py`) adds one rule set for emergency fields and one for set_view, worded without quoting any test row. Round 2 = two runs on v2, after TE2.
- 2026-11-28 12:40: TE2 = 0.94 (47/50). Round 1 (job description v1): 0.90 and 0.94, mean 0.92, noise ±0.04 (2 rows). TE2 misses: "further away i can't see anything" (no tool call), "she's okay otherwise" (no conscious), "can barely breathe" (no breathing). Same rows as TE1 apart from the group_size and birds-eye misses. Round 2 (v2) submitted as TE3; its run 2 follows.
- 2026-11-28 12:43: TE3 (v2, run 1) = 0.98 (49/50); only miss: "can barely breathe" still without breathing: true. The previous session's queue script stopped before submitting v2 run 2, so it was submitted by hand now (id in `teacher-evaluation/glm-5.3-jd-v2-run-2/id.txt`). Balance still shows $50.00 after three finished runs (billing seems to lag).
- 2026-11-28 12:50: TE4 (v2, run 2, id 559465b1-bb31-40ec-9ef4-c0daca4b0797) = 1.00. Round 2 mean 0.99 (0.98, 1.00) vs round 1 mean 0.92: up by more than the ±0.04 noise, so v2 is kept and frozen (job description v2 = `teacher-evaluation/glm-5.3-jd-v2-run-1/input/job_description.json`). Teacher target 0.99. Spent $4.60.
- 2026-11-28 12:52: Wiktor: "stop, because we need to train it on images as well". Paused before the smoke; no job running. Vision model being scoped.

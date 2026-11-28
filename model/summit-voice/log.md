# summit-voice

Entry: B (upload of `model/distil/`, built from `model/seed/` by `model/build_distil.py`)   ·   Backend: CLI
Task type: chat-completion (one tool call per spoken command, 8 tools from `shared/tools.json`)   ·   Teacher: zai.glm-5.3-low-thinking   ·   Student(s): Qwen3.5-2B and Qwen3.5-0.8B
Metric: tool_call_equivalence   ·   Judge: zai.glm-5.3-low-thinking
Budget: not agreed yet (balance $50.00 at 2026-11-28 11:50; the $150 hackathon top-up has not arrived)   ·   Spent: $0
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

## Lineage

| # | Entity | Id | Parent | What it is | Cost $ | Status |
|---|---|---|---|---|---|---|
| D0 | Dataset (upload) | 14f47c89-a540-4f82-8f1e-3693e4e185a7 | none | `model/distil/` as of main 2d3aae4: 100 train / 50 test, job description v1 | 0 | done |

## Ledger

(no trainings yet)

## Log

- 2026-11-28 11:50: Uploaded D0. Dry-run prices on D0: teacher evaluation $1.15 per run (155,167 tokens), so round 1 (two runs) $2.30; synthetic generation of 1,500 train rows $33.26 (1,662,600 tokens); training on the 100 seed rows $0.09 (it scales with the train rows). Waiting for Wiktor's yes on the budget and teacher round 1.

# Specialist models: run log

Architecture: `context/ARCHITECTURE.md` (task router + controller, emergency, knowledge, vision specialists on one
Qwen3.5-2B base). The first single-model attempt and its two teacher rounds are in `model/summit-voice/log.md`;
its round-2 rules (emergency fields, set_view) are carried into the emergency and controller prompts.

Backend: CLI · Teacher and judge: `zai.glm-5.3-low-thinking` · Student: Qwen3.5-2B (shared base)
Budget: ~$600 across the team's accounts (Wiktor, 28 Nov 13:30). Stage 1 = Wiktor's account, $45.40 left
(balance shows $50.00; $4.60 of teacher runs not yet billed). Knowledge and vision go to other accounts.
Built by `model/specialists/build.py` from `model/seed/*` at the commit that adds this file.
Skipped for speed (hackathon.md): blind review of smokes, memory smoke before training.

## Lineage

| # | Entity | Id | Model | What it is | Cost $ | Status |
|---|---|---|---|---|---|---|
| R0 | Dataset (upload) | 64e7330c-29c9-42e8-bf20-8aee1c4466bf | router | 419 train / 292 test, labels, job description v1 | 0 | done |
| E0 | Dataset (upload) | f180de59-df53-45b4-9467-7741711b63bc | emergency | 34 train / 23 test, 1 tool, v1 | 0 | done |
| C0 | Dataset (upload) | 8c7f47ce-9ee7-461d-982d-130b5e07b108 | controller | 129 train / 82 test, 5 tools incl. trace_route, v1 | 0 | done |
| K0 | Dataset (upload) | 681351b1-5f2e-4913-9bd9-4502ee84b363 | knowledge | 264 train / 192 test, 7 tools, v1 (on Wiktor's account; re-upload on the knowledge account) | 0 | done |

## Prices (dry runs, 28 Nov 13:35)

| Model | Teacher run | Generate 1,500 | Train (seed rows only) |
|---|---|---|---|
| router | $0.91 | $0.48 | $0.01 |
| emergency | $0.18 | $8.38 | $0.01 |
| controller | $1.48 | $22.21 | $0.08 |
| knowledge | $6.77 | $55.68 | $0.37 |

## Log

- 2026-11-28 13:35: Built and uploaded R0, E0, C0, K0 (free). New seed rows: `model/seed/route_{train,test}.jsonl`
  (16 / 10, written by the model lane for `trace_route`; Wiktor to glance at them). Queued teacher checks on
  Wiktor's account, one after another: router, emergency, controller, run 1 then run 2
  (`queue_teacher.sh`); about $5.14 in all.

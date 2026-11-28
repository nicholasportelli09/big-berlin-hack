# SUMMIT models: results (28 Nov)

**Headline: our fine-tuned small models vs the same models untrained, on the phone's runtime.**
Through the whole voice path (router, then the specialist), exact answers rise from **0.449 to 0.904**; on the
team's 50 hand-written commands from **36/50 to 49/50**.

## Lift per model (llama.cpp, the iPhone app's runtime)

| Model | What it does | Untrained base | **Fine-tuned** | Teacher (GLM-5.3) | Test rows | Median latency (Mac) |
|---|---|---|---|---|---|---|
| Router | picks the specialist(s) for a transcript | 0.654 | **0.976** | 0.99 | 292 | 0.05 s |
| Controller | map actions: fly, layers, views, routes, new walking route | 0.683 | **0.976** | 0.96 | 82 | 0.32 s |
| Emergency | structured rescue report, only stated facts | 0.348 | **0.826** | 0.83 | 23 | 0.62 s |
| Knowledge | picks the stored answer: bulletin, terrain, hazards, first aid, gear, position, alpine terms | 0.589 | **0.906** | 0.97 | 192 | 0.69 s |
| Vision interpreter | photo description -> hazard, level, action, reroute | 0.282 | **0.867** | 0.86 | 241 | 1.09 s |
| **End to end** | transcript -> router -> specialist(s) -> app actions | **0.449** | **0.904** | | 292 | 1.03 s |

End to end by group (untrained -> fine-tuned):

| Group | Untrained | Fine-tuned |
|---|---|---|
| Team's 50 hand-written commands | 36/50 | **49/50** |
| Two commands in one sentence | 5/16 | **15/16** |
| German, French, Italian | 18/33 | **32/33** |
| Position and alpine knowledge | 12/20 | **19/20** |
| New walking routes (trace_route) | 5/10 | **10/10** |
| Lookups (hazards, first aid, gear) | 55/163 | **139/163** |

Vision interpreter by group (untrained -> fine-tuned): real hazard photos through the 0.8B describer **6/50 -> 21/50** (capped by the describer); generated photo descriptions **62/191 -> 188/191**.

## The same models on MLX (the app's other runtime)

mlx-community/Qwen3.5-2B-4bit (1.6 GB) with the same five distil adapters loaded as-is, the way SummitCore's
`PEFTRemap.swift` does (`eval_mlx.py`; same test sets, prompts and scoring, temperature 0, measured on the Mac).

| Model | Untrained (MLX 4-bit) | **Fine-tuned (MLX)** | llama.cpp fine-tuned, for comparison |
|---|---|---|---|
| Router | 0.435 | **0.976** | 0.976 |
| Controller | 0.549 | **0.939** | 0.976 |
| Emergency | 0.174 | **0.783** | 0.826 |
| Knowledge | 0.531 | **0.870** | 0.906 |
| Vision interpreter | 0.212 | **0.880** | 0.867 |
| **End to end** | **0.236** | **0.870** | 0.904 |

On MLX the team's 50 go from 20/50 to 47/50. The untrained MLX 4-bit base is weaker than llama.cpp's Q4_K_M, so the
lift is larger on MLX; the fine-tuned scores are within a few rows of llama.cpp's (MLX's plain 4-bit keeps no
weights at higher precision, Q4_K_M does). The 0.8B describer on MLX (4-bit, mlx-vlm) names the right hazard shape
in 7/25 photos (llama.cpp 8-bit: 9/25).

## How it was measured

- **Same runtime as the phone:** llama.cpp b12359; one Qwen3.5-2B base quantized to Q4_K_M (1.28 GB); each
  specialist is a LoRA adapter (F16 GGUF, 87 MB) applied per request on that same base. "Untrained base" is the
  same Q4_K_M model with the same prompt and no adapter. Temperature 0, thinking off, each model's exact trained
  system prompt and tool list (`shared/prompts/`, `shared/specialists.json`). Measured on a MacBook Pro (M5 Pro).
- **Held-out test sets, never trained on:** `model/specialists/<model>/upload/test.jsonl` (vision:
  `test_full.jsonl`). The team's 50 hand-written commands (`model/seed/test.jsonl`) are frozen. Other groups:
  reviewed lookup rows from the content lane, two-command sentences, German/French/Italian, position and alpine
  questions, new route requests. Vision: the 25 labelled Wikimedia hazard photos run through the describer (two
  contexts each) plus 191 generated descriptions.
- **Scoring:** exact match, like distil's `tool_call_equivalence`: every tool call and argument must be exactly
  right and in order (the router: the exact label). No partial credit.
- **Training:** distil labs; the teacher (GLM-5.3) wrote 1,500-3,300 training rows per model from 30-400 seed
  examples; malformed rows filtered out; LoRA rank 64, 3 epochs. The teacher's score is distil's evaluation
  (mean of two runs).
- **Source data:** every run in `model/specialists/results.jsonl`; every job, price and decision in
  `model/specialists/LOG.md`. Scripts: `build.py`, `eval_llama.py`, `filter_rows.py`.

## Fallback: 0.8B models (distil's evaluation)

| Model | Untrained 0.8B | Fine-tuned 0.8B |
|---|---|---|
| Router | 0.216 | **0.942** |
| Controller | 0.390 | **0.927** |
| Knowledge | 0.229 | **0.813** |
| Emergency | 0.087 | **0.739** |

## On the iPhone 16 Pro

First on-device run (17:12, ios-engine worker): the whole 2B stack loads (base + adapters + image part), peak
1.2 GB with about 2.2 GB headroom, 12 tokens/s decode, all test sentences valid. Latency per request was 5-25 s
because the long system prompt was re-read each time; a per-role prompt cache is being added. Final on-device
numbers come from the ios-engine worker.

## Read with care

- The emergency test set is small (23 rows): one row is 4 points.
- The vision real-photo group is capped by the off-the-shelf 0.8B describer (it names the right hazard shape in
  about 9 of 25 photos); the interpreter itself scores 0.98 on clear descriptions.
- distil's server-side evaluation and llama.cpp differ by about ±0.02-0.04 per model; the shipped adapters were
  chosen on llama.cpp (knowledge iteration 1: 0.906 here vs 0.880 for the larger iteration).
- The models never say "safe": the vision interpreter reports possible hazards only, and the app reads stored,
  checked text for every answer.

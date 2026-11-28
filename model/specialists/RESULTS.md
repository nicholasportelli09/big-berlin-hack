# SUMMIT models: results (28 Nov)

**Headline: our fine-tuned small models vs the same models untrained, on the runtime the demo uses (MLX on the
iPhone, Qwen3.5-2B at 6-bit).** Through the whole voice path (router, then the specialist), exact answers rise from
**0.432 to 0.911**; on the team's 50 hand-written commands from **35/50 to 49/50**.

## Lift per model on MLX 6-bit (the demo's runtime)

One shared base, mlx-community/Qwen3.5-2B-6bit (language weights 1,459 MB; a text-only copy without the unused
vision tower is at `~/summit-assets/models/mlx/Qwen3.5-2B-6bit-text`), and one LoRA adapter per specialist, loaded
as SummitCore's `PEFTRemap.swift` does and switched per request.

| Model | What it does | Untrained base | **Fine-tuned** | Teacher (GLM-5.3) | Test rows | Median latency (Mac) |
|---|---|---|---|---|---|---|
| Router | picks the specialist(s) for a transcript | 0.630 | **0.976** | 0.99 | 292 | 0.67 s |
| Controller | map actions: fly, layers, views, routes, new walking route | 0.707 | **0.976** | 0.96 | 82 | 0.29 s |
| Emergency | structured rescue report, only stated facts | 0.261 | **0.826** | 0.83 | 23 | 0.50 s |
| Knowledge | picks the stored answer: bulletin, terrain, hazards, first aid, gear, position, alpine terms | 0.625 | **0.917** | 0.97 | 192 | 0.32 s |
| Vision interpreter | photo description -> hazard, level, action, reroute | 0.191 | **0.867** | 0.86 | 241 | 0.85 s |
| **End to end** | transcript -> router -> specialist(s) -> app actions | **0.432** | **0.911** | | 292 | 0.42 s |

End to end by group (untrained -> fine-tuned, MLX 6-bit):

| Group | Untrained | Fine-tuned |
|---|---|---|
| Team's 50 hand-written commands | 35/50 | **49/50** |
| Two commands in one sentence | 6/16 | **15/16** |
| German, French, Italian | 19/33 | **33/33** |
| Position and alpine knowledge | 12/20 | **19/20** |
| New walking routes (trace_route) | 2/10 | **10/10** |
| Lookups (hazards, first aid, gear) | 52/163 | **140/163** |

Vision interpreter by group (untrained -> fine-tuned): real hazard photos through the 0.8B describer **0/50 ->
21/50** (capped by the describer); generated photo descriptions **46/191 -> 188/191**. Latencies are on a MacBook
(system prompt cached per model); on the iPhone 16 Pro the ios-engine worker measures them.

## The same adapters on other runtimes (comparison)

| Model | MLX 6-bit (demo) | MLX 4-bit | llama.cpp Q4_K_M |
|---|---|---|---|
| Router | 0.630 -> **0.976** | 0.435 -> 0.976 | 0.654 -> 0.976 |
| Controller | 0.707 -> **0.976** | 0.549 -> 0.939 | 0.683 -> 0.976 |
| Emergency | 0.261 -> **0.826** | 0.174 -> 0.783 | 0.348 -> 0.826 |
| Knowledge | 0.625 -> **0.917** | 0.531 -> 0.870 | 0.589 -> 0.906 |
| Vision interpreter | 0.191 -> **0.867** | 0.212 -> 0.880 | 0.282 -> 0.867 |
| **End to end** | **0.432 -> 0.911** | 0.236 -> 0.870 | 0.449 -> 0.904 |
| Base weights (language part) | 1,459 MB | 1,010 MB | 1,222 MB (GGUF, memory-mapped) |

The adapters work on all three: fine-tuned scores agree within a few rows. MLX 4-bit loses a little (plain 4-bit;
only 3 of its 35 misses are values outside the tool schema, so it is precision, not the missing grammar that
llama.cpp adds); 6-bit recovers it. The 0.8B describer names the right hazard shape in 9/25 photos on llama.cpp
(8-bit) and 7/25 on MLX (4-bit).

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

## A bigger photo describer? (2026-11-28 22:15)

Qwen3.5-2B used as is as the describer, same prompt (`shared/prompts/vision_describer.txt`), the 25 labelled photos;
camera path = description -> the fine-tuned vision interpreter (llama.cpp Q4_K_M + vision-it1), 50 rows (`vision/camera_path.py`).

| Describer | Names the right shape | Camera path exact | Right action | Real hazard, no warning |
|---|---|---|---|---|
| **0.8B Q8_0, llama.cpp (shipped)** | 9/25 | **21/50** | **48/50** | **2/50** |
| 2B Q4_K_M + its 668 MB projector, llama.cpp | 5/25 | 12/50 | 31/50 | 19/50 |
| 2B 4-bit, MLX | 9/25 | 16/50 | 31/50 | 18/50 |
| 0.8B 4-bit, MLX | 7/25 | 15/50 | 41/50 | 7/50 |

Not worth switching: the 2B says "shapes: none" far more often, so real hazards get no warning. The 0.8B wins partly
by naming an overhanging lip of snow on most photos; false alarms on photos without a hazard are not measured (no
such photos in the test set). Mac: one llama-server with the 2B, its projector and the five adapters used 2,752 MB;
MLX 2B 4-bit describing alone peaked at 2.97 GB.

## Read with care

- The emergency test set is small (23 rows): one row is 4 points.
- The vision real-photo group is capped by the off-the-shelf 0.8B describer (it names the right hazard shape in
  about 9 of 25 photos); the interpreter itself scores 0.98 on clear descriptions.
- distil's server-side evaluation and llama.cpp differ by about ±0.02-0.04 per model; the shipped adapters were
  chosen on llama.cpp (knowledge iteration 1: 0.906 here vs 0.880 for the larger iteration).
- The models never say "safe": the vision interpreter reports possible hazards only, and the app reads stored,
  checked text for every answer.

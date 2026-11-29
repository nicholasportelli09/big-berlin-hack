# SUMMIT models: results (29 Nov)

**Headline: our fine-tuned small models vs the same models untrained, on the runtime the iPhone app ships
(llama.cpp: one Qwen3.5-2B Q4_K_M base + one LoRA adapter per specialist).** Through the whole voice path (router,
then the specialist), exact answers rise from **0.418 to 0.901**; on the team's 50 hand-written commands from
**33/50 to 49/50** (292 test rows, with controller iteration 3, which the merge is taking in; the stack before it, with
controller it2: 0.449 -> 0.904, 36/50 -> 49/50).

## Lift per model on llama.cpp Q4_K_M (the shipped runtime)

One shared base, Qwen3.5-2B Q4_K_M GGUF (1,222 MB of language weights, memory-mapped), and one 87 MB LoRA adapter per
specialist, switched per request. The adapters are in the private Hugging Face repo `riripatate/summit-adapters`.

| Model | What it does | Untrained base | **Fine-tuned** | Teacher (GLM-5.3) | Test rows |
|---|---|---|---|---|---|
| Router | picks the specialist(s) for a transcript | 0.654 | **0.976** | 0.99 | 292 |
| Controller (iteration 3) | map actions: fly, layers, views, known routes, new walking routes, also through or away from a named place | 0.670 | **0.968** | 0.98 | 94 |
| Emergency | structured rescue report, only stated facts | 0.348 | **0.826** | 0.83 | 23 |
| Knowledge | picks the stored answer: bulletin, terrain, hazards, first aid, gear, position, alpine terms | 0.589 | **0.906** | 0.97 | 192 |
| Vision interpreter | photo description -> hazard, level, action, reroute | 0.282 | **0.867** | 0.86 | 241 |
| **End to end** | transcript -> router -> specialist(s) -> app actions | **0.418** | **0.901** | | 292 |

End to end by group (untrained -> fine-tuned, llama.cpp Q4_K_M, the stack with controller iteration 3):

| Group | Untrained | Fine-tuned |
|---|---|---|
| Team's 50 hand-written commands | 33/50 | **49/50** |
| Two commands in one sentence | 5/16 | **16/16** |
| German, French, Italian | 17/33 | **32/33** |
| Position and alpine knowledge | 12/20 | **19/20** |
| New walking routes (trace_route) | 4/10 | **9/10** |
| Lookups (hazards, first aid, gear) | 51/163 | **138/163** |
| New: routes through or away from a named place (not in the 292) | 6/12 | **12/12** |

Vision interpreter by group (untrained -> fine-tuned): real hazard photos through the 0.8B describer **6/50 ->
21/50** (capped by the describer); generated photo descriptions **62/191 -> 188/191**. Median latency on a MacBook
(system prompt cached per model; it varies with the Mac's load): router 0.06 s, controller 0.3-0.9 s, emergency
0.6 s, knowledge 0.7 s, vision 1.1 s, about 1 s end to end. On the iPhone 16 Pro: the merge's G6 run measures it.

## New on 29 Nov: routes through or around a named place (controller iteration 3)

"Route to the Hörnli hut via Schwarzsee but not through the Furggsattel": `trace_route` learned `via` and `avoid`
(job description v3: 26 new seed rows in four languages + 452 generated rows; $14.94 on distil). The pass rule was
fixed before any result: at least 79/82 on the old rows and 11/12 on the new via / avoid rows, on llama.cpp Q4_K_M.

| Controller, 94 test rows (v3 prompt and schema) | Untrained | it2 (shipped until now) | **it3** |
|---|---|---|---|
| Old 82 rows | 57/82 | 79/82 | **79/82** |
| New via / avoid rows (4 languages, incl. 3 that must not use them) | 6/12 | 11/12 | **12/12** |
| All | 0.670 | 0.957 | **0.968** |

End to end with it3: 0.901 on the old 292 rows (untrained 0.418; the it2 stack 0.904) and 0.905 on all 304. It
passed, and ships as one commit (prompt, schema, routing gap, config, prompt fixture: `lane/model-it3-release`
65d6439), applied by the merge agent; it2 stays the rollback (Hugging Face revision cd0ae98).

Said plainly: it2 with only the new prompt and schema already gets 11 of the 12 new rows, so on this small test the
retrain adds robustness (12/12, and via / avoid in its training data) more than score.

## The same adapters on other runtimes (comparison; MLX is not shipped since 28 Nov 22:05)

| Model | llama.cpp Q4_K_M (shipped) | MLX 6-bit | MLX 4-bit |
|---|---|---|---|
| Router | 0.654 -> **0.976** | 0.630 -> 0.976 | 0.435 -> 0.976 |
| Controller | 0.683 -> **0.976** | 0.707 -> 0.976 | 0.549 -> 0.939 |
| Emergency | 0.348 -> **0.826** | 0.261 -> 0.826 | 0.174 -> 0.783 |
| Knowledge | 0.589 -> **0.906** | 0.625 -> 0.917 | 0.531 -> 0.870 |
| Vision interpreter | 0.282 -> **0.867** | 0.191 -> 0.867 | 0.212 -> 0.880 |
| **End to end** | **0.449 -> 0.904** | 0.432 -> 0.911 | 0.236 -> 0.870 |
| Base weights (language part) | 1,222 MB (GGUF, memory-mapped) | 1,459 MB | 1,010 MB |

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

**One run, 29 Nov (merge gate G6): the app, build 8853b1d, on an iPhone 16 Pro in Airplane Mode** (no network
from the first request on), llama.cpp with the shipped adapters and the yes/no photo check. Log:
`~/summit-bench/app-runs/merge-g6-phone-2/` (merge handoff on lane/merge 2ae32a6).

| What | Result |
|---|---|
| Spoken requests answered (map, bulletin, routes, position, first aid, terrain, emergency, small talk) | **10/10**; one misheard by speech recognition ("zoom out" heard as "zermatt", so the map flew to Zermatt) |
| Photos | **3/3** got an avoid warning with a reroute; the hazard was named right on 1 of 3 (the cornice). The crevasse photo was named avalanche and the avalanche-debris photo rockfall, the same as the yes/no check gives on the Mac |
| Emergency report | opened the emergency screen |
| Peak memory | **1,416 MB** |
| Speech recognition (WhisperKit) | 0.37-0.54 s |
| Model turn | 0.3 s (small talk: the router alone) to 7.6 s (emergency report); most 2.9-4.6 s |
| Photo check (nine yes/no questions, then the interpreter) | about 18 s per photo |
| First start | 73 s until the models are ready, 96 s with the voice |

An earlier first run (28 Nov, 17:12) loaded the whole 2B stack at a 1.2 GB peak with 12 tokens/s decode.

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

## Photo check, 29 Nov: what ships

The camera path (photo -> hazard warning) through the fine-tuned interpreter (vision-it1, llama.cpp), on held-out
photos (the data worker's 114, split by creator, plus the 25 Wikimedia photos); every number rechecked by an
independent agent from the saved per-row outputs, and no test photo is in any training data (dHash check).

Each cell: exact answers · missed hazards (a hazard photo with no warning) · false alarms (a hazard-free photo
warned). Every photo is scored in two spoken contexts, so N photos give 2N rows.

| Test set | Today's describer | Fine-tuned describer (it1c) | **Yes/no check, strict (ships)** |
|---|---|---|---|
| 25 Wikimedia photos (all hazards) | 21/50 · 2/50 · – | 37/50 · 6/50 · – | **28/50 · 0/50 · –** |
| 114 held-out photos (36 hazard-free) | 57/228 · 2/156 · 66/72 | 178/228 · 16/156 · 8/72 | **150/228 · 0/156 · 38/72** |
| 93 of them confirmed by eye | 55/186 · 2/146 · 36/40 | 144/186 · 12/146 · 4/40 | **130/186 · 0/146 · 18/40** |
| 79 of them whose photographer has no training photo | 35/158 · 2/110 · 46/48 | 130/158 · 8/110 · 4/48 | **114/158 · 0/110 · 24/48** |

The yes/no check asks the same 0.8B model nine short yes/no questions (one per hazard, plus "no hazard"), combines the
answers with weights fitted on training photos only, and says "no hazard" only above 0.94 (the level at which, on the
training photos, it misses no more than today). It ships because it beats today on every measure and missed no real
hazard. The fine-tuned describer (distil vision student, 471 photos x3) is the most accurate but misses real hazards
3-8 times as often, which the rule fixed before the results forbids. Read with care: 7 of the 25 Wikimedia photos are
also in the 114; on the phone the photo is decoded differently (Swift matches the Python reference on 24/25 classes).

## Read with care

- The emergency test set is small (23 rows): one row is 4 points.
- Controller it3 meets its rule exactly (79/82 old rows, the threshold); it2 under its own prompt had 80/82. The
  via / avoid set is 12 rows, and it2 with only the new prompt and schema already gets 11 of them.
- The vision real-photo group is capped by the off-the-shelf 0.8B describer (it names the right hazard shape in
  about 9 of 25 photos); the interpreter itself scores 0.98 on clear descriptions.
- distil's server-side evaluation and llama.cpp differ by about ±0.02-0.04 per model; the shipped adapters were
  chosen on llama.cpp (knowledge iteration 1: 0.906 here vs 0.880 for the larger iteration; controller it3: 0.936
  on distil vs 0.968 here).
- The models never say "safe": the vision interpreter reports possible hazards only, and the app reads stored,
  checked text for every answer.

# Eval plan: fine-tuned vs base (for the final slide)

The track requires showing the fine-tuned model beats the base model on held-out examples.
This is the plan; the script itself is written at the event.

## Held-out set

`test.jsonl`: 30 transcripts that are not in `train.jsonl` (distil labs keeps the test split out of training). Optionally
add 10–20 real recordings from the team, transcribed by our whisper.cpp setup (speech-to-text errors and all).

## Models compared (same prompt, same tools, temperature 0, run locally with Wi-Fi off)

1. Base `functiongemma-270m-it` (GGUF, llama.cpp), no fine-tuning.
2. Fine-tuned Summit model from `distil slm download`.
3. Optional reference: the teacher's score from `distil slm metrics`.

## Metrics (per example, then averaged)

| Metric | Counts as correct when |
|---|---|
| Valid call | Output parses as one tool call with a known tool name and schema-valid arguments |
| Tool accuracy | Tool name equals the expected one |
| Exact match | Tool name and all arguments equal (place/route compared after lower-casing and stripping punctuation) |
| Resolved match | Place/route resolves to the same `places.json` / `routes.geojson` entry with the app's fuzzy matcher |
| Emergency recall | For `create_emergency_report`: incident_type right and every stated field present |

Also log latency per command on the demo device (ms) and model file size (MB).

## Slide table

| | Valid call | Tool accuracy | Exact match | Resolved match | Latency |
|---|---|---|---|---|---|
| Base 270M | | | | | |
| Summit (fine-tuned) | | | | | |

Only numbers we actually measure go on the slide.

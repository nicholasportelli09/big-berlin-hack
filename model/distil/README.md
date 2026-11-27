# Summit voice-command model (distil labs)

Seed data for the model that turns one spoken command into ONE tool call from `shared/tools.json`.

- Dataset (uploaded and validated 2026-11-27): `b01c48d5-85a2-4d32-a05d-e090d23f9078`
- Student: `functiongemma-270m-it` · Teacher: `zai.glm-5.3-low-thinking` · `max_tool_calls_per_turn: 1`
- 80 train / 30 test examples, written as speech-to-text style transcripts. `make_data.py` regenerates
  everything from `shared/tools.json`.
- Superseded: dataset `c14bb11a-7738-4cde-b73a-541c2aa6bf91` used an older, different tool set. Don't use it.

| Tool | Train | Test |
|---|---|---|
| fly_to | 14 | 5 |
| set_layer | 14 | 5 |
| set_view | 10 | 4 |
| show_route | 8 | 3 |
| get_avalanche_forecast | 10 | 3 |
| get_terrain_info | 8 | 3 |
| analyze_camera | 6 | 2 |
| create_emergency_report | 10 | 5 |

## Cost previews (dry runs, nothing started)

| Job | Estimate |
|---|---|
| Synthetic data generation | $4.82 (240,875 tokens, zai.glm-5.3) |
| Training on the 80 seed rows only | $0.01. Real training on the synthetic set costs more, so dry-run the new ID first |

Balance on 2026-11-27: $50.00.

## Saturday commands

```bash
distil dataset generate-synthetic-data-train b01c48d5-85a2-4d32-a05d-e090d23f9078   # -> new dataset id
distil dataset status <new-id>
distil slm create-from-dataset --dry-run <new-id>
distil slm create-from-dataset <new-id>                                             # -> slm id
distil slm status <slm-id>
distil slm logs <slm-id>
distil slm metrics <slm-id>     # teacher vs student on test.jsonl
distil slm download <slm-id>
```

`distil` is installed at `~/.local/bin/distil` on Wiktor's Mac (logged in).

## Design choices in the data

- Place and route names are copied as spoken (including recognition errors such as "hornli hut",
  "breit horn", "schwarz see"); the app fuzzy-matches them against `places.json` / `routes.geojson`.
- "here", "where I am" -> `my_position`.
- Emergency reports fill only the fields the user said.
- Out-of-scope / small-talk turns are not in the seed data: every example is a tool call (the contract's
  fixed fallback line is handled by the app). Add a few if the team wants the model to refuse.

See `EVAL_PLAN.md` for the base-vs-fine-tuned comparison the final slide needs.

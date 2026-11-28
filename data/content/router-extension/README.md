# Router extension: three lookup tools (proposal)

Wiktor wants Summit to also answer hazard, first-aid and broken-gear questions by voice. The eight map tools in
`shared/tools.json` can't route those, so this folder proposes three lookup tools and the rows to train them. The
contract change is a separate commit in the same PR, so the team can take it or drop it.

| Tool | Reads | Example |
| --- | --- | --- |
| `get_hazard_advice(hazard)` | `data/content/hazards/hazards.json` | "the snow just went whumpf under us" → `avalanche` |
| `get_first_aid(condition)` | `data/content/first-aid/first_aid.json` | "my toes are white and numb" → `frostbite` |
| `get_gear_fix(item, problem)` | `data/content/gear-fixes/gear_fixes.json` | "my crampon strap just snapped" → `crampon`, `broken` |

The enum values are the entry ids in those packs (see `data/content/SCHEMA.md`). Still one tool call per command.

Routing rules, also appended to the distil task description (`task_description_addendum.txt`): anything
life-threatening or getting worse right now goes to `create_emergency_report`, a photo or "look at this" goes to
`analyze_camera`, and the bulletin for a place goes to `get_avalanche_forecast`. The lookup tools cover "how do I…"
questions, minor or stable injuries, the user's own mild symptoms, and gear problems.

## Ready to upload: `dataset-b/`

`dataset-b/` is the full 11-tool distil dataset: the team's base set from `model/distil/` (on `lane/prep`, commit
`ff361fd`, already uploaded as `b01c48d5…`) plus the rows in this folder.

| | Rows | Base | Extension |
| --- | --- | --- | --- |
| train | 258 | 80 | 178 |
| test | 178 | 30 | 148 |

```sh
distil dataset create --data data/content/router-extension/dataset-b          # free; prints the dataset id
distil dataset generate-synthetic-data-train <dataset id>                    # check the price it shows first
```

If `model/distil/` changes, rebuild it: `python3 merge_dataset.py <repo>/model/distil dataset-b`, then
`python3 merge_dataset.py --check dataset-b`.

## How the rows were made and checked

- `make_rows.py` writes `extra_train.jsonl` and `extra_test.jsonl` from two sources: the hand-written lists in the
  script, and `generated_rows.json` (writer agents, one per tool group).
- Every generated label was checked by an adversarial judge per batch, then a cross-batch auditor compared all rows
  with the base set. The auditor also dropped 7 hand-written rows that paraphrased base rows.
- Then two independent labellers per row labelled all 326 extension rows from the text alone, without seeing the
  labels. Both matched the label exactly on 322 rows. On the other 4, both labellers agreed with each other; 3 were
  relabelled and 1 kept with a clearer tool hint (a boot sole coming off is `damaged`, as in the gear pack).
- Conventions match `model/distil/`: place and route names copied as spoken (lower case, recognition errors kept),
  `my_position` for here, `people_involved` only when a number is said. About 1 row in 6 is written exactly as
  whisper prints it (sentence case, digits), and real mis-hearings from the Mac test are used ("hunley heart",
  "bright horn", "kravast", "i sent breathing").
- `merge_dataset.py --check` validates every row: one call, known tool, required arguments, types, enum values, no
  test text in train. A token-overlap scan found no test row that copies a train row.

## Files

- `tools_extension.json`: the three tool definitions, in the same format as `shared/tools.json`.
- `task_description_addendum.txt`: routing rules appended to the distil task description.
- `generated_rows.json`, `make_rows.py`, `extra_train.jsonl`, `extra_test.jsonl`: the extension rows.
- `merge_dataset.py`: builds and checks an 11-tool dataset from the 8-tool one (standard library only).
- `dataset-b/`: the built dataset.

## Trade-off to check on Saturday

Eleven tools and larger enums make the task harder for a 270M model. Compare tuned vs base on the test set, and
look at the map-tool rows separately: if they get worse, ship the 8-tool model (`b01c48d5…`) and offer the lookups
from a menu.

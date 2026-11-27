# Router extension: three lookup tools (proposal)

Wiktor wants Summit to also answer hazard, first-aid and broken-gear questions by voice. The eight map tools in
`shared/tools.json` can't route those, so this folder proposes three lookup tools and seed rows for them. The
contract change is a separate commit in the same PR, so the team can take it or drop it.

| Tool | Reads | Example |
| --- | --- | --- |
| `get_hazard_advice(hazard)` | `data/content/hazards/hazards.json` | "the snow just went whumpf under us" → `avalanche` |
| `get_first_aid(condition)` | `data/content/first-aid/first_aid.json` | "my toes are white and numb" → `frostbite` |
| `get_gear_fix(item, problem)` | `data/content/gear-fixes/gear_fixes.json` | "my crampon strap just snapped" → `crampon`, `broken` |

The enum values are the entry ids in those packs (see `data/content/SCHEMA.md`). Still one tool call per command.

Routing rules, also appended to the distil task description (`task_description_addendum.txt`): anything
life-threatening happening now goes to `create_emergency_report`, a photo or "look at this" goes to
`analyze_camera`, and the bulletin for a place goes to `get_avalanche_forecast`. The lookup tools cover
"how do I…" questions, minor injuries and gear problems.

## Files

- `tools_extension.json`: the three tool definitions, in the same format as `shared/tools.json`.
- `task_description_addendum.txt`: routing rules for the distil task description.
- `make_rows.py` writes `extra_train.jsonl` (97 rows) and `extra_test.jsonl` (30 rows): 84 + 24 lookup-tool
  rows and 13 + 6 boundary rows for the existing tools. Written like speech-to-text output (lower case, some
  misheard words such as "crevices", "cornish", "sir racks", "more rain").
- `merge_dataset.py` builds an 11-tool distil dataset from the 8-tool one, then validates every row (one call,
  known tool, required arguments, enum values, no test row in train).

## Build and upload the extended dataset (free; needs the Mac where distil is logged in)

```sh
cd data/content/router-extension
python3 merge_dataset.py <summit 8-tool dataset folder> ~/Desktop/alpine-router/summit-router-ext
distil dataset create --data ~/Desktop/alpine-router/summit-router-ext
distil slm create-from-dataset --dry-run <new dataset id>
```

The 8-tool contract dataset (`b01c48d5-…`) stays the fallback.

## Trade-off to check on Saturday

Eleven tools and larger enums make the task harder for a 270M model. Compare tuned vs base on the test set, and
look at the map-tool rows separately: if they get worse, ship the 8-tool model and offer the lookups from a menu.

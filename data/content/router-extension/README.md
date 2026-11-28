# Router extension: three lookup tools (proposal, dataset B)

Wiktor wants Summit to also answer hazard, first-aid and broken-gear questions by voice. The eight tools in
`shared/tools.json` can't route those, so this folder proposes three lookup tools and the rows to train them. The
contract change is a separate one-commit PR from `lane/content-tools`, so merging the content packs never changes
`model/distil/`.

| Tool | Reads | Example |
| --- | --- | --- |
| `get_hazard_advice(hazard)` | `data/content/hazards/hazards.json` | "the snow just went whumpf under us" → `avalanche` |
| `get_first_aid(condition)` | `data/content/first-aid/first_aid.json` | "my toes are white and numb" → `frostbite` |
| `get_gear_fix(item, problem)` | `data/content/gear-fixes/gear_fixes.json` | "my crampon strap just snapped" → `crampon`, `broken` |

The enum values are the entry ids in those packs (see `data/content/SCHEMA.md`). Still one tool call per command.

## Dataset B, ready to upload

`dataset-b/` is the team's seed set from `model/seed/` (100 train, 50 test, untouched) plus 362 rows for the
lookup tools and their boundaries, in the same format as `model/distil/`:

| | Rows | Team seed | This folder |
| --- | --- | --- | --- |
| train | 299 | 100 | 199 |
| test | 213 | 50 | 163 |

```sh
python3 data/content/router-extension/build_dataset_b.py     # rebuild after any change to model/seed or shared/tools.json
```

Then upload `data/content/router-extension/dataset-b` instead of `model/distil` (same distil-cli steps as in
`context/SETUP.md`), and merge the `lane/content-tools` PR so the app's `shared/tools.json` matches. After that,
don't re-run `model/build_distil.py` for dataset A: it would put eleven tools in `model/distil/` with no rows for the
new three. `config.yaml` is `model/distil/config.yaml` plus three tool-mutator values and two validation
rules; the task description is `model/build_distil.py`'s with rule 3 narrowed to emergencies happening now and a new
rule 5 for the lookup tools. `model/eval_local.py` reads `model/distil/`; to score B locally, point its `DATASET` at
`data/content/router-extension/dataset-b`, and report the team's 50 test rows separately from the 163 new ones.

## Routing rules (in the task description)

- Anything happening now that is life-threatening or getting worse is `create_emergency_report`: someone fell, is
  buried, is hanging in a crevasse, has collapsed, is not breathing, bleeds heavily, cannot walk, is seriously ill,
  or the group is lost or stuck. Serious illness (choking, a seizure, stroke signs, a bad asthma attack, stove fumes)
  is `incident_type` `illness` with `injury` `other`.
- The lookup tools take "how do I…" questions, minor or stable injuries, the user's own mild symptoms, and gear
  problems. "i twisted my ankle but i can still walk on it" is `get_first_aid` `sprain`; the team's "i twisted my
  ankle and can't walk down" stays an emergency.
- A photo or "look at this" is `analyze_camera`; the bulletin for a place is `get_avalanche_forecast`.
- Shopping, packing and knot-tying questions stay no-tool, like the team's "how do i tie a figure eight knot"
  (six rows such as "which crampons should i buy for the breithorn").

## How the rows were made and checked

- Writer agents wrote rows per tool group; an adversarial judge checked every label per batch, then a cross-batch
  auditor compared all rows with the base set and dropped 7 that paraphrased base rows.
- Two independent labellers then labelled every row from the text alone, without the labels: 322 of 326 matched
  exactly, and the 32 rows for the five new first-aid conditions matched 32 of 32.
- On 28 Nov the rows moved to `main`'s conventions (Nicholas's commit of 27 Nov 23:31): canonical place and route
  enums, and `casualties` ("my friend" = 1), `group_size` (only when the group is counted), `injury` (enum),
  `conscious`, `breathing`. Two rows naming places outside the enum (Stockhorn, Riffelalp) were dropped.
- About 1 row in 6 is written as whisper prints it (sentence case, digits), and real mis-hearings from the Mac test
  are kept in the text ("hunley heart", "bright horn", "kravast", "i sent breathing").
- `build_dataset_b.py` validates every call against the schema (tool, required fields, types, enums) and checks for
  duplicate utterances across all four seed files. A token-overlap scan against `model/seed/` found five similar
  pairs with different tools, all intended contrasts (sprain you can walk on vs can't walk down).

## Files

- `tools_extension.json`: the three tool definitions (the `lane/content-tools` PR adds them to `shared/tools.json`;
  `build_dataset_b.py` adds them itself while they are not there).
- `seed_train.jsonl`, `seed_test.jsonl`: the rows, in `model/seed/` format (`utterance`, `call`).
- `build_dataset_b.py`: builds and checks `dataset-b/` (standard library only; imports `model/build_distil.py`).
- `dataset-b/`: the built dataset.

## Trade-off to check on Saturday

Eleven tools and enums of up to 29 values make the task harder. Compare tuned vs base on the test set, and look at
the team's 50 rows separately: if the eight map and emergency tools get worse, train on `model/distil/` and offer
the lookups from a menu instead.

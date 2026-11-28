# Model training plan (model lane)

The complete plan for training Summit's distil labs model, end to end. Agreed in the team thread on
2026-11-28. Where anything here differs from `hackathon.md` (distil labs' official playbook), `hackathon.md` wins.
Steps 2 and 3 (growing the test set, adding seed rows) are recommendations: confirm them with the team first.

## Read first

- `AGENTS.md`, `context/BRIEF.md`, `context/DECISIONS.md`, `context/CONTRACT.md`, `context/SETUP.md`,
  `hackathon.md`, and the newest `context/handoffs/`.
- Use the distil-cli skill for every platform step, plus the speed rules in `hackathon.md`.
- Work on branch `lane/model` in your own worktree. Claim the task in `context/TASKS.md` and on the dashboard.

## What we are training

- **One model, one job.**
  - In: a speech-recognition transcript (lowercase, no punctuation, filler words, misheard names).
  - Out: exactly **one** tool call from `shared/tools.json`.
  - When no tool fits: no call. Reply exactly *"I can help with the map, the avalanche bulletin, terrain and
    emergencies."*
- **8 tools:**
  - `fly_to`, `set_layer`, `set_view`, `show_route`
  - `get_avalanche_forecast`, `get_terrain_info`
  - `analyze_camera`, `create_emergency_report`
  - Places, routes, layers, views and injuries are enums.
  - Emergency fields: `incident_type`, `casualties`, `group_size`, `injury`, `conscious`, `breathing`.
- **Two students** on the same Dataset, trained in parallel:
  - **Qwen3.5-2B**: accuracy; runs on the laptop or a Pro-class iPhone.
  - **Qwen3.5-0.8B**: phone-sized; runs on a non-Pro iPhone 15.
- **Teacher and judge:** `zai.glm-5.3-low-thinking`. Never change it.
- **The model never writes advice.**
  - Avalanche text, first aid and hazard precautions come from stored, checked content in the app.
  - The camera view is not a distil model; see `context/HAZARD_DETECTION.md`.
  - Never say "safe".
- **Success:** on the frozen test set, the student matches or beats the teacher (within the noise) and clearly
  beats the base model.
  - Current base scores: 2B 0.78 exact match, 0.8B 0.50.
  - Weakest areas: emergency reports and zoom/overview commands.
  - Only show numbers we measured.

## Step 0: account and budget

- `distil whoami`, then `distil billing balance`.
- Post the account email in the distil Slack `#general` for +$150 credits, if not done yet.
- Run `--dry-run` before every generation and training, and say the price in chat.
- A job cancelled within 30 minutes is refunded.

## Step 1: lock the tools (before any upload)

- Decide with the team whether the content tools on `lane/content` join `shared/tools.json`
  (`get_hazard_advice`, `get_first_aid`, `get_gear_fix`).
- Adding or changing tools after the upload means a new root Dataset, a new teacher check and retraining.
- Once decided:
  1. Freeze `shared/tools.json`.
  2. Record it in `DECISIONS.md`.
  3. Run `python3 model/build_distil.py`.

## Step 2: the test set (the proof; build it once, never train on it)

Grow `model/seed/test.jsonl` from 50 to **about 120 rows**. `hackathon.md` asks for 100 to 150. Use distil-cli's
make-rows protocol into the test split, plus hand edits.

The rows must cover the costly mistakes:

- every tool, and no-tool cases
- emergencies with only the stated fields (conscious, breathing, casualties, group size), never invented
- avalanche question (`get_avalanche_forecast`) vs avalanche map (`set_layer avalanche`)
- steepness question (`get_terrain_info`) vs slope map (`set_layer slope`)
- misheard names: "hunley heart" for Hörnli hut, "bright or" for Breithorn, "zermat", "cervino", "glacier paradise"
- "here", "where I am", "this slope" → `my_position`
- short gloved commands ("slope on", "zoom out") and panicked emergencies

Then:

1. Read 15 to 20 rows together with the team, and fix anything that doesn't match the real app.
2. Freeze the test set and record it in `DECISIONS.md`.
3. Re-run the base baseline for both sizes: `python3 model/eval_local.py`, with `llama-server` and the base GGUF,
   `enable_thinking` false.
4. Keep the rows in `model/results.jsonl`.

## Step 3: train seed rows

- Keep `model/seed/train.jsonl` (100 rows).
- Add a few rows only where coverage is thin:
  - real speech-recognition garbles of place names
  - emergencies that state conscious, breathing or group size
  - "is that a crevasse / cornice?" → `analyze_camera`
- Never copy test rows.
- Rebuild with `python3 model/build_distil.py`.

## Step 4: config (`model/distil/config.yaml`, the hackathon tool-call settings)

- **base**
  - `task: chat-completion`
  - student `Qwen3.5-2B` (second run: `Qwen3.5-0.8B`)
  - teacher `zai.glm-5.3-low-thinking`
  - `llm_num_parallel_requests: 32`
- **tuning**
  - `num_train_epochs: 3`
  - `per_device_train_batch_size: 4`
  - `gradient_accumulation_steps: 4`
  - `learning_rate: 2e-4`
  - Leave `lora_r`, the scheduler and the rest at their defaults.
- **evaluation**
  - `llm_as_a_judge_model_name: zai.glm-5.3-low-thinking`
  - The tool-call metric is `tool_call_equivalence`.
- **synthgen**
  - `train_generation_target: 1500`
  - `max_tool_calls_per_turn: 1`
  - Mutator `tool`: one value per tool plus the no-tool value, weights `3,3,2,2,3,2,1,4,1`.
  - Mutator `speech`, four values:
    - clean
    - filler words, no punctuation
    - misspelled or anglicised Swiss names
    - clipped 1–4 word command
  - Consider adding the speech value "a speech-recognition garble of a place name".
  - `validation_instructions` must reject:
    - a wrong tool
    - a non-canonical place or route
    - `my_position` swapped with a named place
    - an emergency field the user didn't state
    - confusion between the avalanche question and the avalanche map layer
    - a tool call when none fits, or anything other than the exact fixed sentence
    - more than one call, or extra text

## Step 5: teacher check (up to 3 rounds, about 5 minutes and under $2 each)

1. Upload `model/distil` as the root Dataset.
2. Run the teacher twice on the test set at the same time. The gap between the two runs is the noise.
3. Read every wrong answer with the team and sort it:
   - an unstated convention → add one short rule to `task_description`
   - a hard case → add one or two seed examples (never test rows)
   - a wrong test label → log it; don't change the test set
   - a style or tone choice → leave it
4. Each round is a new root Dataset. Keep the **best** round, not the last.
5. Then freeze `task_description`, the judge and the test set. Changing the system prompt after the freeze voids
   every score.

## Step 6: smoke, then generate

1. Smoke 128 rows and read them:
   - check the answers, the input shape, and the mix against the test set;
   - fix the mutator weights or the validator if needed. Every first smoke in distil's prep was off.
2. Dry-run and say the price, then generate 1,500 rows.
3. Start long jobs before breaks.

## Step 7: train both sizes in parallel

- Run `distil slm create-from-dataset` (dry-run first) for Qwen3.5-2B and Qwen3.5-0.8B on the same generated
  Dataset. The 2B takes about 30 minutes, evaluation included.
- Watch with `distil slm status` and `distil slm logs`.
- Read `distil slm metrics`: student vs teacher vs base on the test set.

## Step 8: iterate (one change per iteration, 4 to 6 iterations this weekend)

Run distil-cli's error analysis and show the team the biggest failure mode. Then change **one** thing:

| What the errors show | Change |
|---|---|
| student wrong where the teacher is right | top up 300 to 700 rows aimed at it (new mutator value, weighted up) |
| a bad habit, or an input the rows never show | change the generation prompt (`synthetic_data_generation_instructions`) **and** the validator together, then top up |
| close to the teacher, no pattern | bigger student, or one more epoch |
| the teacher is wrong too | stop; tell the team; don't change the frozen prompt or labels |

- Training data only grows: 3,000 rows total at most. Smoke before every top-up.
- Stop when any of these is true:
  - the student matches or beats the teacher within the noise;
  - two iterations in a row don't improve it;
  - the budget is spent;
  - the next training can't finish before Sunday morning (submission is **Sunday 14:00**).

## Step 9: run it locally, offline (first time Saturday evening, with the iteration-1 model)

You need about 15 GB free.

```sh
distil slm download --destination my-model <slm-id> && tar -xf my-model/model.tar -C my-model
python model/tools/merge.py my-model my-model-merged                  # handles Qwen3.5 being a VL model
python <llama.cpp-src>/convert_hf_to_gguf.py my-model-merged --outfile my-model-f16.gguf --outtype f16
llama-quantize my-model-f16.gguf my-model.gguf Q4_K_M                 # Q8_0 for the 0.8B
llama-server -m my-model.gguf --jinja --port 8080 --chat-template-kwargs '{"enable_thinking": false}'
python3 model/eval_local.py --label tuned-2B-it1                      # compare with the base rows in results.jsonl
rm -rf my-model-merged my-model-f16.gguf
```

- Always send the trained system prompt (`task_description`) together with the tools.
- Test with **Wi-Fi off**.
- Hand the GGUF to the iOS lane by AirDrop or USB, never git. Record its name, size and latency.

## Step 10: record everything

- **Run log:** dataset IDs, SLM IDs, prices, scores per iteration, what changed and why.
- **Final slide table**, on the frozen test set:
  - rows: base, teacher, fine-tuned 2B, fine-tuned 0.8B
  - columns: exact match, right tool, emergency accuracy, latency, file size
- Update `context/TASKS.md` and the dashboard.
- Add decisions to `context/DECISIONS.md`.
- Write `context/handoffs/<date-time>-model.md` whenever you stop.

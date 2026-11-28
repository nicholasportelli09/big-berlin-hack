# Model training plan (paste into your coding agent)

The model lane's full plan for training Summit's voice-command model with distil labs. Paste everything below the line into Claude Code (or any coding agent) in this repo. How the camera hazard check works, which is not a distil model, is in `context/CAMERA-HAZARDS.md`.

---


You own the **model lane** for Summit, our entry in the distil labs "Going Offline" track at Big Berlin Hack (submission Sunday 29 Nov 14:00, finalist pitches 15:30). Work in a `lane/model` worktree (`sh scripts/new-lane.sh model`, or `git worktree add` if the branch exists) and follow `AGENTS.md`. Use the **distil-cli skill** for every platform step, and `hackathon.md` (distil's weekend playbook, on main) wherever it differs from distil-cli. This prompt is the team's agreed plan on top of those two.

## 0. Read first, in this order

1. `context/BRIEF.md`: what we build and the track requirement.
2. `context/DECISIONS.md`: decisions already made. Don't reopen them; ask a human if one looks wrong.
3. `context/TASKS.md`: the model row ("Upload `model/distil` + teacher eval + first training run (2B and 0.8B)", owner Wiktor + Claude Code, branch `lane/model`). Update it as you go.
4. `context/CONTRACT.md` and `shared/tools.json`: the 8 tools.
5. `context/SETUP.md`, section "Saturday morning, in this order", steps 2 and 3.
6. `hackathon.md`: the whole file. It is the source for every setting below.
7. `model/distil/`: `job_description.json`, `config.yaml`, `train.jsonl`, `test.jsonl`; `model/seed/`; `model/build_distil.py`; `model/eval_local.py`; `model/results.jsonl`; `model/tools/` (merge.py, score_local.py, agent_loop.py).

## 1. What the model does (one job)

Input: a speech-recognition transcript (WhisperKit), lower-case, little punctuation, filler words, misheard place names.
Output: **exactly one tool call** from `shared/tools.json`, with nothing else, or, when no tool fits, exactly the sentence:
"I can help with the map, the avalanche bulletin, terrain and emergencies."

The 8 tools (all arguments are enums or fixed types; distil scores with exact `tool_call_equivalence`):

| Tool | Arguments |
|---|---|
| `fly_to` | `place`: Matterhorn, Hörnli hut, Zermatt, Gornergrat, Breithorn, Monte Rosa hut, Klein Matterhorn, Schwarzsee, Theodul pass, Riffelsee, Trockener Steg, Furi, Riffelberg, Rotenboden, Gandegg hut, Furggsattel, Kleiner Pollux, Rothorn, my_position |
| `set_layer` | `layer`: slope, avalanche, routes, satellite, topo; `visible`: true/false |
| `set_view` | `mode`: overview, top_down, first_person, follow_me, zoom_in, zoom_out |
| `show_route` | `route`: Hörnli ridge, Breithorn normal route, Monte Rosa hut trail, Gornergrat to Riffelsee |
| `get_avalanche_forecast` | `place` (same 19 values) |
| `get_terrain_info` | `place` (same 19 values) |
| `analyze_camera` | none |
| `create_emergency_report` | `incident_type` (required): fall, avalanche, injury, illness, lost, stuck, weather, other; optional `casualties` (int), `group_size` (int), `injury`: head, back_or_neck, arm, leg, chest, bleeding, hypothermia, buried, altitude_sickness, other; `conscious` (bool), `breathing` (bool) |

The rules the model must learn (already in `task_description`):
1. Map place and route names to the canonical enum, even when misspelled or misheard ("hornli" → Hörnli hut, "Cervino" → Matterhorn, "Glacier Paradise" → Klein Matterhorn). "Here", "where I am", "this slope" or no place → `my_position`.
2. Asking **about** avalanche danger → `get_avalanche_forecast`; asking to **see** it on the map → `set_layer avalanche`. Asking about steepness, altitude or aspect → `get_terrain_info`; asking to **see** steep slopes → `set_layer slope`.
3. Anyone hurt, ill, caught, buried, lost, stuck or trapped by weather → `create_emergency_report`. Fill **only** fields the speaker stated or clearly implied ("my friend" = 1 casualty). Never invent a count, injury, consciousness or breathing.
4. Looking at or checking something with the camera → `analyze_camera`.
5. Nothing fits (weather, small talk, general questions) → the fixed sentence, no tool.

**Not this model's job:** reading photos. The camera feature uses a ready-made open-source vision model (qwen2.5vl:3b on the laptop; FastVLM or SmolVLM on the phone) that returns a hazard label, and the app reads a stored, checked precautions card. Our model only outputs `analyze_camera()`. No vision training, no distil vision job.

## 2. Decisions already made (don't reopen)

- **Dataset:** `model/distil/` on main, built from `model/seed/` (100 train, 50 test, 8 tools) by `python3 model/build_distil.py`.
- **Not these:** lane/prep's old upload `b01c48d5-85a2-4d32-a05d-e090d23f9078` (FunctionGemma, 80/30, superseded) and `c14bb11a`; lane/content's 11-tool "dataset B". The three lookup tools (`get_hazard_advice`, `get_first_aid`, `get_gear_fix`) stay **out** of the model (DECISIONS.md, 28 Nov).
- **Students:** Qwen3.5-2B (accuracy, laptop) and Qwen3.5-0.8B (iPhone 15, 6 GB), trained **in parallel on the same Dataset**.
- **Teacher and judge:** `zai.glm-5.3-low-thinking` (the only teacher this weekend; never change the judge).
- **Test set** `model/seed/test.jsonl` is hand-written and frozen; never train on it (see section 4 for one open team question).
- **Never** write "safe", "safely" or "safety" in anything the app says.

## 3. Settings (already in `model/distil/config.yaml`; check, don't change without a reason)

```yaml
base:
  task: chat-completion              # tool calls
  student_model_name: Qwen3.5-2B     # second training: Qwen3.5-0.8B, same Dataset
  teacher_model_name: zai.glm-5.3-low-thinking
  llm_num_parallel_requests: 32      # the biggest speed setting
tuning:
  num_train_epochs: 3
  per_device_train_batch_size: 4
  gradient_accumulation_steps: 4     # 4 x 4 for tool calls
  learning_rate: 0.0002
evaluation:
  llm_as_a_judge_model_name: zai.glm-5.3-low-thinking
synthgen:
  train_generation_target: 1500      # top-ups 300-700, 3,000 in total at most
  max_tool_calls_per_turn: 1
```
Leave everything else at the platform default (teacher_temperature 0.7, lora_r 64, linear scheduler, max_completion_length 2048) unless a log or the errors point at it.

**Mutators** (decide the mix of the 1,500 generated rows; weights follow the test set and push up the costly cases):
- `tool`: one value per tool plus the no-tool case, weights `[3,3,2,2,3,2,1,4,1]` (set_layer, fly_to, set_view, show_route, get_avalanche_forecast, get_terrain_info, analyze_camera, emergency, no tool). Emergencies are weighted highest because they are the costliest mistake and the base model's worst case.
- `speech`: clean, filler words and no punctuation, misspelled or anglicised place name, short gloved command of 1–4 words; weights `[2,2,2,1]`.

**Validator** (`synthgen.validation_instructions`) re-derives the right call and rejects a generated row if: (1) the tool differs; (2) a place or route isn't the canonical enum, or a named place was swapped with my_position; (3) an emergency field wasn't stated or clearly implied; (4) avalanche questions went to set_layer or map requests to get_avalanche_forecast; (5) a no-tool message got a tool call or anything but the exact sentence; (6) more than one call, or text next to the call.

**Which prompt to change, when** (hackathon.md):
- System prompt (`task_description`): only during teacher rounds 1–3, then frozen. Changing it later voids every score and means a restart.
- Generation prompt, validator, mutators: any time; they only affect rows generated afterwards. These are the levers when the student is weak. Change the generation prompt and a matching validator reason together, as one change.
- Judge rubric: never after the freeze.

## 4. Before the upload: data gaps (ask a human before each change)

The baseline to beat (`model/results.jsonl`, base models served with llama.cpp, 50 test rows):

| Model | Exact match | Tool name | Weakest |
|---|---|---|---|
| base Qwen3.5-2B Q4_K_M | 0.78 | 0.92 | emergency 4/9, set_view 2/5, fly_to 5/7 |
| base Qwen3.5-0.8B Q8_0 | 0.50 | 0.62 | emergency 0/9, set_view 0/5, set_layer 3/7 |

The base models invent emergency details (`casualties: 0`, `breathing: true`). Fixing that is our clearest win to show.

Train-seed gaps (train rows only; cheap; the test set is untouched):
1. **Real speech-recognition garbles:** add 5–10 train rows like "hunley heart" → Hörnli hut, "bright or" → Breithorn (what WhisperKit actually wrote in Friday's test), and add the value "a transcript where a Swiss place name is garbled by speech recognition (hunley heart, bright or)" to the `speech` mutator.
2. **Emergency fields:** only 4 seed rows have `group_size`, 3 `conscious`, 2 `breathing`. Add about 5 rows that state them, plus rows that clearly don't (so the field must stay empty).
3. **Camera:** add 3 rows like "is that a crevasse", "is that cornice going to hold, look" → `analyze_camera()`.
Then rebuild with `python3 model/build_distil.py`.

**Open team question (needs Nicholas, Aristé and Wiktor to agree):** hackathon.md recommends 100–150 test rows covering the edge cases and costly mistakes; we have 50, so one miss moves the score 2 points. Growing it to about 120 now is still clean (nothing trained or teacher-scored yet), but it overrides the "frozen" decision. If agreed: add rows for emergencies (stated fields only), avalanche question vs avalanche map layer, steepness question vs slope layer, misheard names, short gloved commands and no-tool cases; read 15–20 together; freeze; append a line to DECISIONS.md; re-run both base baselines with `model/eval_local.py` before any training.

## 5. Order of work (stop at every **checkpoint** and show the human)

1. `distil whoami`, `distil billing balance`. Credits: $50 at signup, +$150 when the account email is posted in #general on the distil labs Slack. Ask the team's budget and write it in the run log.
2. **Upload** `model/distil` as the root Dataset (`distil dataset create --data model/distil`). `ECONNRESET` → run it again.
3. **Teacher check** (about 5 minutes a round, under $2): run the teacher twice on the test set at once; the gap between the two is the noise. **Checkpoint:** read every wrong answer with the human and sort it:
   - a convention the prompt never states → one short rule in `task_description`
   - a hard case → one or two short examples from the seed rows (never from the test set)
   - the test label is wrong → note it in the run log; don't change the test set
   - style or tone → leave it
   Round 2: run twice again. Up by more than the noise → keep; within the noise → freeze; down → revert. At most 3 rounds. **Freeze the best round, not the last.**
4. **Smoke 128 rows.** **Checkpoint:** read 15–20 rows with the human; count the mix against the test set (every first smoke in distil's prep was off). Fix mutators or validator and smoke again if needed.
5. **Generate 1,500** (`distil dataset generate-synthetic-data-train <id>`, then `distil dataset status`). About 5 minutes for short rows.
6. **Price first:** `distil slm create-from-dataset ... --dry-run`. **Checkpoint:** say the price; spend nothing without the human's OK.
7. **Train both students at once** on the same Dataset: Qwen3.5-2B and Qwen3.5-0.8B (about 30 minutes for 2B, evaluation included). Start long jobs before breaks. A job cancelled within 30 minutes is refunded; a failed job is refunded.
   - Out of GPU memory: halve the batch, double the accumulation; then `tuning.memory_optimized_training: 1`.
8. **Metrics:** `distil slm metrics <id>` and `distil slm status/logs`. **Checkpoint:** student vs teacher vs base, per tool.
9. **Run it on the laptop** (SETUP.md step 3; do it once on Saturday evening with iteration 1 so problems show up early):
   ```sh
   A=~/summit-assets; V=model/.venv/bin/python
   distil slm download --destination my-model <slm-id> && tar -xf my-model/model.tar -C my-model
   $V model/tools/merge.py my-model my-model-merged
   $V $A/tools/llama.cpp-src/convert_hf_to_gguf.py my-model-merged --outfile my-model-f16.gguf --outtype f16
   llama-quantize my-model-f16.gguf my-model.gguf Q4_K_M        # Q8_0 for the 0.8B
   llama-server -m my-model.gguf --jinja --port 8080 --chat-template-kwargs '{"enable_thinking": false}'
   python3 model/eval_local.py --label tuned-2B-it1             # appends to model/results.jsonl
   $V model/tools/score_local.py model/distil                    # distil's own local exact-match check
   rm -rf my-model-merged my-model-f16.gguf                      # frees ~5 GB
   ```
   venv if missing: `uv venv --python 3.12 model/.venv && uv pip install --python model/.venv/bin/python torch transformers peft accelerate openai gguf`. Needs about 15 GB free for a 2B. `NoMatchingPeftModuleError` on merge: Qwen3.5 is a vision-language model; `merge.py` already loads the right class. Always send the trained system prompt.
   Test once with Wi-Fi **off**. GGUF files stay **out of git**; share them with the iOS lane by AirDrop or USB, and record each file's name, size and median latency.

## 6. Iterate (4–6 iterations fit before Sunday morning, about 1–1.5 hours each)

After each training run the error analysis, show the human the biggest failure mode, and change **one** thing:

| What the errors show | Change |
|---|---|
| student wrong where the teacher is right, in one kind of input | top up 300–700 rows aimed at it (a new mutator value, weighted up) |
| a bad habit copied from the data, or a kind of input the rows never show | generation prompt + matching validator reason, then top up |
| close to the teacher, no clear pattern | a bigger student, or one more epoch |
| the teacher is wrong too | frozen prompt or test labels: tell the team; don't change them |

Training data only grows (add rows, never replace), 3,000 rows at most. Smoke 128 rows before every generation; `--dry-run` and say the price before every training. Run things in parallel: smoke the next top-up while a training runs.

**Stop** when the student matches or beats the teacher within the noise, two iterations in a row don't improve it, the budget is spent, or the next training wouldn't finish before Sunday morning.

## 7. What "done" means

- The student **matches or beats the teacher** (distil's target; never call the teacher's score a limit; the student beat it in 4 of distil's 9 prep tasks) and **clearly beats the base model** on the test set: base 2B 0.78, base 0.8B 0.50.
- The tuned 2B and 0.8B GGUFs run offline with llama.cpp, scored with `model/eval_local.py`, rows appended to `model/results.jsonl`.
- The pitch slide uses **only numbers from `model/results.jsonl` and `distil slm metrics`**: a table of base vs teacher vs tuned 2B vs tuned 0.8B on the test set (exact match, right tool, emergency accuracy, latency, file size), plus one iteration that worked and one that didn't. The vision model is presented as an open-source model, not something we trained.

## 8. Bookkeeping (AGENTS.md)

- Small commits on `lane/model` (`feat:`, `fix:`, `chore:`, `docs:`); shared files (`shared/tools.json`, `context/CONTRACT.md`) only in small separate commits.
- Keep a run log in `model/` with every ID and score: root dataset, synthetic dataset, SLM 2B, SLM 0.8B, teacher runs, costs, skipped steps.
- New decisions: one line in `context/DECISIONS.md`. Update the model row in `context/TASKS.md`. When you stop: a handoff in `context/handoffs/YYYY-MM-DD-HHMM-model.md`.
- No secrets in git (`.env.local` only). Don't merge to main or spend credits without a human's OK.
- On-site help: the distil labs team (Vineeth, Maciej, Lev), in person or #general on Slack. Questions worth asking them: which `distil slm metrics` number to quote on the slide; whether preparing seed data before the event is fine.

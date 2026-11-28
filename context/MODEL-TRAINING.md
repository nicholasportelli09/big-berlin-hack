# Model training plan (paste into your coding agent)

> **28 Nov 13:30: the architecture changed** to a task router + specialist models (`context/ARCHITECTURE.md`).
> The settings, languages, two-command sentences, real recordings and seed rows below still apply, split across
> the specialists by `model/specialists/build.py` on `lane/model`. Where this file says "the model" or "13 tools",
> read "each specialist" and its own tools.
> **Update 28 Nov (Nicholas, after talking to distil labs):** we now DO train a distil vision model for crevasse / glacier
> hazard recognition, as one of 3-4 specialist models. See `context/BRIEF.md` (Models) and `context/DECISIONS.md`.
> Where this file says otherwise, those win.

The full plan for training Summit's voice-command model with distil labs. **The model lane (Aristé) does all of
it**: the five upgrades below and the whole training. Wiktor approves every paid job. Paste everything below the
line into Claude Code (or any coding agent) in this repo. The camera hazard check is not a distil model; it is
explained in `context/CAMERA-HAZARDS.md`.

---

You own the **model lane** for Summit, our entry in the distil labs "Going Offline" track at Big Berlin Hack
(submission Sunday 29 Nov 14:00, finalist pitches 15:30). Work in your `lane/model` worktree and follow `AGENTS.md`.
Use the **distil-cli skill** for every platform step, and `hackathon.md` (distil's weekend playbook, on main) wherever
it differs from distil-cli. This plan is the team's decision on top of those two. Your run log is
`model/summit-voice/log.md` on `lane/model`; keep it going.

## Start here: where we are and what changed (28 Nov, 13:00)

**Done so far (your run log):** root Dataset D0 `14f47c89-…` (8 tools, 100 train / 50 test); teacher round 1 mean
0.92, round 2 (job description v2: emergency-field and set_view rules, `teacher-evaluation/make_jd_v2.py`) mean
0.99, frozen. Spent $4.60 of $50. Paused at 12:52 before the smoke, to scope images.

**Images: settled, no distil vision model.** We don't train on images. The camera feature uses a ready-made
open-source vision model plus our stored hazard cards (`context/CAMERA-HAZARDS.md`). Our model only has to output
`analyze_camera()`. Resume the voice model.

**New: make the task harder before the smoke** (Wiktor's decision, 13:00). A harder task shows a bigger tuned-vs-base
gap and a richer demo. Five upgrades, all before any generation:

1. **The three lookup tools** join the model: `get_hazard_advice`, `get_first_aid`, `get_gear_fix` (11 tools).
2. **Two commands in one sentence:** "fly to the hörnli hut and show me the steep slopes" → `fly_to` then
   `set_layer`, in the order said. At most two calls; an emergency is always one call on its own.
3. **German and French commands:** "zeig mir die steilen hänge", "vole vers la cabane du hörnli" → the same calls.
   Place names stay the canonical enum values. The no-tool reply stays the same English sentence.
4. **A real-recordings test:** teammates speak test commands outside, through WhisperKit; the model is scored on
   those real transcripts too.
5. **Two more tools** (Wiktor, 13:05), from his list of 56 use cases: `get_my_position` (`info`: location,
   coordinates, heading: "where are we", "read out our gps coordinates", "which way am i facing") and
   `get_alpine_info` (`topic`: what a danger level or avalanche problem means, bulletin concepts, the alpine distress
   signal, helicopter signals, rescue numbers, how a transceiver works, glacier travel gear). 13 tools in total.
   No `topic` on `get_avalanche_forecast`: the frozen 50 answer bulletin-detail questions without one.

**This changes the tools and the prompt, so it is a restart of the teacher check** (hackathon.md: a new root
Dataset, a new teacher round, then smoke). Carry the v2 rules forward into the new prompt; expect about 20 minutes
and about $5 for one round of two runs. Generation will cost more than the $33.26 you priced for 8 tools (each row
carries 13 tool schemas): dry-run it and tell Wiktor the price before you submit. If stage 1's $50 won't cover
generation plus the 2B training, wait for the $150 hackathon credits (post the account email in #general on the
distil labs Slack) rather than shrinking the 1,500 rows.

### Head start: branch `lane/model-upgrade` (optional; check it, then use it or redo it)

Built on main 5a32d9b by the cloud Claude for upgrades 1, 2 and 5. Not merged. It has:
- `shared/tools.json`: the 8 tools, the three lookups (identical to PR #3 `lane/content-tools`), `get_my_position`
  and `get_alpine_info`.
- `model/seed/lookup_train.jsonl` / `lookup_test.jsonl`: 199 / 163 rows for the lookup tools and their borders
  (from `data/content/router-extension/` on PR #2).
- `model/seed/multi_train.jsonl` / `multi_test.jsonl`: 24 / 16 two-command rows (`"calls": [call, call]`).
- `model/seed/info_train.jsonl` / `info_test.jsonl`: 31 / 20 rows for `get_my_position` and `get_alpine_info`.
- `model/build_distil.py`: reads `<split>.jsonl` + `lookup_` + `multi_` + `info_<split>.jsonl`, writes tool calls
  as a list, writes `model/test_groups.json` (each test row's group: team, lookup, two_calls, info). Result: 354
  train / 249 test, 13 tools.
- `model/distil/config.yaml`: `max_tool_calls_per_turn: 2`, tool mutator plus values for the five new tools and
  two-command sentences (weights `[3,3,2,2,3,2,1,4,1,3,3,3,2,2,2]`), validator rules (6)–(10).
- `model/eval_local.py`: scores two-call rows (both calls, in order) and reports each group separately, so the
  team's frozen 50 keep their own score next to the old base numbers.
- `context/CONTRACT.md` and `context/DECISIONS.md` lines for 13 tools and two calls.

**A head start for upgrades 3 and 4 is on branch `lane/model-lang`** (optional, like the one above: built on top of
`lane/model-upgrade` by Claude on Wiktor's Mac, 28 Nov; not merged; check it, then use it or redo it):
- `model/seed/lang_train.jsonl` / `lang_test.jsonl`: 49 / 33 rows (German 21/14, French 18/12, Italian 10/7; Wiktor
  asked for Italian too) covering all 13 tools, two-command sentences, emergencies and no-tool cases (group `lang`).
- `TASK_DESCRIPTION` rule 1 made multilingual (enum values and the no-tool reply stay English); `config.yaml`
  gets a `language` mutator `[5,2,2,1]`, a "garbled place name" speech value (real whisper errors: "hunley heart",
  "wörn-lehwütte", "horneux", "orli") and validator reason (11).
- `model/real_speech/`: 41 recording prompts, `make_test.py` (whisper.cpp multilingual base, or WhisperKit
  transcripts as CSV) → `model/seed/recorded_test.jsonl` (group `recorded`), and a README with the recording
  protocol. A smoke test with macOS voices showed place names are where speech recognition breaks.
- `build_distil.py` reads the `lang_` and `recorded_` files: 403 train / 282 test, builds clean.

**Still yours (all of it is the model lane's job; Wiktor only approves the paid jobs):** port your v2 rules (`make_jd_v2.py`) into `TASK_DESCRIPTION` in `build_distil.py` (it starts from
v1, plus the multilingual rule 1); read 20 rows of each new seed file before you trust them; get the recordings
made. To use both: `git merge origin/lane/model-lang` into `lane/model` (it already contains `lane/model-upgrade`;
conflicts in `context/*.md`: keep both sides). The "how" sections below for upgrades 3 and 4 describe what the
branch does.

### Upgrade 3: German and French (how)

- New seed files `model/seed/lang_train.jsonl` and `lang_test.jsonl` (same row format), added to the file list in
  `build_distil.py` as group `lang`. About 40 train and 30 test rows, split evenly between German and French,
  covering every tool, a few two-command sentences, emergencies (only stated fields) and no-tool cases. Write them
  as WhisperKit would: lower case, little punctuation, Swiss place names as people say them ("hörnlihütte",
  "cervin", "gornergrat").
- `task_description`: say the transcript may be English, German or French, that every value is the canonical
  enum value whatever the language, and that the no-tool reply is always the English sentence.
- `config.yaml`: a third mutator `language` with values "a transcript in English", "a transcript in German",
  "a transcript in French", weights `[4, 2, 2]`; one validator reason: "a place, route, layer or other value is not
  the canonical enum value, whatever the language of the message".
- WhisperKit: the app must transcribe with language detection on (not forced English). Tell the iOS lane.

### Upgrade 4: the real-recordings test (how)

- Pick about 40 commands that cover every tool, two-command sentences, emergencies, misheard names, German and
  French. Two or three teammates each speak them on the phone or laptop, ideally outside or with wind noise,
  some with gloves on (short commands).
- Run them through WhisperKit `openai_whisper-base` (the app's model), and save the transcripts with the expected
  calls in `model/seed/recorded_test.jsonl` (group `recorded`, test split only, never trained on). Keep the audio
  out of git; note who recorded what in the run log.
- Report it as its own row on the slide: "real spoken commands, outdoors".
- It doesn't block training: it only has to exist before the final scores. If time is short, record 20.

### Then, before the new upload

- `python3 model/build_distil.py` (it checks every call against the schema and duplicates across splits).
- `model/seed/test.jsonl` (the team's hand-written 50) stays frozen; the new test files are added next to it, and
  every score is also reported per group.
- **Re-measure the base models on the new test set** before training (llama.cpp, `model/eval_local.py --label
  base-2B-v2` and `base-0.8B-v2`). The old numbers (0.78 / 0.50) only cover the 50.

## 0. Read first, in this order

1. `context/BRIEF.md`: what we build and the track requirement.
2. `context/DECISIONS.md`: decisions already made. Don't reopen them; ask a human if one looks wrong.
3. `context/TASKS.md`: the model row. Update it as you go.
4. `context/CONTRACT.md` and `shared/tools.json`: the tools.
5. `context/SETUP.md`, "Saturday morning, in this order", steps 2 and 3.
6. `hackathon.md`: the whole file. It is the source for every setting below.
7. `model/distil/`, `model/seed/`, `model/build_distil.py`, `model/eval_local.py`, `model/results.jsonl`,
   `model/tools/` (merge.py, score_local.py, agent_loop.py), and your run log.

## 1. What the model does

Input: a speech-recognition transcript (WhisperKit), lower-case, little punctuation, filler words, misheard place
names, in English, German or French.
Output: **one tool call, or two** when the user asks for two separate things, with nothing else; or, when no tool
fits, exactly the sentence "I can help with the map, the avalanche bulletin, terrain and emergencies."

The 13 tools (all arguments are enums or fixed types; distil scores with exact `tool_call_equivalence`):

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
| `get_hazard_advice` | `hazard` (enum in `shared/tools.json`) |
| `get_first_aid` | `condition` (enum) |
| `get_gear_fix` | `item` (enum), optional `problem` (enum) |
| `get_my_position` | `info`: location, coordinates, heading |
| `get_alpine_info` | `topic`: level_1_low … level_5_very_high, new_snow, wind_slab, persistent_weak_layers, wet_snow, gliding_snow, aspects_elevations, slope_angle, bulletin_times, remote_triggering, avalanche_sizes, alpine_distress_signal, helicopter_signals, rescue_numbers, avalanche_transceiver, glacier_travel_gear, other |

The rules the model must learn (in `task_description`):
1. Map place and route names to the canonical enum, even when misspelled, misheard or in German or French
   ("hornli" → Hörnli hut, "Cervino" → Matterhorn, "Glacier Paradise" → Klein Matterhorn). "Here", "where I am",
   "this slope" or no place → `my_position`.
2. Asking **about** avalanche danger → `get_avalanche_forecast`; asking to **see** it on the map → `set_layer
   avalanche`. Asking about steepness, altitude or aspect → `get_terrain_info`; asking to **see** steep slopes →
   `set_layer slope`.
3. Anything happening now that is life-threatening or getting worse → `create_emergency_report`, always alone.
   Fill **only** fields the speaker stated or clearly implied (your v2 rules on casualties, group_size, conscious,
   breathing). Never invent a value.
4. Looking at or checking something with the camera → `analyze_camera`.
5. How to recognise or deal with a hazard → `get_hazard_advice`; a minor or stable injury, own mild symptoms or a
   first-aid technique → `get_first_aid`; broken, lost or failing gear → `get_gear_fix`.
6. Where am I, my coordinates, which way am I facing → `get_my_position` (showing me on the map stays `fly_to
   my_position`; my altitude stays `get_terrain_info`). What a danger level, avalanche problem, signal, rescue
   number, transceiver or glacier gear means → `get_alpine_info` (today's bulletin stays `get_avalanche_forecast`).
7. Two separate requests in one sentence → two calls, in the order said.
8. Nothing fits (weather, small talk, general questions) → the fixed sentence, no tool.

**Not this model's job:** reading photos, or writing advice. The app reads stored, checked text for every lookup.

## 2. Decisions already made (don't reopen)

- Students (updated 28 Nov, phone only): every specialist is a LoRA adapter on ONE shared Qwen3.5-2B base that runs on the **iPhone 16 Pro (A18 Pro, 8 GB)**, offline, with the vision image part (mmproj). Qwen3.5-0.8B versions of each specialist are trained too, as the fallback if the 2B stack doesn't fit or is too slow on the phone, and their lift is reported the same way.
- Teacher and judge: `zai.glm-5.3-low-thinking` (never change the judge).
- `model/seed/test.jsonl` (50 hand-written rows) is frozen; never train on any test file.
- Don't train on lane/prep's old upload `b01c48d5…` or `c14bb11a`.
- Never write "safe", "safely" or "safety" in anything the app says.
- Price every job with `--dry-run` and get Wiktor's yes before paid jobs. The account runs one job at a time
  until funds are added, so 2B trains before 0.8B.

## 3. Settings (`model/distil/config.yaml`; check, don't change without a reason)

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
  max_tool_calls_per_turn: 2         # was 1; two commands per sentence
```
Leave everything else at the platform default (teacher_temperature 0.7, lora_r 64, linear scheduler,
max_completion_length 2048) unless a log or the errors point at it.

**Mutators** (they decide the mix of the 1,500 generated rows; weight the costly cases up):
- `tool`: one value per tool, plus no tool, plus "two separate actions in one sentence";
  weights `[3,3,2,2,3,2,1,4,1,3,3,3,2,2,2]` (set_layer, fly_to, set_view, show_route, avalanche forecast, terrain,
  camera, emergency, no tool, hazard advice, first aid, gear fix, my position, alpine info, two calls).
- `speech`: clean; filler words and no punctuation; misspelled or anglicised place name; short gloved command of
  1–4 words; weights `[2,2,2,1]`. Add "a Swiss place name garbled by speech recognition (hunley heart, bright or)".
- `language`: English, German, French, weights `[4,2,2]`.

**Validator** (`synthgen.validation_instructions`) re-derives the right calls and rejects a row if: (1) a tool
differs; (2) a place or route isn't the canonical enum, or a named place was swapped with my_position; (3) an
emergency field wasn't stated or clearly implied; (4) avalanche questions went to set_layer or map requests to
get_avalanche_forecast; (5) a no-tool message got a call or anything but the exact sentence; (6) two calls for one
request, one call for two requests, more than two calls, the wrong order, an emergency combined with another call,
or text next to the calls; (7) a hazard, first-aid or gear request missed its lookup tool or its value doesn't fit;
(8) something life-threatening now went to a lookup tool instead of create_emergency_report; (9) position questions
missed get_my_position, or showing me on the map missed fly_to my_position; (10) knowledge questions missed
get_alpine_info, or today's bulletin missed get_avalanche_forecast; plus the language reason above.

**Which prompt to change, when** (hackathon.md):
- System prompt (`task_description`): only during teacher rounds, then frozen. Changing it later voids every score.
- Generation prompt, validator, mutators: any time; they only affect rows generated afterwards. Change the
  generation prompt and a matching validator reason together, as one change.
- Judge rubric: never after the freeze.

## 4. Base scores to beat

`model/results.jsonl`, base models served with llama.cpp, on the team's 50:

| Model | Exact match | Tool name | Weakest |
|---|---|---|---|
| base Qwen3.5-2B Q4_K_M | 0.78 | 0.92 | emergency 4/9, set_view 2/5, fly_to 5/7 |
| base Qwen3.5-0.8B Q8_0 | 0.50 | 0.62 | emergency 0/9, set_view 0/5, set_layer 3/7 |

Re-measure both on the new full test set before training (see "Then, before the new upload"). The base models
invent emergency details (`casualties: 0`, `breathing: true`); fixing that is our clearest win to show.

## 5. Order of work (stop at every **checkpoint** and show Wiktor)

1. Upgrades 1, 2, 3 and 5 and the rebuild (above). **Checkpoint:** row counts per group, 20 rows of each new file read.
2. `distil whoami`, `distil billing balance`.
3. **Upload** the rebuilt `model/distil` as a new root Dataset (`distil dataset create --data model/distil`).
   `ECONNRESET` → run it again.
4. **Teacher check** on the new root: two runs, one after the other. **Checkpoint:** read every wrong answer:
   - a convention the prompt never states → one short rule in `task_description`
   - a hard case → one or two short examples from the seed rows (never from a test set)
   - the test label is wrong → note it in the run log; don't change the frozen 50
   - style or tone → leave it
   Another round only if it helps by more than the noise; at most 3. **Freeze the best round, not the last.**
5. **Smoke 128 rows.** **Checkpoint:** read 15–20 rows; count the mix (tools, two calls, languages) against the
   test set. Fix mutators or validator and smoke again if needed.
6. **Price** the 1,500-row generation with `--dry-run`. **Checkpoint:** say the price; Wiktor says yes. Generate
   (`distil dataset generate-synthetic-data-train <id>`, then `distil dataset status`).
7. **Price** the training with `distil slm create-from-dataset ... --dry-run`. **Checkpoint:** say the price. Train
   Qwen3.5-2B first, then Qwen3.5-0.8B on the same Dataset (about 30 minutes for 2B, evaluation included). Start
   long jobs before breaks. A job cancelled within 30 minutes, or a failed job, is refunded.
   Out of GPU memory: halve the batch, double the accumulation; then `tuning.memory_optimized_training: 1`.
8. **Metrics:** `distil slm metrics <id>`, `distil slm status/logs`. **Checkpoint:** student vs teacher vs base,
   per tool and per group.
9. **Run it on the laptop** (SETUP.md step 3; do it once on Saturday evening with iteration 1):
   ```sh
   A=~/summit-assets; V=model/.venv/bin/python
   distil slm download --destination my-model <slm-id> && tar -xf my-model/model.tar -C my-model
   $V model/tools/merge.py my-model my-model-merged
   $V $A/tools/llama.cpp-src/convert_hf_to_gguf.py my-model-merged --outfile my-model-f16.gguf --outtype f16
   llama-quantize my-model-f16.gguf my-model.gguf Q4_K_M        # Q8_0 for the 0.8B
   llama-server -m my-model.gguf --jinja --port 8080 --chat-template-kwargs '{"enable_thinking": false}'
   python3 model/eval_local.py --label tuned-2B-it1             # appends to model/results.jsonl, per group
   $V model/tools/score_local.py model/distil                    # distil's own local exact-match check
   rm -rf my-model-merged my-model-f16.gguf                      # frees ~5 GB
   ```
   venv if missing: `uv venv --python 3.12 model/.venv && uv pip install --python model/.venv/bin/python torch
   transformers peft accelerate openai gguf`. Needs about 15 GB free for a 2B. `NoMatchingPeftModuleError` on
   merge: Qwen3.5 is a vision-language model; `merge.py` already loads the right class. Always send the trained
   system prompt. Test once with Wi-Fi **off**. GGUF files stay **out of git**; share them with the iOS lane by
   AirDrop or USB, and record each file's name, size and median latency.

## 6. Iterate (4–6 iterations fit before Sunday morning, about 1–1.5 hours each)

After each training run the error analysis, show Wiktor the biggest failure mode, and change **one** thing:

| What the errors show | Change |
|---|---|
| student wrong where the teacher is right, in one kind of input | top up 300–700 rows aimed at it (a new mutator value, weighted up) |
| a bad habit copied from the data, or a kind of input the rows never show | generation prompt + matching validator reason, then top up |
| close to the teacher, no clear pattern | a bigger student, or one more epoch |
| the teacher is wrong too | frozen prompt or test labels: tell the team; don't change them |

Training data only grows (add rows, never replace), 3,000 rows at most. Smoke 128 rows before every generation;
`--dry-run` and say the price before every job.

**Stop** when the student matches or beats the teacher within the noise, two iterations in a row don't improve it,
the budget is spent, or the next training wouldn't finish before Sunday morning.

## 7. What "done" means

Wiktor's two criteria come first (28 Nov):

1. **Lift over the untrained base model** is the headline. For every specialist (router, controller, emergency,
   knowledge, vision interpreter) and end to end through the router, report base vs fine-tuned on the same
   held-out test set, with the same quantization and the same runtime (llama.cpp, same GGUF settings).
   Re-measure the base on the current test sets so the comparison is fair. `distil slm metrics` (base vs tuned
   on distil's servers) is the first reading; the llama.cpp re-measurement on the Mac and on the phone is the
   number for the slide. The teacher and cloud-model comparison stays, below the lift.
2. **It runs on an iPhone 16 Pro (A18 Pro, 8 GB), offline**, proven on the device, not only on the Mac: the
   whole stack loaded together (base GGUF + adapters + mmproj), file sizes, peak memory, tokens per second, time
   to first token and end-to-end latency per request, with Wi-Fi off. If the 2B stack doesn't fit or is too slow,
   say so early and switch to the 0.8B students, with their lift.

Also:
- Each student **matches or beats its teacher** where it can (distil's target; never call the teacher's score
  a limit).
- The pitch slide uses **only measured numbers** (`model/results.jsonl`, `model/specialists/LOG.md`, `distil slm
  metrics`, the on-device measurements): base vs tuned per specialist and end to end, then the teacher, per test
  group (team 50, languages, two-command sentences, real recordings), latency and file size on the iPhone, plus
  one iteration that worked and one that didn't. The vision describer is presented as an open-source model used
  as is, not something we trained.

## 8. Bookkeeping (AGENTS.md)

- Small commits on `lane/model`; shared files (`shared/tools.json`, `context/CONTRACT.md`) in small separate commits.
- Run log `model/summit-voice/log.md`: every ID, price and score, and every skipped step.
- New decisions: one line in `context/DECISIONS.md`. Update the model row in `context/TASKS.md`. When you stop: a
  handoff in `context/handoffs/YYYY-MM-DD-HHMM-model.md`.
- No secrets in git (`.env.local` only). Don't merge to main or spend credits without Wiktor's OK.
- On-site help: the distil labs team (Vineeth, Maciej, Lev), in person or #general on Slack.

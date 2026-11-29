# Specialist models: run log

Architecture: `context/ARCHITECTURE.md` (task router + controller, emergency, knowledge, vision specialists on one
Qwen3.5-2B base). The first single-model attempt and its two teacher rounds are in `model/summit-voice/log.md`;
its round-2 rules (emergency fields, set_view) are carried into the emergency and controller prompts.

Backend: CLI · Teacher and judge: `zai.glm-5.3-low-thinking` · Student: Qwen3.5-2B (shared base)
Budget: ~$600 across the team's accounts (Wiktor, 28 Nov 13:30). Stage 1 = Wiktor's account, $45.40 left
(balance shows $50.00; $4.60 of teacher runs not yet billed). Knowledge and vision go to other accounts.
Built by `model/specialists/build.py` from `model/seed/*` at the commit that adds this file.
Skipped for speed (hackathon.md): blind review of smokes, memory smoke before training.

## Lineage

| # | Entity | Id | Model | What it is | Cost $ | Status |
|---|---|---|---|---|---|---|
| R0 | Dataset (upload) | 64e7330c-29c9-42e8-bf20-8aee1c4466bf | router | 419 train / 292 test, labels, job description v1 | 0 | done |
| E0 | Dataset (upload) | f180de59-df53-45b4-9467-7741711b63bc | emergency | 34 train / 23 test, 1 tool, v1 | 0 | done |
| C0 | Dataset (upload) | 8c7f47ce-9ee7-461d-982d-130b5e07b108 | controller | 129 train / 82 test, 5 tools incl. trace_route, v1 | 0 | done |
| R1 | Dataset (upload) | 7573b7a4-f992-476c-a3d5-fe0a78933bcf | router | same rows, job description v2 (frozen) | 0 | done |
| E1 | Dataset (upload) | 2a6d1d9f-d750-4918-8640-a0df0083c5d0 | emergency | same rows, job description v2 (frozen) | 0 | done |
| C1 | Dataset (upload) | 9aeb2f8d-fe2f-401a-8421-f1f028be6d1f | controller | same rows, job description v2 (frozen) | 0 | done |
| R2 | Dataset (filtered upload) | 7a23b3b6-17b4-458c-a17d-f0756140e3da | router | full-1 (1,500 generated on R1) filtered: 1,958 train kept of 1,958 | 0.48 | done |
| E2 | Dataset (filtered upload) | 445b815e-51d4-4d70-a933-cc12335387de | emergency | full-1 (1,500 generated on E1) filtered: 1,466 kept of 1,555 (89 text answers dropped) | 8.38 | done |
| C2 | Dataset (filtered upload) | eaa49fe0-e32a-4f5e-9f46-f0dee94ffc95 | controller | full-1 (1,500 generated on C1) filtered: 1,650 kept of 1,653 (3 text answers dropped) | 22.21 | done |
| R3 | Dataset (filtered upload) | 2635ffd4-f95f-4b4e-b0d7-9521cc264c76 | router | R2 + aimed top-up-1 (544 new rows on R2), 2,502 rows, none dropped | 0.22 | done |
| C3 | Dataset (filtered upload) | 3e00568c-6467-426e-b2ae-da45b6794506 | controller | C2 + aimed top-up-1 (555 new rows on C2), 2,203 kept of 2,205 (2 text answers dropped) | 7.51 | done |
| K1 | Dataset (upload) | 74bec900-85f4-420f-8e42-271221bec81c | knowledge | same rows, job description v2 (frozen) | 0 | done |
| K2 | Dataset (filtered upload) | c722978d-4c7c-4734-ad51-d7390ae60883 | knowledge | full-1 (1,500 generated on K1, reweighted mix) filtered: 1,839 kept, none dropped | 55.68 | done |
| K0 | Dataset (upload) | 681351b1-5f2e-4913-9bd9-4502ee84b363 | knowledge | 264 train / 192 test, 7 tools, v1 (on Wiktor's account; re-upload on the knowledge account) | 0 | done |

## Prices (dry runs, 28 Nov 13:35)

| Model | Teacher run | Generate 1,500 | Train (seed rows only) |
|---|---|---|---|
| router | $0.91 | $0.48 | $0.01 |
| emergency | $0.18 | $8.38 | $0.01 |
| controller | $1.48 | $22.21 | $0.08 |
| knowledge | $6.77 | $55.68 | $0.37 |

## Log

- 2026-11-28 13:35: Built and uploaded R0, E0, C0, K0 (free). New seed rows: `model/seed/route_{train,test}.jsonl`
  (16 / 10, written by the model lane for `trace_route`; Wiktor to glance at them). Queued teacher checks on
  Wiktor's account, one after another: router, emergency, controller, run 1 then run 2
  (`queue_teacher.sh`); about $5.14 in all.
- 2026-11-28 13:55: Balance now $200.00 (hackathon credits landed); everything can run on this account, one job
  at a time. Friends' accounts join later (Wiktor signs them in with Google, one step each).
- 2026-11-28 14:00: Teacher round 1 (job description v1), tool_call_equivalence or binary:
  router 0.935 / 0.928 (mean 0.93, noise ±0.01); emergency 0.652 / 0.870 (mean 0.76, noise ±0.22: three run-1
  rows came back as broken tool-call text from the teacher, e.g. `"avalanche</arg_value><arg_key>casualties"`);
  controller run 1 0.927. Misses sorted (hackathon.md):
  - router: conventions never stated (steep-slope locations and "where am I on the map" are controller; known
    route questions are controller; "follow me" is the map; hazards with nobody hurt are knowledge; a fall or
    broken bone now is emergency even when conscious; shopping and food tips are none; camera checks are vision
    alone; question-first two-part order).
  - emergency: injury other for named conditions not in the list (choking, seizure); breathing with difficulty
    stays true; no unstated breathing. Debatable test labels, left as they are: "the other is missing" after an
    avalanche (teacher: buried), "lightning ... not responding" (teacher: injury other), a garbled
    "I sent breathing".
  - controller: extra calls nobody asked for (zoom out on "back to my location", fly_to on "around here",
    slope layer on "how steep is"), dropped second call on "then overview", "path to the monte rosa hut" not
    read as the known route.
  Job description v2 (build.py TASK, no test row quoted): one rule set per model for the above. Round 2 queued
  (`JD=jd-v2 queue_teacher.sh`), about $5.14.
- 2026-11-28 14:20: Vision describer (Qwen3.5-0.8B Q8_0 + mmproj F16, llama-server b12359, as is) on the 25 hazard
  test photos (crevasse 8, serac 6, cornice 6, avalanche debris 5; `~/summit-assets/hazard-photos`), about 0.6 s
  per photo on the Mac. `vision/descriptions_*.jsonl`:
  - A, checklist prompt (lists cracks, overhanging snow, debris...): the model repeats the list for every photo
    (other-class words in 45 of 75 chances). Useless for telling hazards apart.
  - B, neutral ("describe in two or three sentences"): honest but vague; names the deciding feature in 1/25.
  - C, "main thing first": 2/25.
  - D, structured (ground / shapes / people): the first shape named matches the class in 9/25 (chance about 6);
    "overhanging lip of snow" for most photos.
  Finding: the 0.8B describer cannot tell these hazards apart, so a text interpreter after it is capped by it.
  Next: try the shared Qwen3.5-2B base as describer (it is a vision model too; needs the 1.2 GB base + 0.64 GB
  mmproj, Wiktor to approve) before building the interpreter dataset.
- 2026-11-28 14:23: Teacher round 2 (job description v2): router 0.983 / 0.990 (mean 0.99, was 0.93);
  emergency 0.826 / 0.826 (mean 0.83, was 0.76 with ±0.22 noise); controller 0.939 / 0.988 (mean 0.96, was
  0.94). v2 kept and frozen for all three (targets: router 0.99, emergency 0.83, controller 0.96). Emergency rows
  still missed: teacher slips against stated rules (unstated breathing false after "not responding"; conscious
  missing after "okay otherwise"), a lightning strike as incident other (our label: injury, hurt without a
  fall), the garbled "I sent breathing", one broken tool-call output. Within the noise, so no round 3
  (hackathon.md). Uploaded R1 / E1 / C1 with v2 (free) and queued the 128-row smokes (`queue_gen.sh`):
  about $0.04 + $0.72 + $1.90.
- 2026-11-28 14:45: Smokes on R1 / E1 / C1 (about 175 new rows each, not 128; $0.05 / $0.72 / $1.90).
  Read 25 rows of each (`smoke_check.py`, blind review skipped per hackathon.md):
  - router: 0 malformed; all 25 sampled labels right (two-label order, de/fr/it emergencies, camera checks).
    Knowledge 28% of new rows vs 62% of the test set: weights of the two knowledge values 3 -> 4.
  - emergency: 168 of 173 rows one correct-looking call, 24 of 25 sampled follow the v2 rules; 5 rows (3%)
    answer with text ("Emergency report created."); lightning written as incident other (test label and schema:
    injury); messages 23 words vs 11 in the test set.
  - controller: 45 of 175 rows (26%) answer with narration instead of calls ("Flying you to the Hörnli hut
    now.", "I've drawn a walking route ..."); only 1 exact fixed sentence. Failed.
  One change (generation prompt + matching validator reason, hackathon.md): `synthetic_data_generation_instructions`
  for controller / emergency / knowledge ("the assistant turn is only the tool calls, never text"; emergency also
  "a lightning strike that hurt someone is injury", "many messages short and broken"), validator reason "text
  instead of tool calls" (+ lightning for emergency); emergency speech weights [2,2,2,2,1]. The frozen
  task_descriptions are unchanged (checked against jd-v2). Every full run is filtered by `filter_rows.py`
  (drops malformed rows, logs counts) and re-uploaded before training. Queued: controller smoke-2, router full-1
  (1,500), emergency full-1 (1,500); emergency's settings changed after its smoke, so its full run is
  sample-read before training (make-rows "when time runs short").
- 2026-11-28 15:00: controller smoke-2 ($1.90): 0 text answers (was 45 of 175); 19 of 20 sampled rows right
  (one "way to the Hörnli hut" as the Hörnli ridge route). Passed; controller full-1 (1,500, $22.21) queued.
  Router full-1 ($0.48): 1,958 rows, nothing to filter -> R2. Emergency full-1 ($8.38): 89 of 1,555 rows still
  text answers, dropped -> E2 (1,466 rows); sample read (settings changed after its smoke): lightning now
  injury in 52 of 53 rows, 150 messages of 6 words or fewer, fields stated vs left out follow v2; a few debatable
  rows (stove fumes without injury other, "barely answering" as conscious false). Trainings queued on
  Qwen3.5-2B: router on R2, then emergency on E2 (`queue_train.sh`).
- 2026-11-28 15:10: controller full-1 ($22.21): 1,650 of 1,653 rows kept -> C2. trace_route 17% (335 rows, every
  argument mix; 8 of 8 sampled right); fly_to+set_view 18%; fixed sentence only 2% of rows vs 10% of the test
  set: first top-up candidate if the student misses no-map messages. Router training started on R2 ($0.04);
  emergency (E2) and controller (C2) trainings queued behind it.

## Ledger, per model (each on its own frozen test set; scores from `distil slm metrics`, base = Qwen3.5-2B untrained)

| Model | Iteration | Trained on | SLM | Base | Tuned | Teacher | Cost $ |
|---|---|---|---|---|---|---|---|
| router | it1 | R2 (1,958 rows) | ade38438-521a-4748-993e-f695c55d82dc | 0.555 | **0.973** | 0.99 | 0.04 |
| controller | it1 | C2 (1,650 rows) | 067fcce1-ac88-46cc-80b9-5fc899467308 | 0.646 | **0.915** | 0.96 | 0.94 |
| emergency | it1 | E2 (1,466 rows) | 8f459c07-239f-4a41-a5ff-391db4086a76 | 0.174 | **0.870** | 0.83 | 0.33 |
| router | it2 | R3 (2,502 rows) | c77e9857-f8d4-4336-8094-3df8f8131ced | 0.568 | 0.962 (within noise of it1, slightly worse: it1 stays best) | 0.99 | 0.05 |
| router 0.8B | it1 | R2 | 39b0b0f8-e60d-4a5f-bb3a-b17c9ddf066d | 0.216 | **0.942** | 0.99 | 0.02 |
| controller | it2 | C3 (2,203 rows) | a4d62dee-e3f6-461e-9c30-01f6b741706f | 0.646 | **0.963** (= teacher; best) | 0.96 | 1.25 |
| knowledge | it1 | K2 (1,839 rows) | 5f830772-643d-4f81-8895-6f58da506110 | 0.557 | **0.865** | 0.974 | 2.58 |
| router | it3 | R4 (3,027 rows: R3 + balancing top-up-2) | 3dd7fdfd-e0dc-4af9-be79-5816f4e18f36 | 0.521 | **0.976** (best, final) | 0.99 | 0.06 |
| knowledge 0.8B | it1 | K2 | ac3fe6ca-3939-42ab-8003-c51bec5712ab | 0.229 | **0.813** | 0.974 | 1.03 |
| emergency 0.8B | it1 | E2 | 4e45f7dc-a5c1-44ef-94b9-36c4105f34c6 | 0.087 | **0.739** | 0.83 | 0.13 |
| controller 0.8B | it2 | C3 | f1aaf1eb-ba0b-4839-b08d-bf2159865d0b | 0.390 | **0.927** | 0.96 | 0.50 |
| controller 0.8B | it1 | C2 | 2e4fc193-356d-4e20-9232-8b427abe3ee9 | 0.415 | 0.927 | 0.96 | 0.38 |
| emergency | it2a (aimed-1) | 1,951 rows | 2d58349d-93c6-4132-b47c-6b77416955ee | 0.261 | 0.870 (= it1) | 0.83 | 0.43 |
| emergency | it2b (more-1) | 2,425 rows | aff7ba0a-2303-4907-ad6c-102d5f09fc44 | 0.304 | 0.783 (worse: it1 stays) | 0.83 | 0.54 |
| knowledge | it2 (aimed-1, acct 1) | K3 2,598 rows | 72ab352e-f78a-4ce0-8096-0028cc78e69c | 0.604 | 0.854 | 0.974 | 3.64 |
| knowledge | it2b (more-1, acct 2) | 3,343 rows | b4365d51-bd92-4e60-913d-5b32fe5d57b4 | 0.542 | **0.885** (best) | 0.974 | 4.69 |
| vision | it1 | 1,621 rows (acct 2) | a9b8aeb3-6ed9-4ce6-a315-abaec8418079 | 0.166 | **0.867** (generated 188/191, real_photo 21/50) | 0.86 (generated 0.97, real 0.44) | 0.52 |

- 2026-11-28 15:40: Trainings take about 10–15 minutes, not 30. Error analysis (hackathon.md, student wrong
  where the teacher is right = coverage gaps):
  - router it1 (8 of 292 wrong): indirect knowledge questions (a first-aid how-to and a gear complaint -> none;
    "show me" + a first-aid technique -> controller; heading asked in German -> vision), seizure slang ->
    none, steep-slope location -> knowledge, a known-route question -> two labels.
  - controller it1 (7 of 82 wrong): Rothorn read as Rotenboden (2), everyday view words (eye level -> top_down;
    back to my location -> zoom out; "from above" second call dropped; extra overview call), an off/on pair
    swapped.
  One change per model: an aimed top-up (`make_topup.py`, new values of the first mutator at about 75% of the
  weight, wording written fresh, no test row quoted). Smokes queued on R2 and C2.
- 2026-11-28 15:45: emergency it1: base 0.174 -> tuned 0.870, above the teacher's 0.83 (round 2 mean). Wrong: a
  garbled "took a full" (fall) as injury, the garbled "I sent breathing" as breathing true, seizure slang without
  injury other. Student beats the teacher: emergency stops here for this round (hackathon.md stop rule).
  Knowledge teacher check queued on Wiktor's account (2 runs, $13.54) after the top-up smokes.
- 2026-11-28 15:48: top-up smokes on R2 ($0.06) and C2 ($1.93): 183 and 155 new rows, 0 malformed; 14 of 14
  sampled rows right in each, aimed cases included (router: first-aid "show me", gear complaints, emergency
  slang, steep-slope location; controller: Rothorn vs Rotenboden, everyday view words as their own call,
  off/on pairs, "back to my position"). Passed; full top-ups queued (500 rows each on R2 / C2).
- 2026-11-28 15:55: Wiktor (via the orchestration bot): the two criteria above everything are LIFT (fine-tuned vs
  untrained base, same test set, same quantization and runtime, llama.cpp GGUF; per specialist and end to end
  through the router) and running on an iPhone 16 Pro (8 GB) offline, proven on the device. Recorded in
  DECISIONS.md and MODEL-TRAINING.md (main af6cddd). The base vs tuned numbers above are distil's server-side
  evaluation; the llama.cpp re-measurement needs the 2B base GGUF (download waiting for Wiktor's OK).
  Hedge: Qwen3.5-0.8B versions of router / emergency / controller queued on R2 / E2 / C2 (`it1-0.8B`), the
  fallback if the 2B stack doesn't fit or is too slow on the phone. "iPhone aristé" (iPhone 16 Pro) is paired
  with this Mac (Xcode 26.6, iOS SDK 26.5) but was unavailable at 15:50.
- 2026-11-28 15:52: Wiktor's account now accepts several jobs at once (the one-job limit lifted once the
  credits landed). Knowledge teacher round 1 (v1): 0.943 / 0.958 (mean 0.95, noise ±0.01). Misses: get_gear_fix
  with a problem the user never stated (3 rows per run); a bad feeling about the tour and a guard dog on the
  path -> fixed sentence (label: hazard other); "where do we stand so stones don't hit us" -> get_my_position;
  extra calls for a place named in passing; stove fumes in a tent -> hazard other (label: first aid carbon
  monoxide); debatable: a sagging line in glacier snow as snow_bridge (label crevasse), a split bottle as damaged
  (label broken). Job description v2 adds one rule set for these (no test row quoted); round 2 (2 runs,
  $13.54) running in parallel.
- 2026-11-28 15:55: knowledge round 2 run 1 (v2) = 0.974 (v1 mean 0.95). Router top-up-1 ($0.22): 544 new rows,
  nothing to filter -> R3; router it2 training on R3 started (runs in parallel with the other jobs).
- 2026-11-28 15:56: knowledge round 2 (v2): 0.974 / 0.974 (mean 0.974, was 0.95): kept and frozen, target 0.97.
  Left: a sagging snow line as snow_bridge (label crevasse), a heat wave as wet_snow_glide (label sun_heat), vague
  gear trouble still given a problem (one invented value "other"), "gps position" as location (label
  coordinates), a smashed screen as broken (label damaged). K1 uploaded; smoke-1 (128) queued.
- 2026-11-28 16:00: controller top-up-1 ($7.51) -> C3 (2,203 rows); controller it2 training on C3 started.
- 2026-11-28 16:05: knowledge smoke-1 on K1 ($4.76): 200 new rows, 0 malformed (the no-text instruction works);
  22 of 22 sampled rows right (de/fr/it, two questions, the map part of a mixed sentence left out). Mix off vs the
  test set: avalanche forecast 25% of new rows (test 8%), first aid 9% (test 27%), alpine info 3% (test 8%).
  Tool weights [3,2,3,3,3,2,2,2,1,1] -> [1,1,4,5,4,2,3,1,1,1]; prompt unchanged. Full run (1,500, about $55.68)
  queued without a second smoke (a weight change only; the full run's mix is checked before training).
- 2026-11-28 16:15: knowledge full-1 ($55.68) -> K2 (1,839 rows, nothing to filter). Mix of the new rows now
  first aid 22% / hazard 17% / gear 13% / alpine 11% / forecast 10% / terrain 8% / position 7% (test: 27 / 25 /
  18 / 8 / 8 / 6 / 4). 12 of 12 sampled rows right. Trainings on K2 started: 2B (it1-2B) and the 0.8B fallback.
- 2026-11-28 16:20: router it2 (on R3): 0.962 vs it1 0.973; base measured 0.568 this time (0.555 before), so the
  evaluation noise is about ±0.01: within the noise, it1 stays best. The aimed errors were fixed, but the top-up
  (58% knowledge rows) pulled general questions (calories, which ice axe, "who are you") and two map phrases
  ("where am I on the map", "further away ...") into knowledge. Router 0.8B fallback: 0.216 -> 0.942.
  Next (one change): a balancing top-up-2 on R3 aimed at none vs knowledge, map phrases, two map requests as one
  controller label, own mild symptoms as knowledge. Smoke queued ($0.06).
- 2026-11-28 16:30: controller it2 (on C3): 0.915 -> 0.963, equal to the teacher (0.963): best, stop rule met.
  Every aimed error fixed (Rothorn, eye level, off/on, back to my position). Left (3 of 82): "make it bigger" as
  zoom out, "from above" second call still dropped, one Italian route request as a known route.
- 2026-11-28 16:40: Wiktor (via the bot): credits are not the limit; run jobs side by side, buy lift (larger
  runs, two alternative top-ups, 2B and 0.8B for every specialist); jobs up to $60 each without asking.
  Started in parallel: controller 0.8B on C3 (it2-0.8B); emergency alternative A (aimed-1: 500 rows aimed at
  misheard words, slang, lightning, very short messages) and B (more-1: 1,000 rows of the usual mix), each
  filtered and trained (it2a / it2b), the better one kept. Adapters downloaded for the iOS engine:
  ~/summit-assets/models/adapters/{router-it1-2B,controller-it2-2B,emergency-it1-2B} (PEFT LoRA r64/alpha 64,
  F32, 167 MB; q/k/v/o of the 6 full-attention layers + gate/up/down of all 24 MLP layers).
- 2026-11-28 16:45: vision interpreter (`vision/build_vision.py`): input = said / describer output / near, goal,
  came from / today's danger; output = one assess_hazards call; conventions in the task description (hazard
  from the first shape named; level avoid for crevasse, cornice, serac, avalanche, rockfall; go_around to the
  goal, else turn_back to where they came from; avalanche at danger 4-5 turn_back; whiteout wait). 20 train
  seeds written by hand. Test group real_photo: the 25 photos x 2 contexts, labelled with the photo's TRUE class
  (measures the whole camera path; the 0.8B describer caps it). Uploaded V0; generating a second test group
  (150 rows, $1.25) to measure the interpreter itself.
- 2026-11-28 16:40: knowledge it1 (2B on K2): 0.557 -> 0.865, teacher 0.974: the biggest gap. 26 of 192 wrong:
  invented enum values (windswept_snow, "hot weather", smashed, fever, burial, a made-up tool), near-miss values
  in the long enums (snow_bridge over-picked 4x, pressure bandage -> sprain, beacon -> headlamp, GPS watch ->
  phone), tool mix-ups (caught in an avalanche -> gear fix, transceiver test -> first aid, glacier kit -> fixed
  sentence). Coverage gap (teacher right): aimed top-up aimed-1 on K2, 700 rows spread evenly over every enum
  value + confusable neighbours (about $26), then 2B and 0.8B retrains (it2).
  Budget: by dry-run prices about $165 of Wiktor's $200 is committed (balance shows $193.14: billing lags);
  asked the coordinator for a friend's account or funds before the larger knowledge run ($56).
- 2026-11-28 16:41: Wiktor approved the four downloads (2B Q4_K_M GGUF, 2B mmproj, llama.cpp source b12359, a
  Python venv) and a friend's distil account. Downloads running to ~/summit-assets/models/base-2B/ and
  ~/summit-assets/tools/{llama.cpp-src,venv}. Friend sign-in started in its own profile
  (~/.config/distil-profiles/friend1, browser opening blocked so Wiktor's browser can't confirm it); the code
  was sent to the coordinator (msg_d66cbd6199be).
- 2026-11-28 16:42: vision test generation ($1.25) -> V0t 4fd74dd9-a78a-41bf-8dc8-1059e783b342: 241 test rows =
  50 real_photo + 191 generated (every hazard; avalanche 26%, crevasse 18%; actions turn_back 38%, go_around
  34%, continue 20%, wait 8%); 6 of 6 sampled generated rows follow the rules. The generated group was written
  by the teacher, so the teacher's own score on it is flattering; base vs tuned is still a fair comparison, and
  real_photo stays the honest camera-path measure. Teacher check on V0t queued (2 runs, $3.28 each).
- 2026-11-28 16:45: llama.cpp converter works for Qwen3.5 LoRA: convert_lora_to_gguf.py (b12359, base config from
  Qwen/Qwen3.5-2B) -> 87.3 MB F16 GGUF LoRA, 192 tensors (blk.N.attn_q/k/v/output on the 6 full-attention
  layers, blk.N.ffn_gate/up/down on all 24). ~/summit-assets/models/adapters-gguf/{router-it1,controller-it2,
  emergency-it1}-2B-f16.gguf.
- 2026-11-28 16:47: router it3 (on R4 = R3 + 525 balancing rows, $0.22 + $0.06): 0.976, base 0.521 this run. it2 and
  it3 are both within the noise of it1 (0.973): plateau, router stops; it3 is the final router. Left: four
  knowledge questions about conditions read as none, the guard dog as vision, seizure slang, steep-slope location.
- 2026-11-28 16:47: account 2 signed in (profile ~/.config/distil-profiles/friend1): Wiktor's own second distil
  account (wiktor.k...@gmail.com, $200), not a friend's; the coordinator said use it. Account 1 is about used up by
  dry-run prices, so new jobs go to account 2. Knowledge alternative B on account 2: K2 copied (6ac98248...),
  +1,500 rows of the usual mix ($55.99), then 2B and 0.8B (it2b-*); alternative A (aimed-1, 700 rows) runs on
  account 1; the better one is kept.
- 2026-11-28 16:48: vision teacher round 1 (v1) on V0t: run 1 real_photo 21/50, generated 174/191; run 2 21/50,
  177/191 (overall 0.809 / 0.822). Generated misses: go_around with no goal (rule: turn_back), a reroute on a
  caution hazard. Rule 3 rewritten (v2: "goal none -> turn_back, never go_around"; caution -> no reroute_to).
  Full vision set (20 seeds, 241 test rows) uploaded to account 2 as V1 1c680ef4-70fd-48ed-8f6d-a6c0062cef4e;
  round 2 (2 runs, about $6.56) running there. real_photo stays capped by the 0.8B describer (about 0.42).
- 2026-11-28 16:49: emergency alternative B upload hit a TLS error ("EPROTO"); generation and filter were done
  (2,425 kept of 2,494, 69 text answers dropped); upload and training retried.
- 2026-11-28 16:55: adapters switch per request in llama.cpp (b12359) on ONE Q4_K_M base: llama-server with
  --lora-init-without-apply and three adapters (router-it3, controller-it2, emergency-it1); each request sets every
  adapter's scale (all 0 = base, one at 1 = that specialist). Router with its adapter answered in 0.43 s at 104
  tokens/s on the Mac. Lift batch running: base vs tuned per specialist + end to end through the router
  (`eval_llama.py`, results in model/specialists/results.jsonl).
- 2026-11-28 16:56: vision teacher round 2 (v2) on account 2: real_photo 22/50 + generated 185/191 and 186/191
  (overall 0.859 / 0.863, was 0.81 / 0.82): kept and frozen. Targets: generated 0.97, real_photo 0.44 (describer-
  capped). V1 (account 2) already carries v2; vision smoke-1 queued there.
- 2026-11-28 16:58: 0.8B fallbacks: router 0.216 -> 0.942, knowledge 0.229 -> 0.813, emergency 0.087 -> 0.739.
  Knowledge aimed-1 ($26.13, account 1): 2,598 rows kept of 2,598 -> K3; it2-2B and it2-0.8B training.
  llama.cpp lift so far (Q4_K_M, same runtime as the phone): router base 0.654 -> tuned 0.976 (0.05 s median per
  request with the system prompt cached); controller base 0.683.

## Lift on the phone's runtime (llama.cpp b12359, Qwen3.5-2B Q4_K_M, one base + LoRA adapters switched per request)

Measured on the Mac with `eval_llama.py` (same prompts, same test sets, temperature 0); `results.jsonl` has every run.

| Model | Base | Fine-tuned | Test rows | Median latency (Mac) |
|---|---|---|---|---|
| router | 0.654 | **0.976** (it3) | 292 | 0.05 s |
| controller | 0.683 | **0.976** (it2) | 82 | 0.32 s |
| emergency | 0.348 | **0.826** (it1) | 23 | 0.62 s |
| knowledge | 0.589 | **0.906** (it1; it2b scores 0.880 here) | 192 | 0.69 s |
| vision interpreter | 0.282 | **0.867** (it1; real photos 6/50 -> 21/50, generated 62/191 -> 188/191) | 241 | 1.09 s |
| **end to end through the router** | **0.449** (every model base) | **0.904** (all four tuned) | 292 seed test rows | 1.03 s |

- 2026-11-28 17:00: vision smoke-1 (account 2, $1.05): 213 new rows, 0 of 212 break the rules for their own hazard,
  212 / 213 in the four-line format, every hazard present. Generation prompt now pins canonical English place
  names in the context lines (some rows used Petit Cervin / Hörnlihütte); filter_rows knows the vision model.
  Vision full-1 (1,500, about $12) queued on account 2, then 2B and 0.8B. Knowledge it1 adapter converted; a second
  lift batch measures knowledge and end to end with all four adapters.
- 2026-11-28 17:10: emergency it2a (aimed-1, 500 rows on E2 -> 1,951 kept, $2.92): 0.870, same as it1 (base 0.261
  this run): no gain on 23 test rows. Emergency it2b (more-1, 1,000 rows -> 2,425 kept, $5.83) training.
  Knowledge A (aimed-1, account 1) -> K3 2,598 rows, it2-2B ($3.64) + it2-0.8B ($1.46) training. Knowledge B
  (more-1, account 2, $55.99) -> 3,343 kept of 3,347, it2b-2B ($4.69) + it2b-0.8B ($1.88) training. Vision full-1
  (account 2, about $12) -> 1,621 kept of 1,621, it1-2B ($0.52) + it1-0.8B ($0.21) training.
- 2026-11-28 17:05: the llama-server for the second lift batch was stopped from outside mid-run (two interrupts,
  then a Metal assert during shutdown; not a model problem). End to end so far, llama.cpp Q4: every model base 0.449
  (team 36/50) -> router + controller + emergency tuned, knowledge base 0.719 (team 45/50, two-call 12/16, lang
  27/33, route 10/10). Knowledge base 0.589 on its 192 rows. Rerun on port 8093 with all four adapters running.
- 2026-11-28 17:15: end to end on llama.cpp with all four adapters: 0.449 -> 0.904 (team 36/50 -> 49/50, two-call
  5 -> 15 of 16, lang 18 -> 32 of 33, info 12 -> 19 of 20, route 5 -> 10 of 10, lookup 55 -> 139 of 163). Knowledge
  0.589 -> 0.906 on its own. Controller 0.8B it2 (C3): 0.390 -> 0.927. Numbers sent to the coordinator.
- 2026-11-28 17:12 (ios-engine worker, reported by the coordinator): first on-device run on the iPhone 16 Pro: the full
  2B stack loads, peak 1.2 GB with about 2.2 GB headroom, 12 tokens/s decode, all 8 test sentences valid; 5-25 s per
  request because the ~2,000-token system prompt is re-read every time; the engine is adding a per-role prompt cache.
  Model-lane advice sent: keep the trained prompts and tool order exactly (cache them per role with the adapter
  applied), cap max_tokens per role, thinking off, temperature 0; next levers if decode stays slow: merged Q4_K_M
  GGUF per specialist (no runtime LoRA; LoRA costs 10-20% decode on the Mac), then the 0.8B students.
- 2026-11-28 17:35: alternatives decided (distil's evaluation): knowledge B (more data, account 2) 0.885 beats it1
  0.865 and A (aimed) 0.854 -> knowledge it2b is the knowledge model. Emergency A 0.870 (= it1) and B 0.783 (worse)
  -> emergency it1 stays. Controller 0.8B: 0.927 on C2 and on C3. Knowledge it2b converted
  (adapters-gguf/knowledge-it2b-2B-f16.gguf); llama.cpp lift and the final end to end re-measured with it.
- 2026-11-28 17:40: vision interpreter it1 (2B, account 2): base 0.166 -> tuned 0.867 on 241 test rows. Generated
  descriptions 188/191 (0.98, above the teacher's 0.97); real photos 21/50 (0.42, teacher 0.44): the 0.8B describer
  caps that group, not the interpreter. Adapter converted: adapters-gguf/vision-it1-2B-f16.gguf.
- 2026-11-28 17:40: on llama.cpp, knowledge it2b scores 0.880 vs it1 0.906 (distil said the opposite: 0.885 vs
  0.865; the two evaluations differ by about ±0.02-0.04). Lift is judged on the phone's runtime (criterion 1),
  so knowledge it1 ships; end to end 0.904 with it1 vs 0.887 with it2b. Shipped set: router-it3, controller-it2,
  emergency-it1, knowledge-it1, vision-it1 (adapters-gguf/). Final table sent to the coordinator as the pitch
  slide numbers; the earlier "it2b replaces it1" message was corrected in the same reply.
- 2026-11-28 17:45: vision on llama.cpp: base 0.282 -> tuned 0.867 (real_photo 6/50 -> 21/50, generated 62/191 ->
  188/191), same tuned score as distil's evaluation. model/specialists/RESULTS.md written for the pitch lane.
- 2026-11-28 18:00: Wiktor: "make sure all these models are MLX"; combining them into one model declined (his OK at
  17:55: it would cost lift for no real saving). MLX lift setup: mlx 0.32.5 / mlx-lm 0.32.2 / mlx-vlm 0.8.1 in the
  tools venv; base mlx-community/Qwen3.5-2B-4bit (1.6 GB, ~/summit-assets/models/mlx/); the five final PEFT
  adapters loaded as SummitCore's PEFTRemap.swift does (layers.N.<rest> match, A/B transposed, scale alpha/r =
  1.0; 96 modules matched per adapter). `eval_mlx.py` reuses eval_llama.py's test sets and scoring; three
  processes in parallel (router + e2e base; knowledge, controller, emergency; vision + e2e tuned). MLX describer
  (mlx-community/Qwen3.5-0.8B-4bit, 622 MB, mlx-vlm) on the 25 photos: `vision/describe_mlx.py`.
- 2026-11-28 18:32: MLX lift (eval_mlx.py, mlx-community/Qwen3.5-2B-4bit + the five PEFT adapters as PEFTRemap.swift
  loads them): router 0.435 -> 0.976, controller 0.549 -> 0.939, emergency 0.174 -> 0.783, knowledge 0.531 -> 0.870,
  vision 0.212 -> 0.880; end to end 0.236 -> 0.870 (team 20/50 -> 47/50). Tuned scores match llama.cpp within a
  few rows (router identical); the untrained MLX 4-bit base is weaker (checked: its misses are real, e.g. invented
  trace_route arguments, not parser errors). MLX describer (0.8B 4-bit, structured prompt): 7/25 (llama.cpp Q8: 9/25);
  a first run used a stale checklist prompt from this worktree, fixed by merging main.
- 2026-11-28 18:45: Wiktor decided the demo runs on MLX. Phone (ios-engine): 4-bit stack + describer peaks 2,880 of
  3,364 MB; 6-bit only fits with the describer unloaded; 8-bit won't fit. Cause analysis for the MLX tuned gap:
  llama.cpp builds a lazy grammar from the tool schemas (enums included) when tools are present
  (common/chat-auto-parser-generator.cpp), MLX has none, so part of the gap may be invalid values, not precision.
  eval_mlx.py: system-prompt prefix cached per (model, adapter); found that Qwen3.5's linear-attention state
  (ArraysCache) is updated in place, so the cache must be deep-copied (shared: 15/24 identical outputs; deep copy:
  22/24, the rest long rambles of the untrained base); --save-preds writes per-row outputs; peak memory reported.
  Running: 6-bit tuned (all five + end to end), then the 4-bit misses for the grammar check. Bases: 4-bit 1,643 MB,
  6-bit 2,091 MB, 8-bit 2,540 MB of weights.
- 2026-11-28 19:10: MLX 6-bit (mlx-community/Qwen3.5-2B-6bit, 2,091 MB weights) fine-tuned: router 0.976, controller
  0.976, emergency 0.826, knowledge 0.917, vision 0.867, end to end 0.911 (team 49/50, lang 33/33): recovers and
  slightly beats llama.cpp Q4_K_M (0.904). Schema-invalid misses: 4-bit 3 of 35 (two invented places/routes in the
  controller, "fever" in knowledge), 6-bit 0 of 22 -> the 4-bit gap is precision, not the missing grammar.
  Recommendation sent: MLX 6-bit if the engine never keeps the 2B and the describer resident together (4-bit
  stack + describer peaked 2,880 of 3,364 MB on the phone; 6-bit adds ~450 MB); else 4-bit + a schema guard;
  mixed 4/6-bit offered. 8-bit not measured (won't fit the phone; 6-bit already matches llama.cpp). Untrained
  6-bit base being measured for the MLX lift headline.
  Hugging Face publish (Wiktor, 18:50): staged at ~/summit-assets/hf-staging/summit-adapters with the licence files
  and a model card; blocked on a Hugging Face login on this Mac; `publish_hf.py` ready. distil's R&D licence allows
  public distribution for non-commercial R&D (2.3) if the base licence is passed on (2.5); territory US + EEA (2.2).
- 2026-11-28 19:20: MLX 6-bit untrained base: router 0.630, controller 0.707, emergency 0.261, knowledge 0.625, vision
  0.191, end to end 0.432 (team 35/50) -> fine-tuned end to end 0.911 (team 49/50). RESULTS.md now leads with the MLX
  6-bit lift (demo runtime), llama.cpp and MLX 4-bit as comparison. Found: 632 MB of every mlx-community Qwen3.5-2B
  base is the unquantized vision tower, unused by our app (the describer is the 0.8B; mlx-lm loads only the 694
  language tensors). Text-only copies built: Qwen3.5-2B-6bit-text (1,529,724,775 bytes) and Qwen3.5-2B-4bit-text
  (1,059,405,135 bytes) in ~/summit-assets/models/mlx/; the text-only 6-bit is smaller than the full 4-bit the phone
  ran. Mixed 4/6-bit hedge (mlx_lm.convert --quant-predicate mixed_4_6 from mlx-community/Qwen3.5-2B-bf16): text-only,
  1,097,678,063 bytes; measuring.
- 2026-11-28 19:45: mixed 4/6-bit (1,097,678,063 bytes): router 0.979, controller 0.939, emergency 0.826, knowledge
  0.859, vision 0.880, end to end 0.870 (untrained 0.264): same as plain 4-bit, so no hedge value. Recommendation:
  text-only 6-bit (0.911), then full 6-bit with the describer swap, then 4-bit text-only + schema guard. A first
  vision run hit a Metal out-of-memory while Blender rendered; retried.
- 2026-11-28 19:55: PAUSED by Wiktor. Hugging Face publish finished: private repo riripatate/summit-adapters, revision
  cd0ae98bb796e72f4ad3642b226eab57dfa02590. Config change kept as model/specialists/hf-config.patch (not pushed, per the
  pause). No process left running. Handoff: context/handoffs/2026-11-28-1955-model.md.
- 2026-11-28 22:06: RESUMED (Wiktor, 21:55). Staged folder audited (19 files, nothing private). publish_hf.py re-run: no
  change, private repo riripatate/summit-adapters stays at cd0ae98bb796e72f4ad3642b226eab57dfa02590. HF API check 15/15
  (size + sha256); summit-models downloaded all ten adapters. Config pushed to main 4c7020e (only the ten adapter
  sources); check_routing.py ok. Handoff: context/handoffs/2026-11-28-2206-model.md.
- 2026-11-28 22:15: 2B as the photo describer (Wiktor 21:55: measure, nothing changes on the phone). Same prompt, 25
  photos; camera path through vision-it1 on llama.cpp Q4_K_M (`vision/camera_path.py`, 50 rows; the 0.8B baseline
  reproduces 21/50). First-shape score / camera exact / right action / real hazard with no warning:
  0.8B Q8 llama.cpp 9/25, 21/50, 48/50, 2/50 (shipped); 2B Q4_K_M + mmproj llama.cpp 5/25, 12/50, 31/50, 19/50;
  2B 4-bit MLX 9/25, 16/50, 31/50, 18/50; 0.8B 4-bit MLX 7/25, 15/50, 41/50, 7/50. The 2B often answers
  "shapes: none". Verdict: keep the 0.8B. Mac memory: 2B + projector + 5 adapters in one llama-server 2,752 MB; MLX
  2B 4-bit describer alone peak 2.97 GB; about 1 s per photo (0.8B 0.3-0.6 s). The describer request now sets
  every adapter's scale to 0 (llama-server reports --lora-init-without-apply adapters at scale 1).
- 2026-11-28 23:15: OVERNIGHT MANDATE (Wiktor 22:30, via the coordinator): via/avoid controller retrain approved
  (~$13, account 2 first, then account 1; ~$10 reserve). Job description v3 for the controller: trace_route via /
  avoid from claude/project-thread-1ksvzn (one place each, same enum as to); TASK rule 4 extended with via / avoid
  and the two collisions spelled out (steep slopes stay max_slope_deg, a hazard stays avoid_marked_hazards, the
  Italian 'via' = way is not via; a Monte Rosa hut or Gornergrat-Riffelsee way that names a via/avoid place is
  trace_route); validation rule (10); two FIRST values; TOPUP_VIA (make_topup.py, run names with "via"). New seed
  group via_avoid: 26 train, 12 test (4 languages; 3 test rows where via / avoid must stay out). PASS RULE, fixed
  before any result: it3 >= 79/82 on the old 82 rows AND >= 11/12 on via_avoid, on llama.cpp Q4_K_M; otherwise
  it2 stays shipped. C4s (seeds, v3, 155 train / 94 test) on account 2: 2f3829da-14e7-4470-bcc2-5060930d3301.
  Teacher jd-v3 run-1 + run-2 queued ($2.28 each, dry run).
- 2026-11-28 23:32: controller teacher jd-v3 (account 2, $2.28 x 2): run-1 0.989 (old 81/82, via_avoid 12/12),
  run-2 0.979 (old 80/82, via_avoid 12/12); v2 was 0.96 mean. v3 kept and frozen. Misses: one lookup row, two
  two_calls rows (none on via / avoid). Next: aimed smoke via-smoke-1 (TOPUP_VIA) on C4s.
- 2026-11-28 23:54: controller via-smoke-1 (account 2, $2.51): 134 new rows, 50 with via, 45 with avoid, 0 schema errors,
  0 avoid-on-slope/hazard collisions, 0 Italian 'la via' errors (samples right, also spoken self-corrections).
  via-topup-1 (TOPUP_VIA, 300, $5.88): 318 new rows, via 105, avoid 97, 0 schema errors. C4 = C3 re-rendered with the
  v3 schema + 26 new seeds + smoke + top-up (combine_rows.py): 2,667 train rows (trace_route 760, via 169, avoid 150),
  test = the 94 rows; uploaded to account 2 as d3878a53-c6fe-4b7a-8761-69a1e745dd6a. Controller it3-2B training on C4
  (account 2, $1.99). via/avoid spend so far: $12.95 + training.
- 2026-11-28 23:58: disk (coordinator: 21 GB free): deleted my superseded MLX copies in ~/summit-assets/models/mlx:
  Qwen3.5-2B-mixed-4-6, -8bit (incomplete), -bf16, and the full -6bit and -4bit (MLX is not shipped; the app keeps its
  own copies in ~/summit-assets/models/summit/mlx, separate files). Freed 9,131 MB (26 GB free after). Kept:
  Qwen3.5-2B-4bit-text, -6bit-text, Qwen3.5-0.8B-4bit, every GGUF, adapter and the HF staging set. eval_mlx.py's
  default base is now the 4-bit text-only folder (same scores as the full 4-bit: e2e 0.870).
- 2026-11-29 07:49: Orca restarted around 00:20; this session was down until 07:49 (nothing ran in between; the
  OmniForge gauntlet had stopped in its Study stage, with no spec or tests yet).
- 2026-11-29 08:00: controller it3 (C4, account 2, $1.99): distil's eval 0.596 -> 0.936 on 94 rows (old 76/82,
  via_avoid 12/12). DECIDING check, llama.cpp Q4_K_M, v3 prompt + schema, 94 rows: base 0.670 (57/82 old, 6/12
  new), it2 0.957 (79/82, 11/12), it3 0.968 (79/82, 12/12). PASSES the rule (>= 79/82 and >= 11/12). Misses: "drop
  the view down to eye level" (top_down), "make it bigger i cant read the names" (zoom_out), "take us around the
  crevasse to the monte rosa hut" (fly_to). End to end with it3: 0.905 on 304, 263/292 = 0.901 on the old 292 (it2:
  264/292). Caveat: it2 with only the new prompt and schema already gets 11/12 via_avoid.
- 2026-11-29 08:15: it3 shipped the AGENTS.md way: GGUF only (MLX is stopped) to the private HF repo, revision
  468d9e2003083bd85d406de73364e26727125bff (gguf/controller.gguf sha256 7dfdf0af..., 87,307,264 B; model card
  updated; it2 stays at cd0ae98). The release is ONE commit, 65d6439 on lane/model-it3-release (main ef99805):
  tools.json via/avoid, prompts/controller.txt v3, tool-routing.json gap closed, summit-models.json
  controller-adapter-gguf source (2 lines), Fixtures/prompt_controller.txt (re-rendered with Qwen3.5's chat
  template; the renderer reproduces the old fixture byte for byte). check_routing ok, sync_prompts --check ok, the
  Swift loader validates, summit-models downloads it3. Not pushed to main by me: the merge agent owns ios/SummitCore
  (AGENTS.md); it is cherry-picking it into lane/merge and rerunning G1-G5 and G7.
- 2026-11-29 08:24: vision: the data worker had 17 labelled photos (1,267 candidates, 104 checked) by morning, too
  few to train a describer; the gauntlet stays stopped until Wiktor decides (coordinator recommends stopping for
  today). via/avoid total spend $14.94 (account 2).
- 2026-11-29 08:45: Wiktor: the photo-model retrain is stopped for today; the current camera model (0.8B describer +
  vision-it1) ships. The vision gauntlet stays off (it left no candidates to clean up). The data worker finalizes its
  dataset around 10:00 for after the hackathon. RESULTS.md headline: llama.cpp, controller it3 stack, 0.418 -> 0.901.
- 2026-11-29 09:17: Wiktor: photo hazard accuracy must go way up today (camera path 21/50 exact, describer 9/25);
  photo work restarts with me as lead. Two tracks, scored the same way (camera_path.py through vision-it1 on
  llama.cpp): the data worker's yes/no classifier (no training) and my fine-tuned describer. Ship rule fixed before
  results: >= 35/50 exact on the 25, misses no higher than now (2/50, and 2/156 on the new split), false alarms no
  higher than now on the hazard-free photos, one independent recheck.
- 2026-11-29 09:42: current path on the new held-out split (114 photos, 228 rows, 72 of hazard-free photos):
  exact 57/228, action 152/228, misses 2/156, FALSE ALARMS 66/72; eye-confirmed rows within that run 55/186,
  misses 2/146, false alarms 36/40. The current path warns on almost everything.
- 2026-11-29 09:33: describer it1 (Qwen3.5-0.8B vision student, account 2, $1.15, job 3b72316d) on the data
  worker's export (489 train photos x3 augmentations = 1,467 rows; the app's prompt, no system prompt; answer = 3
  lines with the true class's sign phrase, ground/people from the shipped describer's own output).
- 2026-11-29 09:34: merge path: Qwen/Qwen3.5-0.8B HF weights (1.6 GB, coordinator OK) -> peft merge -> llama.cpp
  convert Q8_0 + F16 projector, 811.8 MB + 205.0 MB like the shipped files. My first check of it ("25/25 identical")
  was INVALID: my server could not bind port 8097 (the data worker's server held it), so I tested the shipped
  describer against itself, and my cleanup then killed the data worker's server. Redone on my own port 8197: 24/25
  identical descriptions, shapes 8/25 vs 9/25 (our Q8_0 rounds slightly differently from unsloth's).
- 2026-11-29 09:58: LEAK (found by the data worker): the team set's train split holds 18 of the 25 Wikimedia test
  photos, so describer it1 trained on them: its 25-photo score is void. Clean retrain it1c on distil ACCOUNT 1
  ($1.07, job 9a396c1e; in parallel to save time) on train_no_test25.jsonl: 471 photos x3 = 1,413 rows, no id shared
  with the 114 test photos.
- 2026-11-29 10:50: describer it1 (void, trained on 18 of the 25 test photos) finished after 77 min. Merged and
  converted fine (real adapter: LoRA r64 on the language model AND the vision tower: qkv, attn.proj, linear_fc1/2;
  peft merge -> Q8_0 811,841,152 B + projector 204,986,560 B), but it COLLAPSED: "ground: snow | shapes: none |
  people: none" for every photo (25/25 and 114/114): 0/50 exact, every hazard missed. Discarded.
- 2026-11-29 11:12: describer it1c (clean, account 1, $1.07, job 9a396c1e) finished. Camera path (vision-it1,
  llama.cpp), same with and without the system prompt. Today -> it1c: 25 photos exact 21 -> 37/50, MISSED 2 -> 6/50;
  114 photos exact 57 -> 178/228, missed 2 -> 16/156, false alarms 66 -> 8/72; eye-confirmed 55 -> 144/186, missed
  2 -> 12/146, false alarms 36 -> 4/40; creator-clean 35 -> 130/158, missed 2 -> 8/110, false alarms 46 -> 4/48.
  FAILS the fixed rule (more missed hazards). Data worker's STRICT yes/no (P(none) >= 0.94, calibrated on train
  only): 25 photos 28/50, 0/50 missed; 114: 150/228, 0/156, 38/72; creator-clean 114/158, 0/110, 24/48.
- 2026-11-29 11:27: DECISION (Wiktor's rule): ship STRICT (port: branch vision-yesno 4fe9cb9, switch
  engines.llama.cpp.vision.photo_check: yesno_strict); the describer does not ship; not combined. Sent to the merge
  worker and the coordinator. Independent recheck (fresh agent: all numbers from the saved rows + STRICT, and a
  pHash leakage check of every test photo against the it1c training rows) running.
- 2026-11-29 11:31: independent recheck (fresh agent, own code, from the saved per-row outputs; STRICT run through the
  interpreter by the agent itself): all numbers confirmed; it1c fails on misses (every miss = a hazard photo described
  "shapes: none"); STRICT fails only the 35/50 accuracy bar (allowed by Wiktor's rule); no leakage (closest test vs
  training photo dHash 11; no shared ids); 7 of the 25 Wikimedia photos are also in the 114. Decision stands: STRICT.
- 2026-11-29 11:33: demo photo candidates sent (ranked): 1 crevasse/chachacomani_crevasse_mountaineer.jpg (margin
  0.829, P(none) 0.0000, Swift drift 0.022, CC BY 3.0 Loic Perrin), 2 glacier_du_tour_climber_in_crevasse.jpg (0.892,
  CC BY-SA 3.0 Jef132), 3 pitztal_crevasse_snowfield.jpg (0.766, CC BY-SA 2.5 Niklas Dehne); all exact in both
  interpreter contexts under STRICT. The merge worker verifies them on the iPhone.

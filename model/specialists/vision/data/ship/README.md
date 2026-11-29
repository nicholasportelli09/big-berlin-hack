# Ship pack: the yes/no photo check (29 Nov)

The camera path today asks the shipped 0.8B describer for free text and hands that to the vision interpreter.
This pack replaces only the describer step: the same 0.8B answers 9 yes/no questions, a 10 x 9 matrix turns the
answers into one class, and the class becomes the describer-style line the interpreter already reads. The
interpreter (2B + vision-it1), its prompt and the rest of the app stay as they are. Everything runs on the device.

| File | What |
|---|---|
| `prompts.json` | the 9 questions (exact text, in order), image size, request settings, how P(yes) is read, the prompt as llama.cpp renders it |
| `calibration.json` | class order, the 10 x 9 weights, the decision rule, both operating points with how they were chosen and what they measured, the describer line per class, the `assess_hazards` id per class |
| `reference.py` | the reference implementation (Python, stdlib + Pillow): one photo end to end, or `--check` for decision parity |
| `expected_test25.json` | for each of the 25 test photos (`~/summit-assets/hazard-photos`, manifest order): the 9 P(yes) measured on this Mac, the class probabilities and the expected class + line at both operating points |

## In the app (Swift port)

1. Shrink the photo so its longest side is 512 px (the reference uses Lanczos and JPEG q90).
2. For each question in `prompts.json` (in order): the prompt is `rendered_prompt_example` with that question
   (the image goes where `<__media__>` is, via mtmd); decode once; read the next-token logits; softmax; take the
   20 most probable tokens; `y` = sum of the probabilities of those whose text, trimmed and lowercased, is `yes`,
   `n` the same for `no`; `p = y / (y + n)` (0.5 if `y + n <= 0.05`), rounded to 4 decimals.
   The image part of the prompt is identical for all 9 questions: encode it once and reuse its KV cache, so
   each question costs only a few tokens.
3. `x = [logit(clamp(p_k, 1e-4, 1 - 1e-4)) for k in classes] + [1]`; `probs = softmax(x · weights)`;
   `best = argmax(probs)`; if `best == "none"` and `probs["none"] < none_min`, take the best of the 8 hazard
   classes instead.
4. The interpreter's photo line is `ground: <ground> | shapes: <shapes> | people: none` from
   `calibration.json` `describer_line[best]` (the app already joins describer lines with " | ").
5. Parity: feed each `p_yes` of `expected_test25.json` to the Swift decision code; it must return
   `expected.<point>.class` for all 25 (`python3 reference.py --check` does the same in Python). Then run the
   real model on the 25 photos: its P(yes) should be within ~0.02 of the stored ones (the Python reference
   reproduced them within 0.0007 on this Mac).

## Operating points (pick one: `none_min` in `calibration.json`)

Both thresholds were chosen by 5-fold CV on the 448 train photos only (folds grouped by creator) and measured
once on held-out photos; the 18 test photos that also sit in the team set's train split were removed from
calibration. Rows = each photo in the two contexts of `camera_path.py` (lane/model 7fcd2fa), scored by the
tuned interpreter.

| | 25 test photos: exact · right hazard · action · no warning | 114 test rows: exact · no warning · false alarm | 79 creator-clean rows: exact · no warning · false alarm |
|---|---|---|---|
| today's describer path | 21/50 · 9/25 · 48/50 · 2/50 | 57/228 · 2/156 · 66/72 | |
| `default` (none at P >= 0.5) | 26/50 · 13/25 · 48/50 · 2/50 | 174/228 · 6/156 · 10/72 | 128/158 · 2/110 · 8/48 |
| `strict` (none at P >= 0.94) | 28/50 · 14/25 · 50/50 · 0/50 | 150/228 · 0/156 · 38/72 | 114/158 · 0/110 · 24/48 |

`strict` follows the rule "no more missed hazards than today's path" (CV on train: 0.67 % missed, 57 % false
alarms); `default` gives the fewest false alarms. Still missed with `default`: the Shuksan ridge cornice (test
photo), "Huge avalanche at Untere Sulztalalm" and "Avalanche debris caused by glide-snow avalanche" (team val).
Weak spots at both points: crevasse vs serac_icefall, avalanche debris vs rockfall. The check never answers
`wet_snow_glide` or `slip_hard_snow_ice` (no train photos).

Time on the M5 Pro (llama-server, 512 px): 0.07-0.15 s per question, ~0.8 s for the 9 with the GPU free, 3.2 s
median while it was shared; the interpreter adds ~0.6 s. Caching the image part (step 2) should cut the 9
questions to about one image encode plus 9 short decodes.

Rebuild after new train photos or another quantisation: `yesno_classify.py` (answers + measurements), then
`make_ship_pack.py --server http://127.0.0.1:8097`. P(yes) depends on the llama.cpp build, the quantisation
and the image size: if any of them changes, recalibrate and re-check parity.

# SUMMIT film: gauntlet review brief (independent reviewer)

You are an independent, adversarial reviewer of a finished 30-second launch film. You have NOT seen it
being made and you must not trust anyone's claims about it: judge only what the frames show. Your report
decides what gets fixed in the last hour before delivery, so rank by impact on a judge watching it once.

## What the film must be (the brief)

- A **real 3D animated film** (Blender) of a stylized **3D cartoon mountain goat, "Rust"** (approved
  character sheet **Option A**, no outline: ivory fur, big amber eyes with horizontal pupils, dark grey brows,
  grey rounded muzzle, dark ridged swept-back horns, pink ears, burnt-orange one-piece suit, slate harness,
  petrol backpack with a rolled orange pennant, dark split-hoof mittens, dark boots with steel crampons)
  in a **photorealistic Swiss Alpine world**.
- Story (storyboard v5, 14 shots): a creak stops him above ordinary-looking snow by a small triangular
  stone → he asks a generic, unbranded **"Cloud Assistant"** app, which **fails** (spinner, "No internet
  connection", Try again, same error) → he raises the phone for one bar, gives up → switches to **SUMMIT**
  (the team's real current app, Liquid Glass UI) → photographs the snow → the app warns **"Possible crevasse
  ahead"** (red AVOID card) and shows a detour on the map → he steps back → the **hidden snow bridge
  collapses** into a deep blue crevasse → he climbs a crest above a **sea of clouds** (Matterhorn), plants
  his orange flag, **bleats**, the bleat echoes → end card **"SUMMIT · Find another way. Offline."**
- Rules: no real brands or logos anywhere; never the words "safe", "safely" or "safety" on screen.

## Your inputs

- The review pack folder (given in your task): `shot-XX_sheet.jpg` (8 frames per shot), full-res key
  frames `shot-XX_{first,mid,last}_fNNN.jpg`, `cut_strip.jpg` (1 frame per second), `motion.md`
  (frame-difference statistics: spikes = possible flicker/pops, frozen pairs = holds).
- Story and look references in the repo `/Users/aristeguillochet/orca/workspaces/big-berlin-hack/launch-film`:
  `docs/launch-animation/storyboard-3d-v5.md` (shot list with timings and intent) and its concept stills
  `docs/launch-animation/frames-v5/shot-XX.jpg` (intent, NOT a pixel target), the character sheet images in
  `~/summit-assets/film/ref/character-sheet/` (turnaround.png, expressions.png, gear.png).
- Shot timings (s): 01 0–1.5 · 02 1.5–2.5 · 03 2.5–4 · 04 4–6 · 05 6–7.5 · 06 7.5–9 · 07 9–10.5 ·
  08 10.5–14.5 · 09 14.5–16.5 · 10 16.5–19 · 11 19–22 · 12 22–24 · 13 24–27.5 · 14 27.5–30.

## Check, in this order

1. **Broken renders** (blockers): black or missing meshes/textures, magenta, garbage, objects
   intersecting (hoof through phone, goat through snow/rock, flag through goat), frames that pop/flicker,
   a shot that is not 3D (a flat storyboard still), missing frames or frozen action where motion is expected.
2. **The phone UI**: readable at 1080p in 03, 04, 06, 07, 08; correct story beats on screen (Cloud Assistant
   fails; SUMMIT checks offline, AVOID "Possible crevasse ahead", the map with the marked area and lines).
3. **The goat**: on-model vs Option A (proportions, face, colours); face appeal in close-ups (03, 04, 06, 07);
   readable acting (alarm, frustration, relief, triumph, bleat).
4. **Story clarity**: would a first-time viewer understand: the snow looks safe-but-isn't, the cloud app
   fails offline, SUMMIT works offline and warns, the bridge collapses where he would have stepped, the
   triumphant summit. Continuity (stone, flag, sun direction, suit/gear) across shots.
5. **Photoreal world**: snow, rock, ice, clouds, light; anything that reads as CG-cheap.

## Output

Write `REVIEW.md` in the review pack folder:
- A verdict line: ship as is / ship after the listed fixes / blocker.
- A ranked list of issues, each: **severity** (BLOCKER / MAJOR / MINOR), **shot + frame(s)**, what is wrong
  (concrete), why a viewer would notice, and the **cheapest fix** (e.g. re-render with X, swap shot to its
  playblast, trim N frames, grade change). Max 15 issues; merge duplicates.
- What works (max 5 lines) so fixes don't break it.
Be specific and honest. No praise padding, no speculation about things you cannot see in the frames.
Then reply with the verdict and the top 5 issues (short).

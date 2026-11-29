# SUMMIT opening film, two cuts: hand-over note (29 Nov, 12:45)

**Online (29 Nov, 13:14):** the v8 50 s cut is at https://summit-film.vercel.app (Vercel project `summit-film`, deployed on
Nicholas's request; source in `site/`, videos made with `sh tools/web.sh out/summit-v8-50s-4k.mp4`, redeploy with
`cd site && vercel deploy --prod --yes`). 4K, 1080p and 720p versions; the page picks by screen.
The project must stay **disconnected from the GitHub repo**: `vercel link` had connected it, and every push to `main`
then replaced the film with a 404 (fixed 13:45 with `vercel git disconnect`, then a redeploy).

**Newest: v8, the 50 s cut with the measured scores and the 12:42 corrections:** `summit-v8-50s-4k.mp4`,
`summit-v8-50s-1080.mp4`. Against v7's 50 s cut:
- Architecture shot, redrawn after `docs/architecture/architecture.png` on main: the task router sits inside the group
  "Trained on distil labs · five models"; the camera's line goes straight to Vision, not through the router; no line
  from the models to "Cached Tavily research"; Vision reads "Photo hazard check" and carries **no score**.
- Scores from 41.2 s, untrained → fine-tuned: Router 65.4 → 97.6 %, Controller 67.0 → 96.8 %, Emergency 34.8 → 82.6 %,
  Knowledge 58.9 → 90.6 %, end to end 41.8 → 90.1 % in the header. They are the table sent at 12:28 and the figures on
  main's architecture diagram. PITCH-PLAN.md at the commit captured still had older ones: make the spoken numbers match.
- "Let's go" has no model pill (a fixed phrase, no model).
- The listening screen no longer shows "on device · EN DE FR IT" (hidden in the capture: speech in is English only).
- End text: "Real map, recorded in a browser." New line on the end card: "All models and the app run locally on your
  iPhone." **The word "scripted" is no longer in the film** (asked for at 12:43): the answers on screen are still the
  page's scripted results and nothing was recorded on an iPhone, so say so if asked. PITCH-PLAN.md asks for that
  sentence to be spoken.
- **30 s cut, v8:** `summit-v8-30s-4k.mp4`, `summit-v8-30s-1080.mp4`. Same corrections; no scores and no "run locally"
  line (its end card is 2.8 s, too short to read that sentence). Checks: 1800 frames all different, no black or flash
  frames, -14.1 LUFS, -2.6 dBTP, sound within 1.78 frames.
- v8 50 s checks: 3000 frames all different, no black or flash frames, brightness steps at frames 2004, 2005, 2352,
  -14.1 LUFS, -2.7 dBTP, sound within 1.56 frames, 30 of 30 captions pass. No critic saw v8.
- The v7 files below are the versions before these corrections: do not show them.

**Sound not auditioned.** Nobody has listened to either cut; everything about the sound was measured. Listen once.

## Files (not in git, in this worktree: `~/.t3/projects/big-berlin-hack-pitch-film/pitch/film/out/`)
| Cut | 4K master (3840 x 2160, 60 fps) | 1080p copy | Contact sheet |
|---|---|---|---|
| **50 s** (3000 frames, 120 BPM) | `summit-v7-50s-4k.mp4` (400 MB) | `summit-v7-50s-1080.mp4` | `contact-v7-50s.jpg` |
| **30 s** (1800 frames, 128 BPM) | `summit-v7-30s-4k.mp4` (261 MB) | `summit-v7-30s-1080.mp4` | `contact-v7-30s.jpg` |

Kept for comparison: v6 (this morning's 30 s cut) and v1 to v5. `poster-v7.jpg` is the title frame.
Both cuts come from one timeline: `sh tools/cut.sh 50` or `30`, then `sh capture/all.sh` and `NOCAP=1 sh tools/final.sh <name>`.

## What changed from v6, against what was asked
| Asked | 50 s cut | 30 s cut |
|---|---|---|
| Slower between use cases, 50 seconds | Each use case 2 to 3 s (v6: 1.2 to 1.4 s); the map runs at or near the app's own speed, only the route search is 5x | Same pace as v6 |
| More of what the app does | Every answer is readable: the real answer card, or the app's own read-out (hectares per steepness band, cells searched), comes out of the phone enlarged. In the route search, line 2 then line 1 are picked and named. "Let's go" shows "Possible line from steepness only. Check it yourself." The crevasse result is up for 2.3 s | Same answer cards; no line comparison; the crevasse result is up for 2.2 s |
| More of the pain point | 8 s: the stat, four large signal bars going one a beat, "No signal.", then "Exactly when you need": Map, Avalanche bulletin, Call for help, struck out one a beat. The talk button rises where the bars were, after everything is struck | The same sequence in 5.6 s (v6 gave the pain 3.75 s and had no list) |

## Frames to look at
- **50 s:** 1 the stat · 3 bars · 4.5 "No signal." and the needs · 6 all struck · 7.5 the talk button · 8 opens onto the
  Matterhorn · 12.5 "Fly to Zermatt" · 15.5 Zermatt · 18.5 slope scan and its read-out · 21 bulletin · 24.5 trails ·
  27 the Hörnli ridge · 29 route search · 30.5 lines compared · 32 ground view · 33.5 photo check · 34.5 the marked
  hazard · 36.5 red from the SOS button · 38 Swiss grid, 144 / 1414 / 112 · 41 architecture · 46 end card
- **30 s:** 1 the stat · 2.3 the needs · 3.5 all struck · 5 the talk button · 5.6 opens · 8 "Fly to Zermatt" · 10 slope
  scan · 11.5 bulletin · 13 trails · 14.5 ridge · 15.5 route search · 17 ground view · 18 photo check · 20.6 red ·
  24.4 architecture · 27.2 end card

## Checks on the final renders
| | 50 s | 30 s |
|---|---|---|
| Frames, all different from the one before | 3000 | 1800 |
| Black frames, white flashes | none | none |
| One-frame brightness steps over 12 | frames 2005, 2352 | frames 1086, 1418 |
| Loudness, true peak | -14.1 LUFS, -2.7 dBTP | -14.1 LUFS, -2.6 dBTP |
| Worst sound-to-picture offset | 1.56 frames | 1.78 frames |
| Low-motion holds (share, longest) | 13.3 %, 1.4 s (end card; 1.1 s in the architecture) | 12.6 %, 1.5 s (architecture) |
| Captions passing the reading-time rule | 24 of 24 | 24 of 24 |

Two critics looked at the first 50 s render (stills only). Fixed after them: the needs larger and struck before the
talk button arrives, the crevasse result held longer, the flight no longer lingers on dark terrain, the app's read-outs
enlarged. No critic has seen these final renders, and none has seen the 30 s cut.

## Known small things
- 30 s cut: "Talk to the mountain." stays about 0.4 s after the wordmark has gone, as the flight starts (the reading-time
  rule needs it that long).
- Both: the architecture and the end card are the calmest parts (the holds above).
- PITCH-PLAN.md still plans a 30 s film; with the 50 s cut the pitch timing is yours to re-plan.

## Say this if asked
The map and every screen are our real page, the one the app embeds, with scripted voice and answers. It is a capture
on a Mac, not a phone recording; the phone body and its status bar are drawn.

## Please check before you show it
1. **"Call for help" in the opening** is the pitch plan's own sentence. The app answers it with a report to read out
   and the numbers to call, not with a call: do not say the app calls for you.
2. **The architecture names.** Two labels differ from your diagram on purpose: Vision reads "Crevasse check" (the repo
   says the trained part reads a text description of the photo), Knowledge reads "Alpine knowledge" (PITCH-PLAN.md bans
   the word "safe"). The repo also says the app still runs the scripted pipeline and the Tavily and Vonage screens are
   not built: the film shows the design, not a shipped state.
3. **"36 rescue patients a day"** is from Rega's release of 4 Feb 2026 (PITCH-PLAN.md); the film credits it "Rega, 2025".
4. **"Fly to the Hörnli hut" in the live demo:** after that command the page's own camera ends close to steep rock and
   most of the phone screen is black. The film flies to Zermatt for that reason. Try it on the phone first.
5. **The bulletin** shown is the one issued Sat 28 Nov 17:00, valid to today 17:00 (level 2). At 15:30 it is still valid.
6. **The emergency screen** reads "Demo position, no GPS fix yet": that is what the page shows without a fix.
7. Credits and music licence: LICENCES.md.

## What real iPhone footage would still improve
A real hand on the talk button, a real status bar losing signal, airplane mode in the real status bar, and the
emergency screen with a GPS fix.

# SUMMIT opening film v7 (the 50 s cut): hand-over note (29 Nov, 11:20)

**Sound not auditioned.** Nobody has listened to it; everything about it was measured. Listen once before the pitch.

## Files (not in git, in this worktree: `~/.t3/projects/big-berlin-hack-pitch-film/pitch/film/out/`)
- `summit-v7-4k.mp4`: master, 3840 x 2160, 60 fps, 50.0 s, 3000 frames (407 MB)
- `summit-v7-1080.mp4`: 1920 x 1080 copy for the pitch laptop (136 MB)
- `contact-v7.jpg`: one frame per second. `poster-v7.jpg`: the title frame.
- Kept for comparison: v6 (the 30 s cut, same scenes) and v1 to v5.

## What changed from v6, against what was asked
| Asked | Done |
|---|---|
| 50 seconds | 50.0 s, 120 BPM, 100 beats. PITCH-PLAN.md still says "30 s": the pitch timing is yours to re-plan |
| Slower between use cases | Each use case has 2 to 3 s (v6: 1.2 to 1.4 s). The map runs at or near the app's own speed; only the route search is much quicker (5x) |
| More of what the app does | Every answer is readable: the real answer card comes out of the phone, enlarged. New inside the route search: line 2 and line 1 are picked and named ("Line 2, gentlest ..."). "Let's go" shows the app's own line "Possible line from steepness only. Check it yourself." |
| More of the pain point | 8 s instead of 4: "36 rescue patients a day.", four large signal bars going one a beat, "No signal.", then "Exactly when you need": Map, Avalanche bulletin, Call for help, struck out one a beat (the pitch plan's own sentence). The talk button rises where the bars were |

## Frames to look at (seconds)
1 the stat · 3 the bars go · 4.5 "No signal." and the three needs · 5.5 struck out · 7 the talk button · 8 opens onto the
Matterhorn · 9.5 title · 12.5 "Fly to Zermatt" on the listening screen · 15.5 Zermatt · 18 slope scan · 21 bulletin with
its issue time · 24.5 topo and trails · 27 the Hörnli ridge, 1.9 km · 29 route search · 30.5 the lines compared ·
32.5 ground view · 34 photo check · 35.5 the marked hazard · 36.5 red from the SOS button · 38 Swiss grid, 144 / 1414 /
112 · 39.5 the phone turns · 41 architecture · 43 signals through the models · 45.5 the phone turns back · 47 end card

## Checks on the final render
Exactly 3000 frames, every frame differs from the one before, no black frames, no white flashes, three one-frame
brightness steps of about 12 (frames 2058, 2059, 2352), -14.1 LUFS, true peak -2.7 dBTP, every sound within 1.5 frames of
its picture, all 23 captions pass the reading-time rule, the word "safe" is nowhere. Low-motion holds: 12.5 % of the film;
the longest is the end card's last 2.25 s (the phone's map has finished flying home), then 1.1 s in the architecture.

## Say this if asked
The map and every screen are our real page, the one the app embeds, with scripted voice and answers. It is a capture
on a Mac, not a phone recording; the phone body and its status bar are drawn.

## Please check before you show it
1. **"Call for help" in the opening** is the pitch plan's own sentence ("the map, the avalanche bulletin and a way to call
   for help"). The app answers it with a report to read out and the numbers to call, not with a call: fine as a pain
   point, but do not say the app calls for you.
2. **The architecture names.** Two labels differ from your diagram on purpose: Vision reads "Crevasse check" (the repo
   says the trained part reads a text description of the photo), and Knowledge reads "Alpine knowledge" (PITCH-PLAN.md
   bans the word "safe"). The repo also says: the app still runs the scripted pipeline, and the Tavily and Vonage screens
   are not built. The film shows the design, not a shipped state: your call.
3. **"36 rescue patients a day"** is from Rega's release of 4 Feb 2026 (PITCH-PLAN.md); the film credits it "Rega, 2025".
4. **"Fly to the Hörnli hut" in the live demo.** After that command the page's own camera ends close to steep rock and
   most of the phone screen is black. The film flies to Zermatt for that reason. Worth trying on the phone first.
5. **The bulletin** is the one issued Sat 28 Nov 17:00, valid to today 17:00 (level 2, moderate). On stage at 15:30 it
   is still valid.
6. **The emergency screen** reads "Demo position, no GPS fix yet": that is what the page shows without a fix.
7. Credits and music licence: LICENCES.md.

## What real iPhone footage would still improve
A real hand on the talk button, a real status bar losing signal, airplane mode in the real status bar, and the
emergency screen with a GPS fix.

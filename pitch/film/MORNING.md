# SUMMIT opening film v6: hand-over note (29 Nov, 09:45)

**Sound not auditioned.** Nobody has listened to it; everything about it was measured. Listen once before the pitch.

## Files (not in git, in this worktree: `~/.t3/projects/big-berlin-hack-pitch-film/pitch/film/out/`)
- `summit-v6-4k.mp4`: master, 3840 x 2160, 60 fps, 30.0 s, 1800 frames (266 MB)
- `summit-v6-1080.mp4`: 1920 x 1080 copy for the pitch laptop (91 MB)
- `contact-v6.jpg`: 40 frames, 0.75 s apart. `poster-v6.jpg`: the title frame.
- Kept for comparison: v1 to v5 (v5 is last night's dark cut).

## What changed from v5, against what was asked
| Asked | Done |
|---|---|
| The actual brand kit | Snow stage, ink type, the wordmark as the app sets it (Geist Light, half an em of tracking), white glass, one accent (orange), red only for the emergency, the product's own icons. The dark stage, glow and orange dot are gone |
| The actual frontend render | The map draws itself: no film light, shadows, mist or contour title. The phone shows the real page with its own interface and camera |
| 15 % faster | 128 BPM instead of 112 (14 % faster); low-motion holds 15.9 % of the film (v5: 20.5 %), longest 1.0 s |
| At least three more use cases | Nine spoken lines (v5: five). New: trails on the topo map, a stored route with its facts, the photo hazard check; "Let's go" now has its own beat, and the flight shows Zermatt's 3D houses |
| The architecture, visually | Each spoken line gets a pill naming the model that takes it; then an 8-beat shot inside the phone: input, task router, four specialised models, llama.cpp, local tools and data, output, with Tavily, Vonage and Gradium API outside the phone. A signal runs through each model |
| Cleaner flow | The talk button opens the film onto the map; the red spreads from the phone's own SOS button; the phone itself turns into the architecture and back. No hard cuts between scenes, no black or flash frames |
| More of the music | The drop lands on the title, bar hits on the phone, the flight, the red, the architecture and the end; the track's own break sits under the emergency; effects are 2 dB lower against it |

## Frames to look at (seconds)
1.0 the bars go · 3.0 the talk button · 3.9 opens onto the Matterhorn · 5.0 title · 6.5 "Fly to Zermatt" on the real
listening screen · 8.5 Zermatt · 9.5 slope scan · 11.0 bulletin with its issue time · 12.3 topo and trails · 13.5 the
Hörnli ridge and its facts · 14.8 route search · 15.4 three lines · 16.2 ground view · 17.5 photo check · 18.0 the
marked hazard · 19.0 red from the SOS button · 20.5 Swiss grid and 144 / 1414 / 112 · 22.0 the phone turns ·
23.0 architecture · 25.0 the online extras · 26.5 the phone turns back · 28.0 end card

## Checks on the final render
See PROGRESS.md. Exactly 1800 frames, every frame differs from the one before, no black frames, no white flashes, two
one-frame brightness steps of 12 to 13 (frames 1016 and 1306), -14.1 LUFS, true peak -2.7 dBTP, every sound within
1.62 frames of its picture, all 19 captions pass the reading-time rule, the word "safe" is nowhere.

## Say this if asked
The map and every screen are our real page, the one the app embeds, with scripted voice and answers. It is a capture
on a Mac, not a phone recording; the phone body and its status bar are drawn. The film runs the map's reveals faster
than the app does (list: CAPTURE.md).

## Please check before you show it
1. **The architecture names.** I used your diagram's parts. Two labels differ from it on purpose: Vision reads
   "Crevasse check" (your diagram: "Crevasse recognition"; the repo says the trained part reads a text description of
   the photo), and Knowledge reads "Alpine knowledge" (your diagram: "Alpine & safety knowledge"; PITCH-PLAN.md bans the
   word "safe"). The repo also says: the app still runs the scripted pipeline, five adapters exist (the router is
   one), and the Tavily and Vonage screens are not built. The film shows the design, not a shipped state: your call.
2. **"36 rescue patients a day"** is from Rega's release of 4 Feb 2026 (PITCH-PLAN.md); the film credits it "Rega, 2025".
3. **"Fly to the Hörnli hut" in the live demo.** After that command the page's own camera ends close to steep rock and
   most of the phone screen is black (same at the Monte Rosa hut). The film flies to Zermatt for that reason. Worth
   trying on the phone before the demo.
4. **The bulletin** is the one issued Sat 28 Nov 17:00, valid to today 17:00 (level 2, moderate). On stage at 15:30 it
   is still valid. The tracked file in `terrain/public/data/` is older (27 Nov, level 3): a rebuild of the app from it
   would show "Out of date".
5. **The emergency screen** reads "Demo position, no GPS fix yet": that is what the page shows without a fix.
6. **Credits.** The far skyline is Copernicus DEM; it is not in the on-screen credit line (no room). LICENCES.md.
7. Music licence: LICENCES.md. Mixkit Stock Music Free License; open the track page once before any paid use.

## What real iPhone footage would still improve
A real hand on the talk button, a real status bar losing signal, airplane mode in the real status bar, and the
emergency screen with a GPS fix.

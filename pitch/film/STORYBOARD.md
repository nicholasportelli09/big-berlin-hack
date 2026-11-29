# SUMMIT opening film, v7 storyboard (two cuts)

The same film in two lengths, from one timeline (`timeline.mjs`; `sh tools/cut.sh 50|30` picks one): **50 s** at 120 BPM
(table below) and **30 s** at 128 BPM, with the same scenes in the same order. The 30 s cut gives the pain 5.6 s, each
use case 1.2 to 1.6 s, the emergency 2.8 s, the architecture 2.8 s and the end 2.8 s; its route search does not compare
lines, and its map reveals run 1.5 to 9.5 times faster than the app.

50.0 s, 3000 frames, 60 fps, 3840 x 2160. 120 BPM, 100 beats = 25 bars. Works muted. (v6 was the 30 s cut at 128 BPM:
same scenes, half the time for each use case, a 4 s opening.)
Numbers live in `timeline.mjs`; this page is the reading version.

**Look:** the brand kit as the app has it (`terrain/src/ui/app.css`, `ios/Summit/Theme/Theme.swift`): snow white stage,
ink type, the wordmark in Geist Light with half an em of tracking, white liquid glass, one accent (orange), red only
for the emergency. Icons are the product's own (`terrain/src/ui/icons.js`). No dark stage, no glow, no film light.

**Footage:** the real page, drawn by itself (CAPTURE.md). A wide take for the mountain, a phone take for the app.

**What carries through:** the talk button. It is what still answers when the bars are gone, it opens the film onto the
mountain, it sits in front of every line that is said, and it is on the phone at the end.

**Each answer is readable:** the part of the real screen that answers ("Zermatt, 1,620 metres.", the bulletin with
its issue time, the ridge's 1.9 km and 1 240 m, "Possible crevasse ahead") comes out of the phone, enlarged.

**The architecture runs through the film, then gets its own shot.** Every spoken line gets a pill: what was said, an
arrow, and the model that takes it (Controller, Knowledge, Vision, Emergency). The same four names are the centre of
the architecture shot, where a signal runs through each of them.

| Beats | Time (s) | Shot | What happens | Music |
|---|---|---|---|---|
| 0-16 | 0-8 | The pain | "36 rescue patients a day." on the beats. Four large signal bars go, one a beat. "No signal." Then "Exactly when you need": Map, Avalanche bulletin, Call for help, struck out one a beat. Where the bars were, the talk button comes up and calls | the track's break, then its build |
| 16-22 | 8-11 | Title | The button opens onto the Matterhorn (the real map). SUMMIT, "Talk to the mountain." | the drop |
| 22-28 | 11-14 | Talk | The phone comes up: the real listening screen, "Fly to Zermatt" word by word | |
| 28-34 | 14-17 | 1 Fly | Down the valley to the village and its 3D houses. Answer: "Zermatt, 1,620 metres." | bar hit on 28 |
| 34-40 | 17-20 | 2 Slope | "Steeper than 30°?": the slope scan climbs the valley sides | |
| 40-46 | 20-23 | 3 Avalanche | "Avalanche danger?": the bulletin's zone; the bulletin with its issue time. Pill: Knowledge | bar hit on 40 |
| 46-51 | 23-25.5 | 4 Trails | "Show trails": the topo map, north up, trails and ski tours | |
| 51-56 | 25.5-28 | 5 Stored route | "The Hörnli ridge": the line up the ridge, 1.9 km, 1 240 m | |
| 56-62 | 28-31 | 6 Find a route | The search floods the ground, three numbered lines; line 2, then line 1, are picked and named | bar hit on 56 |
| 62-66 | 31-33 | 7 Go, look | "Let's go": down onto the line, the view from the ground | |
| 66-72 | 33-36 | 8 Photo check | The camera screen, the shutter, "Possible crevasse ahead", marked on the map with a line around it. Pill: Vision | riser |
| 72-78 | 36-39 | 9 Emergency | Red spreads from the phone's own SOS button. The report: Swiss grid position, 144 / 1414 / 112. Pill: Emergency | the track's own dip |
| 78-80 | 39-40 | Breath | The phone turns on its side with the report still on it | near silence |
| 80-90 | 40-45 | Architecture | Inside the phone: input, task router, four specialised models on llama.cpp, local tools and data, output. A signal runs through each model in turn. Outside the phone: Tavily before departure; Vonage and Gradium API when there is a connection | the loudest bars |
| 90-100 | 45-50 | End | The phone turns back with the map on it. SUMMIT. "No signal needed." Small print and credits | |

**Use cases shown: 9** (v5 had 5), each for 2 to 3 s (v6: 1.2 to 1.4 s). New: trails on the topo map, a stored route with its facts, the photo hazard check.
The flight also shows the new 3D houses.

**Captions** all pass the reading-time rule (`tools/check-captions.mjs`): each said line stays through the next one,
smaller, above it.

**Scores (v8, 50 s cut only):** from beat 82.3 the model tiles and the header show the measured untrained → fine-tuned
figures.

**Never in the film:** a death, the word "safe", a claim that this ran on an iPhone or that answers were live.
Small print from 45 s (v8): "Real map, recorded in a browser."

**References:** as logged in PROGRESS.md (both Reddit posts, the Vimeo film and the FATMAP portfolio page could not be
fetched; Linear Releases, Linear Insights, That's Framer and Apple's film, a re-upload, are the bars on disk).

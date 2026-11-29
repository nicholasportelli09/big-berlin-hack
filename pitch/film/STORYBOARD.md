# SUMMIT opening film, v6 storyboard

30.0 s, 1800 frames, 60 fps, 3840 x 2160. 128 BPM (v5 was 112: 14 % faster), 64 beats = 16 bars. Works muted.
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

| Beats | Time | Shot | What happens | Music |
|---|---|---|---|---|
| 0-8 | 0.0-3.75 | Hook | Four signal bars go one by one, "No Service". "36 rescue patients a day." / "No signal." The talk button comes up, calls twice | break, then build |
| 8-12 | 3.75-5.6 | Title | The button opens onto the Matterhorn (the real map). SUMMIT and "Talk to the mountain." in the sky | the drop |
| 12-16 | 5.6-7.5 | Talk | The phone comes up: the real listening screen, "Fly to Zermatt" word by word. Pill: Controller | bar hit on 12 |
| 16-19 | 7.5-8.9 | 1 Fly | Down the valley to the village and its 3D houses | bar hit on 16 |
| 19-22 | 8.9-10.3 | 2 Slope | "Steeper than 30°?": the page's slope scan climbs the valley sides | groove |
| 22-25 | 10.3-11.7 | 3 Avalanche | "Avalanche risk?": the bulletin's zone, today's real SLF bulletin in the phone. Pill: Knowledge | |
| 25-27.5 | 11.7-12.9 | 4 Trails (new) | "Show trails": the topo map, trails and ski tours | |
| 27.5-30 | 12.9-14.1 | 5 Stored route (new) | "The Hörnli ridge": the line up the ridge, its real facts in the phone (1.9 km, 1 240 m) | |
| 30-33 | 14.1-15.5 | 6 Find a route | The search floods the ground, three numbered lines | |
| 33-35 | 15.5-16.4 | 7 Go, look | "Let's go": down onto the line, arrows on the ground | |
| 35-40 | 16.4-18.75 | 8 Photo check (new) | The camera screen, shutter, "Possible crevasse ahead", marked on the map, lines around it. Pill: Vision | riser |
| 40-46 | 18.75-21.6 | 9 Emergency | Red spreads from the phone's own SOS button. The report: position on the Swiss grid, 144 / 1414 / 112. Pill: Emergency | hit on 40, then the track falls away |
| 46-48 | 21.6-22.5 | Breath | The phone turns on its side with the report still on it; the red closes to white | near silence |
| 48-56 | 22.5-26.25 | Architecture | Inside the phone: input, task router, four specialised models on llama.cpp, local tools and data, output. A signal runs through each model. Outside the phone: Tavily before departure; Vonage and Gradium API when there is a connection | the track's biggest hit, loudest bars |
| 56-64 | 26.25-30 | End | The phone turns back, the map on it. SUMMIT. "No signal needed." Small print and credits | hit on 56 |

**Use cases shown: 9** (v5 had 5). New: trails on the topo map, a stored route with its facts, the photo hazard check.
The flight also shows the new 3D houses.

**Captions** all pass the reading-time rule (`tools/check-captions.mjs`): each said line stays through the next one,
smaller, above it.

**Never in the film:** a death, a score, the word "safe", a claim that this ran on an iPhone or that answers were live.
Small print from 25.3 s: "Real app and map. Scripted voice and answers."

**References:** as logged in PROGRESS.md (both Reddit posts, the Vimeo film and the FATMAP portfolio page could not be
fetched; Linear Releases, Linear Insights, That's Framer and Apple's film, a re-upload, are the bars on disk).

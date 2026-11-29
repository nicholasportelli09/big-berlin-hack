# Summit demo video: storyline, shot list and script

Copy of the team doc (29 Nov 2026, numbers from README.md on main): https://claude.ai/artifact/P8V5418XfCeYQXPXQMJUGR.
The doc is the live version. Pitch plan: [PITCH-PLAN.md](PITCH-PLAN.md).

The video is 2:00. Clips named **R** are screen recordings from the iPhone 16 Pro in airplane mode. Clips named **V** are
voice-overs over slides that are already built (headlines, architecture, lift, partners, close).

## Storyline

| Time | Section | On screen | Audio |
| --- | --- | --- | --- |
| 0:00–0:16 | Pain | Headlines full screen, then "No service"; Wiktor's face from face-intro in a round bubble in the bottom-right corner the whole time | Wiktor's own audio from face-intro (V1 lines) |
| 0:16–0:22 | Airplane mode | R1 | Phone sound |
| 0:22–0:34 | Architecture | Router → specialists + vision path, distil labs badge | V4 |
| 0:34–1:24 | The app | R2–R10, each with a caption strip naming the model that answered | Spoken commands + Summit voice |
| 1:24–1:44 | The lift | 0.418 → 0.901 and the five rows | V2 |
| 1:44–1:52 | Partners | distil labs, Aikido, Gradium, Gemini (build time) | Music |
| 1:52–2:00 | Close | Zermatt, team names | V3 |

The clips open with the most impressive visual (the route scan in R2), then the first-person view with the camera turning (R3).

## How the architecture shows

Every R clip gets a caption strip on the right panel that says which model handled the sentence.

| Clip | Caption |
| --- | --- |
| R2 scan | Router → Controller · route scan |
| R3 POV | Router → Controller · first-person view |
| R4 fly + slope | Router → Controller · fly to · slope layer |
| R5 two in one | Router → Knowledge + Controller · two commands in one sentence |
| R6 level three | Router → Knowledge · stored SLF answer |
| R7 camera | Router → camera → 0.8B describer → trained vision interpreter |
| R8 emergency | Router → Emergency · rescue report |
| R9 first aid | Router → Knowledge · first-aid card |
| R10 SMS | Rescue report sent by Vonage SMS when signal returns |

## Shot list (what to record)

Record on the iPhone 16 Pro, airplane mode on (except R10), screen recording with the microphone on.

| File | Length | Say | Show |
| --- | --- | --- | --- |
| face-intro.mov | 16 s | The V1 lines, to the lens | Wiktor's face, cut into a circle over the slides (see below) |
| R1-airplane.mov | 6 s | (nothing) | Control Centre, airplane mode on, open Summit on the 3D Zermatt map |
| R2-scan.mov | 10 s | "Find a route to the Gandegg hut." | Route scan animation and the route options |
| R3-pov.mov | 10 s | "Option one." "Let's go." "Look around." | First-person view, full turn of the camera |
| R4-fly-slope.mov | 8 s | "Back to the map." "Fly to the Hörnli hut." "Where is it steeper than thirty degrees?" | Fly-to, then the slope overlay |
| R5-two-in-one.mov | 8 s | "What's the avalanche risk at the Breithorn, and fly me there." | Bulletin answer and the fly-to |
| R6-level-three.mov | 6 s | "What does level three considerable mean?" | Stored answer read aloud |
| R7-camera.mov | 7 s | Open the camera, use the tested cornice photo | "Possible hazard" result |
| R8-emergency.mov | 8 s | "Emergency. My friend fell, his leg is broken, he is conscious. There are two of us." | Rescue report with position |
| R9-first-aid.mov | 5 s | "How do I put on a pressure bandage?" | First-aid card |
| R10-sms.mov | 7 s | Airplane mode off | Report sent by SMS (Vonage) |
| R11-tavily.mov (optional) | 6 s | Pre-trip briefing online | Tavily live conditions |

Voice-overs (record as .m4a, quiet room, phone 20 cm away): V1-pain only as a backup if face-intro audio is noisy, V4-architecture (12 s), V2-lift (20 s),
V3-close (8 s).

## Recording face-intro

The face is cropped into a circle (about 300 px wide) that sits in the bottom-right corner of the headline slides for the whole pain section.

- Back camera, 4K 30 fps, portrait or landscape, phone at eye level on a stand or leaned on books, about 70 cm away.
- Frame tight: head and the top of the shoulders, face in the middle of the picture, with space all round so the circle crop doesn't cut the chin or hair.
- Plain, calm background (a wall), lighter or darker than the face; no window behind.
- Face a window so the light is even on the face.
- Keep the head fairly still, so it stays centred in the circle.
- Quiet room; an AirPods mic is better than the phone mic.
- Look into the lens. Say the V1 lines once at a normal pace (16 s), 2 seconds of silence before and after. Do 3 takes.

## Recording and sending

- Put every file in `~/Desktop/summit-video/` by about 12:30, named exactly as above.
- The finished slide clips are already in `~/Desktop/summit-video/my-clips/`.
- Do 2 takes of each clip; keep the cleaner one.
- Battery full, Do Not Disturb on, auto-lock off, demo position at the Hörnli hut.

## Don't record

- No "through X" or "keep away from X" phrasing.
- No photo that was not tested (use the cornice photo).
- No German, French or Italian speech (speech is English only in this build).
- Never the word "safe".
- No SMS in airplane mode.
- No real emergency call.

## Script to read

**V1, pain (Wiktor, face bubble from face-intro, 16 s).** "In May 2025, five ski tourers were found dead on a glacier near Zermatt. Last year Swiss
air rescue Rega helped 36 patients a day. And up there, this is what your phone shows: no service. Exactly when you
need the map, the avalanche bulletin and a way to call for help."

**V4, architecture (Nicholas, 12 s).** "Summit runs entirely on the iPhone. A small router, fine-tuned with distil
labs, sends each request to one of three specialists: controller, knowledge or emergency. Photos go to a vision model
and a trained interpreter. All on one 2B base in llama.cpp."

**R2 to R10.** The sentences in the shot list, spoken to the phone.

**V2, the lift (Aristé, 20 s).** "Every answer you saw was picked by a small model we fine-tuned with distil labs. On
292 requests it never saw in training, untrained Qwen 2B gets 42 percent exactly right. Fine-tuned, 90 percent. 0.418
to 0.901. The emergency report goes from 0.35 to 0.83, the photo interpreter from 0.28 to 0.87. And on an iPhone 16
Pro in airplane mode: 10 of 10 spoken requests, 1.4 GB at peak."

**V3, close (Wiktor, 8 s).** "Zermatt counted 2.67 million overnight stays in 2023, guests from all over the world.
We want Summit in their pocket next season. We are Wiktor, Nicholas and Aristé."

## Numbers used (README.md on main, llama.cpp Q4_K_M)

| Model | Untrained Qwen3.5-2B | Fine-tuned |
| --- | --- | --- |
| End to end (292 test rows) | 0.418 | **0.901** |
| Router | 0.654 | **0.976** |
| Controller (94 rows) | 0.670 | **0.968** |
| Emergency (23 rows) | 0.348 | **0.826** |
| Knowledge | 0.589 | **0.906** |
| Vision interpreter | 0.282 | **0.867** |

Also: team's 50 commands 33 → 49; two commands in one sentence 5/16 → 16/16; written DE/FR/IT 17/33 → 32/33; photos
(228 rows) exact answers 57 → 150, missed hazards 2 → 0; iPhone 16 Pro airplane mode 10/10 spoken requests, 3/3
photos, peak 1.4 GB, 3–10 s per request, 18 s per photo.

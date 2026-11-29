# Summit 2-minute pitch plan

Copy of the team doc (updated 29 Nov 2026 with the numbers in README.md): https://claude.ai/artifact/DTgumbgnaEBcwEpVnWkSkU. The doc is the live version.

## At a glance

Six blocks. The lift of our models gets the longest block after the demo (30 s, its own slide), because it is what
the distil labs track scores. Pitches Sunday 29 Nov 15:30, deadline 14:00. Speaker roles are a proposal.

| Time | Block | Speaker | On screen |
| --- | --- | --- | --- |
| 0:00–0:20 | Pain: real headlines | Wiktor | Slide 1: 3 real headlines (outlet + date), then a black screen with "No service" |
| 0:20–0:30 | Solution in one line + airplane mode on | Wiktor | iPhone mirrored: Control Centre, airplane mode on, Summit on the 3D Zermatt map |
| 0:30–1:05 | Live demo, 4 spoken commands | Nicholas (holds the phone and speaks) | iPhone mirrored full screen |
| 1:05–1:35 | The lift: tuned vs base | Aristé | Slide 2: one big number 0.418 → 0.901, five rows below |
| 1:35–1:50 | How it runs offline + partners | Aristé | Slide 3: the system diagram with 4 partner logos |
| 1:50–2:00 | Zermatt + the ask | Wiktor | Slide 4: Zermatt photo, one line, team names |

About 280 spoken words. 4 slides. The phone is the only demo device.

## Script, word for word

*Italics* are actions.

**0:00 Wiktor (pain).** *Slide 1.* "In May 2025, five ski tourers were found dead on a glacier near Zermatt. Last year
Swiss air rescue Rega helped 36 patients a day. *Click: black screen, "No service".* And up there, this is what your
phone shows. Exactly when you need the map, the avalanche bulletin and a way to call for help. With gloves on."

**0:20 Wiktor (solution).** *Airplane mode on.* "This is Summit: a mountain assistant you talk to, and it runs
entirely on this iPhone. Airplane mode is on."

**0:30 Nicholas (demo).**
1. "Fly to the Hörnli hut." *The 3D map flies to the hut.*
2. "Where is it steeper than thirty degrees?" *Slope overlay.*
3. "What is the avalanche danger here?" *Stored SLF bulletin read with its date.* "That is the official SLF bulletin
   with its issue date. The model picks which stored answer to read. It never writes one."
4. "Emergency. My friend fell, his leg is broken, he is conscious. There are two of us." *Rescue report.* "A rescue
   report with our position, ready to read to Rega on 1414, or to send as an SMS the moment one bar comes back."

**1:05 Aristé (the lift).** *Slide 2.* "Every answer you just saw was picked by a small model we fine-tuned with
distil labs. Same base model, same runtime as the phone, on test requests it never saw in training. Untrained, Qwen 2B
gets 42 percent of requests exactly right, end to end. Fine-tuned, 90 percent. 0.418 to 0.901, on 292 held-out
requests. And each of our five models beats its own base: the emergency report goes from 0.35 to 0.83, the photo
hazard interpreter from 0.28 to 0.87. And it runs on the phone: on an iPhone 16 Pro in airplane mode, 10 of 10 spoken requests answered, 1.4 GB of memory at peak."

**1:35 Aristé (offline + partners).** *Slide 3.* "Five specialist adapters of 87 MB each share one 2B base in
llama.cpp on the phone. WhisperKit hears you, Gradium's Phonon voice answers, nothing needs the internet. Trained with
distil labs, code scanned with Aikido, voice by Gradium, and Gemini helped us build it."

**1:50 Wiktor (close).** *Slide 4.* "Zermatt counted 2.67 million overnight stays in 2023, guests from all over the
world, third in Switzerland after Geneva and Zurich. We want Summit in their pocket next season. We are Wiktor,
Nicholas and Aristé. Thank you."

Aikido and Gemini are not in the repo yet (no scan report, no Gemini step). Run the scan and agree what Gemini did, or
drop those words.

## Pain slide and Zermatt facts (sources opened 28 Nov)

| Headline (verbatim) | Outlet | Date |
| --- | --- | --- |
| [5 skiers found dead on glacier in Switzerland; another skier killed by avalanche](https://www.cbsnews.com/news/switzerland-skiers-dead-glacier-avalanche) | CBS News (AP) | 25 May 2025 |
| [36 patients per day: more Rega missions than in the previous year](https://www.rega.ch/en/news/news-from-the-world-of-rega/detail/36-patients-per-day-more-rega-missions-than-in-the-previous-year) | Rega | 4 Feb 2026 |
| [More mountain emergencies keep Swiss rescue service busy](https://www.swissinfo.ch/eng/swiss-politics/more-mountain-emergencies-keep-swiss-rescue-service-busy/91902976) | swissinfo.ch | 15 Aug 2026 |
| Spare, old: [Hikers saved by Whatsapp message after falling in Swiss mountains](https://www.thelocal.ch/20180118/hikers-saved-by-whatsapp-message-after-falling-in-swiss-mountains) ("they had no signal to make calls") | The Local | 18 Jan 2018 |

Zermatt: [AGM Zermatt Tourism: A magical financial year](https://zermatt.swiss/en/news/agm-zermatt-tourism-magical-financial-year)
(7 Feb 2024): 2,667,357 overnight stays in 2023, +19.17%, third after Geneva and Zurich. Not verified: foreign-guest
share, any Zermatt innovation project, a recent headline blaming missing signal.

## Slide 2: the lift (llama.cpp Q4_K_M, from `model/specialists/RESULTS.md` on `lane/model`)

| Model | Untrained Qwen3.5-2B | Fine-tuned | Test rows |
| --- | --- | --- | --- |
| Router | 0.654 | **0.976** | 292 |
| Controller | 0.670 | **0.968** | 94 |
| Emergency | 0.348 | **0.826** | 23 |
| Knowledge | 0.589 | **0.906** | 192 |
| Vision interpreter | 0.282 | **0.867** | 241 |
| **End to end** | **0.418** | **0.901** | 292 |

Caveats for Q&A: emergency set is 23 rows (1 row = 4 points); measured on a MacBook with the phone's runtime.

## If the live demo fails

1. **A, live models** (needs tonight's merge).
2. **B, backup video**: the four sentences recorded on the iPhone in airplane mode, under 35 s, on two devices.
3. **C, scripted demo mode** (`ScriptedPipeline`) if the merge isn't done by Sunday 13:00. Say so: "The map, voice
   and screens are the real app; the answers in this run are scripted. The scores are measured." Never call it live.

## Rehearsal checklist

- [ ] Aikido scan + screenshot; one line on Gemini's build-time role
- [ ] Merged app on the iPhone 16 Pro, airplane mode, 4 sentences right 3 times in a row
- [ ] Seconds per request measured; over ~4 s, cut sentence 2
- [ ] Demo position = Hörnli hut (`FixedLocation.hornliHut`)
- [ ] SLF bulletin current, date reads aloud correctly
- [ ] Backup video on two devices
- [ ] Mirroring tested in the hall (cable; AirPlay needs Wi-Fi)
- [ ] Phone: battery full, Do Not Disturb, auto-lock off
- [ ] Slide 2 numbers copied from `RESULTS.md`
- [ ] 3 timed full runs, hard stop 2:00; Q&A drill
- [ ] Submit before 14:00

## Likely judge questions

| Question | Short answer |
| --- | --- |
| How do you know fine-tuning helped? | Same base, prompt, llama.cpp Q4_K_M; held-out sets; exact match. 0.418 → 0.901 |
| Measured on the phone? | Scores on a MacBook with the phone's engine; iPhone 16 Pro, airplane mode: 10/10 spoken requests, 3/3 photos, peak 1.4 GB, 3-10 s per request |
| Why several small models? | distil labs' advice; each beats its own base; one base + 87 MB adapters |
| Model wrong in an emergency? | It only fills a form from what you said; you check it; the call is a normal call to 1414/112 |
| Does it say a slope is safe? | Never. Official SLF bulletin with its date, steep-slope layer. An aid, not a guide |
| Crevasse from a photo? | Sometimes: yes/no questions + trained interpreter, 228 held-out photo rows: exact 57 → 150, missed hazards 2 → 0, 38/72 false alarms; says "possible hazard", never "no hazard" |
| Languages? | Speech is English in this build; written DE/FR/IT sentences 17 → 32 of 33 |

## Words to avoid

Never "safe", "no danger", "no crevasse"; never "replaces a guide"; no number not in `RESULTS.md` (the headline is llama.cpp 0.901); no "through X / keep away from X"; never call scripted mode live.

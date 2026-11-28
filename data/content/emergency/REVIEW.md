# Emergency pack: review fixes

Date: **2026-11-28**. Pack: `emergency.json` (version 2026-11-28); `emergency.md` regenerated from it; `README.md`
updated.

Lenses: **accuracy** (A, 22 issues), **harm** (H, 28 issues), **voice** (V, 28 issues). 78 issues: **77 applied**
(several merged across lenses, some softened, one corrected against a source), **1 skipped** (V27).

Checks after the fixes: `python3 -m json.tool` reports the JSON valid; `check_packs.py /mnt/project-files/content/`
reports OK, with no error or warning for this pack; `emergency.md` equals a fresh render of the JSON;
`reviewed_by_expert` is still false; the `source_checked` dates, entry ids and field names are unchanged (only the
`casualty_state` extra line moved into the template); "safe", "safely" and "safety" appear nowhere in app text.

## Open items

1. **Needs a source check: anchor rules.** "Stay clipped to an anchor" (`helicopter_signals.steps[0]`,
   `helicopter_approach.steps[2]`, `waiting_for_rescue.steps[6]`) and "Do not unclip from an anchor to signal"
   (`helicopter_signals.do_not[3]`). They rest on Air Zermatt's "own protection first" and Rega's rotor-wind figure,
   plus standard alpine practice. Find a Rega, Air Zermatt or ICAR winch-rescue page.
2. **Needs a source check: winch hook and anchor (A14).** "Never clip the winch hook to an anchor" was left out; the
   card says "let the rescuer make every connection". Add the explicit rule once a source is found.
3. **Needs a source check: glacier travel.** "Do not send anyone across a glacier alone or unroped to fetch help"
   (`no_signal.do_not[3]`) and "cross a glacier" in `helicopter_approach.do_not[4]` rest on general alpine practice.
4. **Needs a source check: rescuers keeping warm** (`waiting_for_rescue.do_not[4]`), general practice.
5. **Needs a source check: "hang up only when told"** (`mark_position.steps[5]`), general dispatcher practice. The
   ERC 2025 lay booklet may cover it.
6. **Needs a source check: Precise Location** (`how_to_alert_rega.before_the_trip[1]`). Add an Apple Support page.
7. **Needs a source check: Italian 118 and 115.** The ministry page (salute.gov.it) could not be opened (fetch budget).
   The pack only says 118 is a Swiss fire number and to dial 112 in Italy; it does not say what 118 is in Italy.
8. **Needs a source check: rescue of uninjured parties** ("even if nobody is hurt" in `numbers[1414].use_for`). The
   harm reviewer cites Rega's article "Rescue from the dark rock face", which was not opened here.
9. **First-aid lane:** mirror the transceiver rule in the `avalanche_victim` card: switch the phone completely off
   (not flight mode) while searching, or keep it more than 10 m from the searchers (UIAA 2023). The reviewer's 50 cm
   is the UIAA distance for devices the search needs, such as a headlamp, not for phones. Round 2, open item 6, gives
   the exact replacement lines and adds the hazards `avalanche` card.
10. **Schema owner** (`SCHEMA.md`, outside this folder): document the emergency pack's top-level keys (`numbers`,
    `how_to_alert_rega`, `rescue_call_script`), and decide on a `kind` field for number rows (V27) and a
    `spoken_format` key for the script (V3). `README.md` covers both for now.
11. **Contract and app lanes:** `RescueReport` has no timestamp for the position fix, so `{fix_time}` falls back to
    `created_at`. The app should show the Italian 112 row first south of the border, open the `cpr` card when the
    first `waiting_for_rescue` trigger applies, and read script numbers digit by digit.
12. **Not re-opened in this pass:** Rega's Q&A, helicopter page and checklist, and Apple's satellite page. Wording
    that rests on them (Rega's advice for the border, the SMS conditions, "Rega also lists", iPhone 14, iOS 16.4, Italy
    and the 112-first flow) follows what the accuracy and harm reviewers checked on 2026-11-27.
13. **Generator out of date:** the script that first built `emergency.json` (`build_emergency.py` in the authoring
    session's scratchpad) still holds the old text. Do not rerun it; edit the JSON.
14. **Expert review** is still needed for every change, above all the CPR trigger, the transceiver rule and the
    anchor and winch lines.

## Sources added

Opened with WebFetch on 2026-11-27, just before the shared fetch budget ran out:

- Montagna.TV, "In Valle d'Aosta attivo il 112…" (12 Apr 2017): 112 active in the Aosta Valley since 11 April 2017;
  one first answer for all emergency calls; connects to Soccorso Alpino Valdostano.
- Scotland's Charity Air Ambulance (SCAA), "The danger of laser pointers and high-powered torches for air
  ambulances": a pilot asks people never to shine a light at the helicopter and to light the ground in front of them.
- Air Zermatt, "In an emergency": own protection first; secure the accident site; rockfall as a danger to rescuers;
  first aid until the rescue service arrives; hoist or landing site.
- Air Zermatt, "144: your emergency number": 144 in Valais reaches the KWRO, which deploys the rescue helicopters.
  The page names only Air Zermatt.
- wilderlife.nz, "Helicopters": do not touch a strop from a hovering helicopter until it has touched the ground
  (static).
- UIAA, "Avalanche beacons recommendation" (V1, 2023-10-26): the searcher switches communication devices completely
  off (no airplane mode); devices left on stay more than 10 m away; more than 20 cm in send mode.

Reused, already opened by the pack author on 2026-11-27: the ERC Guidelines 2025 lay booklet (now cited by
`waiting_for_rescue`) and the OFCOM emergency-call reference model (now also cited by `how_to_alert_rega`).

## Accuracy lens

- A1 · numbers (new row), `numbers[+41 333 333 333].notes`, `no_signal.call_for_help_if` · Applied. New "Emergency number in Italy" row after the Swiss 112, citing Montagna.TV and Rega's Q&A, numbers and app pages. The +41 333 notes now say to dial it from an Italian network and that the local number on the Italian side is 112. New `no_signal` trigger: on the Italian side or an Italian network, call 112. "In Italy 118 is the medical number" was not added (open item 7).
- A2 · `numbers[1414].use_for` · Applied the reviewer's wording, merged with H26 (stuck, lost, exhausted, or caught by weather or darkness, even if nobody is hurt).
- A3 · `waiting_for_rescue.call_for_help_if[0]` · Applied. Split in two. The CPR line uses the ERC trigger "stops responding and is not breathing normally" (from V4): start CPR at once (see the CPR card) and call again on speaker. Added the ERC 2025 lay booklet. There is no `related` field in emergency entries, so the README asks the app to open `cpr`.
- A4 · `waiting_for_rescue.steps[1]`, `steps[2]`, `do_not` · Applied as proposed: move them gently and as little as possible; cover them, including the head, and shelter them; new do_not "Do not let a cold, drowsy casualty stand up or walk" (the ICAR paper was already cited). Still 7 steps.
- A5 · `waiting_for_rescue.steps[5]`, `helicopter_approach.do_not`, `alpine_distress_signal.do_not` · Applied: "at night, light the ground, never the helicopter", plus do_not lines in both cards (and in `helicopter_signals`, H16). SCAA verified and cited.
- A6 · `no_signal.steps[0]` · Applied, merged with V9 and H5: "Even if the phone shows No Service or SOS, dial 112; it may connect through another network." 1414 stays in the trigger for when a network appears.
- A7 · `no_signal.steps[3]`, `methods[3]` · Applied, merged with H2: foreign SIM, foreign network or abroad uses +41 76 601 14 14; `methods[3]` names all three cases.
- A8 · `no_signal.steps[2]`, `methods[4]`, `no_signal.uncertainty` · Applied: dial 112 under open sky, then tap Emergency Text via Satellite; `methods[4]` as proposed; the uncertainty line now asks for a clear view of the sky and horizon, which mountains and steep valleys can block.
- A9 · `no_signal.spoken_summary` · Applied: "1 1 2", in a summary rewritten with H8, V1 and V2.
- A10 · `helicopter_approach.spoken_summary`, `steps[0]`–`[1]`, `do_not` · Applied, merged with H14 and V7: the summary says "if the ground allows, pick an open spot"; `steps[0]` "On open, easy ground, pick a cable-free spot…"; `steps[1]` "If you are alone, stay with the casualty; the crew will choose where to land or winch."; do_not "Do not leave the casualty alone, or cross a glacier or steep ground, to find a landing spot; the crew can winch." The old cables step was merged into `steps[0]`, and "Approach only once the rotor has stopped…" was dropped as a duplicate of `do_not[0]`, to stay at 7 steps.
- A11 · `how_to_alert_rega.valais_note`, `numbers[144].use_for` · Applied: "the Swiss side of the Matterhorn", plus "The south side (Breuil-Cervinia, the Lion ridge) is in Italy: call 112 there."
- A12 · call-back wording in `waiting_for_rescue.steps[4]`, `spoken_summary` and `do_not[1]`, `mark_position.steps[5]`, `valais_note` · Applied: answer every call, even from an unknown number; "the rescuers' call"; "rescuers may call back on". `valais_note` says the KWRO sends the helicopters (for example Air Zermatt) and that the call-back may come from 144 or a helicopter crew. Softened: "usually Air Zermatt or Air-Glaciers, not Rega" was not added, because the verified Air Zermatt 144 page (now cited) names only Air Zermatt and does not say "usually".
- A13 · `waiting_for_rescue.steps[6]` · Applied, merged with H18: "Keep everyone out of rockfall and avalanche paths; on steep ground, stay clipped in and stop the casualty sliding." Air Zermatt "In an emergency" verified and cited.
- A14 · `helicopter_approach.do_not` (winch) · Applied, softened: "Do not touch the winch hook or cable until it has touched the ground, and let the rescuer make every connection." wilderlife.nz verified and cited for the static rule. The explicit anchor rule was left out (open item 2).
- A15 · `rescue_call_script.extra_lines` (casualty state) · Applied, using the reviewer's alternative: "Conscious: {conscious}. Breathing: {breathing}." now sits in the template right after "What happened". The `casualty_state` extra line was removed. The README fill rule keeps the sentence whenever anyone is hurt (merged with H23).
- A16 · `how_to_alert_rega.methods[9]` (transceiver) · Applied, corrected against a source: the UIAA 2023 recommendation (opened and cited) says the searcher switches the phone completely off, not into flight mode, and that phones left on stay more than 10 m away. The 50 cm figure is for devices the search needs. Mirroring this in the first-aid card is open item 9.
- A17 · `helicopter_signals.spoken_summary`, `steps[2]` · Applied: "stretch one arm up and the other down in one slanting line" (merged with V16 and V17).
- A18 · `numbers[112].use_for` · Applied as proposed; the row name is now "European emergency number (in Switzerland)".
- A19 · `mark_position.uncertainty` · Applied as proposed.
- A20 · `no_signal.steps[4]` · Applied, merged with H10: "press its SOS button, or message alarm@rega.ch if you stored it"; `methods[5]` follows the same order.
- A21 · `no_signal.steps[1]` · Applied with H13's wording ("If you can move without danger, try again from another spot"). "A higher or more open spot" was not added: no cited source says so.
- A22 · `rescue_call_script.template` · Applied: "latitude {lat} north, longitude {lon} east" (both times); "If we are cut off, call me back on this number." (also in `extra_lines.insert_before`); LV95 shown in digit groups on screen and read digit by digit (README). `word_count` is 68, including H20's sentence and the casualty sentence.

## Harm lens

- H1 · numbers (Italy row, Swiss labels, 118, 144) · Applied: Italy row (A1); "(Switzerland)" in the names of 144, 117, 118 and 145; 118 `use_for` is "Fire, in Switzerland only. In Italy, dial 112."; 144 says "Swiss side of the Matterhorn"; Rega's advice (sure you are abroad, call 112; unsure near the border, use the Rega app first) is in the Italy row's notes; the README tells the app to show 112 first south of the border. Softened: "do not work on Italian networks" became "may not connect"; the meanings of 118 and 115 in Italy were not added (open item 7).
- H2 · `no_signal.steps[3]`, `methods[3]` · Applied (A7).
- H3 · `helicopter_signals.steps[0]`, `do_not` · Applied: "Face the helicopter, back to the wind; on steep or exposed ground, stay clipped to an anchor."; do_not "Do not unclip from an anchor to signal or to move toward the helicopter."; Air Zermatt "In an emergency" cited. Open item 1.
- H4 · `how_to_alert_rega.methods[1]` · Applied as proposed.
- H5 · `no_signal.steps[0]`, `call_for_help_if` · Applied: step 1 now dials 112 (A6); new trigger "On the Italian side, or if the phone shows an Italian network: call 112; 1414 and 144 may not connect there."
- H6 · `waiting_for_rescue.call_for_help_if[0]` · Applied. CPR line as in A3, with the trigger narrowed to "stops responding and is not breathing normally", because someone who stops responding but breathes normally needs the recovery position, not CPR. The signs of getting worse are listed as proposed: drowsy, confused or harder to wake, stops shivering while still cold, bleeds again.
- H7 · `waiting_for_rescue.steps[1]` · Applied (A4's wording).
- H8 · `no_signal.spoken_summary` · Applied: "1 1 2" and "if you can move without danger" (40 words, 2 sentences).
- H9 · `no_signal.steps[2]` · Applied (A8).
- H10 · `no_signal.steps[4]`, `methods[5]` · Applied (A20), with the SOS button first because it needs no stored address and also works abroad.
- H11 · `no_signal.do_not[0]` · Applied, softened: "Do not count on an SMS: Rega says it can fail to arrive, so keep trying other ways until you get a reply." "Until Rega replies" was avoided because no source says Rega always replies. The same idea was added to `methods[3]` and the SMS row's notes.
- H12 · `methods[8]`, `no_signal.steps[6]`, `no_signal.do_not` · Applied. `methods[8]`: "If people can reach the nearest hut or lift station without danger, send them, preferably two together, with your position written down." This keeps the source's "one or preferably two". `steps[6]` as proposed. The do_not was narrowed to "Do not send anyone across a glacier alone or unroped to fetch help." (open item 3).
- H13 · `no_signal.steps[1]`, `methods[2]` · Applied as proposed; `methods[2]` merged with V25.
- H14 · `helicopter_approach` (`steps[0]`, summary, `do_not`), `helicopter_arrival[0]` · Applied (A10). do_not "Do not move the casualty to the landing spot unless the crew asks you to." (softened from "the crew comes to them"). `helicopter_arrival[0]`: "If the ground allows: … otherwise the crew can winch. Always remove or secure loose items".
- H15 · `helicopter_approach.do_not` (winch) · Applied: new `steps[2]` "On steep ground, stay clipped to your anchor until the crew tells you to unclip." (V8) plus the winch do_not from A14. Open items 1 and 2.
- H16 · `waiting_for_rescue.steps[5]`, `helicopter_signals.do_not` · Applied (A5). The `helicopter_signals` do_not reads "Do not shine a headlamp or torch at the helicopter; light the ground near you instead." SCAA cited.
- H17 · `helicopter_approach.steps[2]` (rescue blanket) · Applied: "Pack away or weigh down jackets, rucksacks and mats; tuck in or hold any rescue blanket." The blanket is named only as an example of the loose items Rega already lists; nothing is claimed about rotors.
- H18 · `waiting_for_rescue.steps[6]`, `do_not` · Applied (A13); do_not "Do not let yourselves get cold: put on spare layers, and eat and drink while you wait." (open item 4).
- H19 · `mark_position.steps[5]` · Applied, merged with A12 and V23: "Give a call-back number; hang up only when told. Keep the line free; answer every call, even unknown ones." (open item 5).
- H20 · `rescue_call_script` (accuracy and time of the fix) · Applied: "Accuracy about {accuracy_m} metres, fixed at {fix_time}." follows the Swiss grid sentence; two new placeholders; README fill rules, including "This position may be out of date." for an old fix. `{fix_time}` falls back to `created_at` (open item 11).
- H21 · `helicopter_approach.do_not[3]` · Applied as proposed.
- H22 · `rescue_call_script` "Please call back…" · Applied (A22).
- H23 · `rescue_call_script` (casualty state position) · Applied (A15): placed right after "What happened", as the accuracy reviewer proposed, rather than before it; kept whenever anyone is hurt, even as "unknown".
- H24 · `waiting_for_rescue.spoken_summary` · Applied with V5's wording, which includes "keep checking their breathing".
- H25 · `alpine_distress_signal.steps[1]` · Applied: "Use a whistle, shouts, a headlamp or a bright cloth; use the phone light only if nothing else works." (merged with V19).
- H26 · `numbers[1414].use_for` · Applied (merged into A2). Open item 8.
- H27 · `how_to_alert_rega.methods[9]` · Applied: "watch for further avalanches" now comes first (the SLF leaflet was already cited).
- H28 · `how_to_alert_rega.before_the_trip[1]` · Applied, merged with V28: Precise Location for the Rega app and for this app. Open item 6.

## Voice lens

- V1 · `no_signal.spoken_summary` (digits) · Applied.
- V2 · `no_signal.spoken_summary` (rewrite) · Applied, merged: "call 1 1 2", the danger qualifier (H8), "satellite SOS" and "six whistles or flashes a minute"; the SMS details stay in `steps[3]`.
- V3 · `rescue_call_script` (spoken format) · Applied in the README placeholder section: `{callback_number}`, `{lv95_e}` and `{lv95_n}` are written digit by digit, and lat and lon are read digit by digit. The `spoken_format` JSON key was not added, to keep the schema (open item 10).
- V4 · `waiting_for_rescue.call_for_help_if[0]` · Applied (A3, H6); this reviewer's trigger wording was used.
- V5 · `waiting_for_rescue.spoken_summary` · Applied as proposed (36 words).
- V6 · `waiting_for_rescue.steps[1]`, `steps[2]` · Applied: A4's wording for `steps[1]`, `steps[2]` as proposed.
- V7 · `helicopter_approach.spoken_summary` · Applied, with the harm qualifier "if the ground allows" in place of "if you can" (38 words).
- V8 · `helicopter_approach.steps` · Applied: `steps[0]` and `[1]` merged (A10's wording); new `steps[2]` "On steep ground, stay clipped to your anchor until the crew tells you to unclip."; still 7 steps. Open item 1.
- V9 · `no_signal.steps[0]` · Applied (A6): "No Service or SOS". The step dials 112 only, following the accuracy reviewer's reason that a phone in SOS mode may not place 1414.
- V10 · `numbers[1414].notes`, `no_signal.call_for_help_if[1]` · Applied. The 1414 notes end "…where 1414 may not reach Rega: use the Rega app, +41 333 333 333 or 112." The trigger reads "Near the border and unsure which country you are in: use the Rega app first, or call 112, which works in both countries." (Rega's app-first advice kept).
- V11 · `no_signal.steps[2]`, `uncertainty` · Applied (A8).
- V12 · `helicopter_signals.call_for_help_if[1]` · Applied as proposed.
- V13 · `alpine_distress_signal.call_for_help_if` · Applied as proposed.
- V14 · `helicopter_approach.call_for_help_if` · Applied as proposed.
- V15 · `mark_position.call_for_help_if` · Applied as proposed.
- V16 · `helicopter_signals.spoken_summary` · Applied, merged with A17's slanting line (36 words).
- V17 · `helicopter_signals.steps[2]` · Applied: the verb "stretch" added, with A17's slanting line.
- V18 · `alpine_distress_signal.steps[4]` · Applied as proposed.
- V19 · `alpine_distress_signal.steps[1]` · Applied (H25): the phone light is kept as a last resort rather than dropped.
- V20 · `mark_position.spoken_summary` · Applied as proposed (33 words).
- V21 · `mark_position.uncertainty` · Applied (same text as A19).
- V22 · `waiting_for_rescue.steps[4]`, `do_not[1]` · Applied: `do_not[1]` as proposed; `steps[4]` uses A12's "answer every call, even from an unknown number", which also drops "Rega's".
- V23 · `mark_position.steps[5]` · Applied (H19).
- V24 · `no_signal.do_not[1]` · Applied. The same "nearly flat battery" wording in `methods[3]` and the 1414 notes now reads "battery almost empty".
- V25 · `how_to_alert_rega.methods[2]` · Applied, merged with H13.
- V26 · `rescue_call_script` (fill rules) · Applied in the README: "Altitude unknown" when `elevation_m` is null; ", near {nearest_place}" dropped when no place is known.
- V27 · `numbers` (`kind` field) and `SCHEMA.md` · **Skipped**: a new field changes the pack schema, and `SCHEMA.md` is outside this folder. The README now lists which rows get a call button and says the SMS number, radio channel and e-mail address get none (open item 10).
- V28 · `how_to_alert_rega.before_the_trip[1]` · Applied (H28); it now names "the Rega app" and "this app".

## Round 2 (2026-11-28)

### Open items (round 2, updated after the fix pass)

1. **Needs a source check: staying clipped in during a storm** (`move_or_wait.steps[2]`: "staying clipped in where
   you could fall"). Neither DAV storm page says it: "Unwetter im Gebirge" and "So funktioniert ein Gewitter" (both
   opened in the fix pass) only say to leave via ferratas and secured passages at once. ÖKAS, "Fatal via ferrata
   accident during a thunderstorm" (opened in the fix pass, not cited) reports that there are no clear
   recommendations on unclipping in a storm, and describes a climber who unclipped to go on without a belay. Same
   basis as round-1 open item 1 and the hazards pack's open item 11 (its lightning card uses the same words).
2. **Needs a source check: "Stay clipped in on steep ground"** (`stuck_or_lost.steps[5]`). It rests on Air Zermatt's
   "own protection first" (now cited) and on BMC's "make yourselves safe either by moving or anchoring yourselves",
   which supports `steps[3]` ("anchor yourselves"); like round-1 open item 1.
3. **Needs a source check: leaving flight mode now and then to try 112** (`waiting_for_rescue.faq[3]`). BMC (phones)
   and OS Maps support flight mode when there is no signal; neither says to leave it from time to time to retry.
4. **Expert review** of the five cards, above all `crevasse_fall` (anchor, prusik, lip) and the transceiver and
   probing steps of `avalanche_burial`, and of the fix-pass lines that have no direct source line: "never the
   anchor's axe" (`crevasse_fall.steps[4]`); "go near the edge only roped to an anchor" after an unroped fall
   (`crevasse_fall.uncertainty`, extending `do_not[0]`); phones back on after the search (`avalanche_burial.do_not[4]`,
   `call_for_help_if[3]`: KAT switches them off "for the duration of the search" and says nothing about after); and
   "unless the spot is dangerous" (`going_for_help.call_for_help_if[0]`).
5. **10 or 15 minutes, and the digging distance:** a rescue expert should choose one burial-time figure (KAT 2026:
   10; the 2022 SLF leaflet and DAV: 15). The card now uses KAT's digging distance (start 1 burial depth downhill of
   the probe on deposits of 20 degrees or more, 2 on flat ones); DAV says 1 to 1.5 times. The first-aid and hazards
   packs give neither figure.
6. **First-aid and hazards lanes** (same as round-1 open item 9; keep open until both are changed). For
   `incident_type` avalanche the emergency screen shows `avalanche_burial` with the first-aid card `avalanche_victim`,
   and today they disagree on phones during the search (KAT 2026 and UIAA 2023: completely off, including flight
   mode). First-aid `avalanche_victim.call_for_help_if[0]` should read: "Anyone was buried: call Rega 1414 or 112 at
   once if you have signal, then switch the phone completely off, not flight mode, while you search; a caller stays
   more than 10 metres from the searchers. With no signal, search first and call later." In hazards
   `avalanche.call_for_help_if[0]`, "well away from the searchers" should become "more than 10 metres from the
   searchers".
7. **First-aid lane:** `injury_keywords.suspension_trauma` only matches phrases with "crevasse", so a transcript with
   "crevice", "kravast", "snow bridge" or "bergschrund" puts `crevasse_fall` first here but never selects the
   first-aid card that `crevasse_fall.faq[2]` points to. Add such phrases there.
8. **`alpine_distress_signal`:** the MREW leaflet says to keep signalling until someone reaches you and not to stop
   when you hear a reply; `steps[3]` says to keep repeating "until you clearly see or hear an answer". Check against
   SAC and DAV before changing it.
9. **Round-1 open item 8** (uninjured parties) can be closed: Rega's "Rescue from the dark rock face", now cited by
   `stuck_or_lost`, could also go into `numbers[1414].sources`.
10. **Schema owner:** `SCHEMA.md` lists only the six round-1 emergency ids and none of the pack's top-level keys. Add
    the five new ids, `suggested_cards_for_incident_type` and `suggested_cards_when_call_fails`. `build_md.py` does
    not render the two lists; `README.md` shows them. Also decide whether the quick-link words belong in the JSON:
    the voice reviewer proposed a top-level `first_card_keywords` key (`avalanche_burial`: avalanche, avalanched,
    buried, under the snow; `crevasse_fall`: the crevasse words), skipped in the fix pass to keep the schema. Until
    then the words and the matching rule live only in `README.md` (mapping item 4).
11. **App lane:** put `avalanche_burial` first for burial words or `injury: buried`, and `crevasse_fall` first for the
    crevasse words, burial first when both match (README, mapping item 4); insert the call-failed cards, now
    `no_signal`, `alpine_distress_signal`, `going_for_help`, before `mark_position`; give `move_or_wait` a link to
    `get_hazard_advice(lightning)`; and once the user has left the casualty (`going_for_help`), never present the live
    fix as the casualty's position: offer the position saved before leaving, or label the fix "caller's position"
    (mapping item 2). `shared/tools.json` names the report fields `casualties`, `group_size` and `injury`; the README
    placeholder table still uses the `RescueReport` names.
12. **`mark_position`** (round 1, not in the fix list): it tells the user to read out "the coordinates on this screen"
    and to use the Rega app, which sends the phone's own position. A messenger who has left the casualty needs the
    warning that `going_for_help.do_not[3]` now gives; consider adding it there too until the app labels the fix
    (item 11).
13. **Keeping a waiting group warm** (`stuck_or_lost.steps[5]`, the `waiting_for_rescue` question) applies BMC's
    advice for a casualty, and the DAV storm page's hypothermia warning, to everyone; a direct source would be better
    (same as round-1 open item 4).
14. **Pages with little metadata:** BMC "What to do in a hill walking emergency" and "Using your phone in the
    mountains" show no author or date; Rega "Rescue in all weathers" and the MREW leaflet show no date.
15. **Keeping the phone on after the call** (`waiting_for_rescue.steps[4]`, `faq[3]`): the round-1 page behind
    `steps[4]` was not identified. Rega's "How to raise the alarm correctly", re-opened in the fix pass, does not say
    it; the AVS sheet's "ERREICHBAR BLEIBEN" (stay reachable) now supports it and is cited in `faq[3]` and the entry's
    sources.

### What round 2 did

Five rescue cards added to `emergency.json`, four questions added to `waiting_for_rescue`, and two quick-link lists
added; `emergency.md` re-rendered with `build_md.py emergency`; `README.md` updated (counts, entry table, keys,
mapping, crevasse words, hazard-screen note, decisions, gaps).

Checks: `python3 -m json.tool` reports the JSON valid; `check_packs.py /mnt/project-files/content/` reports
"emergency: 11 entries" with no error or warning for this pack; a rule check in the authoring scratchpad found no
problem (summaries at most 40 words and 2 sentences with no symbols or abbreviations, numbers digit by digit in speech,
3 to 7 steps under 20 words, `faq` answers at most 3 sentences, no "safe", "safely", "safety" or "unsafe" in app text
or publisher names, every URL opened on 2026-11-28 or already cited in this pack with its date). The eleven
earlier top-level keys (`numbers`, `how_to_alert_rega`, `rescue_call_script` and the pack metadata) and the five other
round-1 entries are unchanged; `waiting_for_rescue` only gained `faq`. Every new card has `source_checked: 2026-11-28` and `reviewed_by_expert: false`.

### Added

As first written; the fix pass at the end of this section changed several of these lines, and `emergency.json` holds
the current text.

- **`avalanche_burial`** (Avalanche burial: search and dig). Watch for more avalanches (SLF, KAT); with a
  connection alert Rega at once, the caller more than 10 m from the searchers, or alone make one short call, switch
  the phone off and search; with none, search first (SLF, same order as `how_to_alert_rega.methods[9]`); last-seen
  point and the search area below it (SLF, KAT); searchers' transceivers to search, all others off (KAT, SLF);
  phones completely off, not flight mode (UIAA 2023, KAT); signal, coarse and fine search (KAT); probe at right
  angles to the snow surface and leave it in at a strike (KAT, DAV, SLF); dig from downhill of the probe, 1 to 1.5
  times the burial depth away (DAV), swapping diggers every few minutes (KAT: every 2 to 4); paddle the snow, do not
  lift it (KAT, SLF); head and chest first, then the first-aid card (SLF, KAT, DAV); transceivers back to send
  afterwards (KAT, SLF). Questions: how much time (KAT), more than one burial (KAT), no probe strike (KAT).
- **`crevasse_fall`** (Rope partner in a crevasse). Drop, feet toward the crevasse, heels in (AVS, DAV); anchor with
  an ice screw or a buried axe and a sling (DAV, AVS); move the load slowly onto it and check it holds (DAV); go near
  the edge only on a prusik on the loaded rope (DAV, AVS); an ice axe under the rope at the lip (AVS); talk to them,
  ask about injuries, foot loop and leg movement (DAV, AVS, ICAR MEDCOM); haul only with a practised system (DAV,
  AVS); call Rega early (ICAR MEDCOM: a person stuck on a rope is an emergency, and an early alert is appropriate);
  slow down at the lip (DAV). Questions: snow anchor depths (AVS, DAV), climbing out alone (UIAA), why hanging is
  dangerous (ICAR MEDCOM).
- **`stuck_or_lost`** (Lost or stuck). Stop and breathe (DAV); check the position on the map, GPS works without
  signal (OS); go back only if sure and on easier ground (DAV, OS); neither on nor back: stay and call (DAV); call
  early, before dark, cold or tiredness (OS, Rega); spare layers, sit on a rucksack or rope out of the wind (BMC,
  DAV storms); after calling, stay put until contacted, or tell the rescuers first (MREW). Questions: calling when
  nobody is hurt, helicopters at night (Rega).
- **`move_or_wait`** (Move or wait?). Stay with anyone hurt (BMC); move out of rockfall or avalanche paths, or anchor
  (BMC, Air Zermatt); in a thunderstorm get off summits, ridges and fixed cables fast and see the lightning card (DAV
  storms, same advice as the hazards `lightning` card); otherwise stay put on steep, exposed or unknown ground,
  especially in darkness or fog (DAV, OS); stay put once rescuers know where you are (MREW); shelter only by a known,
  easier way (DAV, BMC); tell Rega before moving and give the new position (MREW, `waiting_for_rescue`). The
  `uncertainty` line points to the first-aid card for altitude sickness, where going down can be the treatment.
  Question: going down to get out of the cold.
- **`going_for_help`** (Going for help). First every way to alert, as in `no_signal`; write down the coordinates,
  time, injuries and number of people (BMC, MREW); leave the casualty sheltered, insulated, in all spare layers and
  with a companion if possible, and make the spot easy to see (BMC); send two together, by a known route with no new
  danger (BMC, `no_signal`); nobody alone or unroped on a snow-covered glacier (AVS: rope up on snow-covered or
  unknown glaciers); call as soon as there is signal. Questions: who goes and who stays (BMC), what to write down
  (BMC, MREW).
- **`waiting_for_rescue`**, four `faq` items; no existing line changed, still 7 steps: how long a rescue can take
  (BMC: hours; Rega: dense fog, icing or strong wind can stop flights); keeping warm (BMC, DAV storms); phone battery
  (inside pocket, low-power mode, close apps, Bluetooth off, power bank: BMC phones, OS); flight mode and switching
  off (keep it on after calling; flight mode only with no signal at all; the transceiver rule: BMC phones, OS, UIAA
  2023).
- **`suggested_cards_for_incident_type`** (the eight incident types, each list ending with `mark_position` and
  `waiting_for_rescue`) and **`suggested_cards_when_call_fails`** (`no_signal`, `going_for_help`,
  `alpine_distress_signal`). The crevasse words (`crevasse`, `crevice`, `kravast`) are listed in `README.md`.

### Changed from the brief, or dropped

- "Switch every transceiver to search" became: searchers to search, all others off (KAT 2026, SLF).
- Burial time: "the first 10 minutes" (KAT 2026: good survival chances, then a fast fall), not the 15 minutes of the
  2022 SLF leaflet and DAV.
- More than one burial: KAT gives no order by nearest or shallowest, so the card gives none; its question gives
  KAT's procedure (mark, free head and chest before searching on unless 1.5 m or deeper with few rescuers, switch off
  the transceivers of people dug out).
- KAT gives the conveyor length: 2 times the burial depth on flat debris, 1 time on slopes of 20 degrees or more,
  digging from below. (Corrected in the fix pass: this line first said that KAT and SLF give no starting point, and
  the card used DAV's 1 to 1.5 times; see open item 5.)
- Dropped, because no source opened supports them: "stay together"; warm clothes for the person in the crevasse and
  "keep them warm"; food, drink, a light and a whistle left with the casualty; sharing warmth; taking turns to watch;
  "icy" ground.
- "Helicopters may not fly in darkness" was not used: Rega flies at night ("Rescue from the dark rock face"). The
  cards say dense fog, icing or strong wind (Rega, "Rescue in all weathers") and that night flights are harder.
  "Rescue may come on foot" was not used: no page opened says so for Switzerland.
- Lightning was first left out of `move_or_wait`; that would have told people on a ridge in a thunderstorm to stay,
  against the hazards `lightning` card, so the DAV storm page was opened and lightning put back.

### Sources opened with WebFetch on 2026-11-28

1. KAT, "Avalanche accident (Switzerland)" companion rescue sheet, 2026 (PDF on slf.ch):
   https://www.slf.ch/fileadmin/user_upload/SLF/Lawinen/Lawinenkunde_und_Praevention/KAT/2026_KAT_Merkblatt_Lawinenunfall_EN.pdf
   (two calls; the second read the cached copy to check the order of the steps). Overview and leader; non-searchers'
   transceivers off; phones fully off, also not flight mode; emergency calls 10 m from the nearest searcher; signal,
   coarse (slow at 10) and fine search (3 or less, low); probe perpendicular, leave it in; no strike: 1 m uphill, dig,
   repeat; conveyor belt, rotate every 2 to 4 minutes, paddle; head and chest first; "first 10 min" good chances;
   multiple burials: marking, head and chest first unless 1.5 m or deeper with few rescuers; back to send. Its "call
   for help" box comes after digging, with no rule for when to call.
2. SLF and partners, "Caution Avalanches!" leaflet, 8th edition 2022 (already cited in `how_to_alert_rega`, 2026-11-27;
   re-opened): https://www.slf.ch/fileadmin/user_upload/SLF/Lawinen/Lawinenkunde_und_Praevention/KAT/20221218_Lawinenfolder_e-web.pdf
   Last-seen point; overview and own protection; alert, and with no connection start companion rescue and alert
   later; search below the last-seen point with eyes, ears and transceiver; unused transceivers off, then all back to
   transmit; leave the probe at a hit; paddle, do not lift; head first; highest chance in the first 15 minutes;
   companion rescue has the highest priority.
3. DAV, "So geht das: Sondieren und Ausgraben von Verschütteten" (Max Bolland):
   https://www.alpenverein.de/bergsport/sicherheit/winter/so-geht-das-sondieren-und-ausgraben-von-verschuetteten_aid_35417.html
   Probe at right angles to the surface; leave the probe in; start 1 to 1.5 times the depth away, from below on
   slopes; diggers side by side, others clearing, change places; do not trample around the probe; head first; 15
   minutes.
4. DAV, "Spaltenbergung mit loser Rolle: Raus aus dem Loch" (Max Bolland, Panorama 4/2023):
   https://www.alpenverein.de/artikel/hochtour-gletscher-spaltenbergung_446b9de1-e7dd-44bf-b58c-5401b25a5346
   Hold the fall with heels dug in; T-anchor or ice screw; load moved slowly and checked; to the edge on a prusik on
   the rope; contact; slow down at the overhang; practise the loose pulley regularly.
5. Alpenverein Südtirol (AVS), "Grundwissen Gletschertouren" (PDF):
   https://alpenverein.it/wp-content/uploads/2022/07/AVS_Grundwissen-Gletschertouren.pdf
   Throw yourself down, feet toward the crevasse; T-anchor depths (at least 30 cm in firm firn, up to 1 m in soft
   snow), ice screws, two independent anchor points; the nearest person advances on a prusik; an axe under the rope
   so it cuts no deeper; contact; hauling methods practised on courses; rope up on snow-covered or unknown glaciers.
6. UIAA, "How to extricate yourself from a crevasse" (1 July 2020): https://www.theuiaa.org/how-to-extricate-yourself-from-a-crevasse/
   Self-rescue only if unhurt and able to climb a rope; wait for the anchor; clip the rucksack to the rope.
7. ICAR MEDCOM, "Suspension syndrome: a scoping review and recommendations" (2023), PubMed Central:
   https://pmc.ncbi.nlm.nih.gov/articles/PMC10710713
   Symptoms after a few minutes to hours, sometimes without warning; leg movement, foot loops, step slings; rescue as
   soon as possible even without symptoms; early alert; "a person stuck on a rope is an emergency"; hypothermia with
   prolonged hanging.
8. Rega, "Rescue from the dark rock face" (14 June 2021): https://rega.ch/en/news/news-from-the-world-of-rega/detail/rescue-from-the-dark-rock-face
   Five exhausted, cold, uninjured climbers rescued by night hoist after an alarm by the Rega app; "better to request
   help in good time"; cables almost invisible at night.
9. DAV, "Abkürzen & Verlaufen in schwieriges Gelände hinein" (Bergwandercheck, 23 May 2023):
   https://www.alpenverein.de/artikel/bergwandercheck-abkuerzen-und-verlaufen-in-schwierigem-gelaende_2365cf44-2a3b-42a6-8552-376a6ab05a71
   Stop and breathe; do not just keep going; turning back is usually the answer; go on only where sure, checked with
   navigation tools; no shortcuts through ground you cannot see; neither on nor back: stay where you are and call.
10. OS Maps, "I think I'm lost. What should I do?" (Hilary Pullen, 19 August 2026):
    https://osmaps.com/discover/guides/i-think-im-lost-what-should-i-do/
    Stop and assess; map, GPS or app (GPS works without signal, give it a minute); consider retracing; call early,
    before dark or when cold, wet or very tired; battery saver, close unneeded apps, Bluetooth off, flight mode with
    no signal.
11. Mountain Rescue England and Wales, "Be Adventure Smart" leaflet (PDF, copy hosted by the Cave Rescue
    Organisation): https://new.cro.org.uk/wp-content/uploads/2025/04/MREWSafetyAdvice.pdf
    "Do NOT change your position until contacted by the mountain rescue team"; details to give (location, casualty,
    injuries, number in the party, phone number); keep signalling until someone reaches you.
12. BMC, "Mountain incidents: what to do?" (John Ellerton, 14 October 2010): https://thebmc.co.uk/mountain-incidents-what-to-do
    Move or anchor out of further danger; do not move a possible spine injury unless essential; shelter, layers,
    survival bag, insulation under and around; leave at least one person with the casualty and send two or more; write
    the details down; make the spot visible; help may take several hours.
13. BMC, "What to do in a hill walking emergency": https://thebmc.co.uk/en/what-to-do-in-a-hill-walking-emergency
    "It could be hours before the team is able to reach you."
14. BMC, "Using your phone in the mountains": https://thebmc.co.uk/en/mobile-phones-in-the-mountains-a-blessing-or-a-curse
    Keep the phone close to your body and warm; power bank; flight mode extends battery life a lot.
15. Rega, "Rescue in all weathers": https://rega.ch/en/our-missions/cutting-edge-technology/rescuing-people-in-all-weathers
    Ice, dense fog at ground level or strong winds can still make missions impossible.
16. DAV, "Unwetter im Gebirge: Das musst du wissen" (2 June 2026): https://www.alpenverein.de/artikel/unwetter-im-gebirge_abf33f74-f927-48ab-975d-d297b38332cd
    Leave exposed ridges, summits and fixed-cable routes at once; hypothermia is a major risk, carry a bivvy bag or
    emergency blanket and a warm layer.

That is 16 pages in 17 WebFetch calls, one over the budget of about 15, to put lightning back into `move_or_wait`.
Reused from this pack without re-opening, with their 2026-11-27 dates and for the same topics as round 1: UIAA
"Avalanche beacons recommendation" (phones during a search), Air Zermatt "In an emergency" (own protection,
rockfall), Paal et al. (cold casualty), Rega "Questions and answers" and "Emergency numbers", Apple Support
(satellite SOS), and the SAC / J+S sheet (alert methods and the distress signal, as in `no_signal`).

### Fix pass (2026-11-28): two reviews of round 2

Two reviewers checked the five new cards, the `waiting_for_rescue` questions and the quick-link lists: **AH**
(accuracy and harm, 26 issues: 1 critical, 14 major, 11 minor) and **VS** (voice and schema, 19 issues: 7 major,
12 minor). 45 issues: **44 applied** (several merged across the two reviews, where they differed the more cautious
wording kept, a few softened or corrected against a source; AH4 recorded as open item 6 because it concerns the
first-aid and hazards packs), **1 skipped** (VS9). `emergency.md` re-rendered with `build_md.py emergency`;
`README.md` updated (mapping items 2, 4 and 5, quick-link order, entry sources, decisions, gaps, a fix-pass summary).
In this section, "open item N" means the round-2 list at the top of this section.

Checks after the fix pass: `python3 -m json.tool` reports the JSON valid; `check_packs.py /mnt/project-files/content/`
reports "emergency: 11 entries" and no error or warning for this pack; a rule check in the fixer's scratchpad found no
problem: ids, entry order, field order, `source_checked` and `reviewed_by_expert: false` unchanged; among the
top-level keys only `suggested_cards_when_call_fails` changed (same three ids); the five entries outside the fix list
unchanged; summaries at most 40 words and 2 sentences, numbers digit by digit, no symbols ("SOS" as in `no_signal`);
3 to 7 steps under 20 words; `faq` answers at most 3 sentences of at most 22 words; every `faq` source also in its
entry's `sources`; every URL dated 2026-11-28 opened that day, the others keeping their date in this pack; no "safe",
"safely", "safety" or "unsafe" in app text.

Pages opened with WebFetch in the fix pass (9 calls, plus 2 web searches):

1. KAT 2026 companion rescue sheet (re-opened): without transceivers, "Probe the most likely burial spots with spot
   probing and the most likely burial areas with probe lines" and "Rescuers shoulder to shoulder, systematically,
   grid 60x60cm"; "Switch off communication and other electronic devices and take off heated gloves for the duration
   of the search!"; conveyor belt "Flat deposit: 2× burial depth", "Deposit ≥ 20°: 1× burial depth", the others
   "digging below the probable location", rotation about every 2 to 4 minutes; with no strike, probe 1 m uphill of
   the smallest reading, dig, repeat the fine search every metre, reposition the probe, dig along the probe. Nothing
   on phones after the search.
2. DAV, "Spaltenbergung mit loser Rolle" (re-opened): a long cord "mittels Prusik um das belastete Seil", a locking
   carabiner to the T-anchor, "die Last langsam auf den Anker zu übertragen"; the holder stays tied in and "mit der
   Prusik am Seil selbstgesichert"; only the rescuer who rigs the pulley unties, and goes to the edge "mit Prusik
   gesichert"; the fallen climber puts a clamp on the rope and stands in a foot loop. No unroped case.
3. AVS, "Grundwissen Gletschertouren" (re-opened): "Mit einem Prusik ... wird die gestürzte Person in der
   Verankerung fixiert"; the nearest person goes to the edge "gesichert an einer Prusikschlinge"; "Bei weichem Schnee
   kann ein Pickel unters Seil gelegt werden"; after an alarm, "ERREICHBAR BLEIBEN". No unroped case.
4. BMC, "Mountain incidents: what to do?" (re-opened): "phones on 'emergency calls only' do not receive return
   calls"; "make yourselves safe either by moving or anchoring yourselves". Nothing on keeping the phone on.
5. DAV, "Unwetter im Gebirge" (re-opened): leave exposed ridges, summits and via ferratas at once. Nothing on staying
   clipped in.
6. DAV, "So funktioniert ein Gewitter" (Martin Prechtl, 14 July 2022), not cited:
   https://www.alpenverein.de/artikel/gewitter-wie-funktioniert-das_da3c3c7c-1c4d-48b1-986c-9930cea101b4
   "Gipfel, exponierte Grate und Steiganlagen sofort verlassen". Nothing on staying clipped in.
7. ÖKAS (Austrian Board for Mountain Safety), "Fatal via ferrata accident during a thunderstorm" (Christina Schwann),
   not cited: https://alpinesicherheit.at/fatal-via-ferrata-accident-during-a-thunderstorm/?lang=en
   Asks "To unhook the set or not?", notes the lack of clear recommendations, and describes a climber who unhooked
   to go on without a belay. Gives no advice (open item 1).
8. Rega, "How to raise the alarm correctly" (re-opened; now also cited by `going_for_help`, dated 2026-11-28): "The
   caller's coordinates are directly transmitted to the Operations Centre". Nothing on the phone after the alarm.
9. OS Maps, "I think I'm lost" (re-opened): "If you only have a few bars left and you're lost, text or call 999 to
   ensure they can locate you" (battery section); "It's better to call early before a situation escalates";
   "Consider using airplane mode if you have no signal but may need power later". It does not mention a power bank
   (`waiting_for_rescue.faq[2]` also cites BMC phones for that).

Reused from this pack without re-opening, with their dates: the SLF leaflet (search below the last-seen point with
eyes and ears), ICAR MEDCOM (early alert, foot loops, leg movement), the MREW leaflet (do not change position until
contacted), Air Zermatt "In an emergency" (own protection) and Rega "Questions and answers" (battery almost empty).

#### Accuracy and harm review (AH)

- AH1 · `going_for_help` · `steps[1]`, `steps[5]`, `do_not`, README mapping item 2 · critical · Applied. `steps[1]`: "Write down the coordinates from this screen before you leave, with the time, injuries and number of people."; `steps[5]`: "As soon as you have signal, call Rega 1414 or 112 and give the casualty's written position, not yours." (keeps "as soon as"); new `do_not[3]`: "Do not give the position on this screen, or the one the Rega app sends, as the casualty's once you have left them: both show where you are now." (reworded from the proposal for grammar). README item 2 and the `{lat}`/`{lon}` row tell the app to use the position saved before leaving or label the live fix "caller's position" (open item 11). Rega's alarm page (re-opened: the app transmits the caller's coordinates) added to the sources. The summary now also says to write the position down and give it when you call (AH25).
- AH2 · `avalanche_burial` · new `faq[3]`, `uncertainty` · major · Applied. "What if the buried person has no transceiver?": "Alert Rega 1414 or 112 at once if you can. Look and listen for clues below the last-seen point, and probe the most likely spots. Then probe the likely areas in lines, shoulder to shoulder, with probe holes about 60 centimetres apart." (KAT, re-opened; SLF). Added last, so the other questions keep their numbers; `uncertainty` ends "If the buried person has no transceiver, see the question below."
- AH3 · `avalanche_burial` · `do_not[4]`, `call_for_help_if[3]` · major · Applied as proposed (phones back on after the search; a phone back on, more than 10 metres from anyone still searching, then call and first aid). KAT only switches phones off "for the duration of the search" (open item 4).
- AH4 · cross-pack: first-aid `avalanche_victim.call_for_help_if[0]`, hazards `avalanche.call_for_help_if[0]` · major · Recorded, not edited: those files belong to other lanes. Open item 6 gives both replacement lines and stays open until both are changed.
- AH5 · `crevasse_fall` · new `call_for_help_if[0]`, `uncertainty` · major · Applied as proposed. The old first trigger now begins "Someone on your rope has fallen into a crevasse", to tell the two cases apart. Sources already cited: ICAR MEDCOM (early alert), DAV and AVS (approach on a prusik, overhanging lip); "go near the edge only roped to an anchor" extends `do_not[0]` to the unroped case (open item 4).
- AH6 · `crevasse_fall` · `steps[2]` · major · Applied as proposed: "Tie a prusik on the loaded rope, clip it to the anchor, then slowly ease the load onto it." Checked against DAV (prusik on the loaded rope, locking carabiner, load moved slowly) and AVS (the load fixed in the anchor with a prusik).
- AH7 · `move_or_wait` · `steps[2]`, `uncertainty`, README · major · Applied: `steps[2]` as proposed; `uncertainty` ends "For thunderstorms, also open the lightning card."; README mapping item 4 asks for a link to `get_hazard_advice(lightning)`. The clip-in qualifier has no direct source (open item 1); both reviewers' fixes and the hazards lightning card use it.
- AH8 · `waiting_for_rescue` · `faq[3]`, new `faq[4]` · major · Applied, merged with VS10. `faq[3]` now begins "Keep it on once you have called, and answer every call." (no promise of a call-back). New `faq[4]` "Can the rescuers call me back?": "Not if the phone shows SOS or emergency calls only: it can still call 112, but nobody can call it. Then call again yourself with any change, and keep the phone on in case the network returns." BMC (re-opened): phones on "emergency calls only" do not receive return calls.
- AH9 · `going_for_help` · `call_for_help_if[0]` · major · Applied with a qualifier: "...; then stay there with the phone on until rescuers contact you, unless the spot is dangerous." (MREW: do not change position until contacted; AVS: stay reachable). The qualifier keeps a messenger from waiting where the signal happens to be dangerous (open item 4).
- AH10 · `going_for_help` · `steps[0]` · major · Applied, merged with VS5: "First try 112, satellite SOS, an SMS to Rega and the distress signal; move for signal only without danger." (19 words). No SMS number, so no wrong number for a foreign SIM; the numbers are on `no_signal`, first in the call-fails list. The distress signal stays (AH), the "without danger" limit is added (both).
- AH11 · `move_or_wait` · `call_for_help_if[0]`, `steps[6]`, `spoken_summary` · major · Applied, merged with VS3 and VS15. `call_for_help_if[0]`: "You decide to move to shelter or a better spot: tell Rega 1414 or 112 first, and give your new position when you stop. To escape rockfall, an avalanche or lightning, move at once and tell them as soon as you can."; `steps[6]`: "Unless escaping danger, tell Rega 1414 or 112 before you move; when you stop, give your new position."; the summary uses VS3's wording, which puts the escape first (team rule 7).
- AH12 · `crevasse_fall` · `do_not[1]` · major · Applied as proposed: "Do not let go of the rope until the anchor clearly holds the load; stay tied in, or on a prusik on the loaded rope, throughout." DAV: the holder stays tied in and self-belayed on a prusik; only the rescuer who rigs the pulley unties, and moves on a prusik.
- AH13 · `stuck_or_lost` · `steps[3]`, `steps[4]` · major · Applied as proposed: "...stay where you are; on steep ground, anchor yourselves." (BMC, re-opened: "either by moving or anchoring yourselves") and "Call Rega 1414 or 112 early, before darkness, cold or tiredness make things worse."
- AH14 · `stuck_or_lost` · `do_not[1]` · major · Applied as proposed: "...turn back instead, but only over ground you know is easier."
- AH15 · `stuck_or_lost` · `call_for_help_if[1]` · major · Applied as proposed ("the phone battery is low"). Rega "Questions and answers" (battery almost empty, 2026-11-27) added to the sources; OS Maps (already cited, re-opened) says to text or call when lost with only a few bars left.
- AH16 · `avalanche_burial` · `call_for_help_if[0]` · minor · Applied as proposed: one person alerts Rega, more than 10 metres from the searchers, while the others search.
- AH17 · `avalanche_burial` · `steps[1]`, `do_not[1]` · minor · Applied, merged with VS18. `steps[1]`: "Searchers: transceiver to search; phones and radios fully off, not flight mode. Others: transceivers off."; `do_not[1]`: "Do not search with a phone or radio switched on, even in flight mode, or wearing heated gloves; a caller stays more than 10 metres away." KAT says to take heated gloves off, so "wearing" replaces the proposed "switched on".
- AH18 · `avalanche_burial` · `steps[5]`, REVIEW · minor · Applied, merged with VS17 (its clearer wording): "Start digging 1 burial depth downhill of the probe, or 2 on flat ground; swap diggers every few minutes." (KAT, re-opened). Bullet 4 of "Changed from the brief, or dropped" above is corrected; the difference from DAV's 1 to 1.5 times is open item 5.
- AH19 · `avalanche_burial` · `faq[0].sources` · minor · Applied: only KAT (10 minutes) is cited there; the SLF leaflet stays in the entry's sources.
- AH20 · `avalanche_burial` · `faq[2]` · minor · Applied: "Push the probe in 1 metre uphill of the lowest reading, then dig toward it from below, as for a strike. Repeat the fine search after every metre you dig, and probe again until you get a strike." (KAT: reposition the probe until a hit is possible, dig along the probe).
- AH21 · `avalanche_burial` · `uncertainty` · minor · Applied, merged with VS2: "Your phone must be off while you search, so read or hear this card first, or have someone more than 10 metres away read it out."
- AH22 · `crevasse_fall` · `steps[4]` · minor · Applied with AVS's condition: "In soft snow, pad the lip: slide a spare ice axe under the rope, never the anchor's axe." (AVS: "Bei weichem Schnee ..."; "never the anchor's axe" in open item 4).
- AH23 · `crevasse_fall` · `steps[5]` · minor · Applied as proposed: "...tell them to stand in a prusik foot loop and move their legs." (DAV: the fallen climber's clamp and foot loop; ICAR: foot loops, leg movement).
- AH24 · `stuck_or_lost` · `steps[6]` · minor · Applied as proposed: "...unless escaping danger, tell them before you move."
- AH25 · `going_for_help` · `spoken_summary` · minor · Applied, merged with VS4 (40 words): "First try every way to call, including 1 1 2 and satellite SOS. If someone must go, shelter the casualty, write down their position to give when you call, and go only by a known route with no new danger." The companion stays in `steps[2]` ("if possible"), so the summary no longer sounds as if one must stay.
- AH26 · `suggested_cards_when_call_fails`, README mapping item 4 · minor · Applied: `["no_signal", "alpine_distress_signal", "going_for_help"]`; the README line matches and adds "For `avalanche`, these cards come after `avalanche_burial` and do not replace searching first."

#### Voice and schema review (VS)

- VS1 · `avalanche_burial` · `spoken_summary` · major · Applied as proposed (38 words): the transceiver to search, and "start searching at once" in its own sentence.
- VS2 · `avalanche_burial` · `uncertainty` · major · Applied, merged with AH21.
- VS3 · `move_or_wait` · `spoken_summary` · major · Applied as proposed (39 words), in place of AH11's version, because it puts the escape first: "Escape rockfall, avalanches or lightning at once. Otherwise stay put if anyone is hurt, ...; move only by a known, easier way, telling rescuers first."
- VS4 · `going_for_help` · `spoken_summary` · major · Applied, merged with AH25: "satellite SOS" and the route limit ("go only by a known route with no new danger").
- VS5 · `going_for_help` · `steps[0]` · major · Applied, merged with AH10. "(see No mobile signal)" left out to stay under 20 words with the distress signal kept.
- VS6 · `stuck_or_lost` · `steps[5]`, `sources` · major · Applied as proposed: "Stay clipped in on steep ground; put on spare layers and sit on your rucksack, out of the wind." Air Zermatt "In an emergency" (2026-11-27) added to the sources; same basis as round-1 open item 1 (open item 2).
- VS7 · README mapping item 4 (burial words) · major · Applied: burial words or `injury: buried` put `avalanche_burial` first, whatever the incident type; when burial and crevasse words both match, `avalanche_burial` goes first. The four words are among the first-aid `injury_keywords.avalanche_victim` phrases (checked).
- VS8 · README mapping items 4 and 5 (crevasse words) · minor · Applied: snow bridge, snowbridge, bergschrund, schrund, Gletscherspalte, Spalte and crepaccio added; item 5 adds the hazards `snow_bridge` screen; open item 7 for the first-aid keywords (checked: `suspension_trauma` matches only "crevasse" phrases).
- VS9 · new top-level key `first_card_keywords` · minor · **Skipped**: a new key changes the pack schema, which this fix pass keeps, and `SCHEMA.md` is outside this folder. The words and the matching rule stay in `README.md`; open item 10.
- VS10 · `waiting_for_rescue` · `faq[3].a` · minor · Applied, merged with AH8: "leave flight mode now and then" (not "turn it off", which could mean the phone), "saves battery" (not "a lot of"), three sentences of 11 to 19 words. AVS ("ERREICHBAR BLEIBEN", re-opened) added for the first sentence: the round-1 page behind `steps[4]` could not be identified (open item 15). The retry clause is open item 3.
- VS11 · `waiting_for_rescue` · `sources` · minor · Applied: the seven `faq` pages the reviewer named, plus AVS, appended with their dates; `source_checked` left at 2026-11-27.
- VS12 · `crevasse_fall` · `call_for_help_if[2]` (was `[1]`) · minor · Applied as proposed: "...call Rega 1414 or 112 at once, after anchoring the rope if you hold it alone."
- VS13 · `crevasse_fall` · `call_for_help_if[3]` (was `[2]`) · minor · Applied as proposed: "You cannot build an anchor or haul them: keep holding the rope, call Rega 1414 or 112 and keep talking to them."
- VS14 · `crevasse_fall` · `spoken_summary` · minor · Applied as proposed (38 words): "keep them moving their legs".
- VS15 · `move_or_wait` · `call_for_help_if[0]` · minor · Applied, merged with AH11.
- VS16 · `move_or_wait` · `faq[0].a` · minor · Applied, with "Stay put" for "Stay where you are" to keep the first sentence at 22 words: "Stay put, out of the wind and in all spare layers, unless nobody is hurt and you know an easier way down. If you have already called for help, tell the rescuers before you go."
- VS17 · `avalanche_burial` · `steps[5]` · minor · Applied (AH18).
- VS18 · `avalanche_burial` · `do_not[1]` · minor · Applied (AH17).
- VS19 · `crevasse_fall` · `faq[2].a` · minor · Applied: "see the first-aid card on hanging in a harness" (the card's title is "Hanging in a harness (suspension syndrome)"), joined to the sentence before with a semicolon to keep three sentences.

## Follow-up after round 2 (2026-11-28)

- Open item AH4 done in the other packs: first-aid `avalanche_victim` and hazards `avalanche` now use this pack's phone
  rule (fully off while searching; a caller more than 10 metres from the searchers).
- The crevasse words are now also first-aid `injury_keywords.suspension_trauma` phrases ("fell into a crevice",
  "into a kravast", "into the bergschrund", "fell through a snow bridge" and more).
- `README.md` "How it maps to the tools" now uses `main`'s `create_emergency_report` fields: `{people_count}` from
  `casualties` and `group_size`, `{injuries}` from the `injury` enum in words plus a phrase from the transcript.
- `SCHEMA.md` lists the five new ids and the top-level quick-link keys.

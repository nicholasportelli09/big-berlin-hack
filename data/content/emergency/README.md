# Emergency pack (`emergency`)

> **Draft. Not checked by a rescue professional.** `reviewed_by_expert: false` everywhere. Someone from mountain
> rescue should check the numbers, the call script and every card before anyone relies on them.

Version `2026-11-28`, language `en`, country `CH`. The numbers, the call script and the first six entries rest on
sources opened on 2026-11-27 (`source_checked: 2026-11-27`), including the six added in the review fixes of
2026-11-28. The five rescue cards added in round 2 and the new `waiting_for_rescue` questions cite pages opened on
2026-11-28 (`source_checked: 2026-11-28` on the new cards), plus pages this pack already cited, which keep their
original dates (see `REVIEW.md`, round 2). A fix pass the same day applied two reviews of round 2 (accuracy and
harm; voice and schema) and re-checked the pages it relied on (`REVIEW.md`, round 2, fix pass). Text is paraphrased,
not copied.

Contents: **11 numbers** (112 has a Swiss row and an Italian row), a **how to alert Rega** guide, the **rescue call
script** (68 words, plus two optional extra lines), **quick-link lists** for the emergency screen, and **11 entries**
(six from round 1, five rescue cards from round 2).

## Files

| File | What it is |
|---|---|
| `emergency.json` | The pack the app reads. **Source of truth**: edit this file. |
| `emergency.md` | Human-review copy, generated from the JSON. Do not edit by hand. |
| `REVIEW.md` | The 2026-11-28 review (accuracy, harm, voice): open items, then what changed for each issue; round 2 at the end: its open items first, then the five rescue cards with every source opened, then the round-2 fix pass, one line per issue. |
| `README.md` | This file. |

## What is inside `emergency.json`

| Key | Contents |
|---|---|
| `numbers` | 1414 (Rega), +41 333 333 333 (Rega from abroad, or from an Italian network near the border), +41 76 601 14 14 (Rega SMS: foreign SIM or network, or a neighbouring country), 112 in Switzerland, 112 in Italy (Italian side of the Matterhorn, Aosta Valley), 144, 117, 118, 145 (Tox Info Suisse), 161.300 MHz (emergency radio channel) and alarm@rega.ch (satellite messengers). Each has `number`, `name`, `use_for`, `notes`, `sources`. The Swiss-only rows (144, 117, 118, 145) say "(Switzerland)" in their name. |
| `how_to_alert_rega` | `methods` (Rega app; 1414, or 112 when you are sure you are outside Switzerland; 112 fallback; SMS, with the number for foreign SIMs, foreign networks and neighbouring countries; iPhone satellite SOS started by dialling 112; satellite messenger SOS or alarm@rega.ch; radio; PLB; no contact at all; avalanche order, and the phone switched off during a transceiver search), `information_to_give` (Rega's checklist), `before_the_trip`, `helicopter_arrival`, `no_false_alarm`, `valais_note` (Swiss side of the Matterhorn, KWRO on 144, who calls back, Italian side on 112), `sources`. |
| `rescue_call_script` | `template` (68 words, max 80), `placeholders` (14), `extra_lines` (`caller`, `landing`), `sources`. |
| `suggested_cards_for_incident_type` | For each of the eight `incident_type` values of `create_emergency_report`, the ordered list of card ids from `entries` to offer as quick links. See "How it maps to the tools". |
| `suggested_cards_when_call_fails` | Cards to add when a call fails or there is no network: `no_signal`, `alpine_distress_signal`, `going_for_help` (the distress signal before anyone splits the group). |
| `entries` | The 11 cards below, same shape as first-aid cards (`call_for_help_if` first) but without `improvise_with`, `emergency` or `related`. The five rescue cards and `waiting_for_rescue` also carry `faq` (questions the summary does not answer, each with its own sources). |

### Entries

| id | Title | Main sources |
|---|---|---|
| `alpine_distress_signal` | Alpine distress signal | SAC / J+S emergency sheet, HGSS, DAV, BMC, BIKE Magazin, SCAA (lights near a helicopter) |
| `helicopter_signals` | Signals to a helicopter (Y and N) | Rega checklist and helicopter page, SAC / J+S, Teton County SAR, Flugrettung Vorarlberg (vol.at), BIKE Magazin, UK MCA, Air Zermatt (own protection first), SCAA |
| `helicopter_approach` | Preparing for the helicopter | Rega (four pages plus magazine no. 94), SAC / J+S, Austrian Red Cross / Bergrettung Salzburg, BMC, Air Zermatt, wilderlife.nz (winch strop and static), SCAA |
| `no_signal` | No mobile signal | Rega Q&A, alarm page, numbers and app pages, Apple Support, Swiss emergency-call reference model (OFCOM), OFCOM radio page, SAC / J+S, oesterreich.gv.at, ch.ch, BMC, Montagna.TV (112 in the Aosta Valley) |
| `mark_position` | Giving your position | Rega (helicopter page, checklist, Q&A, app pages, app factsheet), DAV |
| `waiting_for_rescue` | Waiting for rescue | Rega, SAC / J+S, BMC, oesterreich.gv.at, DAV, BIKE Magazin, ICAR MedCom authors (hypothermia), Resuscitation Council UK, ERC 2025 lay guidelines (CPR trigger), Air Zermatt (own protection), SCAA; round 2 questions (long waits, keeping warm, phone battery, flight mode, call-backs): BMC (incidents, hill walking emergency, phones), Rega (rescue in all weathers), DAV (storms), OS Maps, UIAA 2023, Alpenverein Südtirol (stay reachable) |
| `avalanche_burial` | Avalanche burial: search and dig | KAT companion rescue sheet 2026 (published by SLF; also the digging distance, electronics off and searching without transceivers), SLF "Caution Avalanches!" leaflet, DAV (probing and digging), UIAA 2023 (phones during the search) |
| `crevasse_fall` | Rope partner in a crevasse | DAV (crevasse rescue with a loose pulley), Alpenverein Südtirol (glacier basics), UIAA (climbing out of a crevasse), ICAR MEDCOM (suspension syndrome) |
| `stuck_or_lost` | Lost or stuck | DAV (lost in difficult terrain; storms), OS Maps, Rega (five uninjured climbers rescued at night; Q&A for a low battery), Mountain Rescue England and Wales leaflet, BMC (mountain incidents: anchor yourselves), Air Zermatt (own protection) |
| `move_or_wait` | Move or wait? | BMC (mountain incidents), Mountain Rescue England and Wales leaflet, DAV (lost in difficult terrain; storms), OS Maps, Air Zermatt, ICAR MedCom authors (hypothermia) |
| `going_for_help` | Going for help | BMC (mountain incidents), Mountain Rescue England and Wales leaflet, Alpenverein Südtirol (rope up on snow-covered glaciers; stay reachable), DAV, Rega Q&A, numbers and alarm page (the app sends the caller's position), Apple Support, SAC / J+S |

No entry carries `status: "no_reliable_source"`.

## How it maps to the tools

**`create_emergency_report(incident_type, casualties, group_size, injury, conscious, breathing)`** (contract on
`main`; `injury` is an enum, and `RescueReport` also keeps the `transcript`) opens the emergency screen. Suggested use of this pack on that screen:

1. **Call buttons** from `numbers`: Rega 1414 first, then 112; 144 as the Valais option. When the position is south
   of the border (the Italian side), show the Italian 112 row first. Show `use_for` and `notes` on tap.
   Only these rows are numbers you can call: 1414, +41 333 333 333, both 112 rows, 144, 117, 118 and 145.
   +41 76 601 14 14 is for SMS, 161.300 MHz is a radio channel and alarm@rega.ch is an e-mail address: give them no
   call button. (The JSON has no field for this yet; see `REVIEW.md`, open items.)
2. **Call script**: fill `rescue_call_script.template` from the `RescueReport` (mapping below), show it, and offer
   to read it aloud, using the spoken format below. If the user has left the casualty (`going_for_help`), do not
   present the current fix as the casualty's position: offer the position saved before leaving, or label the fix
   "caller's position". (Suggested: when `going_for_help` opens, offer to save the current fix as the casualty's
   position.) The Rega app also sends the phone's own position, so the card tells a messenger to give the written one.
3. **First-aid card**: chosen as described in `../first-aid/README.md` (`breathing == false` → `cpr`, and so on).
   When the first `call_for_help_if` line of `waiting_for_rescue` applies (stops responding and is not breathing
   normally), open the `cpr` card.
4. **Cards from `entries`** (quick links): show `suggested_cards_for_incident_type[incident_type]`, in order. Every
   list ends with `mark_position` and `waiting_for_rescue`.

   | `incident_type` | Quick links, in order |
   |---|---|
   | `fall` | `move_or_wait`, `crevasse_fall`, `mark_position`, `waiting_for_rescue` |
   | `avalanche` | `avalanche_burial`, `move_or_wait`, `mark_position`, `waiting_for_rescue` |
   | `injury` | `move_or_wait`, `mark_position`, `waiting_for_rescue` |
   | `illness` | `mark_position`, `waiting_for_rescue` |
   | `lost` | `stuck_or_lost`, `move_or_wait`, `mark_position`, `waiting_for_rescue` |
   | `stuck` | `stuck_or_lost`, `move_or_wait`, `mark_position`, `waiting_for_rescue` |
   | `weather` | `move_or_wait`, `stuck_or_lost`, `mark_position`, `waiting_for_rescue` |
   | `other` | `mark_position`, `waiting_for_rescue` |

   - **Crevasse words put `crevasse_fall` first**, whatever the incident type (add it if the list lacks it), when
     the transcript contains any of these words: `crevasse`, `crevasses`, `crevice`, `crevices`, `kravast` (a
     speech-recognition mis-hearing of "crevasse"), `snow bridge`, `snowbridge`, `bergschrund`, `schrund`; for German
     and Italian speakers near Zermatt also `Gletscherspalte`, `Spalte`, `crepaccio`. Match whole words and ignore
     case. `create_emergency_report` files a crevasse fall under `fall`.
   - **Burial words put `avalanche_burial` first**, whatever the incident type (add it if the list lacks it), when
     `injury` is `buried` or the transcript contains `avalanche`, `avalanched`, `buried` or `under the snow` (words
     that are also in the first-aid `injury_keywords.avalanche_victim`). Match whole words and ignore case. If burial
     and crevasse words both match, `avalanche_burial` goes first, then `crevasse_fall`. The words live only in this
     README for now (`REVIEW.md`, round 2, open item 10).
   - **When a call fails or there is no network**, insert `suggested_cards_when_call_fails` (`no_signal`,
     `alpine_distress_signal`, `going_for_help`) right before `mark_position`, skipping any already shown. For
     `avalanche`, these cards come after `avalanche_burial` and do not replace searching first.
   - **Once a helicopter is on its way**, offer `helicopter_approach` and `helicopter_signals`.
   - **Thunderstorms:** `move_or_wait` tells the user to open the lightning card (`uncertainty`); give that card a
     link that calls `get_hazard_advice(lightning)` (hazards pack).
   - `illness` leaves out `move_or_wait` on purpose: with altitude sickness, going down can be the treatment
     (first-aid card `altitude_sickness`), and a "stay put" card could mislead. `move_or_wait` says so in its
     `uncertainty` line.
   - These lists and their order are my suggestion, not from a source.
5. **Hazard screens:** the `get_hazard_advice` screens for `avalanche` (to `avalanche_burial`) and for `crevasse`
   and `snow_bridge` (to `crevasse_fall`) in the hazards pack can link here, for when someone is already buried or
   has already fallen in. The hazards pack belongs to another lane; this pack does not change it.

There is no `get_emergency` lookup tool in `shared/tools.json` (eight tools; `get_first_aid` is only in the router
extension). If the model lane adds one, the eleven entry ids are the enum.

### Placeholders ← `RescueReport` (from `context/CONTRACT.md`)

| Placeholder | Fill from | If missing |
|---|---|---|
| `{lat}`, `{lon}` | `lat`, `lon` (5 decimals is about 1 m). The template already says "north" and "east". After the user has left the casualty, use the position saved before leaving (item 2). | never missing on this screen |
| `{lv95_e}`, `{lv95_n}` | `lv95[0]`, `lv95[1]`; on screen in digit groups, for example `2 617 049` | drop the sentence "Swiss grid east …, north …" |
| `{accuracy_m}` | `accuracy_m`, rounded | drop the sentence "Accuracy about …, fixed at …" |
| `{fix_time}` | time of the position fix, hours and minutes, local time. `RescueReport` has no fix timestamp yet, so use `created_at` until the contract adds one. | dropped with the accuracy sentence |
| `{altitude_m}` | `elevation_m`, rounded | write "Altitude unknown" in place of "Altitude {altitude_m} metres" |
| `{nearest_place}` | name of the nearest entry in `places.json` | drop ", near {nearest_place}" |
| `{what_happened}` | `incident_type` in words, plus a short phrase from `transcript` | the incident type alone |
| `{conscious}`, `{breathing}` | `conscious`, `breathing`: true → "yes", false → "no", missing → "unknown" | keep both sentences whenever anyone is hurt or ill, even as "unknown"; drop them only when both are missing and nobody is hurt (for example `lost` or `stuck` with no `casualties` and no `injury`) |
| `{people_count}` | `casualties` (people hurt, caught or ill) and `group_size`: "1 hurt, 2 in the group"; only one of them: "1 hurt" or "2 in the group" | "unknown" |
| `{injuries}` | `injury` in words: head → "head injury", back_or_neck → "possible back or neck injury", arm → "arm injury", leg → "leg injury", chest → "chest injury or pain", bleeding → "heavy bleeding", hypothermia → "hypothermia", buried → "buried in snow", altitude_sickness → "altitude sickness"; add a short phrase from `transcript` when it says more ("leg injury, broken lower leg"); for `other`, the phrase alone | "unknown" |
| `{weather}` | what the user says (no sensor for it) | "unknown" |

If the fix is old (suggested: more than 5 minutes; this threshold is an app choice, not from a source), add "This
position may be out of date." after the accuracy sentence.

**Spoken format** (SCHEMA rule 6): when the app reads the script aloud, write `{callback_number}`, `{lv95_e}` and
`{lv95_n}` digit by digit with spaces (`2 6 1 7 0 4 9`), and read `{lat}` and `{lon}` digit by digit too
(`4 5 point 9 7 6 3 6`), so the voice does not read them as large numbers. The screen keeps normal digits.

The casualty's state ("Conscious: … Breathing: …") is part of the template, right after "What happened", so the
dispatcher hears it early. Until 2026-11-28 it was an extra line near the end.

`extra_lines` are optional sentences from Rega's checklist, inserted before "If we are cut off, call me back on this
number." only when their values are known:

| Line | Placeholders | Fill from |
|---|---|---|
| `caller` | `{caller_name}`, `{callback_number}` | user settings (not in `RescueReport`) |
| `landing` | `{landing_site}` | what the user says, e.g. "steep, winch needed" |

Also show `accuracy_m` and the time of the fix next to the coordinates: `mark_position` tells the user to say so if
the position is old or vague.

## Review fixes (2026-11-28)

Three reviewers (accuracy, harm, voice) reported 78 issues; 77 were applied (some merged, softened or corrected
against a source) and 1 was skipped. Full list and open items: `REVIEW.md`. The main changes:

- **Italian side:** new 112 row for Italy (112 has answered all emergency calls in the Aosta Valley since
  11 April 2017, Montagna.TV); 1414 and 144 may not connect on an Italian network; +41 333 333 333 reaches Rega from
  one; Swiss-only rows labelled; `valais_note` and 144 now say "the Swiss side of the Matterhorn".
- **No signal:** "1 1 2" written digit by digit in speech; 112 first when the phone shows No Service or SOS;
  iPhone satellite SOS started by dialling 112; the SMS number for foreign SIMs, foreign networks and neighbouring
  countries; satellite messenger SOS button; "without danger" qualifiers on moving and on sending people for help.
- **Waiting:** start CPR when the casualty stops responding and is not breathing normally; specific signs of
  getting worse; gentle handling of cold casualties; own protection from rockfall and avalanches; stay clipped in
  on steep ground; answer calls from unknown numbers (in Valais the call-back may come from 144 or a helicopter crew).
- **Helicopter:** landing spot only on open, easy ground, and stay with the casualty if alone; stay clipped to your
  anchor; winch hook not touched until it has touched the ground; never shine a light at the helicopter (light the
  ground in front of you, SCAA); clearer N signal.
- **Call script:** coordinates read with "north" and "east"; accuracy and time of the fix; conscious and breathing
  early; "If we are cut off, call me back on this number."
- **Avalanche:** watch for further avalanches; while searching with a transceiver, switch the phone completely off
  (not flight mode), or keep it more than 10 m from the searchers (UIAA 2023).

### Round 2 fix pass (2026-11-28)

Two reviewers of the round-2 cards (accuracy and harm; voice and schema) reported 45 issues: 44 applied (several
merged, a few softened or corrected against a source; one, for the first-aid and hazards lanes, recorded as an open
item), 1 skipped (a new `first_card_keywords` key, which would change the schema). Full list and open items:
`REVIEW.md`, round 2. The main changes:

- **Going for help:** write down the casualty's position before leaving and give that position, not your own: once
  you have left, this screen and the Rega app show where you are. Distress signal before splitting the group; move
  for signal only without danger; after a call, stay where the signal is with the phone on, unless the spot is
  dangerous.
- **Avalanche burial:** one person calls while the others search; searchers switch off phones and radios and take
  off heated gloves (KAT 2026); read the card before switching the phone off; phones back on after the search;
  digging starts 1 burial depth downhill of the probe, 2 on flat ground (KAT 2026); what to do without transceivers.
- **Crevasse fall:** an unroped fall (call at once, keep back from the edge); a prusik clipped to the anchor before
  the load moves; stay tied in or on a prusik; a spare axe at the lip, never the anchor's.
- **Move or wait, lost or stuck:** escape rockfall, avalanches or lightning at once and tell the rescuers after;
  stay clipped in where you could fall; anchor yourselves on steep ground; call when the battery is low.
- **Waiting for rescue:** a phone on SOS or "emergency calls only" can call 112 but cannot be called back.

## What changed from the earlier draft (kept outside the repo, left untouched)

- **Correction:** the old file said "+41 333 333 333 from abroad *or a foreign SIM*". Rega's numbers page says a
  foreign SIM inside Switzerland dials 1414, and +41 333 333 333 is for calling Rega from abroad. Fixed.
- **Kept:** 1414, 112, 144, 117, 118 and 145, the app-first advice, Rega's checklist (`information_to_give`,
  `before_the_trip`, `helicopter_arrival`, `no_false_alarm`) and the call script template (word for word at the
  time; the review fixes of 2026-11-28 changed it).
- **Added numbers:** +41 333 333 333 and the SMS number +41 76 601 14 14 now have their own rows (they were notes
  under 1414), plus the 161.300 MHz radio channel (no licence needed for emergency use, gaps in coverage, 123.0 Hz
  tone squelch on new radios) and alarm@rega.ch for satellite messengers.
- **Added methods:** iPhone Emergency SOS via satellite (Apple lists Switzerland; iPhone 14 or later, iOS 16.4 or
  later), PLB (registration, alert to RCC Zurich, no voice link), SMS caveats (Rega says messages can fail to
  arrive), and the avalanche order ("raise the alarm quickly, then search; with no connection, search first").
- **112 wording:** a 2022 Swiss emergency-call reference model describes national emergency roaming for 112, so the
  pack says a 112 call *may* get through on another network, not that it will. The SAC sheet's note that 112 works
  without the SIM PIN is included.
- **Valais:** Zermatt and the Swiss side of the Matterhorn are in canton Valais, where the cantonal rescue
  organisation (KWRO) runs mountain rescue on 144. The pack keeps "call Rega 1414 or 112" everywhere (Rega says
  calls reach the right service within seconds) and adds the 144 note.
- Six new entries; `extra_lines` added to the script.

## Decisions I made (please check)

- **what3words left out.** No Rega page I opened mentions it. A 2020 what3words article lists only the Aargau
  cantonal police among Swiss call centres
  ([source](https://what3words.com/news/emergency-de/what3words-mit-drei-woertern-leben-retten)). The pack uses
  coordinates (WGS84 and Swiss LV95), which Rega asks for.
- **Y and N arm positions** come from Teton County SAR, Flugrettung Vorarlberg, BIKE Magazin and the UK MCA. Rega's
  checklist and the SAC sheet show the signs only as pictures; the card says so in its `uncertainty` line.
- **Helicopter landing spot** numbers (about 25 × 25 m, roughly 100 m from the casualty, rotor wind of 50 km/h or
  more within about 50 m) are Rega's. Since 2026-11-28 the cards use them only on open, easy ground and tell a lone
  rescuer to stay with the casualty.
- **Alpine distress signal:** six signals a minute, one minute pause, answer three a minute (SAC, DAV, HGSS, BMC).
- **Phones during a transceiver search** follow the UIAA 2023 recommendation (switch off completely, or keep more
  than 10 m away), not the 50 cm a reviewer suggested: UIAA gives 50 cm only for devices the search needs, such as
  a headlamp.
- **Italian 118** is not described: the Italian source was not opened. The pack says 118 is a Swiss fire number and
  to dial 112 in Italy.
- **Round 2, burial time:** `avalanche_burial` uses the KAT 2026 sheet's wording: good survival chances for the
  first 10 minutes, then a fast fall. The 2022 SLF leaflet and the DAV page say 15 minutes.
- **Round 2, transceivers:** searchers switch to search and everyone else switches theirs off (KAT 2026, SLF), not
  "every transceiver to search". Phones follow `how_to_alert_rega.methods[9]` (completely off, or more than 10 m).
  Since the fix pass, searchers also switch off radios and take off heated gloves (KAT 2026), and phones go back on
  once the search is over.
- **Round 2 fix pass, digging distance:** start 1 burial depth downhill of the probe on slopes, 2 on flat ground
  (KAT 2026: conveyor belt 1 times the burial depth on deposits of 20 degrees or more, 2 times on flat ones). DAV
  says 1 to 1.5 times; an expert should confirm (`REVIEW.md`, round 2, open item 5).
- **Round 2 fix pass, the messenger's position:** the emergency screen and the Rega app always show the phone's own
  position, so `going_for_help` tells a messenger to give the casualty's written position, and mapping item 2 asks
  the app to label the fix once the user has left the casualty.
- **Round 2, alarm order:** alert at once with a connection, and with none search first (SLF leaflet, as in
  `methods[9]`). The KAT 2026 sheet puts its "call for help" box after digging and gives no rule for when to call.
- **Round 2, dropped for lack of a source:** "stay together" (`stuck_or_lost`); warm clothes for the person in the
  crevasse (`crevasse_fall`); food, drink, a light and a whistle left with the casualty (`going_for_help`); sharing
  warmth and taking turns to watch (`waiting_for_rescue`); "icy" ground (`move_or_wait`). Lightning stays in
  `move_or_wait`, from the DAV storm page.

## Gaps and limits

- **No expert review.**
- **112 roaming** rests on a 2022 document and was not tested; network changes since then (such as 2G and 3G
  switch-offs) may affect it.
- **Apple satellite SOS** availability and requirements can change; check Apple's page before the demo.
- **Rega app SMS fallback**: none of Rega's pages describes one for general users (only for deaf users), so the
  pack does not claim one.
- **Italian side, partly covered:** the 112 row and the cards say to call 112 there. Not covered: other Italian
  numbers, Italian rescue procedures, the Echo112 and SOS EU ALP apps, and Garmin or other device-specific SOS steps.
- **Precautions from general alpine practice** (stay clipped in, glacier travel, rescuers keeping warm, hanging up
  only when told; since the round-2 fix pass also staying clipped in on fixed cables in a storm and on steep ground
  while stuck, and leaving flight mode now and then to try 112) still need a source; `REVIEW.md` lists them.
- The app cannot see network coverage, the casualty or the helicopter; each card's `uncertainty` line says so.
- **Round 2 cards** rest on club and rescue-service pages (KAT and SLF, DAV, Alpenverein Südtirol, UIAA, ICAR MEDCOM,
  Rega, BMC, Mountain Rescue England and Wales, OS Maps), not on one Swiss crevasse-rescue standard. `crevasse_fall`
  gives no hauling technique and says hauling needs practice. The "keep warm" lines for a waiting group apply BMC's
  advice for a casualty, and the DAV storm page's warning about hypothermia, to everyone.

## Checking the pack

```sh
python3 -m json.tool data/content/emergency/emergency.json > /dev/null && echo valid
python3 data/content/check_packs.py data/content
```

All entries were also checked for: every id present, `call_for_help_if` right after `id` and `title`, summaries at
most 2 sentences and 40 words, phone numbers in summaries written digit by digit (SCHEMA rule 6), 3 to 7 steps under
20 words each (a phone number counts as one word), `reviewed_by_expert: false`, and none of the words banned by
rule 1 of `SCHEMA.md` outside source titles and URLs. Round 2 also checked: summaries with no symbols or
abbreviations, `faq` answers of at most 3 short sentences with their own sources, the quick-link lists naming only
ids in `entries`, and every cited URL either opened on 2026-11-28 or already cited in this pack with its date.

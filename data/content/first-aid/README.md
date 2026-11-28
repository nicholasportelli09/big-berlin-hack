# First-aid pack (`first_aid`)

> **Draft. Not checked by a medic.** Every entry has `reviewed_by_expert: false`. Someone with current first-aid or
> mountain-rescue training must review every card before anyone relies on it on a real mountain.

Version `2026-11-28`, language `en`, **29 entries**, 14 of them emergency cards. The sources of the first 24 cards
were opened and read on 2026-11-27 (`source_checked: 2026-11-27`); sources added in the review of 2026-11-28 carry
their own `accessed` date. The five cards added in round 2 (`choking`, `carbon_monoxide`, `stroke`, `seizure`,
`breathing_difficulty`) have `source_checked: 2026-11-28`; two reviewers then checked round 2 and one fixer applied
their findings the same day (see `REVIEW.md`, "Round 2"). Card text is paraphrased, not copied.

## Files

| File | What it is |
|---|---|
| `first_aid.json` | The pack the app reads. **Source of truth**: edit this file. |
| `first_aid.md` | Human-review copy of every card, generated from the JSON. Do not edit by hand. |
| `REVIEW.md` | Review of 2026-11-28 (accuracy, harm, voice): open items first, then one line per issue. "Round 2" at the end covers the five new cards, their emergency flags, every source opened for them, and the fixes after their review (open items first, then one line per issue). |
| `README.md` | This file. |

## Entry shape

Shared schema: `data/content/SCHEMA.md`. Each entry, in this key order:

| Field | Notes |
|---|---|
| `id`, `title` | `id` is the `get_first_aid` enum value. |
| `call_for_help_if` | **Comes first after id and title.** Specific triggers; the first one always says "call Rega 1414 or 112". |
| `spoken_summary` | Read aloud first. At most 2 sentences and 40 words. Phone numbers are written digit by digit, "call Rega 1 4 1 4 or 1 1 2" (SCHEMA rule 6), and each spoken digit counts toward the 40 words. |
| `steps` | 3 to 7 short imperative steps, each under 20 words. |
| `do_not` | Things to avoid. |
| `improvise_with` | Substitutes from typical alpine kit, only where a source supports them. Empty list when none is source-backed. |
| `uncertainty` | What the app cannot know, or when the card does not apply. |
| `emergency` | Extra field. `true` = the condition is itself an emergency: open the emergency report screen as well as the card. |
| `related` | Extra field. Ids of cards worth offering next. |
| `sources` | `title`, `publisher`, `url`, `accessed`. Every URL was opened by whoever first cited it in these packs; `REVIEW.md` lists the sources the review added and where each came from. |
| `source_checked`, `reviewed_by_expert` | `2026-11-27` (round-2 cards: `2026-11-28`), `false`. |
| `faq` | Optional, last. `{q, a, sources}` for questions the spoken summary does not answer; `a` is at most 3 short sentences. The screen shows them under the steps. The five round-2 cards carry one to three each. |

Top-level extras: `emergency_numbers` (1414, 112, 144, plus a note on Valais, the Italian side of the border and
Rega from abroad, +41 333 333 333), `suggested_cards_for_incident_type`, `injury_keywords`,
`injury_keyword_priority` and `card_for_injury` (all below). No entry carries `status: "no_reliable_source"`: every id has at least one source.

## How the ids map to the tools

**`get_first_aid(condition)`**: `condition` is one of the 29 ids below, exactly. The app looks up the entry by `id`,
speaks `spoken_summary`, then shows `call_for_help_if` first, then `steps`, the `faq` questions, `do_not`,
`improvise_with`, `uncertainty`, the sources and `source_checked`. If `emergency` is `true`, also open the emergency
report screen. `get_first_aid` with this enum is in `data/content/router-extension/tools_extension.json` and is
proposed for `shared/tools.json` on branch `lane/content-tools`; `main` does not have it yet (checked 2026-11-28).

**`create_emergency_report(incident_type, casualties, group_size, injury, conscious, breathing)`** (contract on
`main`; `injury` is an enum): the emergency screen shows one first-aid card. Suggested choice, most serious first:

1. `breathing == false` → `avalanche_victim` when `incident_type` is `avalanche` (rescue breaths come first after
   burial, ICAR 2023); `choking` when `conscious` is not false and a `choking` phrase is found in what the user said;
   otherwise `cpr`
2. `conscious == false` (and breathing not false) → `unresponsive_breathing`
3. otherwise the card whose `injury_keywords` phrase is found in what the user said (the transcript the report came
   from; see below)
4. otherwise, from `injury`: head → `head_injury`, back_or_neck → `spine_injury`, arm or leg → `fracture`,
   bleeding → `bleeding`, hypothermia → `hypothermia`, buried → `avalanche_victim`, altitude_sickness →
   `altitude_sickness` (the same map is in the JSON as `card_for_injury`); chest and other go to the next rule
5. otherwise the first id in `suggested_cards_for_incident_type[incident_type]`, with the others as quick links:

| incident_type | Suggested cards |
|---|---|
| `fall` | other, spine_injury, head_injury, suspension_trauma, bleeding, fracture |
| `avalanche` | avalanche_victim, cpr, hypothermia |
| `injury` | other, bleeding, fracture, head_injury |
| `illness` | other, altitude_sickness, chest_pain, allergic_reaction, hypothermia, choking, carbon_monoxide, stroke, seizure, breathing_difficulty, low_blood_sugar |
| `lost` | hypothermia, exhaustion |
| `stuck` | hypothermia, suspension_trauma, exhaustion |
| `weather` | hypothermia, lightning_injury, frostbite |
| `other` | other |

The router labels "hanging in a crevasse" as `fall`, so `fall` now lists `suspension_trauma`, and a party stuck on a
ledge now sees `hypothermia` first. `illness` lists `allergic_reaction` and `low_blood_sugar` so that anaphylaxis or a
diabetic low described in words the keyword lists lack still gets a quick link. Since round 2 the pack also carries
`injury_keywords` and `injury_keyword_priority` for rule 3; building the matching into the emergency screen is for
the iOS lane.

## Injury keywords (`injury_keywords`)

For each of the 28 card ids except `other`: lower-case words and short phrases (574 in all) that, when they appear in
what the user said, put that card first on the emergency screen.

1. Normalise the text: lower-case it, turn curly apostrophes into straight ones, turn every other punctuation mark
   (hyphen, full stop, comma, slash) into a space, and collapse spaces. "Epi-pen" becomes "epi pen", "can’t" becomes
   "can't".
2. Check every phrase of every card, **longest phrase first**, as whole words only: a phrase must start and end at a
   word boundary, so `hape` does not match "shape" and `burn` does not match "sunburn". Skip a match when the word
   just before it is no, not, never, without, isn't or wasn't (for example "no head injury", "not choking"), except
   for `cpr` and `unresponsive_breathing` phrases, so "no, not breathing" still picks `cpr`. A skipped phrase still
   blanks out its words ("not having a stroke" does not leave "stroke" to match).
3. Each phrase found blanks out the words it covers, so a shorter phrase inside it cannot match again ("heat stroke"
   hides "stroke"). If phrases of one card are found, that card goes first. If phrases of several cards are found,
   the card that comes first in `injury_keyword_priority` goes first, and the other found cards become the first
   quick links, before the suggested cards. If nothing matches, **fall back to `suggested_cards_for_incident_type`**.
   Rules 1 and 2 above (breathing, conscious) still come first.

`injury_keyword_priority` ranks the 28 cards by how little time the first action can wait: cpr, allergic_reaction,
choking, bleeding, avalanche_victim, suspension_trauma, carbon_monoxide, unresponsive_breathing, lightning_injury,
low_blood_sugar, head_injury, spine_injury, chest_pain, stroke, seizure, altitude_sickness, hypothermia,
heat_illness, breathing_difficulty, burns, fracture, frostbite, exhaustion, dehydration, sprain, snow_blindness,
sunburn, blisters. So "stung by a wasp and has trouble breathing" opens `allergic_reaction`, "not responding and not
breathing" opens `cpr`, "diabetic hypo, slurring his words" opens `low_blood_sugar` and "unconscious and bleeding
heavily" opens `bleeding`, each with the other found cards as quick links. A medic should confirm the order
(`REVIEW.md`, Round 2 open items).

No phrase is listed under two cards. Where one card's phrase contains another's, the longer one wins: "heat stroke"
→ `heat_illness` before "stroke", "broken neck" → `spine_injury` before "broken", "knocked unconscious" →
`head_injury` before "unconscious", "sun burnt" → `sunburn` before "burnt". Each list is stored longest first. The
lists include plural, British and US spellings (haemorrhage, hemorrhage; oedema, edema), letters spelled out the way
speech recognition writes them ("c p r", "h a p e", "a m s") and common misspellings ("lightening", "chocking",
"siezure"). Left out on purpose: "can't breathe" (choking, asthma or anaphylaxis), "tight chest" (asthma or heart),
"fit" (it matches "not fit to walk"), bare "hanging" (hanging glacier, hanging serac), bare "dug out" (dug out a snow
hole), "hit the wall" (a fall against the rock), bare "seizing" (legs seizing up), and words that describe the person
rather than what happened ("diabetic", "asthmatic", "epileptic"). The keywords live only in the JSON; `first_aid.md`
does not show them.

## Entries

| id | Title | Emergency card | Main sources |
|---|---|---|---|
| `bleeding` | Severe bleeding | yes | Resuscitation Council UK, British Red Cross, European Resuscitation Council, British Mountaineering Council |
| `fracture` | Suspected broken bone |  | British Red Cross, NOLS, Rega |
| `sprain` | Sprain or strain |  | NHS, British Red Cross |
| `head_injury` | Head injury | yes | British Red Cross, Resuscitation Council UK, European Resuscitation Council |
| `hypothermia` | Hypothermia | yes | ICAR MedCom authors (Paal et al. 2022), Resuscitation Council UK, European Resuscitation Council, NHS |
| `frostbite` | Frostbite |  | WMS 2024 guidelines (summary, 2025), NHS, WMS 2019 guideline (AAFP summary, 2020) |
| `altitude_sickness` | Altitude sickness (AMS, HAPE, HACE) | yes | UIAA Medical Commission, WMS 2024 guidelines (summary), British Mountaineering Council, NHS (carbon monoxide) |
| `exhaustion` | Exhaustion |  | ICAR MedCom authors, NHS, Resuscitation Council UK, UIAA Medical Commission, British Mountaineering Council |
| `snow_blindness` | Snow blindness |  | UIAA Medical Commission |
| `sunburn` | Sunburn |  | NHS |
| `dehydration` | Dehydration |  | NHS, Resuscitation Council UK |
| `heat_illness` | Heat exhaustion and heatstroke |  | NHS, Resuscitation Council UK, European Resuscitation Council |
| `blisters` | Blisters |  | NHS |
| `burns` | Burns and scalds |  | British Red Cross, Rega, NHS |
| `suspension_trauma` | Hanging in a harness (suspension syndrome) | yes | ICAR MEDCOM (2023), ANZCOR |
| `lightning_injury` | Lightning strike | yes | CDC, US National Weather Service, Wilderness Medical Society |
| `avalanche_victim` | After digging someone out of an avalanche | yes | ICAR MedCom (2023), SLF, European Resuscitation Council, WMS 2024 guidelines (summary), ICAR MedCom authors |
| `unresponsive_breathing` | Unresponsive but breathing (recovery position) | yes | European Resuscitation Council, Resuscitation Council UK, St John Ambulance, Swiss Alpine Club SAC, ICAR MedCom authors |
| `cpr` | CPR (not breathing normally) | yes | European Resuscitation Council, Resuscitation Council UK, ICAR MedCom (2023), ICAR MedCom authors, Rega, Apple Support |
| `low_blood_sugar` | Low blood sugar (hypoglycaemia) |  | NHS, Resuscitation Council UK, European Resuscitation Council |
| `allergic_reaction` | Severe allergic reaction (anaphylaxis) | yes | NHS, Resuscitation Council UK, European Resuscitation Council |
| `spine_injury` | Possible neck or back (spine) injury | yes | St John Ambulance, Resuscitation Council UK, Rega, ICAR MedCom, European Resuscitation Council, Swiss Alpine Club SAC |
| `chest_pain` | Chest pain (possible heart attack) | yes | British Red Cross, Resuscitation Council UK, European Resuscitation Council, UIAA Medical Commission |
| `choking` | Choking |  | Resuscitation Council UK, St John Ambulance, NHS (child and baby choking), European Resuscitation Council, Patient.info (care after choking) |
| `carbon_monoxide` | Carbon monoxide from a stove or heater | yes | NHS, UK Health Security Agency, nidirect, British Mountaineering Council (3 pages), Resuscitation Council UK, UIAA Medical Commission, Swiss Alpine Club SAC |
| `stroke` | Possible stroke (face, arm or speech) | yes | Resuscitation Council UK, British Red Cross, St John Ambulance, Stroke Association, European Resuscitation Council, Rega, UIAA Medical Commission, NHS (low blood sugar) |
| `seizure` | Seizure (fit) |  | Epilepsy Society, European Resuscitation Council, Resuscitation Council UK, nidirect, NHS (low blood sugar), UIAA Medical Commission, Swiss Alpine Club SAC, British Mountaineering Council |
| `breathing_difficulty` | Trouble breathing or asthma attack |  | Asthma + Lung UK, Resuscitation Council UK, UIAA Medical Commission, NHS (anaphylaxis, carbon monoxide, shortness of breath, asthma attack), St John Ambulance (spinal injury) |
| `other` | General first check |  | Swiss Alpine Club SAC, European Resuscitation Council, Resuscitation Council UK, Rega, NHS (carbon monoxide) |

## What changed from the earlier draft (kept outside the repo, left untouched)

- `altitude` is now **`altitude_sickness`**. The 9 old cards are kept and reworked; 15 new ids were added.
- The old altitude and exhaustion cards used words banned by rule 1 of `SCHEMA.md`; that wording is gone everywhere.
- **Hypothermia, wet clothing** (old open question): resolved with the ICAR MedCom authors' 2021 update. Take wet
  clothes off only in shelter with dry layers ready; otherwise add a windproof, waterproof outer layer (vapour
  barrier). Heat packs go on the chest and back, never on bare skin. Someone found lying in the cold should not
  walk until they have eaten and shivered for about 30 minutes.
- **Tourniquet** (old open question): Resuscitation Council UK 2025 now tells first aiders to apply one as soon as
  possible for life-threatening limb bleeding that pressure cannot stop: 5 to 7 cm above the wound, not over a
  joint, note the time, leave it on, and add a second one above the first if needed. The card now says this, only
  for someone who carries a tourniquet, and warns against tying cord or a thin sling instead.
- **Soaked dressings**: the old card said never remove them. The current British Red Cross page says to swap a
  soaked pad for a fresh one and keep pressing. The card follows the current page.
- **Suspension in a harness**: the newest source (ICAR MEDCOM recommendations, Dec 2023, grade 1A) says lay the
  person flat on their back once on the ground. The old advice to keep them sitting up has no supporting evidence
  (ANZCOR 2021/2024 says it may be harmful). The card says so.
- **Spine**: Resuscitation Council UK 2025 says only trained rescuers use collars; the card says not to improvise one.

## Decisions I made (please check)

- **Medicines included**, each only because a listed source says a first aider or the person may use it: the
  person's own adrenaline auto-injector, given by the first aider if the person cannot (Resus UK), with a second
  one after 5 minutes (NHS, Resus UK); one 300 mg aspirin to chew for heart-type chest pain in a non-allergic adult
  (British Red Cross, Resus UK, ERC), with "not after an injury" and "none for children" added as conservative
  limits; 15 to 20 g glucose (Resus UK); paracetamol or ibuprofen for altitude headache but not aspirin (UIAA), and
  for sprains, sunburn, snow blindness and frostbite pain (NHS, UIAA), each "if they can normally take them"; the
  person's own angina spray; their glucagon only if trained (NHS). Round 2 adds the person's own reliever inhaler,
  at exactly the rates Asthma + Lung UK and NHS give: a blue reliever, one puff every 30 to 60 seconds up to 10
  puffs; a MART or AIR inhaler, one puff every 1 to 3 minutes up to 6 puffs; with their spacer if they have one
  (RCUK, NHS), and their own asthma plan wins if it gives a different maximum (NHS). The stroke card says no aspirin
  and nothing by mouth (SJA: swallowing may be hard), with one exception since the fix round: glucose for someone
  with diabetes whose meter reads below 4 mmol/L and who is awake and can swallow (RCUK); with no meter, ask Rega
  first.
- **Medicines left out**: prescription altitude drugs (dexamethasone, acetazolamide, nifedipine), the WMS
  weight-based ibuprofen dose for frostbite, antihistamines for mild allergy, and numbing eye drops (UIAA says they
  slow healing and raise the infection risk; the card now says not to use them, with no exception). These need a
  doctor or a trained leader.
- **Small inferences in `improvise_with`**: snow in a bag, wrapped in cloth, as a cold pack (NHS and the Red Cross
  say an ice pack or frozen peas wrapped in a towel); bottled water or other cold drinks, but not ice or ice-cold
  snowmelt, to cool burns (the Red Cross allows other cold liquids, NHS says cool bottled water). Everything else in
  `improvise_with` is named by a source. Round 2: the warmth and insulation items on `carbon_monoxide`, `stroke` and
  `seizure` come from the `hypothermia` and `other` cards, not from a source for those conditions. The breathing
  card's rucksack or rock to lean on, which no source named, was removed in the fix round.
- Every call line says "call Rega 1414 or 112", as agreed; spoken summaries write it digit by digit. Zermatt is in
  canton Valais, where 144 is the cantonal rescue number and 1414 and 112 are passed on. On the Italian side, or on an
  Italian network, 1414 may not connect: call 112, or Rega on +41 333 333 333. That note is in `emergency_numbers`
  and in the emergency pack.
- Cards are written for adults; the choking card's questions add the NHS steps for babies under 1 and children, and
  send a baby who stops responding to Rega's instructions for baby CPR rather than to the adult `cpr` card.
  `emergency` flags of the first 24 cards were set by me, not by a source; `head_injury`, `hypothermia` and
  `altitude_sickness` were set to `true` in the review of 2026-11-28. Round 2: `stroke` is `true` because its sources
  say to call an ambulance every time. `carbon_monoxide` became `true` in the fix round: it now calls Rega for anyone
  who had symptoms, because on a mountain the medical advice NHS, UKHSA and nidirect ask for comes only through a
  call, and this matches `altitude_sickness` and `other`. `choking`, `seizure` and `breathing_difficulty` stay
  `false`, and their call lines say when to call (reasons in `REVIEW.md`, "Round 2").

## Gaps and limits

- **No expert review.** Accuracy has been checked only against the cited pages.
- **Exhaustion** has no dedicated guideline; the card combines hypothermia, dehydration, low-sugar and altitude
  sources.
- **Source age**: the WMS lightning source is the 2012 press release for the guideline (reverse triage); the NHS
  blisters (Nov 2023), anaphylaxis (Jun 2023), hypothermia (Jun 2023) and low blood sugar (Aug 2023) pages are past
  or near their review date; the NOLS splint article is from 2016; the frostbite field-thawing rules come from the
  2020 AAFP summary of the 2019 WMS guideline.
- **Not opened**: the full ERC 2025 First Aid chapter (the journal site failed), so ERC's lay booklet and
  Resuscitation Council UK 2025 (which follows ERC 2025) were used. The PMC copy of the hypothermia update showed a
  captcha, so the publisher's (MDPI) copy was used. The Swiss Resuscitation Council was not consulted directly. Of the
  WMS 2024 frostbite update, only the PubMed abstract was opened, not the full text.
- **Not covered by any card**: drowning or falls into glacier streams, mild allergic reactions, minor cuts and
  wound cleaning, eye injuries other than snow blindness, non-freezing cold injury (trench foot), abdominal pain,
  dental problems, chest injuries. `other` is the fallback for these. Choking, carbon monoxide, stroke, seizures and
  breathing trouble have their own cards since round 2.
- **Round 2 gaps** (details in `REVIEW.md`): no opened page covers snow holes or vents blocked by drifting snow; none
  gives a different choking method for a pregnant or very large adult; no opened stroke page says to note the time
  the signs began (the card asks the caller to tell Rega when, from Rega's alarm checklist); pregnancy and diabetes
  are not call triggers on the seizure page used; no opened page states the breathing card's chest-injury call.
  Added in the fix round without a page that says it in words: "pull off any rucksack" before back blows, "stay in
  the probed area or clipped in" on a glacier or ledge (from the `other` card's protect-yourself rule and the hazards
  pack's crevasse card), and "do not climb, lead or ski on today" after a seizure (from the Epilepsy Society's
  recovery time and the BMC's note that tiredness can trigger a fit). Chest pain after abdominal thrusts was left
  out as a call sign: no opened page names it.
- The app cannot examine anyone; each card's `uncertainty` line says what it cannot know.

## Checking the pack

```sh
python3 -m json.tool data/content/first-aid/first_aid.json > /dev/null && echo valid
python3 data/content/check_packs.py data/content
```

All entries were also checked for: every id present, `call_for_help_if` right after `id` and `title`, the first
call line saying "call Rega 1414 or 112", summaries at most 2 sentences and 40 words (spoken digits counted), no
unspaced phone number in `spoken_summary`, 3 to 7 steps under 20 words each, `reviewed_by_expert: false`, and none
of the words banned by rule 1 of `SCHEMA.md` outside source titles and URLs. Since 2026-11-28, `check_packs.py`
itself also reports a phone number written as digits in a `spoken_summary` as an error.

Round 2 was also checked by script: the five new cards keep the shared key order, their spoken summaries have no
abbreviations, brackets or symbols, every `faq` answer has at most 3 sentences, every source is either opened on
2026-11-28 or already cited in this pack with its original date, the reviewed cards changed only by links appended
to `related`, and `injury_keywords` covers every id except `other`, lower-case and longest first, with no phrase
under two cards. The fix round re-ran these checks, checked that `injury_keyword_priority` lists all 28 ids once,
and ran the matching rules above over 45 example phrases (every routing example in the two reviews, plus checks of
the changed phrases); each opened the expected card.

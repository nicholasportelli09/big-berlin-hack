# First-aid pack review, 2026-11-28

Pack: `first_aid.json` (24 entries in round 1, version 2026-11-28). Three reviewers, each working alone, looked at it through three lenses; one fixer applied their findings. Labels: A = accuracy, H = harm, V = voice, numbered in the order each reviewer reported them.

| Lens | What it covers | Issues | Applied | Applied in part | Skipped |
|---|---|---|---|---|---|
| Accuracy | claims checked against the cited sources and current guidance | 32 | 25 | 6 | 1 |
| Harm | what a frightened lay rescuer would do by following a card literally | 55 | 45 | 8 | 2 |
| Voice | spoken summaries, SCHEMA rules, router fit and plain wording | 38 | 38 | 0 | 0 |
| **Total** | | **125** | **108** | **14** | **3** |

Result: 122 of 125 issues applied (14 of them in part), 3 skipped. `first_aid.json` is valid JSON. `check_packs.py`, in its version of 2026-11-28 00:15 (which also rejects phone digits in a spoken summary), reports no error or warning for this pack. Its two current errors are in the avalanche folder: a missing `no_distinct_problem` id and a missing `avalanche_concepts.json`. That folder belongs to another lane and this review did not touch it. `first_aid.md` was regenerated from the JSON and matches the renderer output exactly. At the end of round 1 the README counts (24 entries, 12 emergency cards) matched; Round 2 below has the current counts (29 entries, 14 emergency cards). Every entry keeps `reviewed_by_expert: false` and `source_checked: 2026-11-27`.

## Open items

1. **burns** (A10, H19): needs a source check. The NHS page (reviewed 31 Mar 2026) and the Red Cross page do not give these signs: a burn bigger than their hand; white, charred or painless skin; a burn round a limb or on the hands, feet or joints; or the signs of breathing in smoke (soot, hoarse voice, noisy breathing). The card adds only "bottom" (NHS) and a call line for smoke, hot gases or any trouble breathing.
2. **burns** (A9, H16, H18, V13): needs a source check. "Never snow or ice" is a conservative limit: NHS and the Red Cross say cool or cold water but do not mention ice. The ERC 2025 First Aid chapter, which was not opened, may cover it.
3. **head_injury** (H34, skipped): needs a source check for "if the skull feels soft or dented, press around it".
4. **head_injury** (A11, H4): needs a source check for repeated questions, double vision and slurred speech as call signs. They are not on the Red Cross or RCUK pages; NICE or the NHS head-injury page may list them.
5. **allergic_reaction** (A26, skipped; H30): needs a source check for injecting "through clothing". The NHS page points to the EpiPen and Jext leaflets, which were not opened.
6. **heat_illness** (A20, H52): needs a source check for shivering as the point to ease off cooling. NHS gives no end point, and RCUK's 15-minute limit is for cold-water immersion.
7. **avalanche_victim** (A28): needs a source check for the 50 cm phone-to-transceiver distance (manufacturer manuals or SLF/KAT). ICAR 2023 and the SLF folder do not give it.
8. **cpr, avalanche_victim** (A13, H25, H29): needs a source check for the stop rules "unless you are exhausted" and "or they breathe normally". The ERC 2025 lay booklet says to continue until professional help takes over, and the RCUK 2025 BLS page only says to keep yourself out of danger. Older ERC BLS guidance lists both (from memory, medium confidence).
9. **frostbite** (A14, H38): confirm against the WMS 2024 full text. The two-hour rule and the 30-second water test come from the AAFP 2020 summary of the 2019 guideline. That source says "an uninjured extremity"; the card says "an unhurt hand".
10. **altitude_sickness** (A1, H12): confirm the helicopter-or-walk wording against UIAA MedCom No. 2, section 5.2 (passive transport where available). The PDF could not be re-opened because the web budget ran out.
11. **chest_pain** (H49, skipped): for a medic. Plain aspirin in Switzerland and Italy is mostly sold as 500 mg tablets; decide whether the card should mention half a 500 mg tablet.
12. **fracture** (H8): for a medic. Decide whether to add "Leave a boot on an injured ankle or lower leg unless Rega tells you otherwise."
13. **unresponsive_breathing** (A18, H27): for a medic. do_not[1] now allows the side position after an injury when they vomit or gurgle, or when you must leave them. ERC and RCUK say not to use the recovery position after trauma; these exceptions extend St John Ambulance's "cannot keep the airway open".
14. **other** (H33): the ERC lay booklet gives back blows and abdominal thrusts for choking, but its numbers ("up to 5") are only in a figure that could not be read, so they were not added.
15. **snow_blindness** (H15): needs a source check for pus or sticky discharge as a call sign. UIAA No. 20 names infection risk only in general.
16. **iOS lane** (A12, H55): when `incident_type` is `avalanche` and `breathing` is false, show `avalanche_victim` first. README rule 1 is updated.
17. **iOS lane** (H2, A19): when GPS or the network is Italian, show the Italian-side sentence from `emergency_numbers.note` beside the first call line. A structured `"abroad": "+41 333 333 333"` key was not added, to keep the shared shape; add it if the team agrees.
18. **iOS lane** (A17): consider a one-tap "Start rescue report" on every card whose first call line names Rega. Also decide whether `heat_illness` and `low_blood_sugar` should be emergency cards; both are still `false`.
19. **iOS lane** (H54): for `stuck`, show `suspension_trauma` first when the report mentions a rope, harness or crevasse.
20. **Expert review**: every card still has `reviewed_by_expert: false`. Someone with current first-aid or mountain-rescue training must review them.

## How fixes were chosen

- Where reviewers disagreed, the fixer took the more cautious wording. When fixes from different reviewers were combined, each line names the other issues (for example "with H12").
- No number, dose or recognition sign went in unless a cited page, or a page opened in this review, states it. Conservative limits and extra calls for help were added where needed. Where no source states one, it is listed under open items.
- Every spoken summary is at most 2 sentences and 40 words, with each spoken digit counted. Phone numbers are written "1 4 1 4" and "1 1 2" (SCHEMA rule 6). Every card has 3 to 7 steps, each under 20 words.
- Sources added, opened in this review: NHS "Burns and scalds" (reviewed 31 Mar 2026), for burns; the AAFP 2020 summary of the WMS frostbite guideline, for frostbite; NHS "Hypothermia" (reviewed 9 Jun 2023), for hypothermia; NHS "Carbon monoxide poisoning" (reviewed 16 Dec 2025), for altitude_sickness and other. Their `accessed` dates are the day each was opened.
- Sources added to more entries, copied from entries or packs that already cite them: the ERC 2025 lay booklet (to head_injury; opened in this review), the SAC J+S Notfallblatt (to spine_injury), Rega "How to raise the alarm correctly" (to cpr), and the Apple Support satellite SOS page (to cpr, from the emergency pack). The last three were not re-opened.
- Pages re-opened to check fixes: RCUK 2025 first aid and adult BLS; the ERC 2025 lay booklet; British Red Cross burns and head injury; NHS heat exhaustion and anaphylaxis; ICAR 2023 avalanche and suspension recommendations; the SLF avalanche folder; UIAA MedCom No. 20. UIAA MedCom No. 2 could not be re-opened.
- Confidence: high for the schema, length, wording, order and routing fixes, and wherever a page was opened in this review. Medium where a fix rests on a reviewer's reading of a page not re-opened here (UIAA No. 2, the Rega alarm page, the SAC J+S sheet) or on general first-aid knowledge.

## Accuracy (A1 to A32)

- **A1** [critical] `altitude_sickness`, `do_not[2] (also steps[3] and spoken_summary)`: **applied**. With H12 and V22. do_not[2]: "Do not make a confused, unsteady or breathless person walk down glacier or steep ground if a helicopter can reach you; if none can come soon, go down without waiting." steps[3]: "...call Rega and get them down at least 500 to 1000 metres." The summary ends "call Rega 1 4 1 4 or 1 1 2 to get them down, flown if possible". emergency is now true (A17). UIAA No. 2 could not be re-opened (open item).
- **A2** [major] `unresponsive_breathing`, `call_for_help_if[1]`: **applied**. As proposed.
- **A3** [major] `cpr`, `call_for_help_if[1] (and do_not[0])`: **applied**. As proposed, both lines.
- **A4** [major] `hypothermia`, `steps[3]-[4] (missing step)`: **applied**. steps 4 and 5 merged ("...; heat packs go on chest and back, over clothing."), and a new steps[1]: "Unresponsive: look for breathing for a full minute; if none or only gasps, start CPR." Still 7 steps, with H9's call step first.
- **A5** [major] `head_injury`, `steps[5]`: **applied**. As proposed (with H1). The ERC 2025 lay booklet, which teaches head tilt and chin lift, was added as a source.
- **A6** [major] `spine_injury`, `steps[3]`: **applied**. As proposed.
- **A7** [major] `bleeding`, `steps[4] and steps[5]`: **applied**. With H6. The tourniquet steps now come before the haemostatic step: steps[2] "Limb bleeding that pressure cannot control: apply a tourniquet at once if you carry one; note the time." and steps[3] "Put it 5 to 7 cm above the wound, tighten until bleeding stops; if needed, add a second above." This follows RCUK 2025: bleeding "not controlled by direct manual pressure", applied "as soon as possible".
- **A8** [major] `bleeding`, `do_not (missing item)`: **applied**. In H6's stricter wording, with no "unless trained" exception: "Do not tie a cord or thin sling round a limb as a tourniquet; without a real one, keep pressing hard."
- **A9** [major] `burns`, `do_not (missing item) and improvise_with[0]`: **applied**. New do_not: "Do not put snow or ice on a burn, or cool it with ice-cold water." improvise_with[0] uses V13's stricter wording ("not ice or ice-cold snowmelt"). NHS "Burns and scalds" added as a source. The reason clause was left out, because NHS and the Red Cross say cool or cold water but do not mention ice (open item).
- **A10** [major] `burns`, `call_for_help_if[0] (plus a new line)`: **applied in part**. "bottom" added to call_for_help_if[0] (NHS: face, genitals or bottom). New call line: "They breathed in smoke or hot gases, as in a tent or stove fire, or have any trouble breathing: call Rega 1414 or 112." Left out, as they are not on the NHS page (reviewed 31 Mar 2026) or the Red Cross page: hand size; white, charred or painless skin; hands, feet and joints; soot and hoarse voice (open item).
- **A11** [major] `head_injury`, `call_for_help_if[1]`: **applied in part**. call_for_help_if[1] adds "forget what happened, or have blurred vision or a worsening headache, even if altitude could explain it" (Red Cross: blurred vision, memory loss; RCUK: headache, trouble thinking or remembering). Repeated questions, double vision and slurred speech are left out because they are not on the cited pages (open item).
- **A12** [major] `cpr`, `steps[5] (and README card routing)`: **applied**. steps[5] as proposed. README routing rule 1 now sends avalanche with breathing false to avalanche_victim. The app side is for the iOS lane (open item).
- **A13** [major] `cpr`, `steps[6] and do_not[3]`: **applied**. steps[6] (with V37): "If a defibrillator (AED) arrives, follow its prompts; continue until rescuers take over or they breathe normally." do_not[3] in H29's wording: "...unless you are exhausted or in danger." Neither "or they breathe normally" nor "exhausted" is in the opened ERC 2025 lay booklet or RCUK 2025 BLS page; RCUK does tell rescuers to keep themselves out of danger (open item).
- **A14** [major] `frostbite`, `steps[2], steps[3] and steps[5]`: **applied**. With H11 and H38. steps[2]: "If it could refreeze, must be walked on, or hospital is within 2 hours, do not thaw: pad it." steps[3] and steps[5] as proposed. Added the AAFP 2020 summary of the WMS guideline, which states the two-hour rule and the 30-second test. The WMS 2024 update was already cited through a 2025 appraisal; its full text was not opened (open item).
- **A15** [major] `suspension_trauma`, `do_not[2]`: **applied**. With H22 and V12: "Do not attempt a rope rescue you lack the gear or skills for: anchor yourself, call for help, and keep them moving their legs."
- **A16** [major] `snow_blindness`, `do_not[1]`: **applied**. As proposed. UIAA No. 20, re-opened: local anaesthetic drops "delay healing and increase risk of infection". README "Medicines left out" updated.
- **A17** [major] `head_injury, hypothermia, altitude_sickness, heat_illness, low_blood_sugar`, `emergency`: **applied in part**. emergency set to true on head_injury, hypothermia and altitude_sickness (the reviewer's minimum). README table updated (12 emergency cards). heat_illness and low_blood_sugar stay false. A one-tap "Start rescue report" button is for the iOS lane (open item).
- **A18** [minor] `unresponsive_breathing`, `do_not[1]`: **applied**. As proposed (this also covers H27).
- **A19** [minor] `pack (emergency_numbers)`, `emergency_numbers.note`: **applied in part**. Note rewritten: 144 is the Valais rescue number and 1414 and 112 are passed on. On the Italian side or an Italian network, 1414 may not connect: call 112, or Rega on +41 333 333 333. If a call fails, move and try 112. No "abroad" key was added, to keep the shared shape (open item).
- **A20** [minor] `heat_illness`, `steps[5]`: **applied in part**. steps[5]: "Heatstroke signs: cool hard with cold water, wet cloths and fanning until they think clearly again." This matches RCUK's end point, until neurological symptoms resolve. "Or start to shiver" was left out because no cited source gives shivering as an end point (open item).
- **A21** [minor] `frostbite`, `steps[1]`: **applied**. With H11: "In shelter, remove rings and tight gloves; if they must walk on frozen feet, leave boots on." (AAFP: if possible, do not walk on a frozen part.)
- **A22** [minor] `altitude_sickness`, `call_for_help_if[1]`: **applied**. With H40: "Breathless at rest, suddenly much slower on the climb than usual, ...: possible fluid on the lungs (HAPE), call Rega 1414 or 112."
- **A23** [minor] `snow_blindness`, `steps[0]`: **applied**. In H15's form: a new steps[1], "Take out contact lenses and leave them out until the eyes are fully healed.", rather than an edit to steps[0]. UIAA No. 20 says to stop lens wear when infection is possible.
- **A24** [minor] `sprain, frostbite, altitude_sickness`, `steps (sprain[5], frostbite[6], altitude_sickness[1])`: **applied**. All three steps. frostbite and altitude_sickness as proposed; sprain keeps "gel or tablets".
- **A25** [minor] `lightning_injury`, `steps[0]`: **applied**. As proposed.
- **A26** [minor] `allergic_reaction`, `steps[0]`: **skipped**. No cited page says the auto-injector works through clothing. The NHS anaphylaxis page points to the EpiPen and Jext leaflets, which were not opened. Needs a source check. steps[0] was still reworded for H30.
- **A27** [minor] `cpr`, `call_for_help_if[2]`: **applied**. In H28's shorter wording, without "which can use any network". The Rega alarm page and the Apple Support satellite page were added as sources.
- **A28** [minor] `avalanche_victim`, `call_for_help_if[0]`: **applied in part**. "...then keep the phone well away from your transceiver while you search". The 50 cm figure was left out: it is not in ICAR 2023 or the SLF folder (open item).
- **A29** [minor] `spine_injury`, `steps[5]`: **applied**. With H31: "Move them only to escape danger; cover them well, and get insulation underneath as Rega or trained helpers advise." The SAC J+S sheet was added as a source.
- **A30** [minor] `bleeding`, `steps[6]`: **applied**. In H7's wording: "...raise unhurt legs only if they did not fall."
- **A31** [minor] `hypothermia`, `do_not (missing items)`: **applied**. In the NHS wording: "Do not give alcohol, and do not rub their arms, legs, hands or feet." NHS Hypothermia (reviewed 9 Jun 2023) added; it says "do not rub their arms, legs, feet or hands" and "do not give them alcohol".
- **A32** [minor] `blisters`, `call_for_help_if[0]`: **applied**. The Rega line is now first (with H50 and V31).

## Harm (H1 to H55)

- **H1** [critical] `head_injury`, `steps[5]`: **applied**. steps[5]: "If unresponsive, lift the jaw to open the airway; if that fails, tilt the head: breathing comes first." New steps[6]: "Not breathing normally: call Rega 1414 or 112 on speaker and start CPR." cpr added to related, and the ERC 2025 lay booklet as a source.
- **H2** [major] `emergency_numbers`, `note`: **applied in part**. Note rewritten (see A19), with "may not connect" instead of "does not work". It keeps to what the emergency pack says about Valais (144; 1414 and 112 passed on), without the Air Zermatt detail. Showing the Italian-side sentence beside the first call line is for the iOS lane (open item).
- **H3** [major] `head_injury`, `spoken_summary`: **applied**. With V20: "After a fall or hard blow to the head, keep head and neck still; signs can come later, so keep watching. If knocked out even briefly, drowsy, vomiting or confused, call Rega 1 4 1 4 or 1 1 2." (40 words). The cold pack stays in the steps.
- **H4** [major] `head_injury`, `call_for_help_if`: **applied in part**. Merged into call_for_help_if[1] with A11, not added as a new line: worsening headache, blurred vision, memory loss, and "even if altitude could explain it". Double vision was left out because it is not on the cited pages (open item).
- **H5** [major] `bleeding`, `steps[2]`: **applied**. The haemostatic step is now steps[4], after the tourniquet steps: "If you carry a haemostatic dressing and are trained, press it firmly onto the wound." RCUK says to apply the dressing to the wound and press firmly, and to use only kit you are trained for. With no packing, the chest or belly warning is not needed.
- **H6** [major] `bleeding`, `steps[4]`: **applied**. "If you carry one" is in the tourniquet step (wording merged with A7). The do_not line is as proposed.
- **H7** [major] `bleeding`, `steps[6]`: **applied**. As proposed.
- **H8** [major] `fracture`, `steps[4] and do_not[3]`: **applied**. Both lines as proposed. The optional boot line was not added; it is for a medic (open item).
- **H9** [major] `hypothermia`, `steps (order; steps[6])`: **applied**. As proposed, now steps[0].
- **H10** [major] `hypothermia`, `spoken_summary and improvise_with[1]`: **applied**. improvise_with[1] as proposed. The summary keeps "face free" (with V19).
- **H11** [major] `frostbite`, `steps[1] and steps[2] (order)`: **applied**. With A14 and A21. The boots rule is in steps[1] ("if they must walk on frozen feet, leave boots on"), and steps[2] says not to thaw a part that must be walked on.
- **H12** [major] `altitude_sickness`, `do_not[2] and steps[3]`: **applied**. Merged with A1 (see A1). A helicopter is preferred where one can reach them, and they go down without waiting where none can.
- **H13** [major] `altitude_sickness`, `uncertainty`: **applied**. With "turn it off" added. The NHS page says to stop using the appliance and go outside. NHS "Carbon monoxide poisoning" (reviewed 16 Dec 2025) added.
- **H14** [major] `snow_blindness`, `do_not[1]`: **applied**. In A16's wording, with no doctor clause: any use of these drops is a doctor's decision anyway, and the README lists them under medicines left out.
- **H15** [major] `snow_blindness`, `steps (missing step)`: **applied in part**. Contact-lens step added as proposed (steps[1]). call_for_help_if[1] gains "especially in a contact-lens wearer". "Pus or sticky discharge" was not added as a sign: UIAA No. 20 names infection risk only in general (open item).
- **H16** [major] `burns`, `do_not (missing line) and improvise_with[0]`: **applied**. In V13's wording, which allows no snowmelt at all (the stricter choice). See A9.
- **H17** [major] `burns`, `steps[4]`: **applied**. As proposed.
- **H18** [major] `burns`, `spoken_summary`: **applied**. With V25: "Cool the burn with cold water, never snow or ice, for at least 20 minutes, keeping the rest of them warm. For large or deep burns, call Rega 1 4 1 4 or 1 1 2 while you keep cooling." The cling-film sentence left the summary; steps[4] carries the face warning.
- **H19** [major] `burns`, `call_for_help_if[0]`: **applied in part**. See A10: "bottom" and the smoke or hot-gas call line were added. The other size, depth, body-area and smoke signs need a source check (open item).
- **H20** [major] `suspension_trauma`, `spoken_summary`: **applied**. With V4: "Hanging still in a harness can cause collapse within minutes: call Rega 1 4 1 4 or 1 1 2 and keep their legs moving. If trained and equipped, get them down fast and lay them flat on their back." (ICAR 2023 Rec 3: move the legs.)
- **H21** [major] `suspension_trauma`, `steps[0]`: **applied**. As proposed.
- **H22** [major] `suspension_trauma`, `do_not[2]`: **applied**. Merged with A15. "Keep them moving their legs" replaces "keep talking to them", because ICAR Rec 3 supports it.
- **H23** [major] `avalanche_victim`, `spoken_summary`: **applied**. With V5: the summary starts "Call Rega 1 4 1 4 or 1 1 2 if nobody has yet."
- **H24** [major] `avalanche_victim`, `steps[2]`: **applied**. As proposed.
- **H25** [major] `avalanche_victim`, `do_not[2]`: **applied**. As proposed. The exhaustion clause needs a source check (open item).
- **H26** [major] `unresponsive_breathing`, `steps (order; steps[1], steps[2], steps[6])`: **applied**. As proposed (the 7-step order).
- **H27** [major] `unresponsive_breathing`, `do_not (missing line)`: **applied**. Through A18's wording of do_not[1] ("...or you must leave them; then roll them with head and body in line"), not as a separate line.
- **H28** [major] `cpr`, `call_for_help_if[2]`: **applied**. Lightly reworded: "try 112 and move a few metres, use satellite SOS if your phone has it, and shout for help. Only if nothing works, leave them...". The Rega alarm page and Apple Support were added as sources.
- **H29** [major] `cpr`, `do_not[3]`: **applied**. As proposed (see A13).
- **H30** [major] `allergic_reaction`, `steps[0] and spoken_summary`: **applied in part**. steps[0]: "Use their own adrenaline auto-injector in the outer thigh, or help them use it." The summary says "use their adrenaline pen in the thigh, or help them use it" (with V9). "Through clothing" was left out (see A26).
- **H31** [major] `spine_injury`, `steps[5]`: **applied**. Merged with A29: "as Rega or trained helpers advise".
- **H32** [major] `other`, `steps[5] (order) and spoken_summary`: **applied**. Bleeding is now steps[1], "Heavy bleeding: press hard on it at once." It is the second step rather than the third because V2 merged the two danger steps. The summary puts bleeding before the response check (with V1).
- **H33** [major] `other`, `uncertainty`: **applied in part**. Carbon monoxide: "turn it off, get everyone into fresh air and call Rega 1414 or 112" (NHS source added). Choking: "encourage coughing; if they cannot cough, breathe or speak, give back blows, then abdominal thrusts" (ERC 2025 lay booklet text). "Up to 5" was not added, because the booklet gives the numbers only in a figure that could not be read (open item).
- **H34** [minor] `head_injury`, `steps[3]`: **skipped**. "If the skull feels soft or dented, press around it" is not on the cited Red Cross or RCUK pages. Needs a source check.
- **H35** [minor] `fracture`, `steps[3]`: **applied**. As proposed.
- **H36** [minor] `sprain`, `steps[1]`: **applied**. "Not cold or shivering? Cool it with a cold pack or bagged snow, wrapped, up to 20 minutes." The summary says "unless they are cold".
- **H37** [minor] `sprain`, `steps[5] (also altitude_sickness steps[1], frostbite steps[6])`: **applied**. All three steps, in A24's wording.
- **H38** [minor] `frostbite`, `steps[3]`: **applied**. In A14's form: test the water with an unhurt hand for 30 seconds (AAFP: "an uninjured extremity ... for 30 seconds"), rather than "comfortable to your own hand".
- **H39** [minor] `frostbite`, `call_for_help_if[1]`: **applied**. As proposed.
- **H40** [minor] `altitude_sickness`, `call_for_help_if[1]`: **applied**. Merged with A22.
- **H41** [minor] `snow_blindness`, `spoken_summary`: **applied**. With V28. The summary ends "If sight blurs or fails, call Rega 1 4 1 4 or 1 1 2.", matching call_for_help_if[0]. The reassurance about a day was dropped.
- **H42** [minor] `suspension_trauma`, `call_for_help_if[3]`: **applied**. As proposed.
- **H43** [minor] `lightning_injury`, `spoken_summary`: **applied**. With V7: "help them at once, off the ridge if the storm goes on" and "not breathing normally".
- **H44** [minor] `lightning_injury`, `do_not[2]`: **applied**. As proposed.
- **H45** [minor] `unresponsive_breathing`, `uncertainty`: **applied**. As proposed (ICAR 2023: check for signs of life for up to one minute).
- **H46** [minor] `low_blood_sugar`, `steps[0]`: **applied**. As proposed.
- **H47** [minor] `spine_injury`, `steps[2]`: **applied**. As proposed.
- **H48** [minor] `spine_injury`, `call_for_help_if[0]`: **applied**. As proposed.
- **H49** [minor] `chest_pain`, `steps[2]`: **skipped**. "Half a 500 milligram tablet" is a new dose instruction that no cited source gives (RCUK 300 mg; ERC 150 to 300 mg). The reviewer asked for a medic to decide (open item).
- **H50** [minor] `blisters`, `call_for_help_if (order)`: **applied**. Same change as A32.
- **H51** [minor] `blisters`, `call_for_help_if[2]`: **applied**. Split into "Blisters came from a burn, sunburn or cold injury: see that card." and "Blisters with swelling of the face or throat, or breathing trouble: call Rega 1414 or 112 and use the allergic reaction card." The call was added because that card is an emergency card.
- **H52** [minor] `heat_illness`, `steps[5]`: **applied in part**. See A20: the end point is "until they think clearly again", with no shivering rule (open item).
- **H53** [minor] `dehydration`, `spoken_summary`: **applied**. With V24: "Thirst, headache, dizziness and dark yellow pee can mean they need to drink; above 2500 metres, think of altitude sickness too. If they look pale or blotchy, or get confused, call Rega 1 4 1 4 or 1 1 2." Small sips stay in steps[1].
- **H54** [minor] `suggested_cards_for_incident_type`, `stuck`: **applied in part**. stuck is now hypothermia, suspension_trauma, exhaustion. This is V6's order: the harness card stays second, as hanging can kill within minutes. Showing suspension_trauma first for a rope, harness or crevasse is for the iOS lane (open item).
- **H55** [minor] `README`, `Suggested choice, rule 1 (create_emergency_report card selection)`: **applied**. README rule 1 as proposed, with the ICAR 2023 reason.

## Voice (V1 to V38)

- **V1** [major] `other`, `spoken_summary`: **applied**. With H32: "Protect yourself and them from danger, press hard on heavy bleeding, and check they respond and breathe normally. Call Rega 1 4 1 4 or 1 1 2 and keep them warm, with food and drink only if fully awake." The call is unconditional (H32), which is the more cautious choice.
- **V2** [major] `other`, `steps`: **applied**. Danger steps merged, and the "Awake but unwell" step added as proposed. The bleeding step is steps[1] (H32): "Heavy bleeding: press hard on it at once."
- **V3** [major] `low_blood_sugar`, `spoken_summary`: **applied**. As proposed. The 15 to 20 gram dose stays in steps[0].
- **V4** [major] `suspension_trauma`, `spoken_summary`: **applied**. In H20's wording: call, legs moving, "If trained and equipped".
- **V5** [major] `avalanche_victim`, `spoken_summary`: **applied**. In H23's wording, with the call first.
- **V6** [major] `pack`, `suggested_cards_for_incident_type (fall, stuck)`: **applied**. As proposed. README table updated, plus a note on how the router labels crevasse and ledge cases.
- **V7** [major] `lightning_injury`, `spoken_summary`: **applied**. Merged with H43.
- **V8** [major] `spine_injury`, `spoken_summary`: **applied**. As proposed.
- **V9** [major] `allergic_reaction`, `spoken_summary`: **applied**. With H30's "or help them use it": "Swollen throat or tongue, breathing trouble or feeling faint: use their adrenaline pen in the thigh, or help them use it, and call Rega 1 4 1 4 or 1 1 2. If only the stung area swells, watch closely."
- **V10** [major] `frostbite`, `spoken_summary`: **applied**. Same content, reworded with the call first: "Warm numb, white skin against body heat, such as an armpit, and never rub it. If it is hard and frozen, call Rega 1 4 1 4 or 1 1 2 and do not thaw it if it could refreeze."
- **V11** [major] `sprain`, `spoken_summary`: **applied**. With H36: "Rest the joint, support and raise it, cool it with a wrapped cold pack up to 20 minutes unless they are cold. If it looks deformed or they cannot walk, call Rega 1 4 1 4 or 1 1 2."
- **V12** [major] `suspension_trauma`, `do_not[2]`: **applied**. Merged with A15 (see A15).
- **V13** [major] `burns`, `do_not (missing line) and improvise_with[0]`: **applied**. As proposed, both lines (see A9).
- **V14** [major] `snow_blindness`, `do_not[1]`: **applied**. In A16's stricter wording, with no doctor exception (see H14).
- **V15** [major] `unresponsive_breathing`, `spoken_summary`: **applied**. As proposed.
- **V16** [major] `cpr`, `spoken_summary`: **applied**. As proposed.
- **V17** [major] `chest_pain`, `spoken_summary`: **applied**. As proposed.
- **V18** [major] `bleeding`, `spoken_summary`: **applied**. As proposed.
- **V19** [major] `hypothermia`, `spoken_summary`: **applied**. Merged with H10, with "face free" added.
- **V20** [major] `head_injury`, `spoken_summary`: **applied**. In H3's wording: spaced digits, 40 words, and the neck and "even briefly" added.
- **V21** [major] `fracture`, `spoken_summary`: **applied**. As proposed.
- **V22** [major] `altitude_sickness`, `spoken_summary`: **applied**. In A1's wording: "...go no higher. If confused, unsteady or breathless at rest, call Rega 1 4 1 4 or 1 1 2 to get them down, flown if possible."
- **V23** [major] `heat_illness`, `spoken_summary`: **applied**. As proposed.
- **V24** [major] `dehydration`, `spoken_summary`: **applied**. Merged with H53.
- **V25** [major] `burns`, `spoken_summary`: **applied**. Merged with H18, with "never snow or ice" added.
- **V26** [major] `exhaustion`, `spoken_summary`: **applied**. As proposed.
- **V27** [minor] `other`, `related`: **applied**. As proposed.
- **V28** [minor] `snow_blindness`, `spoken_summary`: **applied**. With H41: "light-sensitive" replaces "hate light", plus dark glasses outside and a call trigger.
- **V29** [minor] `blisters`, `spoken_summary`: **applied**. As proposed; step 2 keeps "hydrocolloid".
- **V30** [minor] `head_injury`, `do_not[2]`: **applied**. "Do not let them lead or continue the climb or ski tour; go down the easiest way and have a doctor check them."
- **V31** [minor] `blisters`, `call_for_help_if`: **applied**. Same change as A32, with the allergy line split for H51.
- **V32** [minor] `sprain`, `steps[5]`: **applied**. With "follow the packet" added (A24).
- **V33** [minor] `altitude_sickness`, `steps[1]`: **applied**. In A24's wording.
- **V34** [minor] `frostbite`, `steps[6]`: **applied**. In A24's wording.
- **V35** [minor] `suspension_trauma`, `steps[3]`: **applied**. As proposed.
- **V36** [minor] `fracture`, `steps[3]`: **applied**. In H35's wording ("If they must walk out or be moved"), which also covers walking out.
- **V37** [minor] `cpr`, `steps[6]`: **applied**. Merged with A13: "If a defibrillator (AED) arrives, follow its prompts; ..."
- **V38** [minor] `pack`, `README.md (and data/content/check_packs.py)`: **applied**. README states SCHEMA rule 6 in the spoken_summary row and lists "no unspaced phone number in spoken_summary" under Checking the pack. The check_packs.py part was done by the checker's owner (file updated 2026-11-28 00:15): it now reports 1414, 112, 144, 117 or 118 written as digits in a spoken_summary as an error, and this pack passes.

## Round 2 (2026-11-28)

One agent added five cards, keyword routing and links. Two reviewers, each working alone, then checked this round (AH = accuracy and harm, 26 issues; VS = voice and schema, 32 issues), and one fixer applied their findings: see "Fixes after review" at the end of this section. Pack: 29 entries, 14 emergency cards (13 as the writer left it; `carbon_monoxide` became one in the fixes).

### Open items (after the fix round)

1. **injury_keyword_priority** (AH1, VS8): a medic should confirm the order. The fixer took AH1's list rather than VS8's (cpr, avalanche_victim, unresponsive_breathing, choking, bleeding, allergic_reaction, then the other emergency cards, then the rest), because AH1's puts adrenaline, the airway and bleeding before the recovery position, and the harness card before hypothermia. Effects to check: a scald "while cooking in a tent" opens `carbon_monoxide` before `burns` (the longest-phrase rule already did this with "cooking in the tent"); "buried in avalanche, not breathing" opens `cpr` with `avalanche_victim` as the first quick link, unless the router sets `breathing` (card-choice rule 1).
2. **stroke** (AH10, VS7; R7): a medic should confirm the diabetes rule: glucose only if their meter reads below 4 mmol/L (70 mg/dL) and they are awake and can swallow; with no meter, ask Rega first. VS7 asked for sugar only on Rega's say-so. The fixer kept AH10's meter rule because RCUK 2025 (re-opened) says to "treat if low" and to give glucose "if the person is awake and able to swallow", and with no signal VS7's rule would leave a measured low untreated for hours.
3. **choking** (AH15): needs a source check for chest pain as a call sign after abdominal thrusts; it was left out. Belly pain, a cough that goes on, trouble swallowing and the feeling that something is still stuck are in, from Patient.info (abdominal thrusts "can cause serious injuries", such as gastric and splenic rupture; a persistent cough, difficulty swallowing or the sensation of an object still stuck means referral to hospital).
4. **choking** (AH16): needs a source check. "Pull off any rucksack" before back blows is the fixer's reading of St John Ambulance's "between their shoulder blades"; no opened page mentions a rucksack.
5. **seizure** (AH23): needs a source check. No page says "do not let them climb, lead or ski on today" in words. The line rests on the Epilepsy Society (after a tonic-clonic seizure they "may not feel back to normal for several hours or sometimes days") and the BMC page "Epilepsy and Mountaineering" ("tiredness or other physiological stress can trigger a fit"). A medic should confirm it.
6. **carbon_monoxide** (AH8; R2): a guide should confirm "on a glacier or ledge, stay in the probed area or clipped in". It comes from the `other` card's protect-yourself rule, the SAC J+S sheet ("Gefahr für Helfende? Selbstschutz", "Unfallstelle absichern") and the hazards pack's crevasse card, not from a carbon monoxide source. The spoken summary still says "Get everyone into fresh air now" without this caution (AH7's wording, 31 words); a reviewer should decide whether it needs it.
7. **breathing_difficulty** (AH20): needs a source check for a swollen face or lips as a reason to use adrenaline. RCUK 2025 (re-opened) names breathing trouble after a known allergen or a sting, not lips or face, so the answer uses that and the card's swollen throat or tongue.
8. **breathing_difficulty** (AH6; R6): steps[0] and the spoken summary still start "Sit them up"; only the fall call line says to follow the spine card first. The chest-injury call still has no opened source.
9. **iOS lane** (VS2, AH2, AH1, AH26 with VS28): README card choice now follows the contract on `main` (`casualties`, `group_size`, the `injury` enum, keywords on the transcript), with the choking exception in rule 1, the `injury` mapping as rule 4, the priority list and negation skipping. Nothing in the app does this yet.
10. Still open from the writer's list below: R1 (expert review), R2, R4, R5 (for a medic; the slope step now says to secure yourself first), R8. R3 is closed; R6, R7 and R9 are updated; R10 is a note.

### What was added

- Five cards before `other`, each with `source_checked: 2026-11-28` and `reviewed_by_expert: false`: `choking` (emergency `false`, faq for a baby under 1 and a child over 1), `carbon_monoxide` (`false`, faq on prevention and flame colour), `stroke` (`true`, faq on aspirin), `seizure` (`false`, faq on a known epilepsy seizure) and `breathing_difficulty` (`false`, faq on trouble breathing without asthma).
- Eight reviewed entries: only `related` changed, with ids added at the end where the card already names the condition or a new card points back. `altitude_sickness` + breathing_difficulty, stroke, carbon_monoxide; `allergic_reaction` + breathing_difficulty; `unresponsive_breathing` + seizure; `cpr` + choking; `head_injury`, `low_blood_sugar` and `heat_illness` + seizure (their call lines already name a seizure); `other` + choking, carbon_monoxide (its uncertainty already covers both). A script compared every other field with a copy taken before the edit: none changed.
- `suggested_cards_for_incident_type.illness`: the five ids added after other, altitude_sickness, chest_pain, hypothermia.
- New top-level `injury_keywords`: 534 lower-case phrases for the 28 ids other than `other`, each list longest first, no phrase under two cards. The matching rules are in README.md, "Injury keywords".
- README.md: counts, files table, faq row, card-choice rule 3, illness row, keyword section, five entry rows, decisions and gaps. `first_aid.md` re-rendered with `build_md.py`.

### Why each emergency flag is what it is

`true` only where the opened pages say to call an ambulance every time.

- `stroke`, **true**: the Stroke Association says "Always call 999 straight away", and to call even when brief signs go away ("It is still vital to call 999"), as a stroke may follow. The British Red Cross ("Time: to call 999"), St John Ambulance ("time to call 999 or 112") and RCUK (FAST, then call) agree.
- `choking`, **false**: the call depends on the course. St John Ambulance and the NHS say call when back blows and thrusts have not cleared it; RCUK says start CPR and make sure 999 has been called if they become unresponsive. After abdominal thrusts RCUK asks for a check by a healthcare practitioner, not an ambulance.
- `carbon_monoxide`, **false**: NHS says "Call 999 or go to A&E" only with signs such as trouble breathing, sudden confusion or loss of consciousness, and NHS 111 otherwise. nidirect sends only severe signs straight to the emergency department, and BMC says "Seek medical help if symptoms persist". Two reviewed cards are stricter (R3). **Changed to true in the fix round** (AH7): the card now calls Rega for anyone who had symptoms.
- `seizure`, **false**: the Epilepsy Society says "Usually, when a person has a seizure, there is no need to call 999 for an ambulance", then lists when to always call. The card's call lines give that list.
- `breathing_difficulty`, **false**: Asthma + Lung UK says call when there is no reliever, when they get worse at any point, when 10 puffs (6 of a MART or AIR inhaler) have not helped, or "if you are worried at any point". It does not say to call for every attack.

### Where each card's points come from

- **choking**: cough, up to 5 back blows and up to 5 abdominal thrusts, repeated, then CPR if they stop responding: RCUK 2025 first aid, St John Ambulance (posture, mouth check after each blow, fist position, "call 999 or 112 for emergency help straight away", repeat 5 and 5) and the ERC 2025 lay booklet. Doctor after thrusts: RCUK ("should be evaluated by a healthcare practitioner since complications and injuries may occur"). The baby and child faq, "do not poke blindly", the phone on speaker and "get medical help even if it came out": the NHS child choking page (the finger warning is given there for children; the adult pages opened give none). Dropped: any method for a pregnant or very large adult, which no opened page gives; the uncertainty says so and points to Rega. The RCUK adult BLS page was opened for choking and has no section on it; its adult choking algorithm PDF was not opened.
- **carbon_monoxide**: no colour or smell: NHS ("colourless and does not smell"), UKHSA ("colourless, tasteless, odourless"). Several people ill: nidirect ("other people ... fall ill with similar symptoms") and the BMC heat-exchanger report of two people in one tent. Fresh air, stove off, shelter open: NHS, nidirect, BMC camping stove page. Call lines: the NHS 999 list and nidirect's severe signs; "very drowsy" paraphrases nidirect's "impaired mental state" and "unsteady" its "ataxia". NHS also lists "feeling weak", which is not a call line on its own because weakness is common on a climb; "no better in fresh air" covers it. Medical advice for anyone with symptoms: NHS, nidirect, UKHSA. Prevention and flame faq: the three BMC pages and NHS ("do not use a barbecue or camping stove indoors or inside a tent"). Looks like altitude sickness: no opened page says this in words (UKHSA and nidirect say flu and food poisoning); it rests on the NHS symptom list matching the AMS signs in UIAA MedCom No. 2, added as a source with its pack date, which is the claim the reviewed `altitude_sickness` card already makes. Inferred, not in any opened page (R2): snow holes, checking a vent is not blocked by snow in a storm (from BMC winter camping, "Venting can prove tricky in a blizzard"), and going back in once the stove is off and the shelter aired (NHS and UKHSA say not to go back in until you have advice). Keeping them warm and insulated outside comes from the hypothermia card, not a carbon monoxide source.
- **stroke**: FAST and call now: RCUK, British Red Cross, St John Ambulance, Stroke Association. Call even if it passes, and the other sudden signs (one-sided numbness or weakness, blurred or lost sight, confusion, sudden severe headache): Stroke Association. Comfortable, supported, reassured: St John Ambulance; sit or lie down: British Red Cross. "Still" was dropped: no page says it. Nothing by mouth: St John Ambulance ("it may be hard for them to swallow"); the aspirin faq follows from it, and RCUK names aspirin only for heart-type chest pain. Stops responding: St John Ambulance ("treat them as an unresponsive casualty"), ERC and RCUK (recovery position, CPR). Note the time: not supported (R4). No stroke page opened says to note when signs began; their "T" means time to call. Step 4 asks the caller to tell Rega when the signs began, from Rega's alarm checklist ("What happened, how and when"). Uncertainty: HACE from UIAA MedCom No. 2. That low blood sugar or a head injury can give the same signs rests on the linked cards and their sources (NHS hypoglycaemia, British Red Cross head injury), which this card does not repeat.
- **seizure**: move dangers, not the person; cushion the head; nothing in the mouth; do not hold them down; time it; side position afterwards; stay until recovered; no food or drink: Epilepsy Society. The slope or ledge exception is the card's reading of the Epilepsy Society's "dangerous place" for mountain ground (R5). Call lines: the Epilepsy Society's "always call" list, its 5-minute "status" rule and inhaled or swallowed water. "They do not wake up afterwards" is not on that page; it comes from the unresponsive rule (ERC, RCUK, reviewed `unresponsive_breathing`). Dropped: pregnancy and diabetes as call triggers, which the page does not list. Causes with links: head injury (RCUK lists seizures under concussion; `head_injury` already calls for a seizure), low blood sugar (NHS; `low_blood_sugar` calls for a seizure), heatstroke (RCUK; `heat_illness` calls for a seizure) and carbon monoxide (nidirect lists seizures as a severe sign). HACE is not given as a cause, since no opened page says so; the uncertainty says only that confusion or poor balance at altitude can mean HACE (UIAA) and links the altitude card. Cardiac arrest can cause seizure-like jerks: ERC ("Do not confuse cardiac arrest with seizure!").
- **breathing_difficulty**: sit up and keep calm, and the puff rule word for word: Asthma + Lung UK ("one puff of your blue reliever inhaler every 30-60 seconds up to 10 puffs"; MART or AIR "every 1 to 3 minutes up to six puffs"; repeat after 10 minutes if help has not come). Spacer: RCUK. Call lines: Asthma + Lung UK. "Finding it hard to walk or talk" was taken out of call line 2 in this round, because the page lists it as a sign of an attack, not as a reason to call on its own; blue lips and drowsiness are not on the page and were not used. HAPE pointer: UIAA, worded like `altitude_sickness`. Allergy pointer: NHS anaphylaxis. Chest injury call: kept as asked, but no opened page says it in words; RCUK covers only open chest wounds (R6). No source in words for: no walking on or carrying a load, keeping warm, leaning on a rucksack.

### Open items (round 2)

- **R1** Expert review: all five new cards have `reviewed_by_expert: false`.
- **R2** `carbon_monoxide`: a medic or guide should confirm the inferred lines (snow holes, vents blocked by drifting snow, going back into an aired shelter).
- **R3** (closed in the fix round, AH7 and VS6: the card now says "Anyone who had symptoms, even if they now feel well: call Rega 1414 or 112 for medical advice", like the two reviewed cards) `carbon_monoxide` and the reviewed `altitude_sickness` and `other`: both reviewed uncertainties say to call Rega whenever a stove burned in a closed shelter and anyone has symptoms; the new card calls for severe signs or no improvement and asks for medical advice otherwise. On a mountain medical advice usually means a call, so a reviewer should pick one rule. The reviewed text was not changed. Switzerland's poison information line (Tox Info Suisse, 145, from memory) was not added: no page for it was opened and it is not in the team's number list.
- **R4** `stroke`: find a source for noting when the signs began (for example an NHS stroke page), or keep Rega's "when".
- **R5** `seizure`: a medic should confirm stopping a slide on a slope without holding the limbs, and "call if in doubt" in the spoken summary (shorthand for the Epilepsy Society list, which includes "you do not know how long their seizures last").
- **R6** `breathing_difficulty`: find a source for the chest injury call, and decide whether to warn against sitting them up after a fall that may have hurt the neck or back (`spine_injury`). Fix round (AH6): the fall call line now says to follow the spine injury card before sitting them up or moving them; the chest injury source is still missing (open item 8).
- **R7** `stroke` and `low_blood_sugar`: a known diabetic with slurred speech fits both. One says nothing by mouth, the other gives sugar if they can swallow. A medic should decide which wins. Fix round (AH10, VS7): the stroke card now has one rule, in a diabetes question (open item 2).
- **R8** `choking`: "no abdominal thrusts under 1" is inferred: the NHS page gives chest thrusts for babies but does not say "do not". Check the RCUK paediatric choking algorithm.
- **R9** iOS lane: match keywords on whole words after normalising, longest phrase first across all cards (README). Updated in the fix round (AH1, VS8, AH26, VS28): each found phrase blanks out its words, a phrase right after no, not, never, without, isn't or wasn't is skipped (except `cpr` and `unresponsive_breathing` phrases), and when several cards match, the first in `injury_keyword_priority` goes first and the others become the first quick links. Now "not choking" matches nothing; "fell into crevasse, broken arm" still picks `suspension_trauma`, with `fracture` as a quick link; "breathless" picks `breathing_difficulty` but "breathless at rest" picks `altitude_sickness`.
- **R10** The task allowed about 15 page fetches; this round made 17 (listed below).

### Checks

`python3 -m json.tool first_aid.json`: valid. `check_packs.py`: "first aid: 29 entries", and OK for every pack. A local script checked:
- spoken summaries: at most 2 sentences and 40 words, spaced digits, no symbols or capital abbreviations
- steps: 3 to 7, each under 20 words
- banned words, and faq answers of at most 3 sentences
- every source opened in this run, or already in the pack with its own date
- reviewed entries changed only by appended `related`
- the keyword rules

It found no problems.

### Sources opened in this run (WebFetch, 2026-11-28)

Cited, `accessed: 2026-11-28`:

1. Resuscitation Council UK, 2025 Resuscitation Guidelines: First aid. https://www.resus.org.uk/library/2025-resuscitation-guidelines/first-aid-guidelines (choking, carbon_monoxide, stroke, seizure, breathing_difficulty)
2. St John Ambulance, Choking. https://www.sja.org.uk/first-aid-advice/choking/ (choking)
3. NHS, How to stop a child from choking. https://www.nhs.uk/baby/first-aid-and-safety/first-aid/how-to-stop-a-child-from-choking/ (choking)
4. European Resuscitation Council, Guidelines 2025: Guidelines for Everyone (PDF). https://www.erc.edu/media/p5ymaeej/gl2025_layperson_book_ipdf-v11-e.pdf (choking, stroke, seizure; the first 100,000 of 107,755 characters were read, and the choking figure could not be read)
5. NHS, Carbon monoxide poisoning. https://www.nhs.uk/conditions/carbon-monoxide-poisoning/ (carbon_monoxide, breathing_difficulty)
6. UK Health Security Agency, Carbon monoxide: general information. https://gov.uk/government/publications/carbon-monoxide-properties-incident-management-and-toxicology/carbon-monoxide-general-information (carbon_monoxide)
7. nidirect, Carbon monoxide poisoning. https://nidirect.gov.uk/conditions/carbon-monoxide-poisoning (carbon_monoxide, seizure)
8. BMC, Camping stove safety: How to avoid carbon monoxide and fire risks. https://www.thebmc.co.uk/camping-stove-safety-how-to-avoid-carbon-monoxide-and-fire-risks (carbon_monoxide)
9. BMC, Stove danger: Heat exchanger pots warning. https://services.thebmc.co.uk/stove-danger-heat-exchanger-pots-warning (carbon_monoxide)
10. BMC, Winter camping. https://services.thebmc.co.uk/winter-camping (carbon_monoxide)
11. British Red Cross, Stroke. https://www.redcross.org.uk/first-aid/learn-first-aid/stroke (stroke)
12. St John Ambulance, Stroke. https://www.sja.org.uk/first-aid-advice/stroke/ (stroke)
13. Stroke Association, Stroke symptoms. https://www.stroke.org.uk/stroke/symptoms (stroke)
14. Epilepsy Society, What to do if someone has a seizure. https://epilepsysociety.org.uk/first-aid (seizure)
15. Asthma + Lung UK, Asthma attacks. https://asthmaandlung.org.uk/conditions/asthma/asthma-attacks (breathing_difficulty)

Opened, not cited:

16. Resuscitation Council UK, Adult basic life support guidelines 2025. https://www.resus.org.uk/professional-library/2025-resuscitation-guidelines/adult-basic-life-support-guidelines (no choking section; still cited on `other` with its 2026-11-27 date)
17. NHS 111 Wales, Carbon monoxide poisoning. https://111.wales.nhs.uk/carbonmonoxidepoisoning/ (adds nothing beyond the NHS and nidirect pages)

Already in the pack, reused with their pack dates (2026-11-27), not re-opened: Rega "How to raise the alarm correctly" (stroke); UIAA MedCom Consensus Statement No. 2 (carbon_monoxide, stroke, seizure, breathing_difficulty); NHS "Low blood sugar (hypoglycaemia)" (seizure); NHS "Anaphylaxis" (breathing_difficulty). Web searches were used only to find pages; none is cited.

### Fixes after review (2026-11-28)

Two reviewers' reports, applied by one fixer. Where they disagreed, the fixer took the more cautious wording, or kept one reviewer's version where the other gave a convincing reason (named in the line). No claim went in unless a cited page, or a page opened in this fix round, supports it; where none does, the claim was left out or listed under "Open items (after the fix round)" at the top of this section. Every summary stays at 2 sentences and 40 words or fewer, with spaced spoken digits; every step stays under 20 words; every `faq` answer has at most 3 sentences (the longest now 26 words, the choking baby answer).

Result: 58 issues (AH 26, VS 32): 58 applied, 4 of them in part (AH15, AH20, VS7, VS8), 0 skipped.

#### Accuracy and harm (AH1 to AH26)

- **AH1** [critical] `injury_keywords`, README keyword rule 3: **applied**. New top-level `injury_keyword_priority` in AH1's order, right after `injury_keywords`. README rule 3 rewritten: each found phrase blanks out its words; with several cards found, the first in the priority list goes first and the others become the first quick links, before the suggested cards. A script ran every example from both reviews; each opens the expected card. Bare "hanging" removed (AH24). Medic check: open item 1.
- **AH2** [major] `choking`, README card-choice rule 1: **applied**, with VS2's field names: `choking` when `conscious` is not false and a `choking` phrase is found in what the user said.
- **AH3** [major] `suggested_cards_for_incident_type`, `illness`: **applied** as proposed; README row updated.
- **AH4** [major] `breathing_difficulty`, `call_for_help_if`: **applied**. New first line: "They cannot get words out, their lips or skin turn very pale, blue or grey, or they become confused: call Rega 1414 or 112 now." New third line: "Chest pain, or pain spreading to the arms, back, neck or jaw: call Rega 1414 or 112 now and use the chest pain card." NHS "Shortness of breath" (reviewed 30 Jan 2024) opened and added: its 999 list has "not able to get words out", "lips or skin are turning very pale, blue or grey", "suddenly confused" and "pain that spreads to your arms, back, neck and jaw". The README gap on blue or grey lips is removed.
- **AH5** [major] `breathing_difficulty`, `call_for_help_if` (choking pointer): **applied**. New second line: "It started suddenly while eating, or something may be stuck in the throat: use the choking card now." RCUK 2025, re-opened: "Suspect choking if a person is suddenly unable to speak or cough, particularly if eating." The uncertainty sentence stays.
- **AH6** [major] `breathing_difficulty`, `call_for_help_if[7]` (was [4]) and `related`: **applied** as proposed; `spine_injury` added to related, and St John Ambulance "spinal injury" added as a source with its pack date (2026-11-27). Open item 8.
- **AH7** [major] `carbon_monoxide`, `call_for_help_if[1]` and `[2]`, `spoken_summary`, `emergency`: **applied**. The two lines are now one, in VS6's wording: "Anyone who had symptoms, even if they now feel well: call Rega 1414 or 112 for medical advice." Summary as proposed (31 words). `emergency` is now true; VS6 said it could stay false, and true is the more cautious choice. This is stricter than the NHS, which sends milder cases to NHS 111 ("Call NHS 111 if you think you might have symptoms"), because on a mountain the medical advice the NHS ("get medical advice as soon as possible"), UKHSA and nidirect ask for comes only through a call. It now matches `altitude_sickness` and `other` and closes R3. NHS page re-opened (reviewed 16 Dec 2025).
- **AH8** [major] `carbon_monoxide`, `steps[0]`: **applied** as proposed (19 words). The SAC J+S sheet, re-opened ("Gefahr für Helfende? Selbstschutz", "Unfallstelle absichern"), added as a source. Open item 6.
- **AH9** [major] `carbon_monoxide`, `faq[1].a`: **applied**, merged with VS3, whose order puts the warning first: "Only in part: any stove that burns fuel makes carbon monoxide, so keep a door or vent open whatever the flame looks like. A mostly orange flame means a fault or too little air, and makes more. Petrol and multi-fuel stoves burn orange while they preheat." The "healthy flame" sentence is gone. BMC camping stove page re-opened: "Any stove that burns fuel produces carbon monoxide."
- **AH10** [major] `stroke`, `do_not[0]` and `faq`; `low_blood_sugar`, `related`: **applied**. do_not[0] ends "if they have diabetes, see the diabetes question on this card" ("on this card", not "below": the screen shows faq above do_not, VS31). New faq "They have diabetes. Can I give sugar?", with "below 4 mmol/L (70 mg/dL)": the low blood sugar card gives both units, and Italian meters often show mg/dL. Sources: RCUK 2025 (re-opened) and NHS "Low blood sugar" (pack date 2026-11-27, also added to the entry's sources). `stroke` appended to `low_blood_sugar.related`, the only change to a reviewed card. Medic check: open item 2.
- **AH11** [major] `seizure`, `steps[0]` and `do_not[0]`: **applied** as proposed. The SAC J+S sheet added as a source for securing yourself. R5 stays open.
- **AH12** [major] `choking`, `faq[0].a`: **applied**, split into two questions so that each answer keeps to 3 short sentences. faq[0] gives the baby technique: up to 5 sharp back blows between the shoulder blades with the heel of the hand, then up to 5 sharp chest thrusts with 2 fingers mid-chest, just below the nipple line. The new faq[1], "The baby is still choking, or stops responding. What now?", says to call Rega 1414 or 112 on speaker and keep repeating, to follow Rega's instructions for baby CPR (the CPR card is for adults), and to call for advice even if it comes out. NHS child choking page re-opened (reviewed 28 Oct 2024).
- **AH13** [minor] `choking`, `spoken_summary`: **applied** in VS1's wording (see VS1), which fits in 39 words.
- **AH14** [minor] `choking`, `uncertainty`: **applied** as proposed.
- **AH15** [minor] `choking`, `call_for_help_if[2]` and `[3]`: **applied in part**. [2]: "You gave abdominal thrusts, even if they worked: go down and have a doctor check them; call Rega 1414 or 112 if they have belly pain, keep coughing, find it hard to swallow or still feel something stuck." [3] as proposed. Patient.info (Dr Colin Tidy, updated 26 Jan 2022) opened and added for the signs. Chest pain is left out: no opened page names it (open item 3).
- **AH16** [minor] `choking`, `steps[1]`: **applied**: "Cannot cough or breathe: pull off any rucksack, lean them forward and support the chest with one hand." (18 words; "any" covers someone without a pack). Inference: open item 4.
- **AH17** [minor] `carbon_monoxide`, `do_not[1]`: **applied** as proposed.
- **AH18** [minor] `carbon_monoxide`, `do_not[2]`: **applied** as proposed (NHS: "do not use a barbecue or camping stove indoors or inside a tent"). faq[0] now uses the same narrower wording (see VS14).
- **AH19** [minor] `breathing_difficulty`, `steps[2]` and `steps[3]`: **applied**, merged with VS19. The spacer step moves up to steps[1]: "Use their spacer if they have one, and follow their asthma plan if it says otherwise." steps[3]: "Their plan says MART or AIR: help them take one puff every 1 to 3 minutes, up to 6." NHS "Asthma attack" (reviewed 7 Apr 2025) opened and added: "use a spacer with the inhaler if you have one" and "If your personal asthma action plan has a different maximum dose for treating an asthma attack, follow the instructions in your plan."
- **AH20** [minor] `breathing_difficulty`, `faq[0].a`: **applied in part**, merged with VS22 (shorter sentences): "Sit them up, keep them calm and call Rega 1414 or 112; at altitude, use the altitude card. After a sting or known allergy, or with a swollen throat or tongue, use their adrenaline pen (allergic reaction card). Near a stove in a closed shelter, get everyone into fresh air at once." AH20's "swollen face, lips" was not used (open item 7).
- **AH21** [minor] `breathing_difficulty`, `call_for_help_if[5]` (was [2]): **applied** as proposed.
- **AH22** [minor] `seizure`, `spoken_summary`: **applied**, with "may be a first fit" instead of "is a first fit", so that a stranger's seizure also gets a call (the Epilepsy Society also says to call when "you do not know how long their seizures last"). 40 words. The side position stays in steps[4].
- **AH23** [minor] `seizure`, `do_not`: **applied** as proposed, as do_not[3]. Supporting pages found: the Epilepsy Society (re-opened) and the BMC "Epilepsy and Mountaineering" page (opened, added). Neither says it in words: open item 5.
- **AH24** [minor] `injury_keywords`, `suspension_trauma`: **applied**: bare "hanging" removed (same as VS27). The longer phrases stay.
- **AH25** [minor] `injury_keywords`, `allergic_reaction`: **applied**: "lips are swelling", "swollen lips", "lips swelling", "face is swelling", "swollen face" added.
- **AH26** [minor] README keyword rule 2 (negation): **applied**, merged with VS28, which is more cautious: its longer word list, and the exception for `cpr` and `unresponsive_breathing` phrases, so "no, not breathing" still opens `cpr`. Also added: a skipped phrase still blanks out its words, so "not having a stroke" leaves no "stroke" to match.

#### Voice and schema (VS1 to VS32)

- **VS1** [major] `choking`, `spoken_summary`: **applied** as proposed (39 words, 2 sentences): "Encourage coughing. If they cannot cough, give up to 5 back blows, then up to 5 abdominal thrusts; still stuck, call Rega 1 4 1 4 or 1 1 2 and repeat; if they stop responding, start chest compressions." St John Ambulance re-opened (clinically reviewed 28 Apr 2025): "If the blockage has not cleared, call 999 or 112 for emergency help straight away."
- **VS2** [major] README, tool mapping and keyword intro: **applied** as proposed: the signature from the contract on `main`, rule 3 on what the user said, a new rule 4 for the `injury` enum, the suggested cards as rule 5, and "in what the user said" in the keyword intro. Checked against `context/CONTRACT.md` and `shared/tools.json` on `origin/main`.
- **VS3** [major] `carbon_monoxide`, `faq[1].a`: **applied**, merged with AH9 (see AH9).
- **VS4** [major] `injury_keywords`, `choking`: **applied**: 5 phrases added, including the router's "something stuck in the throat".
- **VS5** [major] `injury_keywords`, `carbon_monoxide`: **applied**: 10 phrases added ("cooking in a tent", "heating in a closed room" and others).
- **VS6** [major] `carbon_monoxide`, `call_for_help_if[2]`: **applied** in VS6's wording, merged with AH7. R3 closed. `emergency` set to true, as AH7 asks.
- **VS7** [major] `stroke`, `uncertainty`: **applied in part**: "...Call in every case and tell Rega what happened before the signs began. If they have diabetes, check their sugar if they carry a meter, and tell Rega: see the diabetes question on this card." "Give sugar only if Rega says so" was replaced by AH10's meter rule (reason in open item 2).
- **VS8** [major] README keyword rule 3: **applied in part**: its wording (a longer phrase hides the shorter phrases inside it; the other found cards and the suggested cards stay as quick links) is in, but the order is AH1's list (open item 1). R9 updated.
- **VS9** [major] `injury_keywords`, `avalanche_victim`: **applied**: "dug out" removed, "was dug out" added.
- **VS10** [major] `injury_keywords`, `exhaustion` and `head_injury`: **applied**: "hit the wall" removed; "bonked their head", "bonked her head", "bonked his head", "bonked my head" added to head_injury.
- **VS11** [minor] `choking`, `steps[2]`, `steps[4]`, `faq[0].a`: **applied** as proposed (St John Ambulance: "With the heel of your other hand", "Check their mouth again after each thrust"). steps[2] says "check the mouth" rather than "after each", to stay under 20 words.
- **VS12** [minor] `choking`, child faq: **applied**, now faq[2]: "What is different for a child over 1?", ending "Still stuck: call Rega 1414 or 112 and keep repeating; even if it comes out, call Rega for advice." ("call Rega for advice" matches AH15's call line; NHS: "Call 999 if the blockage doesn't come out", "Even if the object has come out, get medical help").
- **VS13** [minor] `choking`, `do_not[1]`: **applied**, as "(see the baby questions on this card)", plural because AH12 split the baby answer.
- **VS14** [minor] `carbon_monoxide`, `faq[0].a`: **applied**, keeping "If you must" and AH18's narrower "closed tent or snow hole": "Cook outside if you can, and never run a petrol, multi-fuel or solid-fuel stove in an enclosed space. If you must cook inside a tent or snow hole, keep a door or vent open and check snow has not blocked it. Never heat a closed tent or snow hole with a stove, or sleep with one running." BMC: liquid or solid fuel stoves in an enclosed space are "particularly hazardous", and "never sleep with a stove running"; NHS: no camping stove inside a tent. Longest sentence 23 words.
- **VS15** [minor] `carbon_monoxide`, `steps[5]`: **applied** as proposed.
- **VS16** [minor] `stroke`, `steps[6]`: **applied** as proposed.
- **VS17** [minor] `seizure`, `steps[1]`: **applied** as proposed.
- **VS18** [minor] `seizure`, `faq[0].a`: **applied**, keeping the 5-minute rule the old answer had: "Call Rega 1414 or 112 if it lasts 5 minutes, or 2 minutes longer than usual, or for anything on the call list." Epilepsy Society re-opened: "If this goes on for five minutes or more, it is called 'status epilepticus'", and "It is important to call for an ambulance."
- **VS19** [minor] `breathing_difficulty`, `steps[2]` (now steps[3]): **applied**, merged with AH19 ("help them take").
- **VS20** [minor] `breathing_difficulty`, `do_not[1]`: **applied** as proposed. NHS "Asthma attack" ("sit up straight", "Try to stay calm") now backs the sit-and-rest part.
- **VS21** [minor] `breathing_difficulty`, `improvise_with`: **applied**: now an empty list; the README inference bullet says so.
- **VS22** [minor] `breathing_difficulty`, `faq[0].a`: **applied**, merged with AH20 (see AH20).
- **VS23** [minor] `injury_keywords`, `breathing_difficulty`: **applied**: 9 phrases added.
- **VS24** [minor] `injury_keywords`, `stroke`: **applied**: 5 phrases added.
- **VS25** [minor] `injury_keywords`, `altitude_sickness`: **applied**: "a m s" and "ams" added.
- **VS26** [minor] `injury_keywords`, `seizure`: **applied**: "seizing" replaced by "started seizing", "was seizing" and "is seizing".
- **VS27** [minor] `injury_keywords`, `suspension_trauma`: **applied** (same change as AH24).
- **VS28** [minor] README, negation: **applied**, merged with AH26 (see AH26).
- **VS29** [minor] README, `get_first_aid` location: **applied** as proposed. Checked: not in `shared/tools.json` on `origin/main`; in `data/content/router-extension/tools_extension.json` with the 29 ids; proposed on `lane/content-tools` (commit 31c9662).
- **VS30** [minor] README, inferences in `improvise_with`: **applied**, plus a note that the breathing card's unsourced item was removed (VS21).
- **VS31** [minor] README, display order: **applied**: `faq` now comes after `steps`, as SCHEMA.md says.
- **VS32** [minor] REVIEW.md, round 1 header: **applied**. The current counts given there are 29 entries and 14 emergency cards, as `carbon_monoxide` changed after the reviewer wrote 13.

#### Checks (fix round)

`python3 -m json.tool first_aid.json`: valid. `check_packs.py`: "first aid: 29 entries" and OK for every pack. A local script checked:
- summaries: at most 2 sentences and 40 words, spaced spoken digits, no symbols or capital abbreviations in the five new cards
- steps: 3 to 7, each under 20 words
- banned words, and `faq` answers of at most 3 sentences
- every source opened in this fix round, or already in the pack with its own date
- key order unchanged in every entry
- the only change to a reviewed card is `stroke` appended to `low_blood_sugar.related`
- 574 phrases, lower-case and longest first, with no phrase under two cards
- `injury_keyword_priority` lists each of the 28 ids once
- 45 routing examples (every one in the two reviews, plus checks of the changed phrases) each open the expected card

`first_aid.md` was re-rendered with `build_md.py`.

#### Sources opened in the fix round (WebFetch, 2026-11-28)

14 fetches of 12 pages: the RCUK first aid page and the Epilepsy Society page were each asked a second question.

New to the pack, cited with `accessed: 2026-11-28`:

1. NHS, Shortness of breath (reviewed 30 Jan 2024). https://www.nhs.uk/symptoms/shortness-of-breath/ (breathing_difficulty)
2. NHS, Asthma attack (reviewed 7 Apr 2025). https://www.nhs.uk/conditions/asthma/asthma-attack (breathing_difficulty)
3. Patient.info, Choking and foreign body airway obstruction (FBAO) (Dr Colin Tidy, updated 26 Jan 2022). https://patient.info/doctor/choking-and-foreign-body-airway-obstruction-fbao (choking)
4. British Mountaineering Council, Epilepsy and Mountaineering. https://www.thebmc.co.uk/epilepsy-and-mountaineering (seizure)

Already cited, re-opened to check fixes:

5. Resuscitation Council UK, 2025 first aid guidelines (choking, hypoglycaemia, asthma, then anaphylaxis)
6. St John Ambulance, Choking
7. NHS, How to stop a child from choking
8. BMC, Camping stove safety
9. NHS, Carbon monoxide poisoning
10. Epilepsy Society, What to do if someone has a seizure (twice)
11. SAC J+S Notfallblatt (now also cited on carbon_monoxide and seizure, accessed 2026-11-28)

Opened, not cited:

12. Resuscitation Council UK, Guidance: Choking. https://resus.org.uk/choking (it only links to the algorithm PDF)

Reused with their pack dates (2026-11-27), not re-opened: NHS "Low blood sugar (hypoglycaemia)" (stroke) and St John Ambulance "spinal injury" (breathing_difficulty). Web searches were used only to find pages.

## Cross-pack consistency fixes (2026-11-28, after round 2)

Made after the round-2 fixes, from the emergency pack's round-2 open items (AH4 and the crevasse words):
- `avalanche_victim.call_for_help_if[0]`: the phone rule now matches the emergency card `avalanche_burial` and the
  hazards card `avalanche`: call from more than 10 metres from the searchers, and searchers switch phones fully off,
  not flight mode. Source added: KAT 2026 companion rescue sheet (SLF), opened 2026-11-28 for the emergency pack.
- `injury_keywords.suspension_trauma`: 13 phrases added for falls into a crevasse heard as "crevice" or "kravast"
  (speech-recognition spellings already listed in `emergency/README.md`), the bergschrund and a snow bridge. Still no
  phrase under two cards; longest first.
- New top-level `card_for_injury`: rule 4 of the card choice (README) as a map for `main`'s `injury` enum. Same values
  as the README; chest and other are left out on purpose (they go to the next rule).

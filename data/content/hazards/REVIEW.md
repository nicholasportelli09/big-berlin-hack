# Hazards pack: review fixes

Date: 2026-11-28 · Pack `hazards`, version 2026-11-28, 17 entries · `reviewed_by_expert` stays false

Three independent reviews were applied. The **accuracy** lens checked facts against the cited sources, the **harm** lens checked what a tired, cold, scared reader would do with each line taken literally, and the **voice** lens checked what the spoken text and the vision prompts make people and the small models do. 126 issues: 121 applied (5 of them only in part) and 5 skipped. Each line gives the entry id and field as the reviewer wrote them, so they refer to the old file (steps[3] counts from 0, "item 4" from 1); where steps were added or merged, the note says where the text is now. When reviewers disagreed, the more cautious wording was used. A claim that no cited page supports was softened or left out and is listed below.

## Open items

1. **iOS lane, rescue report from hazard cards (harm, pack-wide).** Once the emergency report screen is built (context/TASKS.md: todo), show a Start rescue report button under every `call_for_help_if` list, and consider reading `call_for_help_if[0]` aloud after the summary for crevasse, cornice, avalanche, wet_snow_glide, icefall_serac, lightning and glacier_stream. If a spoken trigger such as "emergency" is tested and reliable, the pack lines can name it then.
2. **iOS lane, vision guard.** Enforce rules 5 and 6 in code: append the closing line, and replace output containing safe, safely, safety, "no hazard" or "all clear" with "No clear signs visible", always with `photo_cannot_show` (README, analyze_camera).
3. **Re-run `eval_vision.py`.** Shared rules 1 and 2, rule 4 in whiteout_fog, lightning and cold, the avalanche opening and the new darkness_bivouac signs all changed. Check false alarms on the no_hazard photos. The script reads `data/content/hazards/hazards.json` in the repo, which still holds the old version: copy the fixed pack there first.
4. **Needs a source check:** glacier_stream steps[4] (old [5]), a knee-height wading limit (accuracy, harm). The BMC river crossing page gives no depth limit.
5. **Needs a source check:** darkness_bivouac steps[4], keep an air hole and the shovel inside a snow cave (harm).
6. **Needs a source check:** darkness_bivouac steps[6], never shine a headlamp at a helicopter whose crew uses night-vision goggles (harm).
7. **Needs a source check:** lightning do_not[1], distance from a cave roof (harm). DAV gives 1.5 m from the rock wall only.
8. **Needs a source check:** avalanche uncertainty, when SLF publishes bulletins outside winter (accuracy).
9. **Needs a source check:** cold do_not[2] (alcohol speeds heat loss and clouds judgement) and steps[2] (vent before you sweat), against the cited NWS cold pages, which were not re-opened tonight.
10. **Needs a source check:** sun_heat steps[1], glacier glasses or goggles and sunscreen. The cited WHO page has no eye or skin advice; `first_aid:snow_blindness` gives category 3 or 4 from its own sources.
11. **Guide check of protective qualifiers added without a direct source line:** stay clipped in where a fall is possible (lightning steps[1], do_not[2]); keep crampons on where steep or icy (lightning steps[4]; DAV says deposit axes and crampons); "roped if you can" (whiteout_fog steps[4]); anchor or braced sitting belay (snow_bridge steps[4], do_not[1]); low-power mode (darkness_bivouac steps[5]); "can fail" (slip_hard_snow_ice uncertainty).
12. **Consistency, not a reviewer issue:** cornice call_for_help_if[1] and wet_snow_glide call_for_help_if[0] still say "search at once" without the UIAA phone rule now in avalanche, and storm_wind steps[2] still says "in a sheltered spot", which on a snowy ridge could be read as the lee side. Align them in a later pass.
13. **Outside this folder:** add `see_also` to the hazards line of `content/SCHEMA.md` (voice); change the snow_bridge enum description to "snow spanning a crevasse or a stream" in `router-extension/tools_extension.json` and `shared/tools.json` (voice).
14. **Expert review.** Every entry stays `reviewed_by_expert: false`; a mountain guide still has to check the pack.

## What was re-checked against the sources tonight

Confidence is high where a cited page was re-opened tonight, medium for the protective qualifiers in open item 11, and low for the open items marked "needs a source check".

- BFU/SAC leaflet *Technik und Taktik Hochtouren*: brake knots for two-person rope teams, "Gruppen gehen in steilen Geröllflanken aufgeschlossen", crampons in an arrest ("Knie in den Schnee, Füsse in die Luft"). It has no "Stein!" call and nothing on ground insulation.
- SLF *Caution Avalanches!*: 30 degrees minimum and most slabs at 35 to 45 degrees, about 90 percent self-triggered, "Transceiver check", escape sideways, airbag, protect face and airways, alert first (or search first with no connection), regroup at "islands of safety", issue at 8 and 17 h. It gives no phone distance.
- UIAA *Electromagnetic interference in avalanche transceivers* (V1, 26 Oct 2023): over 20 cm from electronics in send mode; in search mode, phones fully off (not airplane mode) or more than 10 m away. Added as a source.
- DAV *Unwetter im Gebirge*: deposit ice axes and crampons at a distance, 1.5 m from the rock wall in caves (no roof figure), a dry rucksack or rope as an insulating base, leave via ferratas as fast as possible, increase spacing. It has no lee-side advice and no alcohol advice.
- BMC *Hill skills: river crossings*: no depth limit, a rope only as a last resort ("a very effective way of drowning someone"), feet up and downstream if swept away, rescuers stay out of the water and offer a pole, a well-packed rucksack floats.
- BMC *What to do in a hill walking emergency*: the team texts a SARLOC or PhoneFind link after the call. BMC *whiteout*: send someone to the limit of visibility on a bearing; edges could be corniced; no snow-hole ventilation.
- SAC *EnviroTools: Phänomene auf Gletschern*: transverse crevasses where the bed steepens, marginal crevasses at the side edges, crossing crevasses over bumps, definitions of bergschrund and randkluft; nothing on hollows.
- UIAA *Alpine Summer Skills* extract: cornice advice (judge from off to the side, breaks several metres behind the crest); no warning call. The Mountaineers *How To: Navigate Loose Rock*: yell "ROCK!", pull in to the wall on steep ground, keep close together on scree, never directly above or below, one at a time in narrow gullies. Added as a source.
- WHO *UV radiation*: about 10 percent per 1000 m, fresh snow almost doubles exposure, thin cloud has little effect; no glasses or sunscreen advice. Rega helicopter checklist: nothing on lights at night.
- Not re-opened (shared fetch budget): the NOLS lightning paper (hosted by NWS) and the NWS cold page (both refused tonight), the SLF avalanche-problem pages, the SLF rockfall FAQ, the DAV glacier and snowfield articles, the BMC night page and The Mountaineers snow-bridge article. Facts from these pages are kept as the reviewers quoted them or left as before.
- Other packs, for consistency: first_aid head_injury (knocked out even briefly), hypothermia (stops shivering without getting warmer), lightning_injury (help those not breathing first), snow_blindness (category 3 or 4); emergency waiting_for_rescue (phone on for Rega's call-back) and valais_note (144).

## Accuracy lens (29 issues)

1. `storm_wind` · steps[3] · critical · **Applied**: Used the harm reviewer's stricter wording: "Shelter on the lee side only on rock; on snow, lee slopes hold cornices and drifts." `cornice` and `avalanche` added to see_also.
2. `storm_wind` · spoken_summary · critical · **Applied**: Merged with harm and voice: no lee-side advice, "keep away from cornices and fresh drifts", concrete trigger "Turn back once gusts upset your balance".
3. `rockfall` · steps[3] · critical · **Applied**: Now "On steep scree, keep close together; in narrow gullies, go one at a time; never stay directly below anyone." BFU/SAC ("aufgeschlossen") and The Mountaineers loose-rock page (now cited).
4. `slip_hard_snow_ice` · steps[5] and steps[6] · major · **Applied**: steps[5] "...head uphill, press the pick in and lift crampons off the snow." steps[6] "With no axe, roll onto your front, head uphill; dig in hands and knees, toes only without crampons." Crampon rule is in the BFU/SAC leaflet ("Mit Steigeisen Knie in den Schnee, Füsse in die Luft").
5. `crevasse` · steps (missing step) · major · **Applied**: Added as step 3: "With two on the rope, or three on hard snow, tie brake knots between you." Quote confirmed in the BFU/SAC leaflet.
6. `avalanche` · steps[0] · major · **Applied**: Harm wording: "Check the official SLF bulletin, its issue time and the weather; a stored copy may be old."
7. `avalanche` · spoken_summary · major · **Applied**: Merged with harm and voice; now names "the SLF bulletin and its issue time". The self-trigger and 30-degree sentence made way for the burial action; the 30-degree fact stays in photo_cannot_show.
8. `avalanche` · uncertainty · major · **Applied**: SLF bulletin, issue time and an out-of-date stored copy added. The summer schedule (reviewer's own knowledge, no cited page) softened to "No current bulletin does not mean no danger." (open item 8).
9. `wet_snow_glide` · spoken_summary · major · **Applied**: Merged with harm and voice: glide cracks "can release at any hour" (the cited SLF gliding-snow page, as the reviewer quotes it: "The release can occur at any time during the day"; not re-opened tonight).
10. `darkness_bivouac` · steps[3] · major · **Applied**: "Put on all layers, sit on your pack or rope, and get into a bivvy bag or group shelter." DAV names a dry rucksack or rope as an insulating base.
11. `darkness_bivouac` · steps[5] · major · **Applied**: Took the stricter harm wording: call Rega 1414 or 112, then stay reachable in low-power mode (BMC: the team texts a location link after the call).
12. `whiteout_fog` · steps[2] · major · **Applied**: Merged with harm: "Plan short legs to distinct map features, well away from ridge edges, cornices, drops and steep slopes." BMC: edges "could be corniced".
13. `lightning` · steps[4] · major · **Applied**: "Lay axes and poles a few metres away; keep crampons on where the ground is steep or icy." (DAV says to deposit axes and crampons; the crampon qualifier is a guide-check item, open item 11).
14. `loose_moraine` · steps[3] · major · **Applied**: "On steep scree, stay close together and never walk directly below another person." Kept "never"; BFU/SAC leaflet and The Mountaineers added as sources.
15. `crevasse` · steps[3] · major · **Applied**: Merged with harm and voice: "Prefer flat, even sections away from steepenings, bumps, bends and glacier edges; hidden crevasses can be anywhere." SAC EnviroTools: marginal crevasses at the side edges.
16. `rockfall` · steps[5] · major · **Applied**: "If stones fall, shout "Rock!", get close to the face or behind cover, shield your head, then move on." Source found: The Mountaineers loose-rock page (BFU/SAC and UIAA have no warning call).
17. `crevasse` · spoken_summary · minor · **Applied**: Kept "flows over a bump" from the old text: "Crevasses can hide under snow anywhere on a glacier, most often where it steepens, bends or flows over a bump, and along its edges."
18. `crevasse` · signs[3], camera_signs[3] and vision_prompt · minor · **Applied**: Bergschrund relabelled as proposed. The glacier-to-rock gap kept as its own sign and camera sign under its right name, randkluft (SAC EnviroTools defines both); prompt rebuilt.
19. `slip_hard_snow_ice` · steps[0] · minor · **Applied**: "...if you cannot kick a firm step, put on crampons or turn back."
20. `avalanche` · steps[5] · minor · **Applied**: Harm order (airbag first), "shield your face" (SLF: protect face and airways with arms).
21. `avalanche` · steps[6] · minor · **Applied**: Merged: brief call first, then search; phone rule from the UIAA (see harm, avalanche steps[6]).
22. `avalanche` · steps[1] · minor · **Applied**: Merged with harm: group check added ("check them together first"; SLF leaflet: "Transceiver check").
23. `avalanche` · photo_cannot_show[3] · minor · **Applied**: Harm wording, which drops "most between 35 and 45": "slab avalanches can start from about 30 degrees and run far below".
24. `lightning` · steps[5] · minor · **Applied**: Merged with harm: "If you cannot get lower in time, or gear buzzes, crouch, feet together, on your dry pack or rope."
25. `cold` · do_not[2] · minor · **Applied**: "it speeds heat loss and clouds judgement". The NWS page could not be re-opened (open item 9).
26. `cold` · steps[2] · minor · **Applied**: "Keep clothing dry: vent before you sweat, and add your shell before rain soaks you."
27. `sun_heat` · steps[1] · minor · **Applied**: Adapted: "Wear glacier glasses or goggles and sunscreen all day; UV rises with height and fresh snow nearly doubles it." No lens category: the WHO page has none (open item 10); the WHO UV facts moved here from the summary.
28. `glacier_stream` · steps[5] · minor · **Partly applied**: Now steps[4]: "If water is deep or fast, or pushes you off balance, retreat: wait, detour or turn back." Knee depth and rolling stones left out: the BMC page gives no depth limit (open item 4).
29. `glacier_stream` · steps (missing step) · minor · **Applied**: Old steps[0] and [1] merged; new step 6: "If you are swept away, keep your feet up and downstream and work towards the bank." "Drop the pack" left out: BMC says a well-packed rucksack floats.

## Harm lens (62 issues)

1. `crevasse` · steps[3] (4th step) · critical · **Applied**: No "hollows"; ends "hidden crevasses can be anywhere" (see accuracy, crevasse steps[3]).
2. `avalanche` · steps[6] (7th step) · critical · **Applied**: Adapted to the current UIAA rule: "If someone is buried, call Rega 1414 or 112 briefly; searchers switch phones fully off and search at once." UIAA (V1, 26 Oct 2023) asks for phones completely off or over 10 m away in search mode, stricter than the proposed 50 cm; that UIAA document is now cited.
3. `rockfall` · steps[3] (4th step) · critical · **Applied**: Includes "one at a time" in narrow gullies (The Mountaineers); see accuracy, rockfall steps[3].
4. `slip_hard_snow_ice` · steps[5] (6th step) · critical · **Applied**: See accuracy, slip_hard_snow_ice steps[5]; "head uphill" covers getting the feet downhill.
5. `whiteout_fog` · steps[2] (3rd step) · critical · **Applied**: Includes "steep slopes"; see accuracy, whiteout_fog steps[2].
6. `lightning` · steps[4] (5th step) · critical · **Applied**: "a few metres away" kept; see accuracy, lightning steps[4].
7. `storm_wind` · spoken_summary · critical · **Applied**: "Get off ridges, passes and summits by a lower route, and keep away from cornices and fresh drifts. Turn back once gusts upset your balance; wind gets much stronger with height."
8. `storm_wind` · steps[3] (4th step) · critical · **Applied**: Applied verbatim.
9. `darkness_bivouac` · steps[5] (6th step) · critical · **Applied**: "Call Rega 1414 or 112 while you have battery, then stay reachable in low-power mode; keep the phone warm."
10. `ALL (pack-wide)` · call_for_help_if (all 37 lines) and spoken_summary · major · **Skipped**: Not added to the 37 lines. The rescue report is the `create_emergency_report` tool in shared/tools.json, but its iOS screen is still "todo" in context/TASKS.md and nothing defines or tests a spoken "emergency" trigger, so the line would promise app behaviour that cannot be checked yet and would put an app step before the call. The button and reading call_for_help_if[0] aloud are app changes (open item 1). Partly covered: the avalanche summary now opens with the burial action.
11. `ALL (pack-wide)` · call_for_help_if (emergency numbers) · major · **Applied**: Lines keep "call Rega 1414 or 112"; the proposed sentence was added to the pack disclaimer. The emergency pack already carries the same fact, with sources, in `valais_note`, so nothing changes there.
12. `snow_bridge` · steps[1] (2nd step) · major · **Applied**: Applied verbatim.
13. `snow_bridge` · steps[4] (5th step) · major · **Applied**: Applied verbatim; the technique is a guide-check item (open item 11).
14. `snow_bridge` · call_for_help_if[0] · major · **Applied**: Split into a crevasse line and a stream line; BMC river crossings added as a source ("the aim is for the rescuer to avoid getting wet").
15. `cornice` · steps[5] (6th step) · major · **Applied**: "Near the edge, be belayed from an anchor far back, away from the overhang; this needs training." (UIAA: snow anchors and a rope; breaks several metres behind the crest).
16. `avalanche` · spoken_summary · major · **Applied**: Merged: opens "If someone is buried: call Rega on 1 4 1 4, switch the phone off, search at once." 112 left out of the spoken text for length; "away from steep slopes" covers runouts.
17. `avalanche` · steps[0] (1st step) and uncertainty · major · **Applied**: See accuracy, avalanche steps[0] and uncertainty.
18. `avalanche` · steps[1] (2nd step) · major · **Applied**: "Everyone carries probe, shovel and a transceiver on send, over 20 cm from phones; check them together first." (UIAA: over 20 cm in send mode).
19. `avalanche` · steps[3] (4th step) · major · **Applied**: "Cross steep slopes one at a time; regroup only where no avalanche from above can reach you." (SLF: regroup at islands of safety).
20. `avalanche` · steps[5] (6th step) · major · **Applied**: Applied verbatim.
21. `avalanche` · photo_cannot_show[3] · major · **Applied**: Applied verbatim.
22. `wet_snow_glide` · spoken_summary · major · **Applied**: Merged with voice: action first, glide cracks "can release at any hour".
23. `rockfall` · steps[5] (6th step) · major · **Applied**: "Rock!" rather than "Stone!", as in the cited source; see accuracy, rockfall steps[5].
24. `rockfall` · call_for_help_if[0] · major · **Applied**: Applied verbatim; matches first_aid:head_injury ("knocked out, even briefly").
25. `slip_hard_snow_ice` · steps[6] (7th step) · major · **Applied**: Accuracy wording, which also covers crampons without an axe.
26. `slip_hard_snow_ice` · uncertainty · major · **Applied**: Merged with voice; "can fail" rather than "often fails" (no source gives a rate); the soft-at-noon sentence kept.
27. `slip_hard_snow_ice` · steps[4] (5th step) · major · **Applied**: "Cross snowfields at their flattest part; if a slide would end in rocks or a drop, turn back."
28. `whiteout_fog` · steps[4] (5th step) · major · **Applied**: Merged with voice: "Send one person ahead, roped if you can and still in sight, and keep them on the bearing." (BMC: to the limit of visibility).
29. `lightning` · spoken_summary and steps[5] (6th step) · major · **Applied**: Summary verbatim ("crouch on your pack only as a last resort"); steps[5] merged with accuracy.
30. `lightning` · do_not[2] and steps[1] (2nd step) · major · **Applied**: Applied verbatim. DAV says to leave via ferratas as fast as possible; "clipped in" is a guide-check item (open item 11).
31. `lightning` · call_for_help_if[1] · major · **Applied**: Applied verbatim; matches first_aid:lightning_injury.
32. `cold` · steps[6] (7th step) and call_for_help_if[0] · major · **Applied**: Applied verbatim; matches first_aid:hypothermia ("stop shivering without getting warmer").
33. `sun_heat` · steps[5] (6th step) · major · **Applied**: Applied verbatim.
34. `sun_heat` · steps[3] (4th step) · major · **Applied**: Applied verbatim.
35. `glacier_stream` · steps[5] (6th step) · major · **Partly applied**: "pushes you off balance" added (now steps[4]); knee height left out pending a source (open item 4).
36. `glacier_stream` · do_not[2] · major · **Applied**: "Do not wade while tied into a rope; in current it can hold you under water." (BMC: a rope "can provide a very effective way of drowning someone").
37. `glacier_stream` · call_for_help_if[0] · major · **Applied**: Applied verbatim (BMC: rescuers stay out of the water).
38. `darkness_bivouac` · spoken_summary · major · **Applied**: Merged with voice: "Stop out of the wind, off rockfall and avalanche paths"; Rega spoken as 1 4 1 4.
39. `darkness_bivouac` · steps[3] (4th step) · major · **Applied**: See accuracy, darkness_bivouac steps[3].
40. `darkness_bivouac` · steps[4] (5th step) · major · **Partly applied**: "With a shovel and deep snow, dig a trench or snow cave; this needs training and time." Air hole and shovel inside not added: no cited source (open item 5).
41. `darkness_bivouac` · steps[6] (7th step) · major · **Skipped**: Not added: the pages re-opened tonight (BMC emergency page; Rega helicopter checklist, cited in the emergency pack) say nothing about shining a light at a helicopter, and the cited BMC night page was not re-opened (open item 6).
42. `darkness_bivouac` · camera_signs[3] (and the same phrase in vision_prompt) · major · **Applied**: "fresh rockfall or avalanche debris near the stopping place" added to the voice reviewer's new sign list.
43. `other` · spoken_summary · major · **Applied**: Applied verbatim.
44. `other` · steps[0] (1st step) · major · **Applied**: "Stop where no snow, ice or rock from above can reach you, then regroup."
45. `crevasse` · see_also · minor · **Applied**: Added first_aid:suspension_trauma and first_aid:hypothermia.
46. `snow_bridge` · do_not[1] · minor · **Applied**: Applied verbatim.
47. `cornice` · steps[0] (1st step) · minor · **Applied**: Applied verbatim (UIAA: judge a cornice from off to the side).
48. `cornice` · steps[2] (3rd step) · minor · **Applied**: Applied verbatim.
49. `avalanche` · call_for_help_if[0] · minor · **Applied**: Applied, plus "well away from the searchers" and "switch the phone off" from the UIAA rule.
50. `wet_snow_glide` · steps (add a 7th step) · minor · **Applied**: Added as step 1.
51. `rockfall` · steps[2] (3rd step) · minor · **Applied**: Applied verbatim.
52. `icefall_serac` · steps[4] (5th step) · minor · **Applied**: Applied verbatim.
53. `icefall_serac` · steps[5] (6th step) · minor · **Applied**: Applied verbatim.
54. `slip_hard_snow_ice` · steps[0] (1st step) · minor · **Applied**: Accuracy wording, same effect.
55. `slip_hard_snow_ice` · steps[3] (4th step) · minor · **Applied**: Applied verbatim.
56. `whiteout_fog` · steps[6] (7th step) · minor · **Applied**: "...stop away from edges and steep slopes and wait."
57. `lightning` · steps[3] (4th step) · minor · **Applied**: "at least 7 metres" (DAV: increase the distance between partners).
58. `lightning` · do_not[1] · minor · **Skipped**: The cited DAV page gives 1.5 m from the rock wall only, not the roof (open item 7).
59. `storm_wind` · see_also · minor · **Applied**: Added cornice and avalanche.
60. `cold` · steps[5] (6th step) · minor · **Applied**: Voice wording ("least exposed"); "shortest" left out because the shortest way can be the steepest.
61. `sun_heat` · steps[1] (2nd step) · minor · **Applied**: See accuracy, sun_heat steps[1].
62. `sun_heat` · see_also · minor · **Applied**: Added first_aid:chest_pain.

## Voice lens (35 issues)

1. `rockfall` · spoken_summary · critical · **Applied**: With "or behind cover" instead of "to shelter": "If stones are falling, get out of the fall line or behind cover, protect your head and do not carry on through the gully."
2. `lightning` · steps (item 5) · critical · **Applied**: See accuracy, lightning steps[4].
3. `avalanche` · spoken_summary · major · **Applied**: Merged: alarm signs in the second sentence as "whumpf sounds" (no plural "whumpfs" for TTS); "keep to slopes under 30 degrees" not used, so gentle runouts are not implied to be clear.
4. `avalanche` · call_for_help_if (item 1) and steps (item 7) · major · **Applied**: Merged with harm: one person calls while the others search; brief call, then search.
5. `avalanche` · steps (item 1) and uncertainty · major · **Applied**: Merged; "on the way" dropped because offline it can only mean the stored copy.
6. `rockfall` · steps (items 2 and 7) · major · **Applied**: Merged into steps[1]; new step 7: "If stones keep falling, do not go on: wait out of the fall line, or turn back."
7. `slip_hard_snow_ice` · spoken_summary · major · **Applied**: Added "head uphill": "If you slide, roll onto your front, head uphill, press the axe pick in and lift your crampons."
8. `slip_hard_snow_ice` · steps (item 6) · major · **Applied**: See accuracy, slip_hard_snow_ice steps[5].
9. `slip_hard_snow_ice` · uncertainty · major · **Applied**: Merged with harm.
10. `wet_snow_glide` · spoken_summary · major · **Applied**: Merged with accuracy and harm: "If you sink deep in wet snow or see snowballs rolling, get off and out from under steep slopes."
11. `sun_heat` · spoken_summary · major · **Applied**: "before the midday heat" to match steps[0].
12. `storm_wind` · spoken_summary · major · **Partly applied**: Action first and "passes" instead of "cols"; "move to the sheltered side" rejected because it repeats the lee-side problem that accuracy and harm rated critical.
13. `glacier_stream` · spoken_summary · major · **Applied**: Applied verbatim.
14. `crevasse` · steps (item 4) · major · **Applied**: Harm wording; "wide basins" not used.
15. `darkness_bivouac` · steps (item 6) · major · **Applied**: Harm wording (always stay reachable after the call).
16. `darkness_bivouac` · steps (item 4) · major · **Applied**: See accuracy, darkness_bivouac steps[3].
17. `darkness_bivouac` · vision_prompt and camera_signs · major · **Applied**: New opening and four signs, plus the harm reviewer's debris sign.
18. `whiteout_fog` · vision_prompt (rule 4) · major · **Applied**: Applied verbatim.
19. `all 17 entries` · vision_prompt (rules 1 and 2) · major · **Applied**: Applied to all 17 prompts (`other` keeps its own rule 2); re-run eval_vision.py (open item 3).
20. `all 17 entries` · vision_prompt (rules 5 and 6) · major · **Applied**: Rules kept; README now states the app-side guard as a requirement (open item 2).
21. `cornice` · spoken_summary and steps (item 2) · minor · **Partly applied**: Action first and "away from the overhang"; kept "windward" instead of "gentle side", because from the crest a cornice's own flat top can look like the gentle side.
22. `darkness_bivouac` · spoken_summary · minor · **Applied**: Merged with harm: "call Rega on 1 4 1 4"; "sheltered spot" not used.
23. `lightning` · vision_prompt (rule 4) and camera_signs (item 5) · minor · **Applied**: Applied verbatim.
24. `cold` · vision_prompt (rule 4) · minor · **Applied**: Applied verbatim.
25. `avalanche, wet_snow_glide, glacier_stream` · camera_signs (and the vision_prompt built from them) · minor · **Applied**: Applied verbatim; prompts rebuilt from the new signs.
26. `avalanche` · vision_prompt (first sentence) · minor · **Applied**: Applied verbatim.
27. `icefall_serac` · steps (item 5) · minor · **Applied**: Harm wording, same meaning.
28. `whiteout_fog` · steps (item 5) · minor · **Applied**: Merged with harm.
29. `cold` · steps (item 6) · minor · **Applied**: Applied verbatim.
30. `glacier_stream` · do_not (item 3) · minor · **Applied**: Merged with harm.
31. `rockfall` · do_not (item 3) · minor · **Applied**: "Do not kick stones loose; if one falls, shout "Rock!" at once." (The Mountaineers).
32. `crevasse` · see_also · minor · **Applied**: Applied verbatim.
33. `wet_snow_glide, cornice` · see_also · minor · **Applied**: Added first_aid:avalanche_victim to both.
34. `all 17 entries` · see_also (not in SCHEMA.md) · minor · **Skipped**: SCHEMA.md is a shared file outside this pack's folder (open item 13).
35. `snow_bridge` · get_hazard_advice enum description (router-extension/tools_extension.json) · minor · **Skipped**: tools_extension.json and shared/tools.json are outside this pack's folder (open item 13).

## Checks after the fixes

- `python3 -m json.tool hazards.json`: valid.
- `check_packs.py`: no error and no warning for the hazards pack.
- Lint: ids, order and field names unchanged; `source_checked` unchanged; spoken summaries at most 40 words and 2 sentences, numbers spoken digit by digit; 6 or 7 steps per entry, each under 20 words; every `call_for_help_if` line says "Rega 1414 or 112"; see_also and map_layers valid; every vision prompt lists exactly its `camera_signs` and ends with the closing line.
- `hazards.md` regenerated from the fixed JSON with the same layout; `README.md` source lists checked against the JSON (28 sources).

## Round 2 (2026-11-28)

Writer round after the review fixes above: 21 sourced `faq` items in 8 entries (the optional field now described in `content/SCHEMA.md`: `q`, an `a` of at most 3 short sentences, and the item's own `sources`), and a rewrite of `other`'s spoken_summary and steps so that it fits any unnamed hazard. No entry or id was added. Apart from the new `faq` lists, only `other` changed (spoken_summary, steps, two added sources, source_checked now 2026-11-28). Every faq item cites only pages opened with WebFetch on 2026-11-28 (their `accessed` date). `reviewed_by_expert` stays false everywhere. The shared web-fetch budget ran out twice (16 WebFetch calls, 2 refused), so the items under "Not added" stay open. A review of this round then found 11 issues (4 major, 7 minor), and all 11 are applied; see *Review of round 2* below. The pages, added items and `other` rewrite listed next describe the first pass. Where the review changed a text, its line below gives the text now in the JSON.

### Pages opened in round 2

- BFU/SAC leaflet *Technik und Taktik Hochtouren* (re-opened). Rope spacing on glaciers: "15 – 20 m bei zwei Personen", "3er Seilschaft: 10–12 m", "4er Seilschaft: 8–10 m". Brake knots: "Bei 2er Seilschaften Bremsknoten machen. Bei hartem Schnee auch bei Dreierseilschaften." Holding: "Bricht jemand ein, werden die anderen oft umgerissen und zur Spalte gezogen." "Im Sommer auf schneebedeckten Gletschern immer anseilen!" Ski tours: "Auf Skitouren nur punktuell anseilen", at critical crevasse zones, with a soaked or thin snow cover, in poor visibility and on freshly snow-covered glacier. "Erfahrene Person im Aufstieg vorne, im Abstieg hinten anseilen." Short rope: "Im eher einfachen, gestuften Gelände"; "Ein Sturz, insbesondere des Seilführers, kann zum Absturz der Seilschaft führen!" "Die Mehrheit der Absturzopfer waren seilfrei unterwegs"; "ein kleiner Rutscher kann fatal enden". Planning: "3 Varianten und Umkehrpunkte einzeichnen. Was machen wir, wenn..."; "Abstiegszeit = gut halbe Aufstiegszeit, in technisch leichtem Gelände"; guidebook times are "Zeit für geübte Seilschaften bei günstigen Verhältnissen". Rockfall: "Im Hochsommer bei längeren Wärmeperioden (Nullgradgrenze über 4000 Meter)" and on rock mixed with snow or ice that is exposed to the sun. Nothing on crossing a bergschrund or randkluft, jumping crevasses, a turn-around time, or sounds from seracs.
- DAV *Gletschertouren: Taktik, Route, Risiko* (re-opened; Max Bolland, 7 May 2025). "Nur wenn der Gletscher komplett schneefrei und alle Spalten sichtbar sind, kann aufs Anseilen verzichtet werden." Crevasses are bypassed or crossed at 90 degrees, with good communication in the rope team "besonders wenn ein großer Schritt oder gar ein Sprung nötig ist", staying in line until everyone is across. "Je mehr Personen, desto leichter kann ein Spaltensturz von den Seilschaftsmitgliedern gehalten werden." "Mit Seil kann die Mitreißgefahr die gesamte Seilschaft ins Verderben führen." Nothing on spacing in metres, skis, bergschrunds or early-winter bridges.
- SLF *Caution Avalanches!* (re-opened). "About 90% of all avalanche victims triggered the fatal avalanche themselves." "Strong winds will likely make it impossible to hear whumpf sounds." "Poor visibility (fog) makes assessment very difficult!" "Existing tracks tend to make a slope appear favourable." "Right of veto for each individual against a more risky alternative." Wind slabs: fresh deposits of wind-drifted snow, signs of wind action, "Variable ski penetration when breaking trail", "Recent wind slabs are easily triggered", "often highly variable" in lee areas. No hollow or drum-like sounds.
- DAV *Hitzesommer 2026* (re-opened). Several weeks with the freezing level above 4000 m, some days almost 5000 m; "Schnee- und Eisflächen schmelzen stark ab"; harder conditions at snow bridges in crevasse zones (a climber broke through a thin bridge); "Die Gefahr durch Stein- und Eisschlag nimmt zu"; check conditions right before the tour, and giving up or choosing another goal may be needed. It names the Matterhorn among routes that became harder. Nothing on nights without frost.
- DAV *Unwetter im Gebirge* (re-opened). In a thunderstorm, keep away from all water-carrying areas. Nothing on debris flows, floods or wind speeds.
- OS Maps *What wind speed is dangerous in the mountains?* (re-opened). No speed thresholds; gusts can be much stronger than the forecast average; no single number marks the limit (paraphrased, because the page's own sentence uses a banned word).
- New: MWIS *Introducing wind-effect graphics* (22 January 2023). "anything above 20-25mph will affect balance", "over 30-35mph becomes very strenuous", "over 40-50mph becomes difficult and gusts may blow you over". Converted to km/h and rounded: 32–40, 48–56 and 64–80 km/h, written as 30 to 40, 50 to 55 and 65 to 80 km/h.
- New: SAC *Sicher unterwegs beim Berg- und Alpinwandern: 10 Empfehlungen*. "Stürze als Folge von Ausrutschen oder Stolpern sind die häufigsten Unfallursachen!" Good shoes; too high a pace or tiredness harms sure-footedness and concentration; eat and drink. "Vermeide Abkürzungen und kehre zum letzten bekannten Punkt zurück, wenn du einmal vom Weg abgekommen bist." "Im weglosen Gelände steigt das Risiko für Orientierungsverlust, Absturz und Steinschlag." No death figures and no trail colours.
- New: Schweizer Wanderwege *Mutterkühe, Herdenschutzhunde, Wölfe und Bären*. Cows: keep your distance, never touch calves, dogs on a short lead, go slowly around a herd that stands on the path, do not startle them or turn your back; threat signs "Heben und Senken des Kopfes, Schnauben, Scharren und Brüllen", then "verlasse die Weide langsam rückwärts"; if cows attack your leashed dog, let it go. Guard dogs: stay calm, back off if it does not stop barking, go carefully around the herd if it withdraws, if in doubt turn back, do not bring dogs.
- New: Schweizer Wanderwege *Wanderwegkategorien*. Yellow, white-red-white and white-blue-white as written in the faq; winter hiking trails are "kontrolliert sowie präpariert" and as demanding as yellow trails; snowshoe routes are open to all, usually not prepared or tracked, and graded blue, red or black. It does not name the pink colour or say whether summer trails are kept in winter.
- New: BFU *Schlittschuhlaufen*. "Freie Eisflächen nur betreten, wenn diese von der Behörde freigegeben sind und die weiteren SLRG-Eisregeln beachten"; "Auf Seen ist besondere Vorsicht geboten." No ice thickness and no rescue advice.
- Opened, nothing usable: Schweizer Wanderwege *Bei Gewittern* (lightning only).
- Found by search but not opened (budget): SAC *Bergnotfallstatistik*, naturgefahren.ch *Allgemeine Verhaltensempfehlungen*, the Schweizer Wanderwege blog *Gelb versus Pink*, Herdenschutz Schweiz *Verhaltensempfehlungen*.

### Added (21 faq items)

1. `crevasse` · "How far apart should we walk on the rope on a glacier?" · BFU/SAC leaflet spacing for two, three and four people.
2. `crevasse` · "Do we need brake knots in the rope?" · BFU/SAC leaflet (brake knots; partners pulled over); DAV (a bigger rope team holds a fall more easily).
3. `crevasse` · "When do we rope up on skis on a glacier?" · BFU/SAC ski-tour list and rope order. The leaflet's "nur punktuell" (only at certain points) is left out on purpose, so the line cannot be read as "the rope is optional".
4. `crevasse` · "Can I cross a glacier alone?" · DAV (no rope only on bare glacier with every crevasse visible) and the BFU/SAC summer rule.
5. `crevasse` · "Can we jump over a crevasse?" · DAV (go around or cross at 90 degrees; agree in the rope team; stay in line).
6. `snow_bridge` · "Early in winter, can we trust snow bridges under the first snow?" · BFU/SAC ski-tour list (thin or soaked snow cover, poor visibility, fresh snow on the glacier); DAV (crevasses hidden under snow).
7. `avalanche` · "Who usually triggers the avalanche in an accident?" · SLF leaflet (90 percent, other people's tracks, right of veto).
8. `avalanche` · "We heard no whumpf sounds. Does that mean the snow is stable?" · SLF leaflet (wind, fog); the last sentence repeats the entry's do_not[0].
9. `avalanche` · "How do we spot fresh wind slabs?" · SLF leaflet. It takes the place of the requested hollow-sound item, which no opened page supports.
10. `slip_hard_snow_ice` · "Why can one slip pull our whole rope team off?" · BFU/SAC leaflet (short rope only on fairly easy, stepped ground; the leader's fall); DAV (Mitreißgefahr).
11. `slip_hard_snow_ice` · "What is the most common cause of mountain accidents?" · SAC hiking recommendations (accidents, not deaths) and BFU/SAC leaflet (most fall victims unroped).
12. `storm_wind` · "At what wind speed does walking or standing get hard?" · MWIS bands (UK, converted) and OS (gusts, no single number); the last sentence repeats the entry's summary.
13. `sun_heat` · "What does a high freezing level in the forecast mean for us?" · DAV Hitzesommer and the BFU/SAC rockfall line.
14. `darkness_bivouac` · "How do we plan when to turn around?" · BFU/SAC leaflet (turn-around points, three route options, a plan for what goes wrong).
15. `darkness_bivouac` · "How long will the descent take?" · BFU/SAC leaflet ("gut halbe Aufstiegszeit" on technically easy ground; guidebook times).
16. `other` · "There are cows with calves on the path. What do we do?" · Schweizer Wanderwege animals page.
17. `other` · "A livestock guard dog barks at us near a herd. What do we do?" · Schweizer Wanderwege animals page.
18. `other` · "What do the yellow, white-red-white and white-blue-white trail markings mean?" · Schweizer Wanderwege trail categories.
19. `other` · "What do winter trail and snowshoe route signs mean?" · Schweizer Wanderwege trail categories (no colour named).
20. `other` · "Can we walk across a frozen lake like the Riffelsee or Schwarzsee?" · BFU (only ice that the authorities have opened); nothing specific is claimed about these two lakes.
21. `other` · "We have left the path, but we can see well. What now?" · SAC hiking recommendations (last known point, no shortcuts, higher risk off the path).

### `other` rewritten

- spoken_summary, old: "If something feels wrong and you cannot name the hazard, get out of the fall line of snow, ice and rock, then stop and look. If in doubt, turn back or call for help." New (36 words, 2 sentences): "Get away from the danger: out from under falling rock, ice or snow, away from rising water, and slowly away from animals. Then stop, look and listen; if in doubt, turn back or call for help." Kept: out of the fall line, stop and look, turn back or call for help. Added: water, animals, and listening (odd sounds). Review issue 10 later dropped the opening "Get away from the danger:" and replaced "call for help" with "call Rega on 1 4 1 4".
- steps: steps[0] now also says "away from water" (DAV Unwetter: keep away from water-carrying areas in a thunderstorm); new steps[1] "Near cows or guard dogs, stay calm, keep your distance and back away slowly." (Schweizer Wanderwege); steps[2] now "Look and listen above, below and ahead, and take your gut feeling seriously."; the old steps on the worst realistic accident and on acceptable risk are merged into steps[3]; the group check, "If in doubt, turn back or take your planned retreat route." and the map step are kept word for word.
- sources: added the Schweizer Wanderwege animals page and DAV Unwetter im Gebirge (accessed 2026-11-28); source_checked is now 2026-11-28. DAV Schneefelder was not re-opened; no new text rests on it.
- do_not, call_for_help_if, uncertainty, signs, photo_cannot_show, camera_signs, vision_prompt, map_layers and see_also are unchanged, so this round needs no new `eval_vision.py` run.

### Not added, and why

1. `crevasse` · crossing a bergschrund or randkluft: neither the BFU/SAC leaflet nor the DAV glacier article covers it, and no other page was opened.
2. `crevasse` · how to ski down roped: not covered; faq item 3 gives only the leaflet's rule that the most experienced person goes last on the descent.
3. `snow_bridge` · bridges built by wind: no opened page says this; the faq covers a thin snow cover and fresh snow only.
4. `slip_hard_snow_ice` · falls on exposed rock, ridges, steep grass and paths as the most common cause of mountain-sport deaths in Switzerland: the SAC page that was opened gives the most common cause of accidents on mountain hikes, and the faq says exactly that. The SAC Bergnotfallstatistik page was found but not opened (budget), and the opened page does not name steep grass, rock or ridges.
5. `darkness_bivouac` · a turn-around time rule (for example counting back from dark): no opened page gives one; the faq uses turn-around points and the descent-time rule.
6. `storm_wind` · Alpine or Swiss wind thresholds and speeds for ridges: none found; the faq gives the MWIS bands as a rough guide, and its ridge line repeats the entry's summary.
7. `sun_heat` · a definition of the freezing level and what it means for the overnight freeze: not in the opened pages, which link a high freezing level only to heat waves, melting, snow bridges and rockfall.
8. `avalanche` · hollow, drum-like sounds in drifted snow: the SLF leaflet does not mention them, and EAWS was not re-opened (budget).
9. `icefall_serac` · creaking or cracking sounds: no opened page gives them a meaning (the BFU/SAC leaflet lists only fresh ice debris and leaning ice towers as signs).
10. `other` · debris flows and flash floods after heavy rain: DAV Unwetter and Schweizer Wanderwege *Bei Gewittern* say nothing about them; the naturgefahren.ch behaviour page was found, but the budget ran out.
11. `other` · winter trails: the pink colour, and whether summer trails are kept in winter, are not on the opened page; the *Gelb versus Pink* blog was not opened.
12. `other` · closures: no opened page says what to do at a closed path; the rewritten text covers it only through "if in doubt, turn back".
13. `other` · frozen lakes: ice thickness and rescue from the ice (the SLRG ice rules) are not on the opened BFU page.

### Review of round 2 (11 issues)

A reviewer checked only the round-2 content (the 21 faq items and the rewritten `other`) against the cited pages, with 8 web fetches. The review found 11 issues: 4 major, 7 minor and none critical. All 11 are applied. Two of them use slightly different wording from the reviewer's, and their lines say why.

Before the edits, two WebFetch calls on 2026-11-28 re-checked the new source claims:

- **MWIS.** The table says "30-35 to 45-55mph: Walking strenuous or increasingly arduous, considerable buffeting, stronger gusts may knock you off your feet." It says "we won't necessarily attribute a fixed speed range to each icon". It does not say whether the speeds are mean wind or gusts.
- **Schweizer Wanderwege *Wanderwegkategorien*.**
  - Snowshoe routes: "Sie sollten sich zudem der Gefahren im Gebirge (Lawinen, Eis- und Steinschlag, Rutsch- und Absturzgefahr, Wetterumsturz) bewusst sein".
  - Winter hiking trails: "Winterwanderwege erfordern erhöhte Aufmerksamkeit und Vorsicht in Bezug auf Witterung und Rutschgefahr".
  - Neither section says that the routes are protected from avalanches or checked for them.

The other fixes rest on lines the reviewer quoted from:

- the BFU/SAC leaflet: "häufiger im Hochwinter" in the ski-tour list, which their PDF fetch confirms;
- DAV *Gletschertouren*: "möglichst lang in der Linie";
- the SAC hiking page: "REGA 1414, Euro-Notruf 112".

1. `other` · faq[3].a · major · **Applied, with one change**: The snowshoe sentence no longer says "open to everyone". A new third sentence gives the page's own warning: "On snowshoe routes, watch out for avalanches, falling ice and rock, slips and falls, and sudden changes in the weather." It uses "watch out for", not the reviewer's "you must watch for", because the page says "sollten ... bewusst sein". From the same page, the winter-trail sentence now ends "take care on slippery ground and in bad weather". Without it, "checked and prepared" could be read as "free of hazards". Sources unchanged.
2. `storm_wind` · faq[0].a · major · **Applied**: Now "There is no exact limit, but wind from about 30 to 40 km/h affects your balance. From about 50 km/h, walking is hard and strong gusts can knock you over. Gusts can be much stronger than the forecast average, so on ridges and near edges, turn back once they upset your balance." (52 words, was 58). The knock-over risk now starts at about 50 km/h, as in the MWIS table (30 to 35 mph is about 48 to 56 km/h). The exact bands are gone. Sources unchanged (MWIS, OS).
3. `crevasse` · faq[2].a · major · **Applied**: Now "On skis, rope up in crevasse zones, and more often in midwinter. Always rope up when the snow cover is thin or soaked, visibility is poor or fresh snow covers the glacier, and whenever you are unsure. The most experienced person ties in at the front going up and at the back going down."
   - It no longer reads as a lighter rule than steps[0].
   - "häufiger im Hochwinter" is now in; "nur punktuell" stays out.
   - DAV *Gletschertouren* (accessed 2026-11-28) is added as a second source, for "whenever you are unsure": "Nur wenn der Gletscher komplett schneefrei und alle Spalten sichtbar sind, kann aufs Anseilen verzichtet werden".
   - On the guide-check list.
4. `darkness_bivouac` · faq[1].a · major · **Applied**: Now "On easy ground without climbing, the descent takes a little more than half of the ascent time. On steeper or harder ground, this rule does not apply, so plan more time. Guidebook times are for practised rope teams in good conditions, so a slower group needs more time." "Technically easy" is gone, because a reader could take it as "strictly speaking easy". Sentence 2 follows from the leaflet's own limit ("in technisch leichtem Gelände") and is on the guide-check list.
5. `snow_bridge` · faq[0].a · minor · **Applied, with one change**: Now "Do not trust them. Rope up on the glacier, on foot and on skis. In early winter the snow cover is often thin, and fresh snow can hide open crevasses."
   - As the reviewer asked, it covers people on foot and says "trust", not the idiom "count on".
   - Unlike the reviewer's text, the rope-up sentence comes first and does not depend on the snow being thin.
   - "is thin" became "is often thin": no opened page says the first snow is always thin.
   - Sources unchanged: the BFU/SAC summer rule and ski-tour list, and DAV's rule for going without a rope.
6. `crevasse` · faq[4].a · minor · **Applied**: The idiom "Stay in line until everyone is across." became "Keep to the same line, at right angles to the crevasse, until the whole rope team is across." This follows DAV ("möglichst lang in der Linie") and matches steps[3].
7. `slip_hard_snow_ice` · faq[1].a · minor · **Applied**: The last sentence was "...so think hard before going without a rope". It is now "On high tours most fall victims were unroped: where a small slip could be fatal, use the rope with belays or turn back." (23 words). This matches faq[0] and the entry's uncertainty. On the guide-check list.
8. `darkness_bivouac` · faq[0].a · minor · **Applied**: Sentence 2 is now "At each turn-around point, check the time, the weather and the group, and turn back if you are late or anything is worse than planned." It used to check only the clock, but the leaflet's 3x3 planning also weighs conditions, terrain and people. Still on the guide-check list.
9. `sun_heat` · faq[0].a · minor · **Applied**: Now "When the freezing level stays high for days, for example above 4000 metres, ...". The leaflet gives 4000 m in brackets, as an example. Read the old way, a forecast of 3800 m could sound like no problem.
10. `other` · spoken_summary · minor · **Applied**: Now "Get out from under falling rock, ice or snow, away from rising water, and slowly away from animals. Then stop, look and listen; if in doubt, turn back or call Rega on 1 4 1 4." It has 36 words in 2 sentences, with the digits spaced (SCHEMA rule 6), like the avalanche and darkness_bivouac summaries. Steps and sources unchanged.
11. `other` · faq[5].a · minor · **Applied**: The last sentence is now "Use the map to check the way back; if you cannot get back on your own, call Rega 1414 or 112." The cited SAC page lists "REGA 1414, Euro-Notruf 112", and the condition matches the entry's call_for_help_if. Screen text keeps 1414.

The reviewer also noted three points that were not issues, and one checker result:

- The reviewer's fetch places "Erfahrene Person im Aufstieg vorne, im Abstieg hinten" under ANSEILEN AUF DEM GLETSCHER. The guide-check line is updated.
- `crevasse` faq[3] (going alone) is an inference that leans to the careful side. It is now on the guide-check list.
- The leaflet's "2–4 m" gap is for short rope, not for glaciers, so `crevasse` faq[0] stands. The caption "3er Seilschaft: 10–12 m" does not say "between each person", so that is on the guide-check list.
- `check_packs.py` exited 1 during the review only because ids are missing in `first-aid/first_aid.json`, which is another lane's pack.

### Protective wording without a direct source line (guide check)

Updated after the review of round 2.

- `slip_hard_snow_ice` faq[0]: "use a belay or turn back" repeats the entry's uncertainty wording.
- `slip_hard_snow_ice` faq[1]: "where a small slip could be fatal, use the rope with belays or turn back". The leaflet says "ein kleiner Rutscher kann fatal enden".
- `darkness_bivouac` faq[0]: "check the time, the weather and the group, and turn back if you are late or anything is worse than planned" spells out what a turn-around point is for.
- `darkness_bivouac` faq[1]: "On steeper or harder ground, this rule does not apply, so plan more time." follows from the leaflet's limit "in technisch leichtem Gelände". "easy ground without climbing" is a plain-words reading of "technisch leicht".
- `snow_bridge` faq[0]:
  - "Do not trust them." and "Rope up on the glacier, on foot and on skis." are inferred from the leaflet's summer rule, its ski-tour list and DAV's rule for going without a rope.
  - "In early winter the snow cover is often thin" has no source line.
- `crevasse` faq[3] (going alone) is an inference that leans to the careful side:
  - DAV gives a rule for roping up but says nothing about going alone.
  - "On snow-covered glacier you need a rope team" follows the leaflet's summer rule. On ski tours the leaflet ropes up only at certain points.
- `crevasse` faq[2]:
  - "whenever you are unsure" rests on DAV's rule: go without a rope only on a glacier completely free of snow, with every crevasse visible.
  - The reviewer's fetch places the rope order on the descent under ANSEILEN AUF DEM GLETSCHER. The PDF text comes out scrambled, so a guide should still check it.
- `crevasse` faq[0]: "between each person" is not in the leaflet's caption, which reads "3er Seilschaft: 10–12 m".
- `other` spoken_summary "away from rising water" and steps[0] "away from water": DAV gives this for thunderstorms only.
- WebFetch summarises pages, so the German quotes above come from its output; a guide should check them against the leaflets. The reviewer's PDF fetch confirmed "häufiger im Hochwinter" in the ski-tour list, and `crevasse` faq[2] now uses it ("more often in midwinter").

### Open items from round 2

1. Source debris flows and flash floods and add them to `other` (naturgefahren.ch, BAFU or WSL).
2. Source bergschrund crossing, serac sounds and hollow sounds in drifted snow (EAWS or the SLF wind-slab page).
3. Open the SAC Bergnotfallstatistik and, if it says so, add that falls are the most common cause of death.
4. Winter trails: the pink colour and whether summer trails are kept in winter (Schweizer Wanderwege blog).
5. A guide should check the MWIS figures (UK hills, converted from mph) for the Alps. Since the review, the faq says balance suffers from about 30 to 40 km/h and strong gusts can knock you over from about 50 km/h.
6. iOS lane: show `faq` under the steps, with each item's sources (SCHEMA.md). The router lane may want the faq questions as test utterances.

### Checks after round 2

- `python3 -m json.tool hazards.json`: valid; re-read from the mount ten seconds after writing (same checksum).
- `check_packs.py /mnt/project-files/content/`: no error and no warning for the hazards pack (17 entries). The first run showed 2 errors in the avalanche packs, which others were editing at the time; the final run reported OK for every pack.
- Round 2 lint: ids, order and every field outside `faq` unchanged except in `other`; every faq item has `q`, `a` (1 to 3 sentences, none over 25 words) and sources with title, publisher, an https URL and accessed; no safe, safely or safety; the `other` summary has 36 words in 2 sentences, its 7 steps 10 to 16 words each.
- `hazards.md` regenerated with the extended `render_md.py` (a faq column in the overview and a FAQ block per entry; for a pack without faq its output is unchanged). The `README.md` source list was rebuilt from the JSON (33 sources, 5 of them new).
- After the review of round 2 (11 issues):
  - `python3 -m json.tool hazards.json`: valid. The mount copy was re-read ten seconds after writing, with the same checksum.
  - A field-by-field diff against the file before the review shows that only the 11 fields above and the added DAV source changed.
  - The round-2 lint passes again: every faq answer has 1 to 3 sentences, the longest sentence has 25 words, and the `other` summary has 36 words in 2 sentences with Rega spoken digit by digit.
  - `check_packs.py /mnt/project-files/content/`: no error and no warning for the hazards pack. It exits 1 only because `first-aid/first_aid.json` lacks the ids breathing_difficulty, carbon_monoxide, choking, seizure and stroke. That is another lane's pack, and the reviewer saw the same error.
  - `hazards.md` was regenerated with the same `render_md.py`, which already renders faq. Run on the previous JSON, it reproduces the previous `hazards.md` byte for byte.

## Cross-pack consistency fix (2026-11-28, after round 2)

- `avalanche.call_for_help_if[0]`: "well away from the searchers" is now "more than 10 metres from the searchers", and
  a lone caller switches the phone "fully off", the same rule as the emergency card `avalanche_burial` and the first-aid
  card `avalanche_victim`. Source added: KAT 2026 companion rescue sheet (SLF), opened 2026-11-28 for the emergency pack.

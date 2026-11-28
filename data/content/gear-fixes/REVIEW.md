# Gear fixes pack: review fixes (2026-11-28)

Date: 2026-11-28. Five reviewers read `gear_fixes.json` through different lenses and raised 242 issues: 23 critical,
122 major and 97 minor. This pass applied 229 of them, fully or in part, and skipped 13. The files changed are
`gear_fixes.json`, `gear_fixes.md` (regenerated from the JSON) and `README.md` (counts, coverage table, editorial calls,
technique and source lists). The pack is still a draft: every entry keeps `"reviewed_by_expert": false` and
`"source_checked": "2026-11-27"`. Ids, problem keys, field names and the schema are unchanged, and no item/problem entry
was added. `no_reliable_substitute` went from 16 to 18 entries (`ice_axe.damaged` and `rope.damaged`).

Check results: `python3 -m json.tool` passes. `check_packs.py` reports no error and no warning for the gear pack. Its
only error tonight is in the first-aid pack (missing ids), which belongs to another lane. A local validator also
checked word, sentence and step limits, banned words, digit-by-digit numbers and unit words in spoken text, technique
ids, key order and that every URL is one that was opened.

## Open items

### Needs a source check

Each of these is either left out of the pack or kept as cautious wording until a source is opened.

- Munter hitch on both strands of a doubled abseil (A4, A5, B6, B7). The REI rappelling page says both strands go
  through the device; no opened page says it for a Munter hitch. Applied, because the hitch on one strand fails.
- Munter braking with the brake strand held alongside the loaded strand (A8). Seen only as DAV figures quoted on a
  forum page. Not added.
- An icy rope brakes less in a device (A17, B34). Not added; the autoblock backup was.
- Double fisherman's: second half tied as a mirror image (A10). Not added; REI's "two Xs, four parallel strands" check was.
- A how-to card for two opposed non-lockers, `opposed_carabiners` (A12). Not added.
- Crampon fit: front points about 2 cm past the toe, heel-lever pressure, ankle strap (A19). The Grivel leaflet does
  not state them. Not added.
- A 7 mm minimum for cord tied into anchor loops (A23). Not added; "your thickest cord" was.
- Moving one at a time with belays on steep snow after losing an axe or crampon (A34). Not added.
- Probing a bivouac, camp or snow-collection spot on a glacier (C12, C14, C16, D27). Not added; "stay roped" and
  "don't unrope" (SAC/BFU leaflet) were.
- Snow trench or snow cave for an unplanned night (C12). The SAC/BFU leaflet says a sheltered spot or even a snow cave
  is decisive, but gives no method. Not added.
- Walking off skis loads snow bridges more (C18, D19). Not added; "on a glacier, stay roped" was.
- Taped boot sole: grip and wear (C19, D31). Kept as a conservative `do_not`; the wear line was not added.
- Socks as mittens (C20). Not added.
- Heat-exchanger pots raising carbon monoxide (C22, D43). Not added; the BMC advice (cook in a tent only if you must,
  and ventilate) was.
- What to do if a leaking stove catches fire (C23, D16). Kept as conservative wording; no opened page covers stove fires.
- A piezo igniter that won't spark (C37). Not added; the MSR guide does not cover igniters.
- Closing the pump valve on a leaking liquid-fuel stove (C39). Not added.
- Eating snow instead of melting it (C40). Not added.
- Thawing a frozen bottle in warm water (C41). Not added.
- Cracked phone: water resistance and taping the screen (C43, D47). Not added.
- Keeping wool or synthetic layers on when there are no dry spares (C27). Not added.
- Knotting a broken lace and skipping the top hooks (C29). Not added.
- Warming boots that froze overnight (E17). Not added.
- Goggles pushed up on the forehead or helmet fog up (C25). Not added; the REI goggles page does not say it.
- The STOP mark on trekking-pole sections (C35). Not added; the Black Diamond instructions do not mention one.
- Snow stakes buried flat as deadmen (C31). Not added.
- Warming repair tape before use (C33). Not added; the REI tent-repair page has no temperature advice.
- Probe and shovel inspection step in `avalanche_gear/damaged` (A26, B37, E18). Applied as a check step; the REI
  transceiver page does not describe it.
- Order on a burial: call first or search first (B2, B36). Applied as "call Rega, then switch your phone fully off to
  search", following Rega's alarm page. A rescue manual should confirm the order.
- "Rescue teams are often called to people caught out after dark" (C5, C6). Not added; the misapplied BMC
  reassurance was removed instead.

### Conservative cautions to review

These follow from a source's warning but are not stated by it word for word (README editorial call 7).

- Call Rega if anyone near a stove is confused or hard to wake (D15). "Drowsy" was left out, because tired people in a
  tent at night are often drowsy.
- Hasty harness: partner check, weight test while still anchored, and practise it beforehand (B30, B31).
- A frozen filter with no integrity test is treated as broken (C17).
- Dig out drifting snow around a tent (C32).
- Do not cut prusik loops or other rescue cord for a lace (C29).
- Do not trust a taped sole's grip (C19, D31).
- Stove fire step and `do_not` (C23, D16).

### New entries for a later author

The task did not allow new item/problem entries, so these still fall back to `other`. Each one was asked for by a
reviewer: `ice_axe.loose` (B15, E1), `prusik_cord.loose` (B13), `prusik_cord.broken` (B14), `rope.loose` (B16),
`rope.not_working` for a stuck abseil rope (B19), `harness.not_working` and `harness.wet_or_frozen` (B17),
`belay_device.loose`, `belay_device.not_working` and `belay_device.wet_or_frozen` (A16, B18), `crampon.not_working`,
`carabiner.loose`, `sling.loose` and `helmet.not_working` (B49), and a `life_critical_other` fallback with
`no_reliable_substitute` (E7). Until then, `other` has been made strict: it forbids taping or tying anything that holds
weight or a fall, allows only the substitute in the item's own entry, and ends with calling Rega.

### App and router lane (`shared/tools.json`, README lookup rules)

The README lookup rules and hints were left unchanged. These proposals belong to the router lane:

- Ask for the problem when it is missing, before any lookup (E5).
- A spoken cue before any `other` fallback (E6). The `other` spoken summaries now start with "General advice:" instead.
- A `no_reliable_substitute` badge on screen (E63).
- Aliases that send an uncovered pair to a sibling entry before `other`. These include `prusik_cord.broken` to
  `prusik_cord.damaged`, `belay_device.not_working` and `belay_device.loose` to `belay_device.damaged`, and
  `carabiner.loose` to `carabiner.not_working` (C1, C2, D2). They also include `eyewear.damaged`, `headlamp.damaged`,
  `phone.damaged` and `ski_binding.damaged` to their `broken` entries (D6). Five more are in D51.
- Send burial wording to the emergency or avalanche-victim content, not to `get_gear_fix` (B2).
- A life-critical fallback rule in the README (E7).

### Human decision

- Valais rescue number 144. Zermatt is in Valais. The pack gives Rega 1414 and 112 everywhere; the gap critic asks
  whether 144 should be named too.
- Two source titles contain the word that the team rule bans from app text, because it is part of the real page title
  (the MSR filter page and the CDC emergency-water page). The checker does not scan source titles, and the README
  already says that only source titles contain it. If the app shows source titles, decide whether that is acceptable.

## Gaps to source next (from the gap critic)

High priority:

- The generic `other` fallback when it stands in for a known item (partly done tonight: strict `do_not`, "General
  advice:", Rega step).
- Routing hints for phrases that land on the wrong entry (router lane).
- Stuck abseil rope, a rope that won't reach, a twisted rope.
- A stopper-knot card. Stopper knots are now in `rope.broken`, `rope.damaged` and `belay_device.lost`, but there is no card.
- A slipping prusik and a loosened tie-in knot (new entries).
- A rope running too fast in, or freezing in, the belay or abseil device.
- Crampons that won't go on, won't clip shut or don't fit the boot.
- A loose or broken ice-axe leash, and a loose adze, head or pick.
- A stove that won't light (igniter, lighter) and a frozen gas canister.
- A frozen phone (partly done: `phone.wet_or_frozen` now has a cold-phone step).
- A snow trench or snow cave for a bivouac.
- A lost ski, in powder or slid away at a transition.

Medium priority: abseil device jammed by clothing, hair or a sling; moving without crampons on soft snow; a ski strap
or sling as a temporary crampon strap; ski-touring boot stuck in walk or ski mode; lost or slipping skins and ski
crampons; lost jacket or hat; a dropped pack sliding away; cold hands in gloves, socks as mittens and drying gloves
overnight; lost stove or no fuel; lost boot or liner; avalanche airbag, probe and shovel problems; a binding that won't
let you out, ski brakes and a damaged binding; an improvised harness from the kit parties carry; a lost or cracked lens;
a screwgate that keeps unscrewing; a repair-kit card; no signal and satellite SOS; Valais 144.

Low priority: lost poles and baskets, and stuck or frozen sections; laces and gaiters catching crampon points; cheap
copies still on the fallback; crevasse-rescue kit gaps (no pulley, an iced-up screw, no picket); gear with no item
(sleeping mat, snowshoes, via ferrata set, fixed ropes); a cracked screen, or touch that ignores wet or gloved fingers.

The critic's search-result URLs are leads only. None were opened, so none are cited.

## Lenses

- **A**: accuracy, life-critical gear (harness, rope, belay device, carabiners, prusik, slings, crampons, ice axe,
  helmet, avalanche gear, technique cards). 35 issues.
- **B**: harm, life-critical gear. 49 issues.
- **C**: accuracy, all other gear. 43 issues.
- **D**: harm, all other gear. 51 issues.
- **E**: voice and routing, whole pack. 64 issues.

Outcomes: **applied** (as proposed, or reworded where noted), **partly** (the rest is an open item), **applied
through** another issue's change, **skipped** (with the reason). Step numbers below count from 1; reviewers' field
names count from 0.

## Issue by issue

### A: accuracy, life-critical gear

- A1 · technique:munter_hitch · steps[3] · applied: step 5 "Lock the gate; the brake strand must run on the spine side, never across the gate." (Mammut, The Mountaineers added).
- A2 · belay_device/broken · steps[3] · applied: step 4 keeps the brake strand on the spine side, away from the gate.
- A3 · belay_device/lost · steps[2] · applied: step 3 keeps the brake strand on the spine side, away from the gate.
- A4 · technique:munter_hitch · steps[1] · applied, reworded: new step 2 "To abseil on a doubled rope, tie the hitch with both strands held together as one." (REI rappelling page; Munter source open).
- A5 · belay_device/lost · steps[5] · applied: step 6 "To abseil, tie the hitch on both strands together, go slowly, and add an autoblock."
- A6 · rope/broken · steps[3], spoken_summary · applied: step 4 says a doubled piece reaches only half its length, step 5 adds a stopper knot in each end, and the spoken summary says so (REI rappelling page).
- A7 · technique:autoblock · steps · applied, merged with B32 and E27: short loop that can't reach the device, on the brake strands below it (both strands on a doubled rope), clipped to the belay loop below an extended device, weight test before unclipping; two new common mistakes (REI rappelling page).
- A8 · technique:munter_hitch · steps[4], common_mistakes · partly: added the common mistake about switching brake hands (The Mountaineers); the parallel-braking step is an open item.
- A9 · belay_device/lost · steps[6] · applied: step 5 "Before you abseil, tie a stopper knot in each rope end."
- A10 · technique:double_fishermans · steps[3], steps[5] · partly: step 6 is REI's check "two Xs on one side and four parallel strands on the other"; the mirror-image wording is an open item; tails became "long tails; when joining two abseil ropes, about 45 cm" (REI), see E28.
- A11 · technique:alpine_butterfly · steps[3], new check step · applied, reworded with E64: step 4 "Pass that turn over the other two, then tuck it under them to form the loop."; step 7 pulls both ends apart to check the knot and loop.
- A12 · carabiner/broken (also lost, damaged) · steps[3], techniques_used · partly: the step now says "gates opposite, opening opposite ways" and only at the anchor master point; the `opposed_carabiners` card is an open item.
- A13 · carabiner/lost · do_not · applied, reworded: "Do not use non-lockers, single or paired, for a belay device, abseil or Munter hitch." (also in broken and damaged); belay_device/lost forbids a Munter on non-lockers "even two".
- A14 · carabiner/wet_or_frozen · do_not[0], steps · applied: `do_not` covers a gate or lock frozen open; new step 5 checks a locker's sleeve turns freely and locks fully.
- A15 · carabiner/not_working · steps[2] · applied, reworded with B44 and E26: "Above freezing only, rinse it in clean water, then dry it fully."
- A16 · belay_device/not_working · missing entry · partly: no new entry (task rule; open item). The `other` `do_not` no longer forbids the pack's own Munter substitute, and other/wet_or_frozen has an icy-rope step.
- A17 · rope/wet_or_frozen · steps[4], techniques_used · partly: step 5 backs up every abseil with an autoblock, and the autoblock card is linked (REI rappelling page); "an icy rope brakes less" is an open item.
- A18 · rope/damaged · turn_back_if[0] · applied: "The sheath is cut or the core shows anywhere: use the rope only to get down."
- A19 · crampon/loose · steps[3] to [5] · partly: step 4 checks the length setting suits the boot and nothing sticks out past the heel (Grivel); the 2 cm, heel-lever and ankle-strap points are an open item.
- A20 · harness/loose · steps[3], spoken_summary · applied with B33 and E4: waist belt above the hip bones so it can't be pulled down over them; spoken summary and a new `turn_back_if` (REI harness page added).
- A21 · prusik_cord/lost · steps[0], do_not[0] · applied: "Cut about 1.5 m of 5 to 6 mm accessory cord, clearly thinner than your rope."; `do_not` about cord close to the rope's diameter.
- A22 · prusik_cord/damaged · steps[2] · applied: the same 5 to 6 mm step.
- A23 · sling/broken (also lost, damaged) · steps · partly: "your thickest accessory cord", and the uncertainty says thinner cord is weaker (B35); the 7 mm minimum is an open item.
- A24 · helmet/broken · steps[1] · applied: "Keep wearing it as well as it stays on, but plan your way down as if you had none."
- A25 · helmet/damaged · steps[2] · applied: "Keep wearing it for the descent, but plan your route as if you had no helmet."
- A26 · avalanche_gear/damaged · spoken_summary, steps, turn_back_if · applied, merged with B37 and E18: spoken summary names transceiver, probe and shovel; new probe and shovel check step and `turn_back_if` (check step source open).
- A27 · technique:hasty_harness · steps[1] · applied in B45's wording: "Form a loop about 15 cm from the middle and tuck it into your waistband." (Animated Knots gives about six inches from the centre); step 4 now wraps the rest "snugly".
- A28 · carabiner/broken · do_not[1] · applied: "Do not file off a sharp edge; retire the carabiner, as the edge can cut the rope."
- A29 · carabiner/broken · uncertainty · applied, reworded: "A long drop onto rock can leave damage you miss, such as a bent gate or burrs; when in doubt, don't use it."
- A30 · rope/damaged · steps[6] · applied: "Retire the rope after the trip, or cut off the damaged end if it is near one." moved to the uncertainty; step 7 is the Rega step.
- A31 · sling/damaged · steps[6] · applied through B43: the step became the `do_not` about climbing above an anchor on a sling.
- A32 · belay_device/damaged · steps[2] · applied with E12: step 3 "If you find any, keep your brake hand on and have the climber secure themselves."
- A33 · avalanche_gear/lost · do_not[1] · applied: "Do not count on ski poles or skis to replace a probe or shovel when deciding to go on."
- A34 · ice_axe/lost steps[1] (also crampon/lost) · steps · partly: "On a glacier, stay roped to your partner." and in crampon/lost "Anchor yourself if you can, and on a glacier stay roped to your partner." (SAC/BFU leaflet); the steep-snow belay rule is an open item.
- A35 · harness/lost · steps[0] · applied with B41: "Stay where you are stable, keep away from any drop, and hold the rope or an anchor."

### B: harm, life-critical gear

- B1 · avalanche_gear/not_working · steps[3], uncertainty · applied: step 5 "In search mode, switch phones fully off, not just flight mode, or keep them over 10 m away." (UIAA); the uncertainty says Summit runs on the phone.
- B2 · avalanche_gear/not_working · steps · partly: new step 1 "If someone is buried, call Rega 1414 or 112, then switch your phone fully off to search.", and the spoken summary leads with it (Rega page); routing burial wording is for the router lane.
- B3 · rope/broken · steps[2], steps[3], spoken_summary, do_not · applied with A6 and E3: half-length rule, a stopper knot in each end, new `do_not` "Do not abseil without a stopper knot in each rope end."
- B4 · harness/broken · do_not[0], spoken_summary, steps[0] · applied: no climbing, abseiling or lowering on a broken buckle; step 1 keeps your weight on your feet while clipped through an intact part.
- B5 · harness/damaged · do_not[0], spoken_summary · applied: "Do not climb, abseil, lower or hold falls on a damaged harness."; spoken summary as proposed.
- B6 · belay_device/lost (also broken, damaged) · steps · applied: each Munter step says "on a doubled abseil, use both strands" (source caveat in open items).
- B7 · technique:munter_hitch · steps · applied: new step 2 for a doubled rope (same caveat).
- B8 · other/loose · steps[2], spoken_summary · applied with D2: "Tighten or re-fit it; tape or tie down only parts that carry no weight."; the spoken summary ends "never tape or tie down gear you hang from".
- B9 · other (broken, loose, not_working, damaged) · do_not[0] · applied with D1: all six problems now forbid taping, tying or improvising gear that holds weight or a fall, and forbid substitutes for crampons, ice axe, helmet or avalanche gear.
- B10 · other/broken · steps[2] · applied: "Use tape, cord, ski straps or wire only on gear you never hang from or fall onto."
- B11 · other/damaged · steps[2] · applied: "On fabric you never hang from, patch small tears with repair tape; round the corners."
- B12 · other (loose, wet_or_frozen, not_working, damaged) · steps · applied in D4's wording: "If you can't get down without it, secure yourself and call Rega 1414 or 112." (Rega page).
- B13 · prusik_cord/loose · missing entry · skipped: no new entries in this pass; other/loose now says to retie a knot or hitch and never tape it.
- B14 · prusik_cord/broken · missing entry · skipped: no new entries; other/broken no longer allows repairing cord or anything you hang from.
- B15 · ice_axe/loose · missing entry · skipped: no new entries; other/loose forbids taping an axe head, and its `do_not` names the ice axe.
- B16 · rope/loose · missing entry · skipped: no new entries; other/loose covers retying a loose knot.
- B17 · harness/not_working (also wet_or_frozen) · missing entry · skipped: no new entries; the `other` `do_not` names the harness.
- B18 · belay_device (loose, not_working, wet_or_frozen) · missing entries · skipped: no new entries; `other` allows the Munter substitute, and other/wet_or_frozen has an icy-rope step.
- B19 · rope/not_working · missing entry · partly: no new entry; the reviewer's minimum, a Rega step in other/not_working, was added.
- B20 · rope/damaged · status, spoken_summary, steps[4], turn_back_if[0] · applied: `no_reliable_substitute`; stop climbing, and use the rope only to get down.
- B21 · rope/damaged · steps[2] to [6] · applied: butterfly with nothing clipped, pull test, knot never passes a device, both ends knotted, new middle found from the ends, Rega step.
- B22 · ice_axe/damaged · status, steps[1], turn_back_if[0], do_not, new step · applied: `no_reliable_substitute`; a cracked, bent or loose axe is unusable for arrest or anchors; new `do_not` against taping or wedging; Rega step.
- B23 · crampon/damaged · steps[5], do_not · applied: low-angle step, new Rega step, and the file advice moved to `do_not`.
- B24 · carabiner/lost (also broken, damaged) · spoken_summary, steps, do_not[0] · applied, reworded: opposed non-lockers only at an anchor master point (AAI), never for a belay device, abseil or Munter hitch; new Rega step in lost.
- B25 · belay_device (broken, lost, damaged) · steps, turn_back_if, spoken_summary · applied: "If you can't make a Munter hitch, stay anchored and call Rega 1414 or 112." in all three; the lost summary starts "If you have practised it"; damaged gets the "nobody can tie a Munter" `turn_back_if`. The untwist step was dropped from lost; the Munter card still covers it.
- B26 · sling (broken, lost, damaged) · steps · applied: "If you can't build anchors to get down, stay anchored and call Rega 1414 or 112."
- B27 · prusik_cord (lost, wet_or_frozen, not_working, damaged) · steps · applied: "If you're hanging on the rope and no hitch grips, stay attached and call Rega 1414 or 112."
- B28 · prusik_cord/damaged · steps · applied: new step 1 "Secure yourself another way before you take the damaged cord off."
- B29 · technique:hasty_harness · steps[4], common_mistakes[1] · applied: a reef knot backed up by two half hitches on each side (Animated Knots).
- B30 · technique:hasty_harness · new step 7, common_mistakes · applied: partner check and weight test while still anchored; "practise it beforehand" (conservative caution).
- B31 · harness (broken, lost, damaged) · steps · applied: the hasty-harness step now says "if practised" or "if you have practised one".
- B32 · technique:autoblock · steps · applied, merged with A7.
- B33 · harness/loose · steps[3] · applied: "Tighten the waist belt above your hip bones, so it can't be pulled down over them." (REI harness page).
- B34 · rope/wet_or_frozen · steps[4], techniques_used · partly: autoblock backup and link added; the braking claim is an open item.
- B35 · sling/broken (also lost, damaged) · steps, uncertainty · applied: "your thickest accessory cord", and the uncertainty says thinner cord is weaker still.
- B36 · avalanche_gear (broken, lost, damaged, wet_or_frozen) · steps · applied: the burial step comes first in all four, with the Rega page.
- B37 · avalanche_gear/damaged · steps, turn_back_if, spoken_summary · applied through A26.
- B38 · crampon/broken · steps[4], uncertainty · applied: "Treat a cracked frame, or a broken bar with no matching spare, as unusable."; uncertainty as proposed.
- B39 · crampon/wet_or_frozen · sources · applied (second option): kept the Grivel ice-axe leaflet and added "Knocking with the axe shaft can chip its paint and tear the grip rubber."
- B40 · harness/broken · turn_back_if[0], uncertainty · applied: belay loop, tie-in point or load-bearing strap; "A broken gear loop or worn padding is not structural."
- B41 · harness/lost · steps[0] · applied with A35.
- B42 · ice_axe/lost (also harness/lost) · turn_back_if[0] · applied, reworded: "The way on crosses snow or ice where a slip would not stop by itself." ("or back" left out, because turning back is the action); harness/lost as proposed.
- B43 · sling/damaged · steps[6] · applied: moved to `do_not` "Do not climb above an anchor while clipped to it by a sling; it absorbs almost no fall energy."; step 7 is the Rega step.
- B44 · carabiner/not_working · steps[2] · applied with A15.
- B45 · technique:hasty_harness · steps[1] · applied as proposed.
- B46 · other (all six) · uncertainty · applied: each starts "The app has no specific advice for this item and problem"; the unsupported "loses strength or grip" line in wet_or_frozen was removed.
- B47 · other (broken, loose, not_working, damaged) · turn_back_if · applied: "a fall, falling rock or ice, an avalanche, the cold or the sun".
- B48 · avalanche_gear/wet_or_frozen · steps[1] · applied: cited REI Winter Camping Basics (keep batteries warm) for "Keep spare batteries warm, close to your body."
- B49 · crampon/not_working, carabiner.loose, sling.loose, helmet.not_working · missing entries · skipped: copies would still be new entries; listed for a later author.

### C: accuracy, all other gear

- C1 · other/broken · steps[3], spoken_summary, do_not[0] · partly: step 4 "never hang your weight on a taped or wired repair"; spoken summary "Never repair gear that holds your weight or a fall"; `do_not` extended. Routing `prusik_cord.broken` is for the router lane.
- C2 · other/not_working (also broken, loose, damaged) · do_not[0] · partly: replaced on all six by lines that allow only the item's own substitute, such as a Munter hitch; the lookup aliases are for the router lane.
- C3 · other/loose · spoken_summary, steps · applied, reworded: steps as proposed, except step 3, which takes D2's stricter wording, and a Rega step 7 (D4).
- C4 · other/wet_or_frozen · steps, do_not, sources · applied, reworded: stop-and-secure step, icy-rope step and the strict `do_not` lines; Edelrid and REI belay pages cited; the two warming steps were merged to fit the Rega step.
- C5 · headlamp/broken · uncertainty · partly: the misapplied "need not cause panic" line was removed; it now says "stop early rather than move on risky ground in the dark". The rescue-team statement is an open item.
- C6 · headlamp/lost · uncertainty · partly: same as C5.
- C7 · headlamp/broken · steps[3] · applied: "If moving is risky, stop where nothing can fall on you, out of the wind, and wait for daylight." and "On a glacier stay roped; on a ridge or steep ground stay anchored." (SAC/BFU leaflet).
- C8 · headlamp/lost · steps[3] · applied: same two steps.
- C9 · phone/broken · spoken_summary, steps[2] to [4] · applied, reworded with E14 and D47: Rega only "if you need help"; a cracked-but-working step; the signal step only when you can't call (E58).
- C10 · phone/lost · spoken_summary, steps · applied: "If you need help without your phone, call Rega ..." with a call-back number; a Rega-app step (Rega page).
- C11 · phone/not_working · steps[1] · applied: "Use Low Power Mode, and Airplane mode only until you need to call or be called."
- C12 · shelter/lost · spoken_summary, steps · partly: spoken summary and steps 1 and 2 applied (SAC/BFU leaflet); probing the spot and a snow trench or cave are open items.
- C13 · shelter/lost · turn_back_if[0] · applied in D21's wording ("without crossing dangerous ground"), the more cautious of the two.
- C14 · tent/lost · spoken_summary, steps · partly: as C12.
- C15 · tent/lost · turn_back_if[0] · applied in D20's wording, the more cautious of the two.
- C16 · water/lost · steps · partly: steps reordered as proposed; "on a glacier, don't wander off unroped" (SAC/BFU) instead of "stay inside your probed camp" (open item).
- C17 · water/not_working · steps, spoken_summary · applied: integrity test, "with no test, treat it as broken", boiling times and tablets (CDC page added); the spoken summary mentions boiling.
- C18 · ski_binding/broken · steps[5], uncertainty · partly: "on a glacier, stay roped" (SAC/BFU); the snow-bridge line is an open item.
- C19 · boot/damaged · do_not, uncertainty · partly: `do_not` added in D31's wording as a conservative caution; the tape-wear line is an open item.
- C20 · gloves/lost · steps[1], steps[2] · partly: "on stable ground" added to arm circles (also in wet_or_frozen); socks as mittens is an open item.
- C21 · stove/not_working · steps[6] · applied in D15's wording: "turn the stove off and get everyone into fresh air".
- C22 · stove/not_working (also water/lost) · do_not · partly: "Do not cook with a heat-exchanger pot in a tent unless you must, and then vent it fully." (BMC); the carbon-monoxide claim is an open item.
- C23 · stove/damaged · steps · applied: fire step, move it outdoors, unscrew, clean and refit, stop if it still leaks (fire wording is a conservative caution).
- C24 · eyewear/lost (also broken) · steps, do_not[0] · applied: "even when it is cloudy" and "even for a short time or in cloud".
- C25 · eyewear/wet_or_frozen · steps · partly: neck gaiter below the nose (REI) and sunglasses before drying the goggles; the forehead line is an open item.
- C26 · gloves/wet_or_frozen · spoken_summary, steps[1] · applied, reworded to the source: "against your shoulders or armpits" (REI names shoulders and armpits, not the chest).
- C27 · jacket_clothing/wet_or_frozen · steps · partly: "quickly and out of the wind", drying inside the jacket, and D28's Rega step; the no-spares wool step is an open item.
- C28 · boot/wet_or_frozen · spoken_summary, steps, uncertainty · applied: dry socks first, a sheltered stop, a toe check and a frostbite pointer.
- C29 · boot/broken · steps, do_not · partly: `do_not` "Do not cut your prusik loops or other rescue cord for a lace." added; knotting the lace and skipping hooks is an open item; steps unchanged.
- C30 · backpack/broken (also damaged) · steps · applied with D41: new step 1 "Stop on stable ground; on a slope, clip the pack to yourself or an anchor first."
- C31 · tent/loose · steps · partly: snow stakes now come before stuff sacks; "buried flat across the line of pull" is an open item.
- C32 · tent/wet_or_frozen · steps · applied: "Dig out drifting snow so it can't bury the tent or block the vents." (conservative caution).
- C33 · tent/damaged (also gloves, backpack, jacket_clothing) · steps · partly: the merged cut-and-round step went into backpack/damaged; warming the tape is an open item.
- C34 · skins/not_working · steps · applied: flat spot, scrape, warm the skin, wipe and press, strap, test, glue side out of the snow.
- C35 · trekking_pole/loose · steps · skipped: the cited Black Diamond instructions don't mention a STOP mark (open item).
- C36 · ski_binding/not_working · spoken_summary · applied: "often have iced inserts" instead of "most".
- C37 · stove/not_working · steps[4], steps[0] and [1] · partly: step 5 "shake it to clear the jet, or use the cleaning wire" (MSR maintenance guide); the igniter step is an open item, so steps 1 and 2 were not merged.
- C38 · stove/not_working · uncertainty · applied: "Butane boils at about 0 Celsius and isobutane at about minus 12, so canisters weaken as they near those temperatures".
- C39 · stove/damaged · uncertainty, sources · partly: says the steps are for canister stoves, and a leaking liquid-fuel stove needs its O-rings or gaskets replaced (MSR maintenance guide added); closing the pump valve is an open item.
- C40 · water/lost · do_not · skipped: no cited source covers eating snow; REI Winter Camping is silent (open item).
- C41 · water/wet_or_frozen · steps[0], steps[3] · partly: step 1 as proposed; step 4 "melt snow on the stove and fill another bottle"; thawing in warm water is an open item.
- C42 · phone/wet_or_frozen · steps[2] · applied: "Leave it somewhere dry with airflow; below freezing, keep it in a dry inside pocket."
- C43 · phone/broken · steps · partly: step 3 "If the screen is cracked but the phone works, keep it in a dry inside pocket."; tape and water resistance are an open item.

### D: harm, all other gear

- D1 · other (broken, loose, not_working, damaged; added to lost, wet_or_frozen) · do_not[0] · applied: both proposed lines, plus C2's line allowing only the item's own substitute.
- D2 · other/loose · steps[2], spoken_summary, do_not, lookup · partly: step 3, spoken summary and the `do_not` applied (the `do_not` also names a carabiner gate and axe head); the aliases are for the router lane.
- D3 · other/damaged · spoken_summary, steps[2], steps[3] · applied, with the "General advice:" prefix (E6).
- D4 · other (loose, wet_or_frozen, not_working, damaged) · steps · applied: the Rega step as proposed.
- D5 · other/wet_or_frozen · turn_back_if, do_not, spoken_summary · applied: new `turn_back_if`, the strict `do_not` lines, and a spoken summary that ends with turning back.
- D6 · other/damaged · turn_back_if, lookup · partly: `turn_back_if` "You need the item to see, move with control or call for help, and it no longer works properly." added; the aliases are for the router lane.
- D7 · other/broken · steps[3], spoken_summary, turn_back_if[0] · applied, reworded: "never hang your weight on a taped or wired repair"; "and you have no spare".
- D8 · eyewear/wet_or_frozen · steps[4], steps[5] · applied: swap to sunglasses first, then dry the goggles inside your jacket.
- D9 · eyewear/broken · spoken_summary, turn_back_if[0], uncertainty · applied, reworded with E15: keep intact lenses on, spare or emergency slit goggles, eye protection even in cloud; the snow-blindness first-aid pointer.
- D10 · eyewear/lost · spoken_summary, turn_back_if[0], uncertainty · applied, reworded with E43: "A few minutes without eye protection can cause snow blindness hours later." (UIAA MedCom).
- D11 · headlamp/broken · steps[3], spoken_summary, layering step · applied: the stop-where-nothing-can-fall step, the layers and shelter step, and the spoken summary.
- D12 · headlamp/lost · steps[3], spoken_summary · applied as proposed.
- D13 · headlamp/wet_or_frozen · steps · applied: "If it still fails, share a partner's light or wait for daylight; call Rega 1414 or 112 if stuck." (BMC and Rega pages).
- D14 · headlamp/not_working · steps · applied: the same step 7 (BMC and Rega pages).
- D15 · stove/not_working · steps[6], do_not · partly: step 7 and "Do not wait to call Rega 1414 or 112 if anyone is confused or hard to wake." applied; "drowsy" left out (conservative caution).
- D16 · stove/damaged · do_not · applied as a conservative caution: "Do not grab or unscrew a stove or canister that is on fire; get everyone away from it and out of any tent."
- D17 · stove/broken (also not_working do_not[5]) · steps[4] · applied: leak checks outdoors, away from any flame.
- D18 · ski_binding/loose · spoken_summary, do_not, uncertainty · applied: lash and ski gently down the easiest way; no fast skiing or jumps; a lashed binding can't release.
- D19 · ski_binding/broken · steps[5], uncertainty · partly: step 6 as proposed (SAC/BFU); the snow-bridge line is an open item.
- D20 · tent/lost · turn_back_if[0] · applied as proposed.
- D21 · shelter/lost · turn_back_if[0] · applied as proposed.
- D22 · tent/broken · turn_back_if[0], steps · applied: "before dark" trigger and "If it fails at night, layer up and huddle; call Rega 1414 or 112 if anyone is very cold." (BMC and Rega pages).
- D23 · tent/damaged · turn_back_if · applied: both lines as proposed.
- D24 · shelter/damaged · turn_back_if[0], steps · applied: "before dark" trigger and a Rega step.
- D25 · shelter/lost · steps[0], do_not · applied, reworded: the glacier rule is its own step 2 (with C12); `do_not` "Do not unrope or wander on a glacier to look for a spot." (SAC/BFU leaflet).
- D26 · tent/lost · steps[1], do_not · applied, reworded: the same in tent/lost.
- D27 · tent/loose · do_not, uncertainty · partly: "Do not unrope to build or anchor a camp on a snow-covered glacier." (SAC/BFU) instead of the probed-area rule; the crevasse line added to the uncertainty.
- D28 · jacket_clothing/wet_or_frozen · steps · applied, reworded: "Call Rega 1414 or 112 if anyone is confused, clumsy or can't get warm." ("clumsy", as the entry's own `turn_back_if` says).
- D29 · gloves/wet_or_frozen · turn_back_if, uncertainty · applied as proposed.
- D30 · boot/wet_or_frozen · turn_back_if[0], uncertainty · applied as proposed.
- D31 · boot/damaged · do_not · applied as a conservative caution: "Do not trust a taped sole's grip on rock, snow or ice; the tape covers the tread."
- D32 · water/lost · turn_back_if[0] · applied: "You can't melt or find enough water to drink for the rest of the route."
- D33 · trekking_pole/damaged · steps · applied: inspect first, and splint only a cracked or bent pole; the spoken summary follows the new order.
- D34 · trekking_pole/loose · spoken_summary · applied: "If a lever-lock section slips".
- D35 · boot/wet_or_frozen · spoken_summary · applied through C28 (the same order, C28's wording).
- D36 · gloves/lost (also wet_or_frozen) · steps[2] · applied: "Warm cold fingers in your armpits, or do arm circles on stable ground."
- D37 · gloves/wet_or_frozen · steps[1] · applied, reworded: "inside your jacket: on your shoulders or in your armpits" (the source's words).
- D38 · jacket_clothing/wet_or_frozen · steps[3] · applied: "Dry socks and gloves inside your jacket: on your shoulders, in your armpits or waistband."
- D39 · gloves/damaged · turn_back_if · applied: "Your fingers stay numb or pale despite warming them."
- D40 · eyewear/wet_or_frozen · steps[3] · applied: "Wipe smudges off the outside of the lens gently, only once it is dry."
- D41 · backpack/broken · steps[0] · applied with C30.
- D42 · stove/not_working · uncertainty · applied through C38.
- D43 · stove/not_working · do_not · partly: as C22.
- D44 · stove/damaged · uncertainty · applied, extended with E50's liquid-fuel line.
- D45 · skins/not_working · steps[0] · applied through C34.
- D46 · ski_binding/broken · turn_back_if · applied: "You can't get down on the lashed ski or on foot: call Rega 1414 or 112." (Rega page).
- D47 · phone/broken · spoken_summary, steps[2], uncertainty · applied, reworded: E14's spoken summary, Rega "if you need help", and "call early while the phone still works".
- D48 · phone/lost · spoken_summary, steps[0] · applied, reworded: C10's spoken summary and "If you need help, use a partner's phone to call Rega 1414 or 112."
- D49 · phone/wet_or_frozen · steps[2] · applied through C42.
- D50 · shelter · title · applied: "Shelter (bivvy bag, group shelter or none)".
- D51 · other · lookup aliases · skipped: lookup rules belong to the router lane (open item).

### E: voice and routing, whole pack

- E1 · ice_axe/loose · missing entry · skipped: no new entries in this pass; other/loose forbids taping an axe head (open item).
- E2 · belay_device/broken · spoken_summary · applied: brake hand stays on until the climber is secure, then the Munter swap.
- E3 · rope/broken · spoken_summary, steps · applied, reworded with A6 and B3.
- E4 · harness/loose · spoken_summary, turn_back_if · applied as proposed.
- E5 · README lookup step 1 · skipped: lookup rules belong to the router lane (open item).
- E6 · other · README step 2 · partly: every `other` spoken summary now starts "General advice:"; the README rule is for the router lane.
- E7 · other (five problems) · do_not, README fallback · partly: the `do_not` lines name crampons, ice axe, helmet, avalanche gear and all gear that holds weight or a fall; `life_critical_other` and its README rule are open items.
- E8 · crampon/broken · spoken_summary · applied as proposed.
- E9 · carabiner/broken · spoken_summary · applied, reworded: the replacement is limited to an anchor master point (B24).
- E10 · sling/broken · spoken_summary · applied, with "your thickest cord" (B35).
- E11 · sling/damaged · spoken_summary · applied, with "your thickest cord" (B35).
- E12 · belay_device/damaged · steps[2] · applied with A32.
- E13 · tent/broken · spoken_summary, steps · applied: a jammed-zip step, and a `do_not` against forcing it.
- E14 · phone/broken · spoken_summary, steps · applied as proposed.
- E15 · eyewear/broken · spoken_summary, steps[1] · applied, with "in an emergency" for cardboard slits (UIAA MedCom).
- E16 · tent/wet_or_frozen · spoken_summary, steps · applied: a frozen-zip step (St. Elias repair-kit page added).
- E17 · boot/wet_or_frozen · spoken_summary, steps · partly: dry socks now come first (C28); warming boots that froze overnight is an open item.
- E18 · avalanche_gear/damaged · spoken_summary, steps · applied through A26.
- E19 · avalanche_gear/lost · spoken_summary · applied as proposed.
- E20 · avalanche_gear/broken · spoken_summary · applied as proposed.
- E21 · helmet/damaged · spoken_summary, steps, uncertainty · applied: head-injury check first, and a pointer to the first-aid guidance.
- E22 · stove/not_working · spoken_summary · applied as proposed.
- E23 · water/lost · spoken_summary · applied as proposed.
- E24 · phone/lost · spoken_summary, steps[0] · applied through C10.
- E25 · phone/not_working · spoken_summary · applied as proposed.
- E26 · carabiner/not_working · steps[2] · applied with A15.
- E27 · technique:autoblock · steps, common_mistakes · applied, merged with A7 (REI rappelling page opened).
- E28 · technique:double_fishermans, prusik_cord/lost, prusik_cord/damaged · steps · applied: "leaving long tails" in the prusik steps; the card adds "about 45 cm" for abseil ropes (REI).
- E29 · harness/lost · spoken_summary · applied: "6 metres".
- E30 · prusik_cord/lost · spoken_summary · applied: "5 to 6 millimetre cord" and "double fisherman's knot".
- E31 · sling/lost, prusik_cord/damaged · spoken_summary · applied: "double fisherman's knot".
- E32 · crampon/lost · spoken_summary · applied as proposed.
- E33 · crampon/wet_or_frozen · spoken_summary · applied as proposed.
- E34 · crampon/damaged · spoken_summary · applied, reworded: keeps the Rega option ("otherwise turn back, or call Rega").
- E35 · ice_axe/lost · spoken_summary · applied, reworded: "trekking poles won't reliably stop a slide" (the source says they are poor tools for self-arrest).
- E36 · ice_axe/damaged · spoken_summary · applied, reworded: "a loose head", "no reliable field repair", and the Rega option that goes with the new status.
- E37 · ice_axe/damaged · status · applied: `no_reliable_substitute`; README coverage table updated.
- E38 · rope/lost · spoken_summary · applied as proposed.
- E39 · rope/wet_or_frozen · spoken_summary · applied as proposed.
- E40 · carabiner/lost · spoken_summary · applied, reworded: anchor master point only (B24).
- E41 · carabiner/wet_or_frozen · spoken_summary · applied, plus "and any lock closes fully" (A14).
- E42 · sling/damaged · steps[6] · applied through B43.
- E43 · eyewear/lost · spoken_summary · applied, reworded: "in an emergency", "even in cloud", "a few minutes" (UIAA MedCom).
- E44 · eyewear/wet_or_frozen · spoken_summary · applied, reworded: "If they won't clear or have iced up".
- E45 · headlamp/broken · spoken_summary · applied, reworded: "wait for daylight where nothing can fall on you" (D11).
- E46 · headlamp/lost · spoken_summary · applied, reworded (D12).
- E47 · backpack/broken · spoken_summary, steps · applied: a jammed-zip step.
- E48 · backpack/damaged · spoken_summary · applied: torn strap stitched or tied on with cord.
- E49 · stove/damaged · spoken_summary · applied, reworded: the second sentence now covers a fire (C23).
- E50 · stove/damaged · uncertainty, sources · applied: worn O-rings or gaskets; MSR maintenance guide added.
- E51 · stove/not_working · steps[5] · applied: "if no pressure builds, oil the pump cup" (MSR maintenance guide).
- E52 · stove/not_working · uncertainty · applied through C38.
- E53 · skins/wet_or_frozen · spoken_summary · applied: "hairs" instead of "plush".
- E54 · ski_binding/broken · spoken_summary · applied as proposed.
- E55 · ski_binding/not_working · spoken_summary · applied through C36.
- E56 · water/wet_or_frozen · spoken_summary · applied as proposed.
- E57 · phone/wet_or_frozen · spoken_summary, sources · applied: the cold-phone sentence and step; Apple "too hot or too cold" page added.
- E58 · phone/broken, phone/lost · steps[4] · applied, reworded: "Need help but can't call? Whistle or flash six times over one minute, pause a minute, repeat." (DAV page).
- E59 · helmet/broken · spoken_summary, steps · applied: cracked shell included; check shell, strap, buckle and headband.
- E60 · avalanche_gear/not_working · spoken_summary · partly: the summary now leads with the burial call (B2); the probe and shovel clause did not fit in 40 words, and avalanche_gear/damaged covers probe and shovel checks.
- E61 · other/wet_or_frozen · spoken_summary · partly: the "spare layers close to your body" sentence is gone; the second sentence carries D5's turn-back rule instead of batteries.
- E62 · other/damaged · spoken_summary · applied through D3.
- E63 · README lookup step 4 · skipped: lookup rules belong to the router lane (open item).
- E64 · technique:alpine_butterfly · steps[3] · applied with A11.

## Other changes made for consistency

- Every block that names Rega now cites Rega's "How to raise the alarm correctly" page; 14 blocks named Rega without it.
- The six `other` spoken summaries start with "General advice:".
- The README counts, coverage table, `no_reliable_substitute` list, editorial calls, technique list and source list
  were regenerated from the JSON. The lookup rules and hints were not touched.

## Sources opened on 2026-11-28

Opened with WebFetch while applying the fixes, and cited with `"accessed": "2026-11-28"`:

- The Mountaineers, "Almost Toast - Munter Rappel Goes Bad": brake strand on the spine, never over the gate; switching
  brake hands let the rope open the gate.
- REI, "How to Rappel: Climbing Skills": both strands through the device, stopper knots in both ends, the middle mark,
  the autoblock on the brake strands below an extended device, and a weight test before unclipping.
- REI, "How to Choose Climbing Harnesses": the waist belt sits above the hip bones and must not pull down over them.
- SAC, Swiss Mountain Guides Association, BFU and partners, "Technik und Taktik Hochtouren" (German, 2024): always rope
  up on snow-covered glaciers in summer; self-belay before unroping; a sheltered spot is decisive in a bivouac; decide
  to bivouac early; Rega 1414.
- German Alpine Club (DAV), "Notruf und Rettung in den Alpen" (German): the alpine distress signal, six signals in one
  minute, a minute's pause, then repeat.
- US Centers for Disease Control and Prevention (CDC), emergency-water page: a rolling boil for 1 minute, or 3 minutes
  above about 2000 m (6,500 ft); follow the label for tablets.

Two pages checked tonight gave no support, so nothing was added from them: the American Alpine Institute bivy-kit
page and the BMC emergency-equipment page say nothing about anchoring during a bivouac. Confidence is high for the
rope, abseil, Munter and harness fixes, which were checked against the pages above. It is medium for the bivouac,
glacier, stove and phone wording, where some points rest on general guidance and are listed as open items.

## Round 2 additions (2026-11-28)

Date: 2026-11-28. Three writers added entries in three groups (rope systems; snow, ice and ski; camp, clothing and
phone), and two reviewers read their patches: **H** (accuracy and harm, 21 issues) and **V** (voice, schema and
routing, 28 issues). That is 49 issues, 27 major and 22 minor, none critical. All 49 were applied; where the two
reviewers proposed different wording, the more cautious one was taken, and the issue line says so. The patches were
merged with `merge_patches.py`, and two entry titles were changed after the merge (ids unchanged), as D50 did for
`shelter`.

Result: 91 to 123 item/problem entries (32 new: 28 fixes and 4 `no_reliable_substitute`), `no_reliable_substitute`
18 to 22, techniques 11 to 13 (`stopper_knot`, `repair_kit`), source pages 68 to 93. Every entry keeps
`"reviewed_by_expert": false` and `"source_checked": "2026-11-27"`; no id, problem key or field name changed.
`gear_fixes.md` was regenerated and `README.md` updated (counts, coverage table, hints, editorial calls, gaps,
technique and source lists). `merge_patches.py` printed OK, `check_packs.py` printed OK for every pack, and a local
validator found 0 errors and 0 warnings (limits on words, sentences and steps, banned words, digit-by-digit numbers,
abbreviations and symbols in spoken text, key order, technique ids, the Rega page in every block that names Rega, and
every source object identical to the pack's copy of that URL). Step numbers below count from 1; reviewers' field
names count from 0.

### Round 2 open items

#### Needs a source check

Dropped or softened in round 2, because no cited or opened page supports them:

- A pine branch strapped under a ski in place of skins (`skins.lost`; H10). Removed: Outside Bozeman does not mention it.
- A 45 cm stopper-knot tail and "the knot of choice" for the barrel knot (`stopper_knot`; H11, V16). Removed: no
  opened page gives a stopper tail length (45 cm is REI's figure for joining two abseil ropes); the card says "leaving
  a tail".
- Warming a bootless foot against a partner's belly (`boot.lost`; H18, V28). Replaced by a pointer to the first-aid
  frostbite advice.
- Digging around nearby trees for a lost ski (`ski_binding.lost`; H19). Removed; it also leads the searcher to the edge
  of a tree well.
- "Stand further out" to free a stuck rope (`rope.not_working`; V4). UKC limits it to the bottom of a route or a
  gentle snow slope; the step now says "on the ground, step back".
- More wraps on icy rope. Re-opened on 2026-11-28: REI "How to Tie Climbing Knots, Hitches and Bends" says more
  wraps grip harder, but neither it nor Animated Knots "Prusik Knot" mentions icy or wet rope, which the
  `prusik_knot` card's extra-wrap line names. UKC, which reviewer H21 quotes on prusiks slipping "particularly on
  iced up ropes", is cited in `belay_device.wet_or_frozen`.

Left out by the round-2 writers (needs a source):

- Rope systems: a sling harness for `harness.lost` (only an unopened American Alpine Club accident report as a lead);
  a frozen harness buckle (`harness.wet_or_frozen` still falls back to `other`); untwisting a kinked rope; a rope
  frozen inside the device (only a turn-back trigger was written); taking the weight off a jammed device with a
  prusik or foot loop; a cord-to-rope diameter ratio; a sling sliding off a spike or horn (the uncertainty now says
  the app has no advice for it).
- Snow, ice and ski: a ski strap as a temporary crampon strap (also needs an expert decision); ski crampons; a splint
  for a snapped ski; a touring boot stuck in walk or ski mode (`boot.not_working` still falls back); a binding that
  won't release the boot, and ski brakes; freeing a frozen pole section (`trekking_pole.wet_or_frozen` still falls
  back); heel lift and lacing; tightening bolted picks; the crampon fit details from A19.
- Camp, clothing and phone: keeping a lighter warm; a snow-cave method; a touch screen that ignores gloved fingers;
  Emergency SOS with the side and volume buttons when the screen is dead (two Apple pages returned no text); water
  resistance of a cracked phone and taping the screen (C43, D47); socks as mittens (C20); thawing boots that froze
  overnight (E17, partly open); taping a loose headlamp battery door; eating snow instead of melting it (C40);
  running a canister upside down (kept to the uncertainty, "only if the manual says so").

#### Conservative cautions to review (round 2)

These follow from a source but are not stated by it word for word (README editorial call 7):

- `rope.not_working`: "don't prusik up one stuck strand" (UKC also describes prusiking with back-up knots), and
  leading back up on the free end "only if practised".
- `belay_device.not_working`: "Do not cut anything near the rope, the autoblock or your harness."
- `harness.not_working`: hold the rope or an anchor and don't load the harness while the buckle is open (H2); the
  `no_reliable_substitute` status of this block and of `helmet.not_working`.
- `boot.lost`: "Do not walk on snow, ice or rock in socks or a liner alone."
- `ice_axe.loose`: "or to hold your weight" for the leash (Grivel says only that it is too weak for an anchor).
- `avalanche_gear.not_working`: a failed airbag check also means staying out of avalanche terrain.
- `crampon.not_working`, `crampon.loose`: knock snow and ice off the welts and binding; `crampon.loose`: "anchor
  yourself if you can" on steep ice (V8).
- Camp: never chase a sliding pack or blown-away clothing onto risky ground; keep wearing glasses whose cracked lens
  still covers the eye until a spare is found; the shell over insulation under shelter drips; "if fingers feel hard,
  call Rega" (as the first-aid pack's frostbite advice says).

#### Expert check

- VDiff Climbing names no author and is the only page behind "clip two large lockers" for more friction (BMC is the
  source for the grooved side). UKC's "Problem Solving when Abseiling" is by a trainee British Mountain Guide.
- The match and lighter order (close the gas, hold the flame at the burner, then open the gas) follows the MSR
  PocketRocket Deluxe instructions; other stoves may differ, and the uncertainty says to follow the stove's manual.
- The burial order (with signal, call Rega first, then phones fully off and search at once) now matches the emergency
  pack's avalanche-burial advice; a rescue manual should still confirm it (B2, B36).
- The writers opened every page they cite. The reviewers spot-checked UKC, the American Alpine Institute knots page,
  Outside Bozeman and the Black Diamond pole instructions; the merger re-checked only the MSR PocketRocket Deluxe,
  REI knots and Animated Knots prusik pages. The rest rests on the writers' reading.

#### App and router lane (round 2)

- Describe `ski_binding` as "ski or ski binding" in the `get_gear_fix` item enum (V14), and `avalanche_gear` as
  including the airbag (V15).
- Send an ice-axe leash problem to `ice_axe.loose` (V25). "My leash snapped" maps to `ice_axe.broken`, which now
  says a snapped leash alone is not a broken axe.
- Use the new README hints: jammed ropes and devices to `not_working`, crampons that don't fit to `crampon.loose`, a
  lost basket to `trekking_pole.lost`, an unresponsive touch screen to `phone.not_working`, an airbag to
  `avalanche_gear.not_working`.
- Burial wording should still go to the emergency content, not to `get_gear_fix` (B2, unchanged).

#### Human decision (round 2)

- Valais 144 is still not named; the pack gives Rega 1414 and 112 only.
- Two more source titles contain the banned word: the BMC camping-stove page (cited in `stove.not_working` and
  `stove.wet_or_frozen`) and the Backcountry Access trailhead-check page (`avalanche_gear.not_working`). They join the
  MSR filter and CDC titles.

### New entries (32)

One line each: entry · status · what it says · main sources.

- `rope.not_working` · fix · stuck rope: stay clipped, test-pull, flick it or pull the other strand, never prusik up one stuck strand, lead back up only mid-route and only if practised; too short: stop above the end knots and build an anchor once the autoblock holds, or call Rega · UKC "Problem Solving when Abseiling"; American Alpine Club "Know the Ropes: Rappelling"; REI "How to Rappel".
- `rope.loose` · fix · a loosened tie-in knot: tighten every strand, or secure yourself and retie; on a glacier keep the rope taut; call Rega if nobody can tie in · REI "How to Tie Climbing Knots, Hitches and Bends"; Animated Knots "Figure 8 Follow Through Loop"; SAC/BFU leaflet.
- `prusik_cord.loose` · fix · a slipping prusik: secure yourself another way, add a wrap, clear ice off the rope, use thinner cord, test under full weight · REI "How to Tie Climbing Knots, Hitches and Bends"; Animated Knots "Prusik Knot".
- `prusik_cord.broken` · fix · retire a snapped loop; tie a new one from 5 to 6 mm cord with a double fisherman's, or a Klemheist with a nylon sling, and test it · Animated Knots "Prusik Knot"; Animated Knots "Double Fisherman's Bend"; REI "How to Tie Climbing Knots, Hitches and Bends".
- `belay_device.wet_or_frozen` · fix · brake hand on, gloves, test how the rope runs, more friction on a tube device, stopper knots, an autoblock with an extra wrap on icy rope · Metolius BRD instructions; BMC "Belaying/Abseiling: get it right!" leaflets; UKC "Problem Solving when Abseiling".
- `belay_device.loose` · fix · rope slipping through the device: brake hand on, more friction on a tube device, an autoblock, test before you load it · BMC "Belaying/Abseiling: get it right!" leaflets; Metolius BRD instructions.
- `belay_device.not_working` · fix · hair, clothing or a sling jammed: brake hand on until the autoblock holds, ease it out, cut hair or cloth only, away from the rope; an assisted-braking device that won't lock · American Alpine Club "Know the Ropes: Rappelling"; REI "How to Rappel"; Metolius BRD instructions.
- `carabiner.loose` · fix · a screwgate that unscrews: screw it fully shut and check it often; swap to an auto-locker for the belay, abseil or Munter hitch · Mammut carabiner guide; Metolius BRD instructions.
- `harness.not_working` · `no_reliable_substitute` · a buckle that won't stay closed: stay stable without loading the harness, re-thread and test it; if it still won't close, end the climb; a hasty harness for an emergency lower only; Rega · REI "How to Choose Climbing Harnesses"; Animated Knots "Hasty Harness".
- `sling.loose` · fix · a loosening water knot: clip in a replacement, swap to a sewn sling or retie with long tails, check it often · REI "How to Tie Climbing Knots, Hitches and Bends"; BMC "Slings for climbers".
- `helmet.not_working` · `no_reliable_substitute` · a strap or buckle that won't close: plan as if you had no helmet, avoid ground exposed to falling rock or ice, turn back · REI "When to Retire Climbing Gear"; Mammut helmet help page.
- `crampon.not_working` · fix · won't go on or won't clip shut: flat spot, clear snow and ice, adjust the length bar; a binding that won't close firmly or doesn't suit the boot stays off steep ground; welt rule · REI "How to Use Crampons"; REI "How to Choose Crampons"; Grivel crampon leaflet.
- `ice_axe.loose` · fix · a moving head, pick, adze or spike makes the axe unusable for self-arrest or anchors; a broken leash is replaced with 5 to 7 mm cord and never used in an anchor · REI "How to Choose an Ice Axe"; Grivel ice-axe leaflet.
- `ski_binding.lost` · fix · a lost ski: mark the spot, probe with your pole uphill of where you landed, then down the fall line; Rega if you can't get down · Outside Bozeman "Survival with Style"; American Alpine Institute "Being prepared for Plan B".
- `skins.lost` · fix · end the climb and head down the easiest way; no steep or icy climbing on skis without skins; Rega · Black Diamond skin-repair page; SAC/BFU leaflet.
- `skins.loose` · fix · stop before it comes off, scrape the glue side and base, press it back on, strap the tip and tail · Black Diamond skin-repair page; Baker Mountain Guides repair kits.
- `skins.damaged` · fix · strap a torn or peeling skin at the tip and tail, and either side of the binding if needed; check the straps often · Black Diamond skin-repair page; Baker Mountain Guides repair kits.
- `avalanche_gear.loose` · `no_reliable_substitute` · burial first (with signal, call Rega, then phones fully off and search); otherwise a probe or shovel that won't lock is unreliable: tell the group and avoid avalanche terrain · Mammut "Avalanche kit: the essentials at a glance"; PIEPS "Powder ahead: be ready in seven steps".
- `ski_binding.damaged` · fix · check for cracks, bent parts or screws pulling out; lash the boot to the ski only to get out, and ski slowly, because it can't release · Baker Mountain Guides repair kits; Alpine Ascents repair kit; Last Frontier Heliskiing repair tips.
- `boot.lost` · `no_reliable_substitute` · no substitute: keep the foot dry, warm and off the snow; if you can't walk out, stay put and call Rega · REI "Winter Camping Basics"; Rega alarm page.
- `trekking_pole.lost` · fix · look only where you can move without slipping; one pole on easy ground, the ice axe on steep snow; a lost basket: push a spare on and turn it clockwise · The Mountaineers "Axe versus Trekking Pole usage"; Black Diamond trekking-pole instructions.
- `trekking_pole.not_working` · fix · a stiff lever lock: loosen its screw or put one drop of oil on the lever pin, never on the shafts; fit a spare basket · Black Diamond trekking-pole instructions.
- `boot.loose` · fix · tie or tuck in laces, strap ends and gaiter straps so crampon points can't snag them; gaiter buckles on the outside · REI "How to Use Crampons".
- `stove.wet_or_frozen` · fix · warm a cold canister inside your jacket or in lukewarm water, never with a flame; cook outside; never light a stove whose gas was left running · MSR "Stoves 101"; REI "How to Choose a Backpacking Stove"; MSR PocketRocket Deluxe instructions.
- `shelter.wet_or_frozen` · fix · vent a little even in the cold, knock snow off a sagging roof, keep the sleeping bag and dry layers off wet walls · REI "How to Choose Bivy Sacks"; REI "Winter Camping Basics".
- `stove.lost` · fix · share a partner's stove and fuel, ration water, keep bottles from freezing; turn back if you can't drink enough for the rest of the route · REI "Winter Camping Basics"; REI "Cold-Weather Hiking Tips".
- `phone.damaged` · fix · call Rega now while it still works; if touch stops working, dry the screen, remove the case or protector and restart · Apple "If the screen isn't working on your iPhone or iPad"; Apple liquid-detection page.
- `jacket_clothing.lost` · fix · don't chase it onto risky ground; every layer, the hood, borrowed spares; turn back if you can't stay warm · REI "Cold-Weather Hiking Tips"; American Alpine Institute "The Bivy Kit".
- `backpack.lost` · fix · let a sliding pack go; check what was lost, including rope, crampons, axe, probe or shovel, and turn back if the way ahead needs them · SAC/BFU leaflet; BMC "Emergency equipment"; REI avalanche-transceiver page; BMC "Walking boots, crampons and micro spikes".
- `gloves.not_working` · fix · warm cold hands in your armpits or with arm circles, switch to dry spares or mittens, loosen tight cuffs, warm your core · REI "How to Keep Your Hands Warm"; REI "Cold-Weather Hiking Tips".
- `eyewear.damaged` · fix · keep wearing a cracked lens that still covers the eye; borrow a spare or make slit goggles; eye protection on snow at all times · UIAA MedCom Standard No. 20 (eye problems).
- `headlamp.damaged` · fix · keep it dry and warm, check the battery door and contacts; share a light or wait for daylight; Rega if stuck · Petzl "Cold Weather Headlamp Tips"; BMC "Emergency equipment".

### Field edits (103)

103 field edits (rope systems: 12; snow, ice and ski: 32; camp, clothing and phone: 59), one line per edited
entry: entry · fields · what changed · main sources.

Rope systems:

- `rope.broken` · steps, techniques_used, uncertainty · the stopper knot before an abseil or lower is its own step; `stopper_knot` linked; the uncertainty points a stuck or jammed, uncut rope to `rope.not_working` (V13) · REI "How to Rappel".
- `rope.damaged` · steps, techniques_used · "tie a stopper knot in each end" replaces "knot both rope ends"; `stopper_knot` linked · REI "How to Rappel".
- `belay_device.lost` · steps, techniques_used · stopper step "Before you abseil or lower, tie a stopper knot in every free rope end." (H16); `stopper_knot` linked · REI "How to Rappel".
- `belay_device.broken` · steps, techniques_used, uncertainty · check steps merged and the same stopper step added (H16); `stopper_knot` linked; the uncertainty says a jammed device is not broken and points to `belay_device.not_working` (V13) · REI "How to Rappel".
- `belay_device.damaged` · steps, techniques_used · check steps merged and the same stopper step added (H16); `stopper_knot` linked · REI "How to Rappel".

Snow, ice and ski:

- `crampon.loose` · steps, sources, do_not, turn_back_if · refit steps name the length bar and the screw check; test and recheck merged and a Rega step added (H7); the welt rule (V11); the steep-ice trigger ends "anchor yourself if you can and call Rega 1414 or 112" (V8) · Grivel crampon leaflet; REI "How to Choose Crampons"; Rega alarm page.
- `ice_axe.broken` · uncertainty, sources, steps · a snapped leash or torn grip is pointed to `ice_axe.loose`; step 2 says a snapped leash alone is not a broken axe (V25) · REI "How to Choose an Ice Axe"; Grivel ice-axe leaflet.
- `ski_binding.broken` · spoken_summary, steps, uncertainty, sources · a snapped ski: get down on the other ski or on foot · American Alpine Institute "Being prepared for Plan B"; Outside Bozeman "Survival with Style".
- `crampon.lost` · steps, spoken_summary, sources · without crampons, keep to easy, low-angle ground with nothing dangerous below, and off hard snow and ice (H8, V19) · BMC "Crampons for mortals"; REI "How to Use Crampons".
- `crampon.broken` · steps, sources · the same retreat step (H8, V19) · BMC "Crampons for mortals"; REI "How to Use Crampons".
- `crampon.damaged` · steps, sources · the same retreat step (H8, V19) · BMC "Crampons for mortals"; REI "How to Use Crampons".
- `avalanche_gear.not_working` · spoken_summary, steps, do_not, turn_back_if, uncertainty, sources · now covers the airbag and the probe and shovel checks; burial step "with signal" (H14); the send and search step keeps "at least", "electronics" and the 10 m option (H13, V17); "set off into avalanche terrain"; a Rega trigger for a cut-off way back (V18) · Backcountry Access trailhead check; Mammut "Avalanche kit: the essentials at a glance"; PIEPS "Powder ahead: be ready in seven steps"; UIAA transceiver interference recommendation.
- `avalanche_gear.broken` · steps, do_not · burial step "with signal" (H14); "set off into avalanche terrain" · Rega alarm page; REI avalanche-transceiver page.
- `avalanche_gear.lost` · steps, do_not · the same two changes · Rega alarm page; REI avalanche-transceiver page.
- `avalanche_gear.wet_or_frozen` · steps, turn_back_if · burial step "with signal"; a Rega trigger for a cut-off way back · Rega alarm page; REI avalanche-transceiver page.
- `avalanche_gear.damaged` · steps, turn_back_if · the same two changes · Rega alarm page; REI avalanche-transceiver page.

Camp, clothing and phone:

- `stove.not_working` · spoken_summary, steps, uncertainty, sources, do_not · ignition first: piezo with the gas just open enough to hear it, then a match or lighter with the gas closed first, flame then gas (H4); the canister swap moved to `stove.wet_or_frozen`; the carbon monoxide step puts fresh air first; "Do not light a stove whose gas was left running" · MSR piezo-igniter support page; MSR PocketRocket Deluxe instructions; REI "How to Choose a Backpacking Stove".
- `phone.wet_or_frozen` · spoken_summary, steps, do_not, uncertainty, sources · cold branch first, wet steps merged, a Rega step · Apple "too hot or too cold" page; REI "Cold-Weather Hiking Tips".
- `shelter.lost` · steps, do_not, uncertainty, sources · a snow trench roofed with skis and snow blocks; stay dry while digging; the stove vent rule · WildSnow "Winter Survival Lessons".
- `tent.lost` · steps, do_not, uncertainty, sources · the same snow trench; the search step dropped, because the `do_not` already forbids extra risk to recover a tent · WildSnow "Winter Survival Lessons".
- `tent.damaged` · spoken_summary, steps, do_not, uncertainty, sources, techniques_used · a cracked pole gets the `tent.broken` splint; `repair_kit` linked · REI "How to Fix a Tent Pole".
- `water.lost` · steps, turn_back_if, sources · a no-stove branch; a Rega trigger, as in the first-aid pack's dehydration advice · REI "Winter Camping Basics"; Rega alarm page.
- `phone.not_working` · spoken_summary, steps, uncertainty, sources · no-signal and satellite lines as in the emergency pack; warm and charge merged, a touch-screen step added (V12) · Apple "Use Emergency SOS via satellite"; Apple "If the screen isn't working on your iPhone or iPad".
- `phone.broken` · steps, uncertainty, sources · the no-signal and satellite line · Apple "Use Emergency SOS via satellite".
- `gloves.wet_or_frozen` · steps, do_not, turn_back_if, sources · drying gloves overnight; a Rega trigger, as in the first-aid pack's frostbite advice · American Alpine Institute "Staying Dry on the Mountain"; Rega alarm page.
- `boot.wet_or_frozen` · spoken_summary, steps, do_not, turn_back_if, sources · boots frozen overnight: never thaw them by a stove or fire; dry socks overnight; a Rega trigger · American Alpine Institute "Staying Dry on the Mountain"; Rega alarm page.

`repair_kit` linked in `techniques_used` (the writer linked the first three; V26 asked for the rest, and the camp
patch also links the three new snow blocks after they are merged):

- `backpack.broken` · techniques_used · uses a spare buckle, cord or a ski strap, needle and thread or repair tape · REI "Backpacking Repair Kit Checklist".
- `skins.broken` · techniques_used · uses a ski strap · Black Diamond skin-repair page.
- `ski_binding.loose` · techniques_used · uses a driver and spare screws · Baker Mountain Guides repair kits.
- `tent.broken` · techniques_used · uses a pole repair sleeve, tape and lip balm on a zip · REI "How to Fix a Tent Pole".
- `boot.damaged` · techniques_used · uses duct tape on a peeling sole · Backpacker boot repair.
- `jacket_clothing.broken` · techniques_used · uses lip balm or candle wax on a stuck zip · St. Elias Alpine Guides repair kit.
- `jacket_clothing.damaged` · techniques_used · uses repair tape · REI "How to Repair a Tent".
- `backpack.damaged` · techniques_used · uses repair tape, needle and thread · REI "How to Repair a Tent".
- `shelter.damaged` · techniques_used · uses repair tape or duct tape · REI "How to Repair a Tent".
- `gloves.damaged` · techniques_used · uses repair tape · REI "How to Repair a Tent".
- `trekking_pole.broken` · techniques_used · uses hose clamps or tape · Baker Mountain Guides repair kits.
- `trekking_pole.damaged` · techniques_used · uses tape and a stake, or hose clamps · Baker Mountain Guides repair kits.
- `ski_binding.broken` · techniques_used · uses wire, a hose clamp or ski straps · WildSnow Denali repair kit.
- `skins.loose` · techniques_used · uses a multi-tool and ski straps (new block) · Black Diamond skin-repair page.
- `skins.damaged` · techniques_used · uses ski straps (new block) · Black Diamond skin-repair page.
- `ski_binding.damaged` · techniques_used · uses a driver, spare screws, wire, a hose clamp or ski straps (new block) · Baker Mountain Guides repair kits.

### New technique cards (2)

- `stopper_knot` · Stopper knot (barrel knot in each rope end): before anyone abseils or is lowered, a separate double
  or triple overhand in each strand, pulled tight with a tail, checked, and untied before the pull; linked from
  `rope.broken`, `rope.not_working`, `rope.damaged` and all six `belay_device` blocks · American Alpine Institute "Knots for Rappelling"; REI "How to Rappel"; American Alpine Club "Know the Ropes: Rappelling"; Animated Knots "Double Overhand Stopper".
- `repair_kit` · Small repair kit (what to carry and how to use it): repair tape, duct tape, a pole sleeve, ski
  straps, hose clamps and wire, spare buckle, cord, needle and thread, lip balm or wax; never for gear that holds your
  weight or a fall, or for crampons, ice axe, helmet or avalanche gear (H1, V1); linked from 17 blocks · REI "Backpacking Repair Kit Checklist"; St. Elias Alpine Guides repair kit; Baker Mountain Guides repair kits; REI "How to Fix a Tent Pole".

### Title edits (after the merge; ids unchanged)

- `ski_binding`: "Ski binding" to "Ski and binding" (V14), because it now covers a lost or snapped ski.
- `avalanche_gear`: "Avalanche transceiver, probe and shovel" to "Avalanche gear (transceiver, probe, shovel,
  airbag)" (V15), because `avalanche_gear.not_working` now covers the airbag.

### Sources opened on 2026-11-28 (round 2)

25 new pages are cited with `"accessed": "2026-11-28"`: 7 opened by the rope writer (American Alpine Club, UKC,
American Alpine Institute knots, Animated Knots stopper, BMC leaflets, Metolius, VDiff Climbing), 8 by the snow
writer (REI crampons and ice axe, Outside Bozeman, American Alpine Institute trip report, Last Frontier Heliskiing,
Backcountry Access, Mammut avalanche kit, PIEPS), 9 by the camp writer (MSR piezo page, REI stove, BMC camping stove,
REI cold-weather hiking, REI bivy sacks, WildSnow winter survival, Apple satellite SOS, Apple screen, American Alpine
Institute staying dry) and 1 by the merger: the MSR PocketRocket Deluxe instructions (flame first, then gas, for a
match; never light a stove whose valve was left open). The merger also re-opened Animated Knots "Prusik Knot" and
REI "How to Tie Climbing Knots, Hitches and Bends" (both keep 2026-11-27); REI's "the more times you wrap the cord
around the rope, the tighter the grip" now backs the extra wrap in `belay_device.wet_or_frozen`. Pages already in
the pack keep their original accessed dates.

### Issue by issue (round 2)

#### H: accuracy and harm

- H1 · repair_kit · use, common_mistakes[0] · applied in V1's broader wording (adds helmet and avalanche gear); steps 2 and 4 now name a pole splint and a skin or pack strap instead of "a splint" and "a broken buckle".
- H2 · harness/not_working · steps[0], spoken_summary · applied as proposed; steps 4 and 7 no longer rely on being clipped in or anchored either ("still holding the rope or anchor", "stay where you are stable").
- H3 · boot/lost · turn_back_if[0] · applied, keeping the liner: "A boot or liner is lost and you can't walk out without it: stay put and call Rega 1414 or 112."
- H4 · stove/not_working · steps[0], steps[1] · applied and checked against the MSR PocketRocket Deluxe instructions (opened 2026-11-28): step 1 "Piezo: open the gas just enough to hear it flow, then press the igniter at once."; step 2 "Igniter won't spark? Close the gas, wait, hold a lit match or lighter at the burner, then open it." (flame first, then gas, as MSR says for a match, instead of "reopen and light at once"). A new `do_not`, "Do not light a stove whose gas was left running; close it and air the area first.", is also in stove/wet_or_frozen.
- H5 · rope/not_working · steps[4], techniques_used · applied, reworded: "Too short? Stop above the end knots; once the autoblock holds you, build an anchor if you can." (no hands-free before the hitch is holding, as V3 asks); the autoblock card is linked.
- H6 · rope/loose · turn_back_if[0], sources · applied in V9's wording ("stay where you are stable and call Rega 1414 or 112"); Rega page added.
- H7 · crampon/loose · steps[5], steps[6], sources · applied as proposed; Rega page added.
- H8 · crampon/lost, broken, damaged · steps, spoken_summary · applied, combined with V19: "Without crampons, keep to easy, low-angle ground with nothing dangerous below, and off hard snow and ice." (broken and damaged say "a working pair" and "a sound pair"); spoken: "There's no reliable substitute for a lost crampon on hard snow or ice. Stop somewhere stable, keep to easy ground, off hard snow and ice; if you can't, call Rega on 1 4 1 4 or 1 1 2." "Low-angle" is kept from the old wording.
- H9 · backpack/lost · steps[3], turn_back_if · applied in V6's wording with "axe" added: "Check what you lost: layers, water, food, light, phone, first aid, rope, crampons, axe, probe or shovel."; V6's turn_back_if line; REI transceiver and BMC crampon pages added.
- H10 · skins/lost · spoken_summary, steps, uncertainty · applied as proposed: the pine-branch steps are gone (5 steps remain); listed under needs a source check.
- H11 · stopper_knot · steps[4], common_mistakes[4] · applied as proposed: "Pull it tight, leaving a tail; a loose double overhand can come undone."; the 45 cm mistake removed.
- H12 · rope/not_working · spoken_summary · applied as proposed. Chosen over V5, because it keeps "don't prusik up one stuck strand" in the voice.
- H13 · avalanche_gear/not_working · steps[2] · applied, merged with V17: "Sending: electronics at least 20 cm away. Searching: phones fully off, not flight mode, or over 10 m away."
- H14 · avalanche_gear/loose, not_working · steps[0], spoken_summary · applied in all six avalanche_gear blocks: step 1 "Someone buried? With signal, call Rega 1414 or 112; then phones fully off and search at once."; both spoken summaries as proposed, the loose one with V2's "Otherwise".
- H15 · belay_device/wet_or_frozen, loose · friction step · applied: "For more friction on a tube device, use its grooved side or clip two large lockers."
- H16 · belay_device/broken, damaged · stopper step · applied: "Before you abseil or lower, tie a stopper knot in every free rope end."; the same step is now also in belay_device/lost, wet_or_frozen and loose.
- H17 · rope/not_working · turn_back_if[0] · applied as proposed.
- H18 · boot/lost · steps[2] · applied: "If toes stay numb or pale, follow the first-aid guidance for frostbite." This also settles V28; the partner's-belly method is listed under needs a source check.
- H19 · ski_binding/lost · steps[3] · applied: "Probe systematically with your pole around where you landed."
- H20 · stove/lost · steps[2] · applied: "Keep water from freezing: bottles upside down if the lid seals well, inside your pack."
- H21 · belay_device/wet_or_frozen · steps[4] · applied: "...around both strands; add a wrap on icy rope."; UKC and REI "How to Tie Climbing Knots, Hitches and Bends" (re-opened: more wraps, tighter grip) cited. Neither card source mentions icy rope (needs a source check).

#### V: voice, schema and routing

- V1 · repair_kit · use, common_mistakes[0] · applied as proposed (merged with H1).
- V2 · avalanche_gear/loose · spoken_summary, do_not[0] · applied: "Otherwise" separates the burial branch (with H14's "with signal"); do_not "Do not set off into avalanche terrain with a probe or shovel that won't lock."; "set off into" is now also used in avalanche_gear/not_working, broken and lost.
- V3 · belay_device/not_working · steps[0], do_not[0] · applied as proposed.
- V4 · rope/not_working · steps[0], steps[2], steps[3] · applied as proposed.
- V5 · rope/not_working · spoken_summary · applied through H12: the too-short case is now spoken. H12's wording was taken because it keeps the single-strand ban in the voice instead of voicing prusiking up as an option; prusiking up both strands stays on screen.
- V6 · backpack/lost · steps[3], turn_back_if, sources · applied, with "axe" added to the checklist (merged with H9).
- V7 · prusik_cord/loose · steps, do_not, spoken_summary · applied as proposed (7 steps).
- V8 · crampon/loose · turn_back_if[2], sources · applied, reworded: "...: anchor yourself if you can and call Rega 1414 or 112." (the climber may not be anchored yet); Rega page added (with H7).
- V9 · rope/loose · turn_back_if[0], sources · applied as proposed (merged with H6).
- V10 · belay_device/not_working · spoken_summary · applied, reworded to match V3: "If hair, clothing or a sling jams your device, keep your brake hand on until your autoblock holds you, then ease it out slowly. If an assisted-braking device won't lock, keep your brake hand on." Cutting stays on screen only.
- V11 · crampon/loose · do_not, hint · applied: the welt rule is added and the README hint changed.
- V12 · phone/not_working · steps, uncertainty, sources, hint · applied as proposed: warm and charge merged, touch step added, the cold-charging line moved to the uncertainty, Apple screen page added, README hint changed.
- V13 · belay_device/broken, rope/broken · uncertainty, hint · applied as proposed; README hint added.
- V14 · ski_binding · title, hint · applied after the merge: "Ski and binding" (id unchanged); the enum description is a router-lane open item.
- V15 · avalanche_gear · title, hint · applied after the merge: "Avalanche gear (transceiver, probe, shovel, airbag)"; README hint changed; the enum description is a router-lane open item.
- V16 · stopper_knot · steps[3], steps[4], common_mistakes[4] · applied: step 4 as proposed; step 5 in H11's wording ("leaving a tail"), because no opened page says "long"; the tail mistake removed (H11) instead of replaced by "A short tail."
- V17 · avalanche_gear/not_working · steps[2] · applied, merged with H13.
- V18 · avalanche_gear/not_working · turn_back_if · applied; the same trigger is also in avalanche_gear/wet_or_frozen and damaged.
- V19 · crampon/lost, broken, damaged · spoken_summary, steps · applied, combined with H8.
- V20 · carabiner/loose · steps[0] · applied as proposed.
- V21 · sling/loose · spoken_summary, steps[3], do_not[0] · applied: "water knot" throughout, and in the README hint.
- V22 · sling/loose · uncertainty · applied, reworded: "...The app has no specific advice yet for a sling sliding off a spike or horn."
- V23 · trekking_pole/lost · steps, sources, hint · applied as proposed (7 steps; Black Diamond pole instructions added; README hint changed).
- V24 · ski_binding/lost · uncertainty · applied as proposed.
- V25 · ice_axe/broken · steps[1] · applied as proposed; the leash alias is a router-lane open item.
- V26 · repair_kit links · techniques_used · applied to all 13 blocks named; the card is now linked from 17 blocks.
- V27 · rope/not_working · README hint · applied as proposed.
- V28 · boot/lost · steps[2] · applied through H18 (the first-aid pointer, more cautious than warming with body heat); REI Winter Camping was not re-opened.

### Other changes made for consistency (round 2)

- The burial step says "with signal" in all six `avalanche_gear` blocks (four of them through new field edits), and
  "set off into avalanche terrain" replaces "enter" in the `do_not` lines of `avalanche_gear` not_working, broken and
  lost, as V2 asked for loose.
- "Avalanche terrain cuts off your way back: stay put and call Rega 1414 or 112." is a turn-back trigger in
  `avalanche_gear` not_working, wet_or_frozen and damaged; broken, lost and loose give the same advice as a step.
- The stopper step is the same in every `belay_device` block that has one (lost, broken, damaged, wet_or_frozen,
  loose).
- `harness.not_working` steps 4 and 7 no longer rely on being clipped in or anchored (H2).
- The README counts, coverage table, `no_reliable_substitute` list, hints, editorial calls, gaps, technique list and
  source list were updated from the merged JSON; the lookup rules were not touched.

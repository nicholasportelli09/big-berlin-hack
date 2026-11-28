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

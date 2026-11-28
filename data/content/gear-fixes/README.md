# Gear fixes pack (Summit)

Temporary fixes and substitutes for broken, lost or failing mountaineering equipment. The app serves it through
`get_gear_fix(item, problem)`. The on-device model only picks `item` and `problem`; the text in this pack is the
advice that is read aloud and shown, so it is written to be strict.

**Status: draft.** Every entry has `"reviewed_by_expert": false`. A mountain guide or similar professional should
check it before anyone relies on it. Pack version `2026-11-28`, sources opened on 2026-11-27. Six more sources were
opened on 2026-11-28 while the review fixes were applied; `REVIEW.md` lists every change. Round 2 (also 2026-11-28)
added 32 item/problem entries and the `stopper_knot` and `repair_kit` cards, citing 25 more pages opened that day. Two
reviewers checked it; the "Round 2 additions (2026-11-28)" section of `REVIEW.md` lists every round-2 change.

## Files

| File | What it is |
| --- | --- |
| `gear_fixes.json` | The pack the app reads (`"pack": "gear_fixes"`). |
| `gear_fixes.md` | The same content laid out for human review. It was generated from the JSON; if you edit the JSON by hand, the Markdown goes stale. |
| `README.md` | This file. |
| `REVIEW.md` | The 2026-11-28 review: open items, gaps to source next, and one line per reviewer issue saying what changed or why it was skipped. Its last section, "Round 2 additions (2026-11-28)", does the same for round 2 and lists every new entry, edit and card. |

## Counts

- 25 items (every item id in the `get_gear_fix` enum) and 123 item/problem entries.
- 101 entries give a field fix; 22 are `"status": "no_reliable_substitute"`; 0 are `"status": "no_reliable_source"`.
- 13 techniques: the 8 required ones plus `klemheist_knot`, `autoblock`, `hasty_harness`, `stopper_knot` and `repair_kit`, which fixes use.
- 93 distinct source pages from 32 publishers (37 publisher names: BMC, MSR, the American Alpine Institute, The Mountaineers and UIAA each appear under two). Every URL was opened with WebFetch while writing (2026-11-27), reviewing or adding round 2 (2026-11-28); none were guessed.

## How the app should look things up

1. Find the entry whose `id` equals `item`, then read `problems[problem]`.
2. If that item has no entry for that problem, fall back to `entries[id == "other"].problems[problem]`.
   `other` has all six problems. Its title is "Other gear (general approach)", so show it that way, and the user
   knows the advice is general.
3. Read `spoken_summary` aloud. Show `steps`, `do_not`, `turn_back_if`, `uncertainty`, the `sources` (title,
   publisher, URL, accessed date) and the entry's `source_checked` date.
4. If `status` is `no_reliable_substitute`, say so clearly: no reliable field substitute exists, and the
   steps are about retreating, staying put or calling for help.
5. `techniques_used` holds ids from the top-level `techniques` array. Show those as how-to cards. Each has
   `title`, `use`, `steps`, `common_mistakes` and `sources`.

Problem ids: `broken`, `lost`, `loose`, `wet_or_frozen`, `not_working`, `damaged`.

Suggested hints for the tool description, so the model picks the right problem:

- snapped or cracked through: `broken`. A snapped boot lace is `boot.broken`; a stuck zipper is `jacket_clothing.broken`.
- dropped, left behind or blown away: `lost`. A tent blown away is `tent.lost`; no shelter at all is `shelter.lost`; ran out of water is `water.lost`.
- slipping, coming off, won't stay tight or doesn't fit: `loose`. Covers crampons (including crampons that don't fit the boot), harness buckles, helmet fit, trekking pole locks, tent anchors in snow and binding screws.
- iced up, soaked, balling up or fogged: `wet_or_frozen`. Balling crampons, frozen carabiner gates, wet gloves, fogged goggles (`eyewear.wet_or_frozen`), frozen bottles.
- won't work, won't stick, won't light or won't close: `not_working`. A frozen water filter is `water.not_working`; skins not sticking are `skins.not_working`.
- torn, cut, frayed, dented, delaminating or leaking: `damaged`. A peeling boot sole is `boot.damaged`; a leaking gas stove is `stove.damaged`.

Item hints added in round 2 (from the writers' notes, with the reviewers' routing fixes):

**Rope, belay and harness**

- a stuck or jammed abseil rope, a rope that won't pull down or won't reach the next anchor: `rope.not_working`.
- a stuck or jammed rope or belay device that is not cut or cracked: `rope.not_working` or `belay_device.not_working`, not `broken`; `rope.broken` and `belay_device.broken` point there on screen.
- a tie-in knot that has loosened, or slack rope between people on a glacier: `rope.loose`.
- a prusik that slips on the rope: `prusik_cord.loose` (same core as `prusik_cord.not_working`); a snapped prusik loop or one whose knot came apart: `prusik_cord.broken`.
- rope running too fast or slipping through the belay or abseil device: `belay_device.loose`; a wet, icy or freezing rope in the device: `belay_device.wet_or_frozen`.
- hair, clothing or a sling jammed in the device, or an assisted-braking device that won't lock: `belay_device.not_working`.
- a screwgate that keeps unscrewing: `carabiner.loose`; a loosening water knot on a sling: `sling.loose`.
- a harness buckle that won't stay closed: `harness.not_working`; a helmet strap or buckle that won't close: `helmet.not_working` (both `no_reliable_substitute`).

**Snow, ice and ski**

- crampons that won't go on or won't clip shut: `crampon.not_working`; crampons that don't fit the boot: `crampon.loose` (the tool maps "does not fit" to `loose`). Both carry the welt rule.
- a loose ice-axe head, pick, adze or spike, or a slipping or snapped leash: `ice_axe.loose`. A snapped leash sent to `ice_axe.broken` is pointed there too.
- a lost ski (came off in deep snow, or slid away at a transition): `ski_binding.lost`; a snapped ski: `ski_binding.broken`; a cracked, bent or pulling-out binding: `ski_binding.damaged`. The entry is titled "Ski and binding".
- lost or forgotten skins: `skins.lost`; skins sliding back or a peeling tip or tail: `skins.loose`; a torn skin or glue coming off in patches: `skins.damaged`.
- an avalanche probe or shovel that won't lock or keeps slipping: `avalanche_gear.loose`; an avalanche airbag pack that won't arm: `avalanche_gear.not_working`, not `backpack`.
- a lost boot or liner: `boot.lost`; laces, strap ends or gaiters catching crampon points: `boot.loose`.
- a lost trekking pole or a lost basket: `trekking_pole.lost`; a stiff pole lever: `trekking_pole.not_working`.

**Camp, clothing and phone**

- a smashed or cracked phone screen: `phone.damaged`; a touch screen that won't respond: `phone.not_working` or `phone.damaged` (both cover it).
- no phone signal: `phone.not_working` (dial 112, then satellite texting; the emergency pack's no-signal content has more).
- an igniter that won't spark: `stove.not_working`; a cold or frozen gas canister, or wet matches: `stove.wet_or_frozen`; forgot the stove or ran out of fuel: `stove.lost`.
- a dripping, frosted or sagging bivvy bag or group shelter: `shelter.wet_or_frozen`.
- a cracked tent pole: `tent.damaged` (same splint as `tent.broken`); a frozen tent door zip: `tent.wet_or_frozen`.
- boots frozen overnight: `boot.wet_or_frozen`; cold hands inside gloves: `gloves.not_working`.
- a cracked lens: `eyewear.damaged`; a snapped glasses arm: `eyewear.broken`.
- a jacket or hat blown away: `jacket_clothing.lost`; a dropped pack sliding away: `backpack.lost`; a cracked headlamp or loose battery door: `headlamp.damaged`.

## Coverage

`fix` = field fix given. `NRS` = `no_reliable_substitute`. `-` = not covered, so the app falls back to `other`.

| item | broken | lost | loose | wet_or_frozen | not_working | damaged |
| --- | --- | --- | --- | --- | --- | --- |
| `crampon` | NRS | NRS | fix | fix | fix | NRS |
| `ice_axe` | NRS | NRS | fix | - | - | NRS |
| `trekking_pole` | fix | fix | fix | - | fix | fix |
| `harness` | NRS | NRS | fix | - | NRS | NRS |
| `rope` | NRS | NRS | fix | fix | fix | NRS |
| `carabiner` | fix | fix | fix | fix | fix | fix |
| `belay_device` | fix | fix | fix | fix | fix | fix |
| `prusik_cord` | fix | fix | fix | fix | fix | fix |
| `sling` | fix | fix | fix | - | - | fix |
| `boot` | fix | NRS | fix | fix | - | fix |
| `gloves` | - | fix | - | fix | fix | fix |
| `eyewear` | fix | fix | - | fix | - | fix |
| `headlamp` | fix | fix | - | fix | fix | fix |
| `backpack` | fix | fix | - | - | - | fix |
| `tent` | fix | fix | fix | fix | - | fix |
| `stove` | fix | fix | - | fix | fix | fix |
| `skins` | fix | fix | fix | fix | fix | fix |
| `ski_binding` | fix | fix | fix | fix | fix | fix |
| `jacket_clothing` | fix | fix | - | fix | - | fix |
| `shelter` | - | fix | - | fix | - | fix |
| `water` | - | fix | - | fix | fix | - |
| `phone` | fix | fix | - | fix | fix | fix |
| `helmet` | NRS | NRS | fix | - | NRS | NRS |
| `avalanche_gear` | NRS | NRS | NRS | fix | fix | NRS |
| `other` | fix | fix | fix | fix | fix | fix |

## Rules this pack follows

- The words "safe", "safely" and "safety" never appear in app text. Only source titles contain them.
- `spoken_summary` is at most 2 sentences and 40 words. In it, phone numbers are written digit by digit,
  as "call Rega on 1 4 1 4 or 1 1 2" (SCHEMA rule 6), and each digit counts as a word. Screen text keeps "call Rega 1414 or 112".
- `steps` has 3 to 7 short imperative sentences, each under 20 words.
- Every problem has `do_not`, `turn_back_if`, `uncertainty`, at least one source and `techniques_used`.
- Every fix is temporary. Fixes include a test or check step where there is something to test, and the pack `disclaimer` says
  to test every fix before trusting it and to turn back or descend if it does not hold.
- Text is paraphrased from the sources; no passage is copied beyond a short phrase.
- Every item entry has `"source_checked": "2026-11-27"` and `"reviewed_by_expert": false`.
- A build-time validator checked word and sentence limits, step counts, forbidden words, how numbers are written,
  that every technique id exists, and that every URL is on the list of pages actually opened.

## Editorial calls (please review)

1. **Life-critical gear** (harness, rope, belay device, carabiners in the belay chain, crampons on steep ground,
   helmet, avalanche transceiver, probe and shovel) only gets improvised methods that a reputable source documents:
   - A lost, broken or damaged belay device becomes a Munter hitch on a locking HMS carabiner (REI, Mammut,
     Animated Knots), with the brake hand always on the rope and the brake strand on the spine side, never across the
     gate (Mammut, The Mountaineers). On a doubled abseil both strands go through the hitch, as REI says for a device
     (a Munter-specific source is still an open item); both rope ends get a stopper knot and an autoblock backs it up (REI).
     Each belay-device entry ends with calling Rega if nobody can tie the hitch.
   - Two non-lockers with gates opposite and opposed replace a missing locker only at an anchor master point
     (American Alpine Institute), never for a belay device, an abseil or a Munter hitch.
   - A damaged rope section is isolated in an alpine butterfly (Animated Knots). `rope.damaged` is now
     `no_reliable_substitute`: the rope is used only to get down, then retired, or cut if the damage is near an end
     (Edelrid, Mammut).
   - A lost harness becomes a hasty harness from about 6 m of webbing, for an emergency lower only and only if the user
     has practised it (Animated Knots). The entry still carries `no_reliable_substitute`.
   - These entries are `no_reliable_substitute` and tell the user to turn back, stay put or call Rega:
     `crampon.broken`, `crampon.lost`, `crampon.damaged`, `ice_axe.broken`, `ice_axe.lost`, `ice_axe.damaged`, `harness.broken`, `harness.lost`, `harness.not_working`, `harness.damaged`, `rope.broken`, `rope.lost`, `rope.damaged`, `boot.lost`, `helmet.broken`, `helmet.lost`, `helmet.not_working`, `helmet.damaged`, `avalanche_gear.broken`, `avalanche_gear.lost`, `avalanche_gear.loose`, `avalanche_gear.damaged`.
   - Fit problems (`harness.loose`, `helmet.loose`, `crampon.loose`) are covered, because the sources give fitting steps; these are not substitutes.
   - Round 2 added `harness.not_working` (a buckle that won't stay closed) and `helmet.not_working` (a strap or buckle
     that won't close) as `no_reliable_substitute`: re-thread or refit it, and if it still won't close, don't climb,
     abseil or lower on the harness, and plan as if the helmet were missing. `boot.lost` and `avalanche_gear.loose` are
     `no_reliable_substitute` too.
   - Rope and belay-device jams (`rope.not_working`, `belay_device.not_working`): the brake hand stays on until the
     autoblock is holding, nobody prusiks up a single stuck strand, and leading back up on the free end is for mid-route
     only, belayed and only if practised (UKC, American Alpine Club). Before anyone abseils or is lowered, every free rope
     end gets a stopper knot (`stopper_knot` card).
2. **Gaps are left out, not marked `no_reliable_source`.** No item/problem pair that lacked a source got made-up
   text. Those pairs are simply missing, so the app falls back to `other`. That is why there are 0 `no_reliable_source` entries.
3. **Ice axe** `lost`, `broken` and `damaged` are `no_reliable_substitute`, although the axe is not on the life-critical
   list above: the sources say trekking poles are poor tools for self-arrest, and a cracked, bent or loose axe should not
   be used. Round 2 added `ice_axe.loose` with the same rule: if the head, pick, adze or spike moves, the axe is not
   trusted for self-arrest or anchors. Only a broken or slipping leash is replaced, with 5 to 7 mm cord tied through the
   head (REI), and never used in an anchor (Grivel). `ice_axe.broken` now says a snapped leash alone is not a broken axe.
4. **Ski binding** `broken`: guide services document lashing the boot to the ski with wire, a hose clamp or ski straps.
   The entry warns that a lashed binding cannot release, and says to ski gently or walk. Round 2: if the ski itself
   snaps, get down on the other ski or on foot (American Alpine Institute trip report); no splint is given, because no
   opened page describes one. `ski_binding.damaged` uses the same lashing only to get out. The entry is retitled "Ski and
   binding" (id unchanged), because it now also covers a lost or snapped ski.
5. **Avalanche shovel**: WildSnow's tent-stake splint for a broken shaft is mentioned with "don't count on it".
   The status stays `no_reliable_substitute`.
6. REI's **tent-pole splint** (a sleeve, or a stake taped alongside the break) is also used for broken or cracked trekking poles.
7. A few `do_not` lines are conservative cautions that follow from a source's warning but are not stated by it word for word.
   For example, "Do not warm a gas canister with a flame or a hot surface" follows from MSR's warning about overheating canisters.
   The 2026-11-28 fixes added a few more, each listed in `REVIEW.md` for a check: what to do if a leaking stove catches
   fire, calling Rega for anyone confused or hard to wake near a stove, not trusting a taped sole's grip, not cutting
   rescue cord for a lace, digging out drifting snow around a tent, treating a frozen filter that has no integrity test as
   broken, and testing a hasty harness while still anchored. Round 2 added more, each listed in the round-2 section of
   `REVIEW.md`: never prusik up a single stuck strand; lead back up on the free end only if practised; cut nothing near the
   rope, the autoblock or your harness; don't walk on snow, ice or rock in socks or a liner alone; don't use an ice-axe
   leash to hold your weight; a failed airbag check means staying out of avalanche terrain; knock snow and ice off crampon
   welts and bindings; never chase a sliding pack or blown-away clothing onto risky ground; keep wearing glasses whose
   cracked lens still covers the eye; wear the shell over insulation under shelter drips; and call Rega if fingers feel
   hard, as the first-aid pack's frostbite advice says.
8. `tent.lost` reuses the bivouac advice from `shelter.lost`. Both, and the `headlamp` entries, now say to get out of
   the wind where nothing can fall on you, and to stay roped on a glacier and anchored on a ridge or steep ground
   (SAC/BFU leaflet). The stove carbon monoxide warnings (BMC, American Alpine Institute) also appear in `water.lost`,
   because melting snow in a tent is the classic carbon monoxide case. Round 2 added a snow trench to `shelter.lost` and
   `tent.lost` (WildSnow), as in the hazards pack's bivouac advice; a snow-cave method still needs a source. The stove
   carbon monoxide step now says to get everyone into fresh air and turn the stove off, in the first-aid pack's order.
9. Phone fixes follow Apple Support, since Summit is an iPhone app.
10. Two URLs keep a `?scope=anon` query (Backpacker, Climbing), because that is exactly the form that was opened.
11. `no_reliable_substitute` entries cite the pages on inspecting and retiring that item. Their turn-back advice
    follows this pack's rule for life-critical gear, not a single quoted line.
12. Where turning back may be impossible (no way to abseil, a rope too short, a burial, someone very cold or hurt),
    the steps end with calling Rega 1414 or 112. Every block that names Rega cites the Rega alarm page. Round 2 added
    Rega lines to `water.lost`, `gloves.wet_or_frozen` and `boot.wet_or_frozen`, and, where reviewers found a block that
    could leave someone stuck, to `rope.loose`, `crampon.loose`, `boot.lost` and the `avalanche_gear` blocks whose way
    back may cross avalanche terrain. In all six `avalanche_gear` blocks the burial step now reads "Someone buried? With
    signal, call Rega 1414 or 112; then phones fully off and search at once.", as in the emergency pack's
    avalanche-burial advice.
13. The six `other` fallbacks start their spoken summary with "General advice:", so the user hears that the advice is not
    specific to their item, and their `do_not` lists name all gear that holds weight or a fall. Reviewers also proposed a
    separate `no_reliable_substitute` fallback for life-critical items and changes to the lookup rules and hints above.
    Those belong to the app and router lane (`shared/tools.json`), so they are open items in `REVIEW.md`; this file's
    lookup rules are unchanged.
14. **Round 2 calls** (2026-11-28):
    - The `repair_kit` card says what a small kit holds and which fixes use each item. It is never for gear that holds
      your weight or a fall, or for crampons, ice axe, helmet or avalanche gear (both reviewers asked; the broader list
      was taken). It is linked from the 17 blocks that use kit items.
    - `avalanche_gear` now also covers the airbag (Backcountry Access trailhead check, Mammut) and probe and shovel
      assembly (Mammut, PIEPS); any failed check means staying out of avalanche terrain. The entry is retitled "Avalanche
      gear (transceiver, probe, shovel, airbag)" (id unchanged). Its `do_not` lines say "set off into avalanche terrain"
      rather than "enter", so a searcher already on the debris is not told to stop.
    - Without crampons, `crampon.lost`, `crampon.broken` and `crampon.damaged` keep to easy, low-angle ground with nothing
      dangerous below, and off hard snow and ice (REI, BMC); "only on soft snow" would have ruled out easy rock and paths.
    - Stove lighting order: with a piezo igniter, open the gas just enough to hear it flow, then press the igniter at once
      (MSR support page); with a match or lighter, close the gas, hold the flame at the burner, then open the gas (MSR
      PocketRocket Deluxe instructions). Never light a stove whose gas was left running.
    - The belay-device friction tricks (the grooved side, two large lockers) are worded for tube devices only. VDiff
      Climbing, which names no author, is the only page behind the two-locker trick, and the UKC article's author is a
      trainee British Mountain Guide; both are flagged for the expert check.
    - Transceiver search: phones fully off (not flight mode) or more than 10 m away; other electronics at least 20 cm away
      when sending (UIAA, as in the emergency pack).

## Gaps and limits

- **Not covered** (the app falls back to `other`): `ice_axe.wet_or_frozen`, `ice_axe.not_working`, `trekking_pole.wet_or_frozen`, `harness.wet_or_frozen`, `sling.wet_or_frozen`, `sling.not_working`, `boot.not_working`, `gloves.broken`, `gloves.loose`, `eyewear.loose`, `eyewear.not_working`, `headlamp.loose`, `backpack.loose`, `backpack.wet_or_frozen`, `backpack.not_working`, `tent.not_working`, `stove.loose`, `jacket_clothing.loose`, `jacket_clothing.not_working`, `shelter.broken`, `shelter.loose`, `shelter.not_working`, `water.broken`, `water.loose`, `water.damaged`, `phone.loose`, `helmet.wet_or_frozen`.
- Most of those pairs rarely make sense (a loose phone, a broken water supply). The ones most worth sourcing next are
  `harness.wet_or_frozen` (a frozen buckle), `boot.not_working` (a touring boot stuck in walk or ski mode) and
  `trekking_pole.wet_or_frozen` (a frozen pole section). Inside covered entries, the round-2 writers still lack sources
  for ski crampons, a splint for a snapped ski, a binding that won't let the boot out, ski brakes, a sling harness, a
  snow-cave method, socks as mittens, and the crampon fit details in `REVIEW.md` (A19).
- `REVIEW.md` has the reviewers' list of gaps to source next (2026-11-28), with priorities, and its round-2 section
  lists what is still open. Round 1 added no item/problem entries; round 2 added 32.
- **Techniques**: `overhand_on_a_bight` is included as required, but no fix uses it yet.
- **Nothing is expert-reviewed.** Treat the pack as a draft.
- Petzl technical-tip pages came back empty when fetched, so Petzl is cited only through one news article (cold-weather headlamp tips).
- Web fetching was rate-limited (a shared hourly budget), so fewer sources could be opened than planned. Most sources are
  US or UK pages (REI, BMC, American Alpine Institute, Animated Knots, manufacturers). Swiss and German sources: Rega
  (raising the alarm), the SAC/BFU leaflet "Technik und Taktik Hochtouren" (German) and the German Alpine Club's
  emergency page (German).
- `get_gear_fix` was not yet in `shared/tools.json` in the local checkout when this pack was written.
  Check the enum there against the ids above before wiring it up. Round 2 asks the router lane to describe
  `ski_binding` as "ski or ski binding" and `avalanche_gear` as including the airbag, and to send an ice-axe leash
  problem to `ice_axe.loose` (open items in `REVIEW.md`).

## Techniques

- `munter_hitch`: Munter hitch (Italian or HMS hitch) (used by fixes; sources: Animated Knots by Grog, Mammut, REI Co-op Expert Advice, The Mountaineers)
- `prusik_knot`: Prusik knot (used by fixes; sources: Animated Knots by Grog, REI Co-op Expert Advice)
- `double_fishermans`: Double fisherman's bend (used by fixes; sources: Animated Knots by Grog, REI Co-op Expert Advice)
- `alpine_butterfly`: Alpine butterfly loop (used by fixes; sources: Animated Knots by Grog, REI Co-op Expert Advice)
- `figure_eight_follow_through`: Figure eight follow-through (used by fixes; sources: Animated Knots by Grog, REI Co-op Expert Advice)
- `clove_hitch`: Clove hitch (used by fixes; sources: Animated Knots by Grog, REI Co-op Expert Advice)
- `girth_hitch`: Girth hitch (used by fixes; sources: Animated Knots by Grog, REI Co-op Expert Advice)
- `overhand_on_a_bight`: Overhand on a bight (not used by any fix yet; sources: REI Co-op Expert Advice)
- `klemheist_knot`: Klemheist knot (used by fixes; sources: Animated Knots by Grog, British Mountaineering Council (BMC), REI Co-op Expert Advice)
- `autoblock`: Autoblock (friction hitch abseil backup) (used by fixes; sources: REI Co-op Expert Advice)
- `hasty_harness`: Hasty harness (emergency webbing seat) (used by fixes; sources: Animated Knots by Grog)
- `stopper_knot`: Stopper knot (barrel knot in each rope end) (used by fixes; sources: American Alpine Club (Accidents in North American Mountaineering), American Alpine Institute, Animated Knots by Grog, British Mountaineering Council (BMC), hosted by Mountain Training, Fachgruppe Sicherheit im Bergsport (SAC, Swiss Mountain Guides Association, BFU and partners), REI Co-op Expert Advice)
- `repair_kit`: Small repair kit (what to carry and how to use it) (used by fixes; sources: Alpine Ascents International, Backpacker, Baker Mountain Guides, MSR (Cascade Designs), REI Co-op Expert Advice, St. Elias Alpine Guides, WildSnow (Louis Dawson))

## Source pages

- Alpine Ascents International: "A guide to Carabiners" <https://www.alpineascents.com/blog/gear/a-guide-to-carabiners/> (accessed 2026-11-27)
- Alpine Ascents International: "What to Keep in your Backcountry Repair Kit" <https://www.alpineascents.com/blog/what-to-keep-on-your-backcountry-repair-kit/> (accessed 2026-11-27)
- American Alpine Club (Accidents in North American Mountaineering): "Know the Ropes: Rappelling (Rob Hess, IFMGA mountain guide, 2012)" <https://publications.americanalpineclub.org/articles/13201200200/Know-the-Ropes-Rappelling> (accessed 2026-11-28)
- American Alpine Institute: "Carbon Monoxide Poisoning in Tents" <https://www.alpineinstitute.com/carbon-monoxide-poisoning-in-tents/> (accessed 2026-11-27)
- American Alpine Institute: "Knots for Rappelling (Jason D. Martin, 2022)" <https://www.alpineinstitute.com/knots-for-rappelling/> (accessed 2026-11-28)
- American Alpine Institute: "Manage Your Gloves and Mittens in the mountains" <https://www.alpineinstitute.com/manage-your-gloves-and-mittens-in-the-mountains/> (accessed 2026-11-27)
- American Alpine Institute: "Non-Lockers vs. Lockers at the Powerpoint" <https://www.alpineinstitute.com/non-lockers-vs-lockers-at-the-powerpoint/> (accessed 2026-11-27)
- American Alpine Institute: "Staying Dry on the Mountain" <https://www.alpineinstitute.com/articles/expert-tips/staying-dry-on-the-mountain> (accessed 2026-11-28)
- American Alpine Institute: "The Bivy Kit" <https://www.alpineinstitute.com/the-bivy-kit/> (accessed 2026-11-27)
- American Alpine Institute (The Equipment Shop blog): "Trip Report: Being prepared for Plan B" <https://shop.alpineinstitute.com/blogs/equipment-shop-blog/trip-report-being-prepared-for-plan-b> (accessed 2026-11-28)
- Animated Knots by Grog: "Alpine Butterfly Loop" <https://www.animatedknots.com/alpine-butterfly-loop-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Clove Hitch (Rope End Method)" <https://www.animatedknots.com/clove-hitch-knot-rope-end> (accessed 2026-11-27)
- Animated Knots by Grog: "Double Fisherman's Bend" <https://www.animatedknots.com/double-fishermans-bend-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Double Overhand Stopper" <https://www.animatedknots.com/double-overhand-stopper-knot> (accessed 2026-11-28)
- Animated Knots by Grog: "Figure 8 Follow Through Loop" <https://www.animatedknots.com/figure-8-follow-through-loop-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Girth Hitch" <https://www.animatedknots.com/girth-hitch-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Hasty Harness" <https://www.animatedknots.com/hasty-harness-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Munter Mule Combination Hitch" <https://www.animatedknots.com/munter-mule-combination-hitch-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Prusik Knot" <https://www.animatedknots.com/prusik-knot> (accessed 2026-11-27)
- Apple Support: "If the screen isn't working on your iPhone or iPad" <https://support.apple.com/en-us/102567> (accessed 2026-11-28)
- Apple Support: "If you see a liquid-detection alert on your iPhone" <https://support.apple.com/en-ch/102643> (accessed 2026-11-27)
- Apple Support: "If your iPhone or iPad gets too hot or too cold" <https://support.apple.com/118431> (accessed 2026-11-27)
- Apple Support: "Use Emergency SOS via satellite on your iPhone" <https://support.apple.com/en-euro/101573> (accessed 2026-11-28)
- Backcountry Access (BCA): "How to perform a sled safety equipment trailhead check" <https://backcountryaccess.com/en-us/blog/p/how-to-perform-sled-safety-equipment-trailhead-check> (accessed 2026-11-28)
- Backpacker: "How to Fix Hiking Boots and Shoes" <https://www.backpacker.com/skills/how-to-repair-hiking-boots/?scope=anon> (accessed 2026-11-27)
- Baker Mountain Guides: "Repair Kits for Backcountry Skiing" <https://www.bakermountainguides.com/?p=6270> (accessed 2026-11-27)
- Black Diamond Equipment: "How to Choose a Carabiner" <https://eu.blackdiamondequipment.com/blogs/stories/how-to-choose-a-carabiner> (accessed 2026-11-27)
- Black Diamond Equipment: "How to Repair Climbing Skins on the Skin Track" <https://eu.blackdiamondequipment.com/blogs/stories/how-to-repair-climbing-skins-on-the-skin-track> (accessed 2026-11-27)
- Black Diamond Equipment: "Trekking Poles (instructions)" <https://cdn.shopify.com/s/files/1/0014/3353/4525/files/BD-Notice-Technique-Trekking-Poles.pdf> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Belay and abseil devices for climbing" <https://services.thebmc.co.uk/belay-and-abseil-devices-for-climbing> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Camping stove safety: How to avoid carbon monoxide and fire risks" <https://www.thebmc.co.uk/camping-stove-safety-how-to-avoid-carbon-monoxide-and-fire-risks> (accessed 2026-11-28)
- British Mountaineering Council (BMC): "Crampons for mortals" <https://services.thebmc.co.uk/crampons-for-mortals> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Emergency equipment" <https://thebmc.co.uk/en/emergency-equipment> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Slings for climbers" <https://www.thebmc.co.uk/slings-for-climbers> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Stove danger: Heat exchanger pots warning" <https://services.thebmc.co.uk/stove-danger-heat-exchanger-pots-warning> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Walking boots, crampons and micro spikes" <https://thebmc.co.uk/en/walking-boots-crampons-micro-spikes> (accessed 2026-11-27)
- British Mountaineering Council (BMC), hosted by Mountain Training: "Belaying: get it right! and Abseiling: get it right! (leaflets, PDF)" <https://www.mountain-training.org/media/xapducov/bmc_belaying_and_abseiling.pdf> (accessed 2026-11-28)
- Cascade Designs (MSR) support: "A Leaky Canister Stove Is Extremely Dangerous — Here's What to Do." <https://support.cascadedesigns.com/hc/en-us/articles/42261904649235-How-to-troubleshoot-leaking-fuel-from-a-canister-stove> (accessed 2026-11-27)
- Cascade Designs (MSR) support: "Is my water filter safe to use if it freezes?" <https://support.cascadedesigns.com/hc/en-us/articles/42261813692691-Is-my-water-filter-safe-to-use-if-it-freezes> (accessed 2026-11-27)
- Cascade Designs (MSR) support: "The Piezo Ignitor on My MSR Canister Fuel Stove Stopped Working" <https://support.cascadedesigns.com/hc/en-us/articles/40646885763731-The-Piezo-Ignitor-on-My-MSR-Canister-Fuel-Stove-Stopped-Working> (accessed 2026-11-28)
- Climbing: "Want to Survive an Unplanned Bivy? Always Carry These 11 Essentials." <https://www.climbing.com/gear/the-10-essentials-survive-an-unplanned-bivy/?scope=anon> (accessed 2026-11-27)
- Edelrid: "Dangers for climbing ropes" <https://edelrid.com/ch-en/knowledge/knowledge-base/dangers-for-climbing-ropes> (accessed 2026-11-27)
- Edelrid: "Inspection, maintenance and repair of carabiners" <https://edelrid.com/ch-en/knowledge/knowledge-base/inspection-maintenance-and-repair-of-carabiners> (accessed 2026-11-27)
- Fachgruppe Sicherheit im Bergsport (SAC, Swiss Mountain Guides Association, BFU and partners): "Technik und Taktik Hochtouren (Merkblatt, 3rd edition 2024, German)" <https://www.bfu.ch/media/4nmpvai5/merkblatt_hochtouren_2024_de.pdf> (accessed 2026-11-28)
- German Alpine Club (DAV): "Notruf und Rettung in den Alpen (German)" <https://www.alpenverein.de/artikel/notruf-und-rettung-in-den-alpen_3802c636-0bd1-4f83-a33a-e9b266bd51d8> (accessed 2026-11-28)
- Grivel: "Crampons: general user instructions (leaflet IS_CramponGeneral)" <https://grivel.com/cdn/shop/files/IS_CramponGeneral_D_A3.pdf> (accessed 2026-11-27)
- Grivel: "Ice axe: info book and user instructions (leaflet IS_IceAxeGeneral)" <https://cdn.shopify.com/s/files/1/0030/4044/4451/files/IS_IceAxeGeneral_A.pdf> (accessed 2026-11-27)
- Last Frontier Heliskiing (Vince Shuley): "4 Easy Backcountry repair tips" <https://www.lastfrontierheli.com/backcountry-repair-tips> (accessed 2026-11-28)
- Mammut: "Avalanche kit: the essentials at a glance" <https://www.mammut.com/dk/en/stories-guides/avalanche-kit-the-essentials-at-a-glance-video-and-more> (accessed 2026-11-28)
- Mammut: "Carabiners for climbing: Everything you need to know" <https://www.mammut.com/ch/en/stories-guides/carabiners-for-climbing-everything-you-need-to-know> (accessed 2026-11-27)
- Mammut: "Climbing Helmets (Mammut help centre)" <https://help.mammut.com/en_us/article/09d2fa-climbing-helmets> (accessed 2026-11-27)
- Mammut: "Ropes (Mammut help centre)" <https://help.mammut.com/en/article/a65324> (accessed 2026-11-27)
- Marker: "Pin Bindings - Pay Attention to This" <https://markerbindings.com/en-us/blog/p/pin-bindings-pay-attention-to-this> (accessed 2026-11-27)
- Metolius Climbing: "Belay/Rappel Device (BRD) instructions (#91008, Rev. 02/11)" <https://www.metoliusclimbing.com/pdf/BRD-Instructions.pdf> (accessed 2026-11-28)
- MSR (Cascade Designs): "PocketRocket Deluxe stove: instructions (leaflet 33-266-5, PDF)" <https://cascadedesigns.com/cdn/shop/files/33-266-5_PR_Deluxe_Instructions.pdf> (accessed 2026-11-28)
- MSR (Cascade Designs): "Stoves 101: How to Get the Most Out of Your Fuel Canisters" <https://cascadedesigns.com/blogs/msr-gear-guides/stoves-101-how-to-get-the-most-out-of-your-fuel-canisters> (accessed 2026-11-27)
- MSR (Cascade Designs): "The MSR Stove Maintenance Guide" <https://cascadedesigns.com/blogs/msr-gear-guides/msr-stove-maintenance-guide> (accessed 2026-11-27)
- Outside Bozeman (Phil Knight): "Survival with Style" <https://outsidebozeman.com/training/skills-safety/survival-style> (accessed 2026-11-28)
- Petzl: "Cold Weather Headlamp Tips" <https://www.petzl.com/INT/en/Sport/News/2018-12-12/Cold-Weather-Headlamp-Tips> (accessed 2026-11-27)
- PIEPS: "Powder ahead: be ready in seven steps" <https://www.pieps.com/en/2023/10/09/powder-ahead-be-ready-in-seven-steps/> (accessed 2026-11-28)
- REI Co-op Expert Advice: "Backpacking Repair Kit Checklist" <https://www.rei.com/learn/expert-advice/repair-kit-checklist.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "Caring for Your Carabiners" <https://www.rei.com/learn/expert-advice/caring-for-your-carabiners.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "Cold-Weather Hiking Tips" <https://www.rei.com/learn/expert-advice/cold-weather-hiking.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Belay: Rock Climbing Basics" <https://www.rei.com/learn/expert-advice/belay> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose a Backpacking Stove" <https://www.rei.com/learn/expert-advice/backpacking-stove.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Choose an Ice Axe" <https://www.rei.com/learn/expert-advice/ice-axe.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Choose and Use an Avalanche Transceiver" <https://www.rei.com/learn/expert-advice/avalanche-transceiver.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose Bivy Sacks" <https://www.rei.com/learn/expert-advice/bivy-sack.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Choose Carabiners" <https://www.rei.com/learn/expert-advice/carabiners.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose Climbing Harnesses" <https://www.rei.com/learn/expert-advice/climbing-harness.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Choose Climbing Helmets" <https://www.rei.com/learn/expert-advice/climbing-helmet.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose Crampons" <https://www.rei.com/learn/expert-advice/crampons-snow-ice-climbing.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Fix a Tent Pole" <https://www.rei.com/learn/expert-advice/how-to-fix-a-tent-pole.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Keep Your Goggles from Fogging Up" <https://www.rei.com/learn/expert-advice/how-to-keep-goggles-from-fogging-up.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Keep Your Hands Warm" <https://www.rei.com/learn/expert-advice/how-to-keep-hands-warm.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Rappel: Climbing Skills" <https://www.rei.com/learn/expert-advice/how-to-rappel.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Repair a Tent" <https://www.rei.com/learn/expert-advice/tent-repair-how-to.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Tie Climbing Knots, Hitches and Bends" <https://www.rei.com/learn/expert-advice/climbing-knots.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Use Crampons" <https://www.rei.com/learn/expert-advice/how-to-use-crampons.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "When to Retire Climbing Gear" <https://www.rei.com/learn/expert-advice/when-to-retire-climbing-gear.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "Winter Camping Basics" <https://www.rei.com/learn/expert-advice/winter-camping.html> (accessed 2026-11-27)
- St. Elias Alpine Guides: "Tech Tip: Backcountry Repair Kit" <https://www.steliasguides.com/blog/tech-tip-backcountry-repair-kit/> (accessed 2026-11-27)
- Swiss Air-Rescue Rega: "How to raise the alarm correctly" <https://rega.ch/en/news/news-from-the-world-of-rega/detail/how-to-raise-the-alarm-correctly> (accessed 2026-11-27)
- The Mountaineers: "Almost Toast - Munter Rappel Goes Bad" <https://mountaineers.org/blog/almost-toast-munter-rappel-goes-bad> (accessed 2026-11-28)
- The Mountaineers, Everett Branch: "Axe versus Trekking Pole usage (scrambling bulletin)" <https://mountaineers.org/about/safety/safety-forms-documents/ice-axe-versus-trekking-poles> (accessed 2026-11-27)
- UIAA: "Anti-Balling Systems for Crampons (UIAA Journal 3/2000)" <https://www.theuiaa.org/documents/safety/Anti-balling_system_for_crampons.pdf> (accessed 2026-11-27)
- UIAA: "Electromagnetic Interference in Avalanche Transceivers (recommendation, 2023)" <https://www.theuiaa.org/documents/safety/UIAA-Avalanche-Beacons-Recommendation.pdf> (accessed 2026-11-27)
- UIAA Medical Commission: "Eye Problems on Expeditions (UIAA MedCom Standard No. 20)" <https://www.theuiaa.org/documents/mountainmedicine/Engl_UIAA_MedCom_Rec_No_20_Eye_problems_2020_V2-4.pdf> (accessed 2026-11-27)
- UKClimbing (UKC): "Problem Solving when Abseiling" <https://www.ukclimbing.com/gear/review.php?id=8985> (accessed 2026-11-28)
- US Centers for Disease Control and Prevention (CDC): "How to Make Water Safe in an Emergency" <https://cdc.gov/water-emergency/about> (accessed 2026-11-28)
- VDiff Climbing: "Abseiling: How to Increase Friction" <https://www.vdiffclimbing.com/increase-friction-abseil/> (accessed 2026-11-28)
- WildSnow (Louis Dawson): "Oh, That Denali Repair Kit" <https://wildsnow.com/2811/repair-kit-backcountry-skiin/> (accessed 2026-11-27)
- WildSnow (Louis Dawson): "Winter Survival Lessons for Ski Mountaineering" <https://wildsnow.com/2285/winter-survival/> (accessed 2026-11-28)

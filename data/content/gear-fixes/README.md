# Gear fixes pack (Summit)

Temporary fixes and substitutes for broken, lost or failing mountaineering equipment. The app serves it through
`get_gear_fix(item, problem)`. The on-device model only picks `item` and `problem`; the text in this pack is the
advice that is read aloud and shown, so it is written to be strict.

**Status: draft.** Every entry has `"reviewed_by_expert": false`. A mountain guide or similar professional should
check it before anyone relies on it. Pack version `2026-11-28`, sources opened on 2026-11-27. Six more sources were
opened on 2026-11-28 while the review fixes were applied; `REVIEW.md` lists every change.

## Files

| File | What it is |
| --- | --- |
| `gear_fixes.json` | The pack the app reads (`"pack": "gear_fixes"`). |
| `gear_fixes.md` | The same content laid out for human review. It was generated from the JSON; if you edit the JSON by hand, the Markdown goes stale. |
| `README.md` | This file. |
| `REVIEW.md` | The 2026-11-28 review: open items, gaps to source next, and one line per reviewer issue saying what changed or why it was skipped. |

## Counts

- 25 items (every item id in the `get_gear_fix` enum) and 91 item/problem entries.
- 73 entries give a field fix; 18 are `"status": "no_reliable_substitute"`; 0 are `"status": "no_reliable_source"`.
- 11 techniques: the 8 required ones plus `klemheist_knot`, `autoblock` and `hasty_harness`, which fixes use.
- 68 distinct source pages from 27 publishers. Every URL was opened with WebFetch while writing (2026-11-27) or reviewing (2026-11-28); none were guessed.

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
- slipping or won't stay tight: `loose`. Covers crampons, harness buckles, helmet fit, trekking pole locks, tent anchors in snow and binding screws.
- iced up, soaked, balling up or fogged: `wet_or_frozen`. Balling crampons, frozen carabiner gates, wet gloves, fogged goggles (`eyewear.wet_or_frozen`), frozen bottles.
- won't work, won't stick, won't light or won't close: `not_working`. A frozen water filter is `water.not_working`; skins not sticking are `skins.not_working`.
- torn, cut, frayed, dented, delaminating or leaking: `damaged`. A peeling boot sole is `boot.damaged`; a leaking gas stove is `stove.damaged`.

## Coverage

`fix` = field fix given. `NRS` = `no_reliable_substitute`. `-` = not covered, so the app falls back to `other`.

| item | broken | lost | loose | wet_or_frozen | not_working | damaged |
| --- | --- | --- | --- | --- | --- | --- |
| `crampon` | NRS | NRS | fix | fix | - | NRS |
| `ice_axe` | NRS | NRS | - | - | - | NRS |
| `trekking_pole` | fix | - | fix | - | - | fix |
| `harness` | NRS | NRS | fix | - | - | NRS |
| `rope` | NRS | NRS | - | fix | - | NRS |
| `carabiner` | fix | fix | - | fix | fix | fix |
| `belay_device` | fix | fix | - | - | - | fix |
| `prusik_cord` | - | fix | - | fix | fix | fix |
| `sling` | fix | fix | - | - | - | fix |
| `boot` | fix | - | - | fix | - | fix |
| `gloves` | - | fix | - | fix | - | fix |
| `eyewear` | fix | fix | - | fix | - | - |
| `headlamp` | fix | fix | - | fix | fix | - |
| `backpack` | fix | - | - | - | - | fix |
| `tent` | fix | fix | fix | fix | - | fix |
| `stove` | fix | - | - | - | fix | fix |
| `skins` | fix | - | - | fix | fix | - |
| `ski_binding` | fix | - | fix | fix | fix | - |
| `jacket_clothing` | fix | - | - | fix | - | fix |
| `shelter` | - | fix | - | - | - | fix |
| `water` | - | fix | - | fix | fix | - |
| `phone` | fix | fix | - | fix | fix | - |
| `helmet` | NRS | NRS | fix | - | - | NRS |
| `avalanche_gear` | NRS | NRS | - | fix | fix | NRS |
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
     `crampon.broken`, `crampon.lost`, `crampon.damaged`, `ice_axe.broken`, `ice_axe.lost`, `ice_axe.damaged`, `harness.broken`, `harness.lost`, `harness.damaged`, `rope.broken`, `rope.lost`, `rope.damaged`, `helmet.broken`, `helmet.lost`, `helmet.damaged`, `avalanche_gear.broken`, `avalanche_gear.lost`, `avalanche_gear.damaged`.
   - Fit problems (`harness.loose`, `helmet.loose`, `crampon.loose`) are covered, because the sources give fitting steps; these are not substitutes.
2. **Gaps are left out, not marked `no_reliable_source`.** No item/problem pair that lacked a source got made-up
   text. Those pairs are simply missing, so the app falls back to `other`. That is why there are 0 `no_reliable_source` entries.
3. **Ice axe** `lost`, `broken` and `damaged` are `no_reliable_substitute`, although the axe is not on the life-critical
   list above: the sources say trekking poles are poor tools for self-arrest, and a cracked, bent or loose axe should not
   be used. `ice_axe.loose` is still not covered, so it falls back to `other.loose`; reviewers asked for a new entry
   (open item in `REVIEW.md`).
4. **Ski binding** `broken`: guide services document lashing the boot to the ski with wire, a hose clamp or ski straps.
   The entry warns that a lashed binding cannot release, and says to ski gently or walk.
5. **Avalanche shovel**: WildSnow's tent-stake splint for a broken shaft is mentioned with "don't count on it".
   The status stays `no_reliable_substitute`.
6. REI's **tent-pole splint** (a sleeve, or a stake taped alongside the break) is also used for broken or cracked trekking poles.
7. A few `do_not` lines are conservative cautions that follow from a source's warning but are not stated by it word for word.
   For example, "Do not warm a gas canister with a flame or a hot surface" follows from MSR's warning about overheating canisters.
   The 2026-11-28 fixes added a few more, each listed in `REVIEW.md` for a check: what to do if a leaking stove catches
   fire, calling Rega for anyone confused or hard to wake near a stove, not trusting a taped sole's grip, not cutting
   rescue cord for a lace, digging out drifting snow around a tent, treating a frozen filter that has no integrity test as
   broken, and testing a hasty harness while still anchored.
8. `tent.lost` reuses the bivouac advice from `shelter.lost`. Both, and the `headlamp` entries, now say to get out of
   the wind where nothing can fall on you, and to stay roped on a glacier and anchored on a ridge or steep ground
   (SAC/BFU leaflet). The stove carbon monoxide warnings (BMC, American Alpine Institute) also appear in `water.lost`,
   because melting snow in a tent is the classic carbon monoxide case.
9. Phone fixes follow Apple Support, since Summit is an iPhone app.
10. Two URLs keep a `?scope=anon` query (Backpacker, Climbing), because that is exactly the form that was opened.
11. `no_reliable_substitute` entries cite the pages on inspecting and retiring that item. Their turn-back advice
    follows this pack's rule for life-critical gear, not a single quoted line.
12. Where turning back may be impossible (no way to abseil, a rope too short, a burial, someone very cold or hurt),
    the steps end with calling Rega 1414 or 112. Every block that names Rega cites the Rega alarm page.
13. The six `other` fallbacks start their spoken summary with "General advice:", so the user hears that the advice is not
    specific to their item, and their `do_not` lists name all gear that holds weight or a fall. Reviewers also proposed a
    separate `no_reliable_substitute` fallback for life-critical items and changes to the lookup rules and hints above.
    Those belong to the app and router lane (`shared/tools.json`), so they are open items in `REVIEW.md`; this file's
    lookup rules are unchanged.

## Gaps and limits

- **Not covered** (the app falls back to `other`): `crampon.not_working`, `ice_axe.loose`, `ice_axe.wet_or_frozen`, `ice_axe.not_working`, `trekking_pole.lost`, `trekking_pole.wet_or_frozen`, `trekking_pole.not_working`, `harness.wet_or_frozen`, `harness.not_working`, `rope.loose`, `rope.not_working`, `carabiner.loose`, `belay_device.loose`, `belay_device.wet_or_frozen`, `belay_device.not_working`, `prusik_cord.broken`, `prusik_cord.loose`, `sling.loose`, `sling.wet_or_frozen`, `sling.not_working`, `boot.lost`, `boot.loose`, `boot.not_working`, `gloves.broken`, `gloves.loose`, `gloves.not_working`, `eyewear.loose`, `eyewear.not_working`, `eyewear.damaged`, `headlamp.loose`, `headlamp.damaged`, `backpack.lost`, `backpack.loose`, `backpack.wet_or_frozen`, `backpack.not_working`, `tent.not_working`, `stove.lost`, `stove.loose`, `stove.wet_or_frozen`, `skins.lost`, `skins.loose`, `skins.damaged`, `ski_binding.lost`, `ski_binding.damaged`, `jacket_clothing.lost`, `jacket_clothing.loose`, `jacket_clothing.not_working`, `shelter.broken`, `shelter.loose`, `shelter.wet_or_frozen`, `shelter.not_working`, `water.broken`, `water.loose`, `water.damaged`, `phone.loose`, `phone.damaged`, `helmet.wet_or_frozen`, `helmet.not_working`, `avalanche_gear.loose`.
- Most of those pairs rarely make sense (a loose rope, a broken water supply). The ones most worth sourcing next are
  `skins.lost`, `backpack.lost`, `jacket_clothing.lost`, `stove.lost`, `belay_device.wet_or_frozen`, `ski_binding.damaged`,
  `headlamp.damaged`, `eyewear.damaged` and `shelter.wet_or_frozen`.
- `REVIEW.md` has the reviewers' list of gaps to source next (2026-11-28), with priorities. No new item/problem
  entries were added in the review.
- **Techniques**: `overhand_on_a_bight` is included as required, but no fix uses it yet.
- **Nothing is expert-reviewed.** Treat the pack as a draft.
- Petzl technical-tip pages came back empty when fetched, so Petzl is cited only through one news article (cold-weather headlamp tips).
- Web fetching was rate-limited (a shared hourly budget), so fewer sources could be opened than planned. Most sources are
  US or UK pages (REI, BMC, American Alpine Institute, Animated Knots, manufacturers). Swiss and German sources: Rega
  (raising the alarm), the SAC/BFU leaflet "Technik und Taktik Hochtouren" (German) and the German Alpine Club's
  emergency page (German).
- `get_gear_fix` was not yet in `shared/tools.json` in the local checkout when this pack was written.
  Check the enum there against the ids above before wiring it up.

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

## Source pages

- Alpine Ascents International: "A guide to Carabiners" <https://www.alpineascents.com/blog/gear/a-guide-to-carabiners/> (accessed 2026-11-27)
- Alpine Ascents International: "What to Keep in your Backcountry Repair Kit" <https://www.alpineascents.com/blog/what-to-keep-on-your-backcountry-repair-kit/> (accessed 2026-11-27)
- American Alpine Institute: "Carbon Monoxide Poisoning in Tents" <https://www.alpineinstitute.com/carbon-monoxide-poisoning-in-tents/> (accessed 2026-11-27)
- American Alpine Institute: "Manage Your Gloves and Mittens in the mountains" <https://www.alpineinstitute.com/manage-your-gloves-and-mittens-in-the-mountains/> (accessed 2026-11-27)
- American Alpine Institute: "Non-Lockers vs. Lockers at the Powerpoint" <https://www.alpineinstitute.com/non-lockers-vs-lockers-at-the-powerpoint/> (accessed 2026-11-27)
- American Alpine Institute: "The Bivy Kit" <https://www.alpineinstitute.com/the-bivy-kit/> (accessed 2026-11-27)
- Animated Knots by Grog: "Alpine Butterfly Loop" <https://www.animatedknots.com/alpine-butterfly-loop-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Clove Hitch (Rope End Method)" <https://www.animatedknots.com/clove-hitch-knot-rope-end> (accessed 2026-11-27)
- Animated Knots by Grog: "Double Fisherman's Bend" <https://www.animatedknots.com/double-fishermans-bend-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Figure 8 Follow Through Loop" <https://www.animatedknots.com/figure-8-follow-through-loop-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Girth Hitch" <https://www.animatedknots.com/girth-hitch-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Hasty Harness" <https://www.animatedknots.com/hasty-harness-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Munter Mule Combination Hitch" <https://www.animatedknots.com/munter-mule-combination-hitch-knot> (accessed 2026-11-27)
- Animated Knots by Grog: "Prusik Knot" <https://www.animatedknots.com/prusik-knot> (accessed 2026-11-27)
- Apple Support: "If you see a liquid-detection alert on your iPhone" <https://support.apple.com/en-ch/102643> (accessed 2026-11-27)
- Apple Support: "If your iPhone or iPad gets too hot or too cold" <https://support.apple.com/118431> (accessed 2026-11-27)
- Backpacker: "How to Fix Hiking Boots and Shoes" <https://www.backpacker.com/skills/how-to-repair-hiking-boots/?scope=anon> (accessed 2026-11-27)
- Baker Mountain Guides: "Repair Kits for Backcountry Skiing" <https://www.bakermountainguides.com/?p=6270> (accessed 2026-11-27)
- Black Diamond Equipment: "How to Choose a Carabiner" <https://eu.blackdiamondequipment.com/blogs/stories/how-to-choose-a-carabiner> (accessed 2026-11-27)
- Black Diamond Equipment: "How to Repair Climbing Skins on the Skin Track" <https://eu.blackdiamondequipment.com/blogs/stories/how-to-repair-climbing-skins-on-the-skin-track> (accessed 2026-11-27)
- Black Diamond Equipment: "Trekking Poles (instructions)" <https://cdn.shopify.com/s/files/1/0014/3353/4525/files/BD-Notice-Technique-Trekking-Poles.pdf> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Belay and abseil devices for climbing" <https://services.thebmc.co.uk/belay-and-abseil-devices-for-climbing> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Crampons for mortals" <https://services.thebmc.co.uk/crampons-for-mortals> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Emergency equipment" <https://thebmc.co.uk/en/emergency-equipment> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Slings for climbers" <https://www.thebmc.co.uk/slings-for-climbers> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Stove danger: Heat exchanger pots warning" <https://services.thebmc.co.uk/stove-danger-heat-exchanger-pots-warning> (accessed 2026-11-27)
- British Mountaineering Council (BMC): "Walking boots, crampons and micro spikes" <https://thebmc.co.uk/en/walking-boots-crampons-micro-spikes> (accessed 2026-11-27)
- Cascade Designs (MSR) support: "A Leaky Canister Stove Is Extremely Dangerous — Here's What to Do." <https://support.cascadedesigns.com/hc/en-us/articles/42261904649235-How-to-troubleshoot-leaking-fuel-from-a-canister-stove> (accessed 2026-11-27)
- Cascade Designs (MSR) support: "Is my water filter safe to use if it freezes?" <https://support.cascadedesigns.com/hc/en-us/articles/42261813692691-Is-my-water-filter-safe-to-use-if-it-freezes> (accessed 2026-11-27)
- Climbing: "Want to Survive an Unplanned Bivy? Always Carry These 11 Essentials." <https://www.climbing.com/gear/the-10-essentials-survive-an-unplanned-bivy/?scope=anon> (accessed 2026-11-27)
- Edelrid: "Dangers for climbing ropes" <https://edelrid.com/ch-en/knowledge/knowledge-base/dangers-for-climbing-ropes> (accessed 2026-11-27)
- Edelrid: "Inspection, maintenance and repair of carabiners" <https://edelrid.com/ch-en/knowledge/knowledge-base/inspection-maintenance-and-repair-of-carabiners> (accessed 2026-11-27)
- Fachgruppe Sicherheit im Bergsport (SAC, Swiss Mountain Guides Association, BFU and partners): "Technik und Taktik Hochtouren (Merkblatt, 3rd edition 2024, German)" <https://www.bfu.ch/media/4nmpvai5/merkblatt_hochtouren_2024_de.pdf> (accessed 2026-11-28)
- German Alpine Club (DAV): "Notruf und Rettung in den Alpen (German)" <https://www.alpenverein.de/artikel/notruf-und-rettung-in-den-alpen_3802c636-0bd1-4f83-a33a-e9b266bd51d8> (accessed 2026-11-28)
- Grivel: "Crampons: general user instructions (leaflet IS_CramponGeneral)" <https://grivel.com/cdn/shop/files/IS_CramponGeneral_D_A3.pdf> (accessed 2026-11-27)
- Grivel: "Ice axe: info book and user instructions (leaflet IS_IceAxeGeneral)" <https://cdn.shopify.com/s/files/1/0030/4044/4451/files/IS_IceAxeGeneral_A.pdf> (accessed 2026-11-27)
- Mammut: "Carabiners for climbing: Everything you need to know" <https://www.mammut.com/ch/en/stories-guides/carabiners-for-climbing-everything-you-need-to-know> (accessed 2026-11-27)
- Mammut: "Climbing Helmets (Mammut help centre)" <https://help.mammut.com/en_us/article/09d2fa-climbing-helmets> (accessed 2026-11-27)
- Mammut: "Ropes (Mammut help centre)" <https://help.mammut.com/en/article/a65324> (accessed 2026-11-27)
- Marker: "Pin Bindings - Pay Attention to This" <https://markerbindings.com/en-us/blog/p/pin-bindings-pay-attention-to-this> (accessed 2026-11-27)
- MSR (Cascade Designs): "Stoves 101: How to Get the Most Out of Your Fuel Canisters" <https://cascadedesigns.com/blogs/msr-gear-guides/stoves-101-how-to-get-the-most-out-of-your-fuel-canisters> (accessed 2026-11-27)
- MSR (Cascade Designs): "The MSR Stove Maintenance Guide" <https://cascadedesigns.com/blogs/msr-gear-guides/msr-stove-maintenance-guide> (accessed 2026-11-27)
- Petzl: "Cold Weather Headlamp Tips" <https://www.petzl.com/INT/en/Sport/News/2018-12-12/Cold-Weather-Headlamp-Tips> (accessed 2026-11-27)
- REI Co-op Expert Advice: "Backpacking Repair Kit Checklist" <https://www.rei.com/learn/expert-advice/repair-kit-checklist.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "Caring for Your Carabiners" <https://www.rei.com/learn/expert-advice/caring-for-your-carabiners.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Belay: Rock Climbing Basics" <https://www.rei.com/learn/expert-advice/belay> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose and Use an Avalanche Transceiver" <https://www.rei.com/learn/expert-advice/avalanche-transceiver.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose Carabiners" <https://www.rei.com/learn/expert-advice/carabiners.html> (accessed 2026-11-27)
- REI Co-op Expert Advice: "How to Choose Climbing Harnesses" <https://www.rei.com/learn/expert-advice/climbing-harness.html> (accessed 2026-11-28)
- REI Co-op Expert Advice: "How to Choose Climbing Helmets" <https://www.rei.com/learn/expert-advice/climbing-helmet.html> (accessed 2026-11-27)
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
- US Centers for Disease Control and Prevention (CDC): "How to Make Water Safe in an Emergency" <https://cdc.gov/water-emergency/about> (accessed 2026-11-28)
- WildSnow (Louis Dawson): "Oh, That Denali Repair Kit" <https://wildsnow.com/2811/repair-kit-backcountry-skiin/> (accessed 2026-11-27)

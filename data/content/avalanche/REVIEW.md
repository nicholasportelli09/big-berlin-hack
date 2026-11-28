# Avalanche packs: review fixes

- **Date:** 2026-11-28
- **Lenses:** accuracy, harm, voice (three independent reviewers)
- **Files changed:** `avalanche_danger_levels.json`, `avalanche_problems.json`, `avalanche.md` (regenerated from the
  JSON), `README.md`; this file is new.
- **Result:** 121 issues (accuracy 30, harm 61, voice 30). All were applied; 16 of them only in part, or in a more
  cautious or better-sourced form, as each line says. None was skipped outright. Ids, field names, schema,
  `reviewed_by_expert: false` and every `source_checked` date are unchanged.
- **Sources checked while fixing (WebFetch, 2026-11-28):** the "Caution Avalanches!" leaflet (Valais 144, companion
  rescue order, slope angle at the steepest 20 x 20 m, critical new snow amounts and conditions), SLF "Danger levels"
  (advice per level, disproportionate rise of danger, the spring double map), EAWS "Avalanche Problems" (cornices
  break further back than expected, wind slabs from new or old snow), SLF "Additional load" (new source for levels 2
  and 3) and the UIAA recommendation "Electromagnetic interference in avalanche transceivers" (new source for every
  entry). The SLF problem pages were not re-opened: the shared web-fetch budget was nearly used up.
- **Checks:** both JSON files pass `python3 -m json.tool`; `check_packs.py` reports no error or warning for this pack;
  every `spoken_summary` has at most 2 sentences and 40 words, every entry has 3 to 7 steps under 20 words, and no
  app text (including `headline` and `key_facts`) contains safe, safely or safety.

## Open items

1. Needs a source check: `call_for_help_if[1]`, the new "cut off" line in all 10 entries. No cited page says to call
   Rega when stuck; add a Rega page that was actually opened (harm H14, voice V10).
2. Needs a source check: the roped-glacier line in `steps` of levels 1 to 3 and in the `uncertainty` of `wind_slab`
   and `gliding_snow`. The avalanche sources do not cover glacier travel; add an SAC or DAV glacier source, or point
   to `hazards` → `crevasse` (harm H24).
3. Needs a source check: `level_5_very_high` "follow local closures and instructions" (`spoken_summary`,
   `steps[4]`). It is not on SLF "Danger levels" or in the leaflet; the SLF page on exceptional avalanche situations
   was suggested but not opened. "Evacuations and orders to stay indoors" were left out (accuracy A14).
4. Needs a source check: "longer when cold" for wind slabs (`spoken_summary`, `where_when.when`, `steps[1]`) and new
   snow (`spoken_summary`, `steps[0]`, `where_when.when`). Not found in EAWS or the leaflet; EAWS only says air
   temperature affects new snow (A16, A18, H26, H27, H33, H57).
5. Needs a source check: `new_snow` `recognise[1]` "(total of the last 1 to 3 days)". The leaflet gives "Duration:
   1 – 3 days" but no sum rule was found (A15, H56).
6. Needs a source check: `new_snow` `recognise[2]` names a crust, sugary snow and surface hoar as examples; the
   leaflet only says "smooth and loose old snow surface" (A15).
7. Needs a source check: `wind_slab` `where_when.where` "slabs can also lie on other aspects" (cross-loading). Not
   in the EAWS text (A26).
8. Needs a source check: `wet_snow` `spoken_summary` "people can trigger them too". EAWS says "mainly natural" and
   does not mention people triggering them (A28).
9. Needs a source check: `persistent_weak_layers` `steps[0]` "keep to slopes under about 30 degrees". EAWS says to
   travel conservatively and avoid large steep slopes; check whether SLF advises moderately steep terrain for an old
   snow problem (H37).
10. Needs a source check: the README fixed lines for `no_rating` and for no current bulletin ("slopes high up and on
    glaciers can still slide"); add an SLF source on summer or early-winter avalanches (A3, H47, V13).
11. Team decision: the fixed spoken lines (expired bulletin, `no_rating`, `no_snow`, no bulletin, no distinct
    problem) live only in `README.md`. Moving them into the pack as data needs a schema change (H47).
12. Team decision: the harm reviewer's rule "if the stored bulletin is not for today, plan as if the danger were one
    level higher" was not adopted, because it is not SLF wording; the entries say an expired bulletin is out of date
    and the danger may now be higher (H12).
13. Team and iOS decision: the burial line does not point to the rescue report ("Say 'emergency'"), because that
    voice trigger is not confirmed and the search comes first (H13).
14. Shared files this fixer did not change: `SCHEMA.md` should list the avalanche fields (`level`, `headline`,
    `key_facts`, `recognise`, `where_when`), and `check_packs.py` should add `headline` and `key_facts` to
    `APP_TEXT`. Both fields were checked by hand and contain no banned word (V30).
15. Other packs: `emergency` → `no_signal` could say that 112 may connect over another network, `first_aid` →
    `avalanche_victim` should cover searching by eye and ear without transceivers (H13), and `hazards` → `cornice`
    could reuse EAWS "Cornices often break further back than expected, even onto flat terrain" (H4).
16. Repo copy: `/home/user/big-berlin-hack-content/data/content/avalanche/` (untracked on `lane/content`) still holds
    the files from before this review; copy the fixed files from this folder before committing.
17. iOS: the URL of the new UIAA source contains "safety" in its path. Show source titles on screen, not raw URLs.
18. Expert review: `reviewed_by_expert` stays false on every entry, and `source_checked` stays 2026-11-27 as
    instructed, although two sources were added and opened on 2026-11-28.

## Accuracy (30 issues)

- A1 [critical] `README.md` · How the app uses it, step 2, and `uncertainty` of all five levels · Applied (merged with V1 and H48): step 3 now says every rating with its elevation and time (`validTimePeriod` `all_day`, `earlier`, `later`) and explains the highest level for the rest of the day; every level's uncertainty adds "In spring a higher level can apply later in the day; if you may still be out then, plan with the higher one." SLF "Danger levels" confirms the spring morning and afternoon map.
- A2 [major] all 10 entries · `call_for_help_if[0]` · Applied, stricter: start the search at once with transceivers, eyes and ears; one person calls Rega 1414 (in Valais 144) or 112 without delaying it (Valais 144 and "companion rescue has the highest priority" confirmed in the leaflet). The 50 cm phone rule was replaced by the UIAA rule found on opening it: searchers' phones fully off (airplane mode is not enough), the caller more than 10 m away. UIAA source added to every entry.
- A3 [major] `README.md` · Mapping notes, `no_snow` / `no_rating` · Applied (merged with H47 and V13): fixed lines for `no_rating`, `no_snow` and no current bulletin, each saying "That does not mean there is no avalanche danger".
- A4 [major] `README.md` · How the app uses it, step 1 · Applied (merged with V2): the new step 1 compares the time with `validTime.endTime` and says the expiry warning first, ending "the danger may now be higher"; an expired bulletin's levels are never presented as today's.
- A5 [major] `level_1_low` · `steps[3]` · Applied: split into steps[3] "Keep spacing; regroup only out of avalanche paths and runout zones, never below steep slopes, in gullies or hollows." and steps[4] "Keep your transceiver on send, with your phone at least 20 cm from it." (20 cm confirmed by UIAA).
- A6 [major] `level_2_moderate` · `steps[5]` · Applied: the same spacing step as level 1.
- A7 [major] `level_2_moderate` · `key_facts[2]` · Applied: examples from SLF "Additional load" (a fall, a jump, several people close together, a collapsing cornice or ice debris), "above all on the very steep slopes named in the bulletin" and "one person can still trigger a slab"; the optional on-foot fact became key_facts[3]; SLF "Additional load" added as a source.
- A8 [major] `level_3_considerable` · `spoken_summary`; `steps[5]` · Applied (merged with H15, H16 and V7): the summary now starts its advice with "Without avalanche experience, stay on officially open ski runs and trails"; the step moved to steps[0] with "officially open".
- A9 [major] `level_3_considerable` · `key_facts` (added) · Applied: "Even a single person can trigger avalanches, above all on slopes steeper than about 30 degrees at the named aspects and elevations." SLF "Additional load" says a low added load such as one skier can trigger from level 3; the page was added as a source.
- A10 [major] `level_1_low` steps[1], `level_2_moderate` steps[2], `level_3_considerable` steps[1], `level_4_high` steps[0] · Applied (with H23): "at their steepest part" for levels 1 to 3, and "with no steeper slopes above you" for level 4. The leaflet measures the steepest relevant section, about 20 x 20 m, and counts steep slopes above and below the route.
- A11 [major] `level_4_high` · `key_facts[1]` · Applied in sourced form (with H10): the share is small because level 4 is forecast on few days, not because it is less dangerous; SLF says the danger rises disproportionately with each level, so level 4 is far more dangerous than level 3. "Few people go out" was left out because no opened source says it.
- A12 [major] `level_4_high` · `steps` (added); `call_for_help_if` (added) · Applied: steps[2] "If your route crosses or passes below steeper slopes, do not set off; wait in the hut or valley."; the cut-off line is call_for_help_if[1] in every entry (see H14).
- A13 [major] `level_4_high` · `steps[3]` · Applied (merged with H6 and V19): now steps[0] "Level 4 needs a lot of avalanche experience; without it, stay indoors or on officially open runs and trails."
- A14 [major] `level_5_very_high` · `spoken_summary`; `steps`; `do_not[0]` · Applied in part: the summary says "even from moderately steep slopes" and "Stay indoors or on officially open runs and trails, and follow local closures and instructions"; steps[0] "Stay indoors, or only on ski runs and trails that are officially open."; new steps[4] "Follow closures and the local authorities' instructions." ("evacuations and orders to stay indoors" left out: not in the sources, open item 3); do_not[0] now names climbing, snowshoeing and hiking.
- A15 [major] `new_snow` · `recognise[1]`, `recognise[2]`, `steps[1]` · Applied: "at or above the critical amount (total of the last 1 to 3 days)" with unfavourable, mixed and favourable; the conditions now follow the leaflet (wind over about 40 km/h, cold below about -5 to -10 °C, a smooth or loose old surface; favourable: light wind, around freezing, a rough, often-tracked or wind-eroded surface); steps[1] now "If new snow may have reached the critical amount, treat the danger as at least level 3, considerable." (leaflet: critical amount reached means at least considerable). The 1-to-3-day sum and the surface examples are open items 5 and 6.
- A16 [major] `new_snow` · `spoken_summary`; `steps[0]` · Applied (merged with H26, H27 and V3): "Keep off steep slopes during and for at least one to three days after heavy snowfall, longer when cold"; the weak-layer case moved to `where_when.when` ("it can turn into an old snow problem that lasts weeks") to keep the step under 20 words.
- A17 [major] `wind_slab` · `uncertainty` · Applied (same fix as H32 and V21): "so seeing no wind signs does not mean there is no slab".
- A18 [major] `wind_slab` · `spoken_summary`; `where_when.when`; `steps[1]` · Applied (merged with H33, H34 and V20): "above all for one to three days after strong wind, longer when cold"; `when` says slabs can stay easy to trigger longer in cold weather or over a weak layer ("longer when cold" is open item 4).
- A19 [major] `wind_slab` · `steps[2]`; `do_not` (added) · Applied in part: the step became harm's more cautious "If a drifted steep slope blocks your way, turn back rather than cross it." (H35; the leaflet says to turn around when uncertain); do_not added "Do not stop or regroup below a drifted slope."
- A20 [major] `persistent_weak_layers` · `do_not` (added) · Applied: "Do not trust a slope because others have crossed it; the next person can still trigger it."
- A21 [minor] `level_3_considerable` · `steps[4]` · Applied (with H3 and V6): now steps[5] "Go one at a time on steep sections; regroup only out of avalanche paths and runout zones."
- A22 [minor] `level_2_moderate` · `steps[3]` · Applied (merged with H18 and V18): "If an old snow problem is named, follow its advice too: weak layers cannot be seen from the surface."
- A23 [minor] `level_4_high` · `do_not[1]` · Applied with harm's stricter wording (H22): "Do not enter, cross or stop in gullies or valley bottoms below big slopes."
- A24 [minor] `level_5_very_high` · `key_facts[1]` · Applied in sourced form (with H11): the share is small because level 5 is forecast very rarely, not because it is less dangerous; it is the most dangerous level.
- A25 [minor] `new_snow` · `do_not[0]` · Applied with harm's stricter wording (H28): "Do not go onto or below steep slopes during heavy snowfall, with or without wind."
- A26 [minor] `wind_slab` · `where_when.where` · Applied, softened: "Terrain can channel the wind, so slabs can also lie on other aspects" (not found in the EAWS text, open item 7); "Lee slopes (facing away from the wind)" also explains "lee" (H58).
- A27 [minor] `persistent_weak_layers` · `spoken_summary` · Applied (with H36 and V22): "buried in old snow" instead of "deep".
- A28 [minor] `wet_snow` · `spoken_summary` · Applied (merged with H41 and V23): "mostly natural ones" removed and "people can trigger them too" added (open item 8).
- A29 [minor] `wet_snow` · `do_not[0]` · Applied, keeping accuracy's wording because it also covers earlier softening: "once the snow has softened, often by late morning" (harm H44 proposed "from late morning").
- A30 [minor] `gliding_snow` · `uncertainty` · Applied (with H45 and V26): "Summit cannot reliably spot glide cracks, even in a photo, and fresh snow can cover them."

## Harm (61 issues)

- H1 [critical] `level_1_low` · `steps[3]` · Applied (with A5 and V4): "regroup only out of avalanche paths and runout zones, never below steep slopes, in gullies or hollows"; "out of reach of slopes above" is said as "never below steep slopes".
- H2 [critical] `level_2_moderate` · `steps[5]` · Applied: the same step, which names gullies and hollows.
- H3 [critical] `level_3_considerable` · `steps[4]` · Applied: now steps[5], "regroup only out of avalanche paths and runout zones"; do_not[1] still bans stopping below steep slopes or in gullies.
- H4 [critical] `wind_slab` · `steps[3]` · Applied as given: "Prefer windward slopes and scoured ridges; keep far back from ridge edges, since cornices can break well behind them." EAWS says cornices often break further back than expected.
- H5 [major] `level_4_high` · `spoken_summary` · Applied, reworded to fit 40 words: "very critical, with large natural avalanches likely and triggering easy, even from afar. Without strong avalanche experience, stay on officially open runs and trails; with it, keep to slopes under 30 degrees, far from runout zones."
- H6 [major] `level_4_high` · `steps[3]` · Applied: moved to steps[0] ("Level 4 needs a lot of avalanche experience; without it, stay indoors or on officially open runs and trails."); added steps[3] "If already out, return the gentlest way, clear of steep slopes and runout zones, or wait in a hut."
- H7 [major] `level_5_very_high` · `spoken_summary` · Applied (merged with A14 and V8): stay indoors or on officially open runs and trails and follow local closures and instructions; "exposed" removed.
- H8 [major] `level_5_very_high` · `steps[0]` · Applied: "Stay indoors, or only on ski runs and trails that are officially open."; added steps[2] "If already out, do not move through avalanche paths; stay in a hut or building." (local instructions are steps[4]).
- H9 [major] `level_5_very_high` · `do_not[0]` · Applied: "Do not go off-piste, ski touring, climbing, snowshoeing or hiking outside officially open runs and trails." SLF advises no winter sports beyond open ski runs and trails.
- H10 [major] `level_4_high` · `key_facts[1]` · Applied in sourced form (see A11).
- H11 [major] `level_5_very_high` · `key_facts[1]` · Applied in sourced form (see A24).
- H12 [major] all five levels · `uncertainty` · Applied in part: "it must be checked on site" removed; now "your slope can be more dangerous, and seeing no warning signs does not mean it is less" and "an expired bulletin is out of date, and the danger may now be higher". The "plan one level higher" rule was not adopted (open item 12); level 2 keeps its last sentence.
- H13 [major] all 10 entries · `call_for_help_if[0]` · Applied in part (merged with A2): one person calls while the others switch transceivers to search and search at once, watching for further slides; alone, keep the call short. "Say 'emergency' to open the rescue report" was not added (open item 13); the 112 and no-transceiver points belong to other packs (open item 15).
- H14 [major] all 10 entries · `call_for_help_if` (added) · Applied as call_for_help_if[1]: "You cannot get back without crossing or passing below slopes that could slide: stay out of avalanche paths, with no steep slope above you, keep warm and call Rega 1414 (in Valais 144) or 112." No Rega page was opened (open item 1).
- H15 [major] `level_3_considerable` · `spoken_summary` · Applied (see A8): experience first, then the 35-degree rule.
- H16 [major] `level_3_considerable` · `steps[5]` · Applied: moved to steps[0], "Without avalanche experience, stay on officially open ski runs and trails, or go back over gentle ground."
- H17 [major] `level_3_considerable` (and `level_2_moderate`) · `do_not` (added) · Applied, softened: "Do not treat other aspects or elevations as clear; danger spots are most common where named, not only there." in levels 2 and 3. "Limits are fuzzy" was left out: it is not in the sources.
- H18 [major] `level_2_moderate` · `steps[3]` · Applied (see A22).
- H19 [major] `level_2_moderate` · `key_facts[2]` · Applied (see A7).
- H20 [major] all levels `key_facts`; `README.md` step 3 · Applied: "If an avalanche problem's advice is stricter than this level's, follow the stricter advice." in every level, and README step 4 says the stricter advice applies.
- H21 [major] `level_1_low` · `steps[4]` · Applied: now steps[5], "At whumpfs, shooting cracks, fresh avalanches or fresh drifts on steep slopes, leave steep terrain and turn back."
- H22 [major] `level_4_high` · `do_not[1]` · Applied: "Do not enter, cross or stop in gullies or valley bottoms below big slopes."
- H23 [major] levels 1 to 4 · `steps` (angles); `key_facts` (added) · Applied: steepest-part wording (see A10); levels 1 to 4 add "The app's slope map colours terrain over 30 degrees, but it can miss small steep spots, and slopes are easy to misjudge by eye."
- H24 [major] levels 1 to 3 `steps`; `wind_slab` and `gliding_snow` `uncertainty` · Applied: "On a crevassed glacier, stay roped: keep spacing with the rope, never by unroping." (open item 2).
- H25 [major] `level_3_considerable` steps[2], `level_4_high` steps[2], `persistent_weak_layers` steps[5] · Applied: "Slopes can release from a distance: stay away from the foot of steep slopes, even on flat ground." (now level 3 steps[3], level 4 steps[5], persistent_weak_layers steps[5]).
- H26 [major] `new_snow` · `spoken_summary` · Applied (see A16).
- H27 [major] `new_snow` · `steps[0]` · Applied: "After heavy snowfall, keep off steep slopes for at least one to three days, longer when cold."
- H28 [major] `new_snow` · `do_not[0]` · Applied: "Do not go onto or below steep slopes during heavy snowfall, with or without wind."
- H29 [major] `new_snow` · `steps[1]` · Applied (merged with A15): "If new snow may have reached the critical amount, treat the danger as at least level 3, considerable."
- H30 [major] `new_snow` · `steps[3]`; `do_not[1]` · Applied: "Keep off steep slopes above cliffs, crevasses or gullies, where even a small sluff can sweep you over."; do_not[1] adds crevasses.
- H31 [major] `new_snow` · `uncertainty` · Applied: adds "If snow has fallen since the stored bulletin was issued, the bulletin does not include it and the danger is likely higher."
- H32 [major] `wind_slab` · `uncertainty` · Applied (see A17).
- H33 [major] `wind_slab` · `where_when.when` · Applied (merged with A18): "Forms quickly whenever wind moves loose snow, new or old, so also without fresh snowfall. Usually becomes harder to trigger within a few days, but can stay easy to trigger longer..." (EAWS: wind moves new or old snow).
- H34 [major] `wind_slab` · `steps[1]` · Applied (see A18): no fixed deadline, "above all for one to three days after strong wind, longer when cold".
- H35 [major] `wind_slab` · `steps[2]` · Applied: "If a drifted steep slope blocks your way, turn back rather than cross it."
- H36 [major] `persistent_weak_layers` · `spoken_summary` · Applied: "Avoid big steep slopes and the ground below them, above all where snow is thin or near rocks."; "travel conservatively" removed.
- H37 [major] `persistent_weak_layers` · `steps[0]` · Applied: "When this problem is named, keep to slopes under about 30 degrees, away from big steep slopes." (open item 9).
- H38 [major] `persistent_weak_layers` · `steps[1]` · Applied: "Avoid large steep slopes, above all those above gullies, hollows, crevasses or cliffs."
- H39 [major] `persistent_weak_layers` · `steps[2]` · Applied: "Keep off steep slopes where snow is thin, near rocks, or where thin snow turns deep."
- H40 [major] `persistent_weak_layers` · `steps[4]` · Applied, as an imperative: "Use snowpack tests only with training; never take a good result as proof that a slope will hold."
- H41 [major] `wet_snow` · `spoken_summary` · Applied (merged with A28 and V23): "Go only after a clear, freezing night; be off steep slopes and runout zones before the snow softens." EAWS says clear skies and cold let the wet surface freeze overnight.
- H42 [major] `wet_snow` · `steps[1]` · Applied: "After a warm or cloudy night without a hard refreeze, do not start; wait for a clear, freezing night."
- H43 [major] `wet_snow` · `steps` (added) · Applied: steps[5] "If rain falls on snow, leave steep slopes and runout zones at once."
- H44 [major] `wet_snow` · `do_not[0]` · Applied with accuracy's wording (see A29), which also covers earlier softening.
- H45 [major] `gliding_snow` · `uncertainty` · Applied (see A30).
- H46 [major] `README.md` · How the app uses it, steps 2 and 3 (fields shown) · Applied: the level and problem screens now also show `do_not`, `call_for_help_if`, `uncertainty`, `sources` and `source_checked`.
- H47 [major] `README.md` · Mapping notes (`no_rating`) and Gaps (Summer) · Applied in the README: fixed lines for `no_rating`, `no_snow` and no current bulletin, and the Summer gap points to them. Not added to the JSON, which would need a schema change (open item 11).
- H48 [major] `README.md` · How the app uses it, step 2 (several ratings) · Applied in the more cautious form (with A1 and V1): the app explains the highest level for the rest of the day even if the user is below the elevation limit now, instead of choosing the rating for the user's elevation.
- H49 [minor] `level_1_low` · `spoken_summary` · Applied (with V15): "but avalanches can be triggered in isolated cases ... Low is not no danger: cross slopes over about 40 degrees one at a time" (40 words; "still" dropped to fit).
- H50 [minor] `level_1_low` · `key_facts[3]` · Applied: "Natural avalanches are small or medium-sized at most, and a medium one can still bury and kill a person."
- H51 [minor] `level_1_low` · `key_facts[4]` · Applied: "Warning signs are rare; if you see any, the danger is likely higher than forecast."
- H52 [minor] `level_2_moderate` · `steps[1]` · Applied: "On those aspects and elevations, prefer gentler ground and avoid the steepest parts."
- H53 [minor] `level_3_considerable` · `steps[0]` · Applied: now steps[1], "Pick a route over gentle ground, away from steep slopes and runout zones, and agree where you turn back."
- H54 [minor] `level_4_high` · `steps[1]` · Applied: now steps[4], "Keep far from runout zones: large avalanches can run far onto flat ground."
- H55 [minor] levels 2 to 4 · `key_facts` (subdivisions) · Applied: rewritten with examples (for example 3-, 3= or 3+) plus "A minus is still that level: follow its advice in full."; "equals" dropped, since SLF describes = as "more or less in the middle".
- H56 [minor] `new_snow` · `recognise[1]` · Applied (see A15).
- H57 [minor] `new_snow` · `where_when.when` · Applied: "usually for a few days after, longer when cold" (open item 4).
- H58 [minor] `wind_slab` · `spoken_summary` · Applied: "slopes facing away from it" instead of "lee slopes"; `where_when.where` also explains "lee".
- H59 [minor] `wet_snow` · `steps[4]` · Applied: "Keep away from slopes below rock bands that warm in the sun."
- H60 [minor] `gliding_snow` · `spoken_summary` · Applied (merged with V24): "they cannot be predicted and release on their own" (the leaflet says backcountry users cannot trigger them).
- H61 [minor] `gliding_snow` · `steps[2]`, `steps[3]` · Applied (with V25): "as able to glide" and "pass below glide-prone slopes early in the day"; "exposed" removed.

## Voice (30 issues)

- V1 [critical] `README.md` · How the app uses it, step 2 (two ratings) · Applied (merged with A1 and H48): say every rating with its time, explain the highest, and read each problem with its time of day.
- V2 [critical] `README.md` · How the app uses it, step 1 (spoken bulletin line) · Applied: Swiss local time, always the day, the expiry warning first (with A4), and no level before the level's `spoken_summary`.
- V3 [major] `new_snow` · `spoken_summary` · Applied (merged with A16 and H26): "Keep off steep slopes during and for at least one to three days after heavy snowfall, longer when cold, above all on the first sunny day."
- V4 [major] `level_1_low` · `steps[3]` · Applied (see H1).
- V5 [major] `level_2_moderate` · `steps[5]` · Applied (see H2).
- V6 [major] `level_3_considerable` · `steps[4]` · Applied (see H3): "regroup only out of avalanche paths and runout zones".
- V7 [major] `level_3_considerable` · `spoken_summary` · Applied (merged with A8 and H15): "slopes over about 35 degrees", "officially open ski runs and trails", comma splice fixed.
- V8 [major] `level_5_very_high` · `spoken_summary` · Applied (merged with A14 and H7): "exposed" removed; "even from moderately steep slopes, reaching roads and villages".
- V9 [major] `level_5_very_high` · `do_not[0]` · Applied (merged with H9 and A14): names climbing, snowshoeing and hiking as well as skiing.
- V10 [major] `level_4_high`, `level_5_very_high` · `call_for_help_if` (added) · Applied to all 10 entries (merged with H14). No Rega page was opened, so no source was added (open item 1).
- V11 [major] `README.md` · How the app uses it, step 2 (fields shown) · Applied (see H46).
- V12 [major] `README.md` · How the app uses it, step 3 (fields shown) · Applied (see H46).
- V13 [major] `README.md` · Mapping notes (`no_snow` / `no_rating`) and Gaps (Summer) · Applied (merged with A3 and H47); "so check each slope on site" left out, because H12 shows it assumes training.
- V14 [major] `README.md` · Mapping notes (`no_distinct_avalanche_problem` / `favourable_situation`) · Applied: "The bulletin does not single out one avalanche problem here. Avalanches are still possible on steep slopes." ("today" became "here", because the bulletin may be old).
- V15 [minor] `level_1_low` · `spoken_summary` · Applied: "cross slopes over about 40 degrees one at a time".
- V16 [minor] `level_2_moderate` · `spoken_summary` · Applied: "cross slopes over about 35 degrees one at a time" (39 words).
- V17 [minor] `level_1_low` · `steps[4]` · Applied with harm's stricter wording (H21): leave steep terrain and turn back.
- V18 [minor] `level_2_moderate` · `steps[3]` · Applied (see A22).
- V19 [minor] `level_4_high` · `steps[3]`, `steps[4]` · Applied: the experience step merged into steps[0] (with A13 and H6); steps[6] "closed or in avalanche paths".
- V20 [minor] `wind_slab` · `spoken_summary`; `steps[1]` · Applied: "after strong wind" in both.
- V21 [minor] `wind_slab` · `uncertainty` · Applied (see A17).
- V22 [minor] `persistent_weak_layers` · `spoken_summary` · Applied in part: "buried in old snow" and "near rocks" added; "Keep to moderate slopes" not used, because H37 found "moderate" undefined (steps[0] now gives 30 degrees).
- V23 [minor] `wet_snow` · `spoken_summary` · Applied in part: "be off steep slopes and runout zones before the snow softens"; "release mostly on their own" replaced by accuracy's more cautious "people can trigger them too" (A28); "turn back if you sink in deeply" stays in steps[2] because it did not fit in 40 words.
- V24 [minor] `gliding_snow` · `spoken_summary` · Applied (merged with H60): "Keep away from slopes below glide cracks, and never stop under them."
- V25 [minor] `gliding_snow` · `steps[2]`, `steps[3]` · Applied: "rock-slab slopes ... as able to glide" and "pass below glide-prone slopes".
- V26 [minor] `gliding_snow` · `uncertainty` · Applied in merged form (A30 and H45): "cannot reliably spot glide cracks, even in a photo"; "a photo can show an open crack" not used, because it suggests reliable detection.
- V27 [minor] `README.md` · How the app uses it (speaking bulletin codes) · Applied: aspects and elevations as words, never `coreZoneText` raw.
- V28 [minor] `README.md` · Mapping notes (subdivisions) · Applied: `customData.CH.subdivision` `minus`, `neutral` or `plus`, spoken as lower part, middle or upper part.
- V29 [minor] `README.md` · How the app uses it, step 3 (length and titles) · Applied: at most two problem summaries, highest `dangerRatingValue` first (bulletin order if missing), each after its `title`; further problems by title only.
- V30 [minor] `README.md` extra fields; `SCHEMA.md`; `check_packs.py` · Applied in the README (`key_facts` listed). `SCHEMA.md` and `check_packs.py` are shared files outside this pack and were not changed (open item 14).

## Round 2 (2026-11-28)

- **Task:** extend the pack for the forecast handler: a sixth problem entry, EAWS colours on the levels, a new
  concepts pack, the app spec for when each concept is read, and the new optional `faq` field.
- **Files changed:** `avalanche_problems.json` (new entry `no_distinct_problem`), `avalanche_danger_levels.json`
  (colours, one source per level, one corrected key fact), `avalanche_concepts.json` (new, 6 entries),
  `avalanche.md` (regenerated; the renderer `render_md.py` now also takes the concepts file and shows colours and
  `faq`), `README.md` (steps 1 and 5, mapping notes, sources, gaps) and this section. Ids, the wording of the ten
  round-1 entries, `reviewed_by_expert: false` and their `source_checked` dates are unchanged except as listed under
  "Added".
- **Sources opened (WebFetch, 2026-11-28; 10 calls, 9 answered):** the SLF "Avalanche Bulletin Interpretation Guide"
  (edition November 2025: publication times, aspects and altitudes, no distinct avalanche problem, avalanche sizes,
  remote triggering, slope gradient terms); SLF "No distinct avalanche problem"; SLF "Ausgabezeit und Gültigkeit"
  (German page: 5 PM issue valid to 5 PM the next day, translations by 6 PM, 8 AM update when the evening bulletin
  had level 3 or higher anywhere, summer and autumn bulletins only after heavy snowfall, with guide amounts); the
  EAWS "Glossary" (aspect, its general altitude bands accurate to ±100 m, which are not the bulletin's limits, see RR1
  below; avalanche-prone location, runout zone, avalanche size); the
  EAWS downloads page (colour codes); the Valle d'Aosta snow and avalanche bulletin (English home page: publisher,
  zones including Cervinia, languages). Re-opened: the leaflet (30 degrees, slope classes, 20 x 20 m, slopes above
  and below, measuring with slope maps, poles or an inclinometer, rules of thumb, warning signs, remote triggering
  from flat ground, the danger plot in black, the next lower level outside it, issue at 8 and 17 h), SLF "Danger
  levels" (no colours; the level 3 and 4 wording on whumpfs and remote triggering) and the EAWS "Avalanche Danger
  Scale" (no colours; one icon for levels 4 and 5). Refused by the shared web-fetch budget: EAWS "Avalanche Size".
- **Checks:** all three JSON files pass `python3 -m json.tool`; `check_packs.py /mnt/project-files/content/` prints
  OK, with no error or warning for any pack. Own checks: every `spoken_summary` has at most 2 sentences and 40 words
  (35 to 38 for the new ones), every step is under 20 words, every concept has 3 to 7 key facts, every `faq` answer
  has at most 3 sentences and its own sources, and no app text (including `faq`, `key_facts` and `colour_name`)
  contains safe, safely or safety. The extended renderer reproduces the round-1 `avalanche.md` byte for byte from
  the round-1 data.

### Added

1. `avalanche_problems.json` → `no_distinct_problem` (SLF's "no distinct avalanche problem"), with the same fields
   as the other five plus 2 `faq` items, `source_checked` 2026-11-28: keep normal caution, any type of avalanche is
   still possible on steep slopes, it does not mean the snow is stable, follow the level's advice in full (SLF page
   and guide: a very inconclusive scenario, often at level 1, "normal caution is still advised", "any avalanche type
   is possible", not to be read as good conditions). Its `call_for_help_if` lines are copied unchanged from the other
   entries. The README now maps CAAML `no_distinct_avalanche_problem` and `favourable_situation` to it, replacing the
   fixed line from V14.
2. `avalanche_danger_levels.json` → `colour_name` and `colour_hex` after `headline`: 1 green `#CCFF66`, 2 yellow
   `#FFFF00`, 3 orange `#FF9900`, 4 red `#FF0000` (all four codes checked on the EAWS downloads page, which lists them
   as Low, Moderate, Considerable and High) and 5 "red with a black chequer pattern", `#FF0000` (see R2-1). The EAWS
   downloads page was added to each level's `sources` (accessed 2026-11-28); `source_checked` stays 2026-11-27.
3. `level_3_considerable` `key_facts[3]` corrected from "Whumpf sounds, shooting cracks and remote triggering are
   typical." to "Whumpf sounds and shooting cracks are typical; natural avalanches and remote triggering can occur."
   SLF "Danger levels" and the leaflet, both opened today, say remote triggering "can occur" at level 3 and "is
   typical" at level 4; the old line also contradicted the new `remote_triggering` concept.
4. `avalanche_concepts.json` (new pack, version 2026-11-28, 6 entries, every `source_checked` 2026-11-28,
   `reviewed_by_expert` false, each with 1 to 3 `faq` items):
   - `aspects_elevations`: the danger plot (aspects and elevations in black are the core zone), what an aspect is,
     200 m steps (first written as accurate to about 100 m; corrected in RR1 below), usually the next lower level
     outside the core zone but not zero, gradual
     limits (the next compass direction either side), a region and not your slope (guide, leaflet, EAWS glossary).
   - `slope_angle`: slabs need at least 30 degrees, the bulletin's slope terms, "steep" when no angle is given, the
     steepest 20 x 20 m, slopes above and below, the map's slope layer (colours slopes over 30 degrees, can miss
     small spots), runout zones under 15 degrees; FAQ on measuring with an inclinometer or two equal poles and the
     leaflet's rules of thumb (leaflet, guide, glossary).
   - `bulletin_times`: 5 PM issue valid to 5 PM the next day, translations by 6 PM, the 8 AM update rule, updates
     without notice, summer and autumn bulletins only after heavy snowfall (SLF German page, guide, leaflet).
   - `no_current_bulletin`: summer and autumn (bulletins only after heavy snowfall, as a guide 40 cm at 2500 m, 60 cm
     at 3000 m or 80 cm at 3500 m, while 10 to 20 cm can already be critical), an expired copy, wind slabs from old
     snow, and the Italian side, where the Aosta Valley bulletin applies and Summit does not store it (SLF German
     page, guide, leaflet, EAWS problems, the Valle d'Aosta page, the EAWS regions data).
   - `remote_triggering`: release from a point outside the slab and from flat ground next to a slope, can occur at
     level 3 and typical at level 4, long cracks with old snow problems, warning signs, runout zones (guide,
     leaflet, SLF "Danger levels", glossary).
   - `avalanche_sizes`: sizes 1 to 5 with what they can do and how long they run, from the SLF guide; size is set by
     destructive potential, runout length and dimension (glossary).
5. `README.md`: step 1 covers three cases (Italian side, no bulletin stored, expired) and reads
   `no_current_bulletin` in each; step 4's mapping sends the no-distinct-problem CAAML types to the new entry; the
   new step 5 and its table say when each concept is read aloud (at most one per answer, each once a day) and when
   it is shown on screen; new mapping notes for the colours, the slope layer's colour bands and `faq`; sources and
   gaps updated. The fixed line for a missing bulletin moved into step 1 plus the concept; the lines for expiry,
   `no_rating` and `no_snow` are unchanged.
6. `avalanche.md` regenerated with the extended renderer: a colour column and a "Map colour" line for the levels,
   `faq` under each entry that has one, and a "Bulletin concepts" section.

### Not added, and why

1. The slope layer's colour bands (yellow, orange, red): `context/CONTRACT.md` says red above 40 degrees, but
   lane/prep's `slope.png` follows swisstopo (40 to 45 red, over 45 purple). The packs only say that the layer
   colours slopes over 30 degrees (R2-2).
2. The two-pole method step by step: the leaflet shows it, but the opened text gives only the reading rule (the
   hanging pole touching the snow below the mark means steeper than 30 degrees; 10 cm is about 3 degrees), not where
   to place the poles. The FAQ names the method and points to the leaflet.
3. Definitions of "whumpf" and "shooting crack": not in the EAWS glossary, and no opened page defines them.
4. EAWS "Avalanche Size" lengths and volumes: the page was refused by the shared web-fetch budget. The sizes follow
   the SLF guide only; volumes were left out as not useful on the mountain.
5. Aosta Valley details: the page gives no publication times or validity, so the packs give none. Aosta micro-region
   names (for example "Cervinia and Upper Valpelline Valley" in the EAWS regions data) were not added, because Summit
   has no Aosta geometry to match a place to a zone.
6. "Plan one level higher when the bulletin is old" (harm H12): still not adopted (open item 12).
   `no_current_bulletin` says the danger is unknown, not zero, and keeps "the danger may now be higher" for an
   expired copy.
7. Glaciers: the `no_rating` line's "slopes high up and on glaciers can still slide" (open item 10) was not repeated
   in the new concept, because no opened page covers it.
8. `faq` on the ten round-1 entries: none, to keep their reviewed wording. A candidate from today's sources is the
   leaflet's "Strong winds will likely make it impossible to hear whumpf sounds" for `persistent_weak_layers`.

### Earlier open items after round 2

- 10: partly resolved. The missing-bulletin line now comes from `no_current_bulletin`, sourced on SLF's summer rule
  and the leaflet's critical new snow amounts; the `no_rating` line still has the unsourced glacier phrase.
- 11: partly resolved. The missing-bulletin and no-distinct-problem lines are now pack data (`no_current_bulletin`,
  `no_distinct_problem`); the expiry, `no_rating` and `no_snow` lines still live only in `README.md`.
- 14: resolved in the shared files (not by this writer): `SCHEMA.md` now lists the avalanche fields, the colours,
  the concepts pack and `faq`, and `check_packs.py` checks `headline`, `key_facts` and `faq`.
- 1 to 9, 12, 13 and 15 to 18: unchanged. None of the pages opened in round 2 covers a Rega call when stuck, glacier
  travel, closures at level 5, "longer when cold", the new-snow sum or surface examples, cross-loading, people
  triggering wet snow, or the 30-degree limit for old snow problems.

### New open items (round 2)

- R2-1 Needs a source check: level 5's black chequer pattern. The EAWS downloads page gives no separate code for
  Very high, and the EAWS danger scale page uses one icon for levels 4 and 5; the pattern comes from the task and
  from lane/prep's research note (`context/research/terrain-overlays.md` on `origin/lane/prep`, which cites the same
  EAWS page). `colour_hex` `#FF0000` is the EAWS code for High.
- R2-2 Team decision: the slope layer's colour bands (`context/CONTRACT.md` or lane/prep's `slope.png`). Once
  settled, the map legend shows them; the packs need no change.
- R2-3 Data and iOS: step 1's Italian-side rule needs `slf_regions.geojson` to cover all Swiss ground in the box.
  lane/content's file has CH-4222, CH-4224 and CH-4125 (82% of the box), while lane/prep's research names CH-4221,
  CH-4223 and CH-4212 as touching the tile. Check this before relying on "outside every region means Italy".
- R2-4 Data: step 5 uses `nextUpdate` and `avalancheSize` if the stored SLF file has them; check when
  `slf_bulletin.json` is fetched.
- R2-5 Needs review (harm): `aspects_elevations` says the danger outside the core zone is "usually about one level
  lower, but not zero" (SLF guide: customary in backcountry touring; leaflet: "the next lower danger level can
  usually be assumed"). Check that it cannot be heard as leave to relax just outside the core zone.
- R2-6 Needs a source check: `slope_angle` "steepness is often underestimated on sunny slopes" is the leaflet's
  sentence as extracted from the PDF; check its context there.
- R2-7 Source: `bulletin_times` and `no_current_bulletin` cite SLF's German page on publication times. Its English
  page (`.../about-the-avalanche-bulletin/publication-times-and-validity/`) is linked from it but was not opened;
  swap the source once someone opens it.
- R2-8 Voice: the expired case is now long (warning, `no_current_bulletin`, then the old bulletin), and in the
  no-bulletin case both the case line and the concept say there is no current bulletin. A voice reviewer should
  check both.
- R2-9 Repo copy: copy all six files, including the new `avalanche_concepts.json`, to `data/content/avalanche/` on
  `lane/content` before committing (open item 16).

### Review fixes (2026-11-28)

- **Review:** one reviewer checked round 2 for accuracy, harm and voice against the cited pages (7 WebFetch calls and 1
  search, no files edited): 13 issues (5 major, 8 minor) and verdicts on R2-1 to R2-9. All 13 were applied: RR7 with
  a small wording correction from the source, RR2 and RR11 with a small addition that follows from the fix, as their
  lines say. Ids, `reviewed_by_expert: false`, versions and `source_checked` dates are unchanged.
- **Files changed:** `avalanche_concepts.json` (5 entries), `avalanche_danger_levels.json` (`level_5_very_high`
  `colour_name`), `avalanche_problems.json` (`no_distinct_problem` `faq[0].q`), `README.md` (steps 1 and 5, mapping
  notes, sources, gaps), `avalanche.md` (regenerated; `render_md.py` now also shows a concept's `call_for_help_if`)
  and this file.
- **Sources re-opened by the writer (WebFetch, 2026-11-28; 3 calls, all answered):** SLF "Ausgabezeit und
  Gültigkeit" (summer bulletins only when the snowfall covers "mindestens ein ganzes Gebirgsmassiv"; the guide
  amounts are forecast new snow "pro Niederschlagsereignis (im Normalfall 1 - 3 Tage)"; "Lokale Schneefälle, z.B.
  durch einzelne Gewitterzellen, werden nicht berücksichtigt"; at most level 2 the morning update comes
  "situativ"; morning bulletins are "normalerweise im Bulletin des Vorabends angekündigt"); the SLF interpretation
  guide (p. 32: one level lower outside the core zone is a rule of thumb that "like every rule, is subject to
  exceptions"; p. 33: about one eighth of the compass, "often about 200 m up or down", "the given altitude is not a
  clearly defined boundary"; p. 37 to 38: size 1 "In extreme terrain there is a danger of falling", size 3 "Can cross
  flat terrain (well below 30°) over a distance of less than 50 m", size 4 "Traverses flat terrain (well below 30°)
  over a distance of more than 50 m. Can reach the valley floor."); the leaflet ("10–20 cm when conditions are
  unfavourable", with "strong winds", "low temperature" and "smooth and loose old snow surface" among the
  unfavourable conditions; "Even small avalanches can result in death or cause serious injuries"; "Is there danger of
  being swept over cliffs"; "Heed runout zones of very large avalanches"; "International emergency: 112").
- **Checks:** all three JSON files pass `python3 -m json.tool`; `check_packs.py /mnt/project-files/content/` reports
  no error or warning for the avalanche packs (its only error is in `first-aid/first_aid.json`: ids missing from
  another lane's pack). Own checks: every `spoken_summary` has at most 2 sentences and 40 words (the three new ones
  37, 37 and 38), every `faq` answer at most 3 sentences with its own sources, no phone number in a spoken summary,
  and no app text contains safe, safely or safety. The changed renderer reproduces the round-1 and round-2
  `avalanche.md` byte for byte from their data.

- RR1 [major] `avalanche_concepts.json` · `aspects_elevations` `key_facts[2]`, `faq[1].a` and `faq[1].sources` · Applied as proposed: "accurate to about 100 metres" (the EAWS glossary's accuracy for its general altitude bands, not the bulletin's limits) became the SLF guide's "not sharp: often for about 200 metres beyond the limit, the core zone's danger can still apply"; `faq[1]` cites the SLF guide instead of the glossary. The two round-2 lines above that recorded ±100 m are corrected.
- RR2 [major] `avalanche_concepts.json` · `avalanche_sizes` `spoken_summary` · Applied as proposed (37 words): "Keep far from runout zones: large avalanches can run onto flat ground, and very large ones can reach the valley floor. Even a small one can sweep you over a cliff or bury you in a gully." Added so the screen backs it: the runout across flat ground in `key_facts[3]` (size 3, up to about 50 m) and `key_facts[4]` (size 4, more than 50 m), from the guide's size table.
- RR3 [major] `avalanche_concepts.json` · `aspects_elevations` `spoken_summary` (R2-5), `key_facts[3]` · Applied as proposed (37 words): "Near those limits it can be just as high, and elsewhere it is usually lower, not zero." The optional `key_facts[3]` fix was applied too: "but there are exceptions and there is still some danger" (guide p. 32).
- RR4 [major] `avalanche_concepts.json` · `no_current_bulletin` `spoken_summary` · Applied as proposed (38 words): the second sentence is now "Without a current bulletin, any steep slope may slide: the danger is unknown, not zero.", so the first can no longer be heard as leave to go onto other steep slopes, and it no longer repeats the case line (R2-8).
- RR5 [major] `avalanche_concepts.json` `no_current_bulletin` and `README.md` step 1 · `call_for_help_if` · Applied as proposed: the burial and cut-off lines with 112 first ("in Switzerland also Rega 1414, in Valais 144"; the leaflet lists 112 as "International emergency"), the UIAA recommendation added to the entry's sources, and step 1 now shows `call_for_help_if`. The renderer shows it for concepts. The cut-off line keeps open item 1 (no opened page says to call when stuck).
- RR6 [minor] `avalanche_concepts.json` · `avalanche_sizes` `key_facts[1]` · Applied as proposed: "but in steep terrain it can make you fall". The guide says "In extreme terrain"; the wider "steep terrain" follows the EAWS glossary wording the reviewer quotes ("danger of people being carried/falling") and is the more cautious reading.
- RR7 [minor] `avalanche_concepts.json` · `no_current_bulletin` `key_facts[0]` and `[1]` · Applied with one correction: the SLF page says "mindestens ein ganzes Gebirgsmassiv", so the text says "at least a whole mountain massif", not "a whole mountain range"; "gets none" became "gets no bulletin". `[1]` now says the amounts are for one snowfall (usually 1 to 3 days).
- RR8 [minor] `avalanche_concepts.json` · `bulletin_times` `faq[1].a` · Applied as proposed: the 8 AM update also comes "at level 2 or lower only when needed", and the evening bulletin usually announces it.
- RR9 [minor] `avalanche_concepts.json` · `no_current_bulletin` `key_facts[2]` and `faq[1].a` · Applied as proposed: 10 to 20 cm is critical "when conditions are unfavourable, such as strong wind, cold, or a smooth or loose old snow surface" (the leaflet's list).
- RR10 [minor] `avalanche_concepts.json` · `slope_angle` `faq[2].a` · Applied as proposed: third sentence "It gives the angle at that one spot: the steepest part of the slope and the slopes above you can be steeper." (`get_terrain_info` in `shared/tools.json` returns one point).
- RR11 [minor] `README.md` · step 5 table · Applied: the `remote_triggering` row now comes directly below `bulletin_times`, above `aspects_elevations`. Its "Same" and that of `slope_angle` now read "When that trigger applies", so the new order cannot change their meaning.
- RR12 [minor] `avalanche_danger_levels.json` `level_5_very_high` `colour_name` and `README.md` mapping notes (R2-1) · Applied as proposed: `colour_name` is "red" (`colour_hex` `#FF0000` stays, the code the downloads page gives for High and Very high); the README says Summit draws its own black chequer over level-5 areas and badges, always shows 5 and "very high", and must not call the chequer an EAWS colour.
- RR13 [minor] `avalanche_problems.json` · `no_distinct_problem` `faq[0].q` · Applied as proposed: "What does 'no distinct avalanche problem' mean?"

### Open items after the review

- R2-1 closed (RR12). If someone opens a page that shows an EAWS pattern for level 5 (a candidate is the EAWS danger
  scale PDF 2018/19, which the reviewer found by search but did not open), the README may call it an EAWS colour.
- R2-2 unchanged (team decision on the slope layer's colour bands).
- R2-3 resolved by data: the reviewer's point-in-polygon check of the EAWS CH micro-regions file (2026-11-27) on a
  201 x 201 grid over the map box found only CH-4125, CH-4222 and CH-4224; 17.7% of the box is outside every Swiss
  region, all of it in the Aosta Valley. The Matterhorn, Breithorn and Theodul Pass points fall in Swiss regions.
  Border points are a new item (R2-10).
- R2-4 unchanged (`nextUpdate` and `avalancheSize` in the stored file).
- R2-5 closed (RR3).
- R2-6 resolved: the reviewer found "Slope steepness is underestimated on sunny slopes." in the leaflet's list of
  deceptions.
- R2-7 unchanged (the English page on publication times is still not opened).
- R2-8 partly resolved: `no_current_bulletin` no longer repeats the case line (RR4); the expired case is still long.
- R2-9 unchanged: the repo copy needs all six files.
- R2-10 Data (new): the region outlines are simplified, so a border summit can fall just outside every Swiss
  region and step 1 would call it Italy (the reviewer's check puts Pollux about 150 m outside). Consider a tolerance
  of about 200 m for border summits and passes, and test the tool's places near the border (for example Kleiner
  Pollux and Theodul pass) against it.

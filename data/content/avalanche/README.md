# avalanche/

Content packs for Summit's `get_avalanche_forecast(place)` tool: they explain, in speakable form, the danger
level and avalanche problems found in the stored official SLF bulletin, and the terms the bulletin uses. Built
2026-11-27 for the Big Berlin Hack, fixed on 2026-11-28 after an accuracy, harm and voice review, extended the same
day in round 2 and fixed again after the round-2 review (every change is listed in `REVIEW.md`).

## What is inside

| File | What |
| --- | --- |
| `avalanche_danger_levels.json` | Pack `avalanche_danger_levels`, version 2026-11-28, **5 entries** (European danger scale levels 1 to 5, with EAWS map colours) |
| `avalanche_problems.json` | Pack `avalanche_problems`, version 2026-11-28, **6 entries** (EAWS typical avalanche problems and SLF's "no distinct avalanche problem") |
| `avalanche_concepts.json` | Pack `avalanche_concepts`, version 2026-11-28, **6 entries** (the bulletin's terms, read by the forecast handler as step 1 and step 5 below say) |
| `avalanche.md` | All three packs laid out for human review (a generated copy; the JSON is what the app reads) |
| `REVIEW.md` | The 2026-11-28 review: open items first, then one line per reviewer issue; round 2 at the end |
| `README.md` | This file |

Level ids: `level_1_low`, `level_2_moderate`, `level_3_considerable`, `level_4_high`, `level_5_very_high`.
Problem ids: `new_snow`, `wind_slab`, `persistent_weak_layers`, `wet_snow`, `gliding_snow`, `no_distinct_problem`.
Concept ids: `aspects_elevations`, `slope_angle`, `bulletin_times`, `no_current_bulletin`, `remote_triggering`,
`avalanche_sizes`.

## How the app uses it

`get_avalanche_forecast(place)` first reads the facts from the stored bulletin (`terrain/public/data/slf_bulletin.json`):
region, every danger rating with its elevation and time of day, aspects, problems, publication time and validity.
Then it speaks and shows them in this order (the long form; while a bulletin with a level is current the voice says
the short form described after step 5, and steps 2 to 4 are the text on the card):

1. **Check that a current SLF bulletin applies.** In three cases the handler says the case line below and then
   reads the concept `no_current_bulletin` (its `spoken_summary`; `key_facts`, `call_for_help_if`, `uncertainty`,
   `faq`, `sources` and `source_checked` on screen):
   - **Italian side.** The place lies inside Summit's map box but outside every SLF warning region in
     `terrain/public/data/slf_regions.geojson` (CH-4222 Zermatt, CH-4224 Monte Rosa, CH-4125 Mountet). That is the
     Italian side, south of the border, about 18% of the box (`data/slf_regions_source.md`). Say: "This place is in
     Italy. The Swiss SLF bulletin does not cover it; the Aosta Valley avalanche bulletin does, and Summit does not
     have it." Read `no_current_bulletin`, then stop: never read a Swiss level for a place in Italy. The outlines
     are simplified, so a border summit or pass can fall just outside every Swiss region (Pollux by about 150 m);
     the data lane may add a tolerance for such points (`REVIEW.md`, R2-10).
   - **No bulletin stored** (for example from early summer to autumn, when SLF publishes bulletins only after heavy
     snowfall): say "There is no current SLF avalanche bulletin for this area." Read `no_current_bulletin`, then
     stop.
   - **Expired.** Compare the current time with the end of the bulletin's validity (`validTime.endTime`). If it has
     passed, say this first: "Warning: this bulletin has expired. It was issued on <weekday> at <time>. Conditions
     may have changed and the danger may now be higher." Read `no_current_bulletin`, then go on with steps 2 to 4,
     but never present its levels as today's, and read no further concept in step 5 (show them on screen only).
2. **Say when and where.** Say the issue day and time in Swiss local time (CAAML times carry a UTC offset, so
   convert them), then the place facts, for example: "SLF avalanche bulletin from yesterday, 5 PM, for north to east
   slopes above 2400 metres." Always say the day (today, yesterday, or the weekday and date), never the time alone.
   Do not say the level here; the level's `spoken_summary` starts with it.
3. **Say every rating, then explain the highest.** A region can have several danger ratings: by elevation band and,
   in spring, by time of day (`validTimePeriod` `all_day`, `earlier` or `later`, for example dry snow in the morning
   and wet snow later). Say each rating with its elevation and time, for example "level 2, moderate, in the morning,
   rising to level 3, considerable, for wet snow later in the day". Then take the highest level that applies for the
   rest of the day, even if the user is below an elevation limit now (routes change elevation), map it to the entry
   whose `level` equals it (1 = `level_1_low` ... 5 = `level_5_very_high`) and read its `spoken_summary`. Show
   `steps`, `do_not`, `call_for_help_if`, `key_facts`, `uncertainty`, `sources` and `source_checked`.
4. **Explain the problems.** Read at most two problem summaries, starting with the problems whose
   `dangerRatingValue` is highest (bulletin order if it is missing): say each entry's `title` and its time of day
   from `validTimePeriod`, then its `spoken_summary`. For any further problem, say only its title and that the
   details are on screen. For every problem, show `recognise`, `where_when.where`, `where_when.when`, `steps`,
   `do_not`, `call_for_help_if`, `uncertainty`, `sources` and `source_checked`. Where a problem entry is stricter
   than the level's advice, the stricter advice applies; each level's `key_facts` says so on screen.
5. **Explain the terms** (`avalanche_concepts.json`). After the problems, read at most one concept
   `spoken_summary`: the first concept in the table below whose trigger applies and that has not been read aloud
   yet that day. Show every concept whose trigger applies on screen (`title`, `key_facts`, `uncertainty`, `faq`,
   `sources`, `source_checked`), also those not read aloud.

| Concept | Read aloud in step 5 (at most one per answer, each once a day) | Shown on screen |
| --- | --- | --- |
| `no_current_bulletin` | Never in step 5: step 1 reads it every time the place is on the Italian side, no bulletin is stored or the stored one has expired | In those three cases |
| `bulletin_times` | The stored bulletin is current, but it is now past its `nextUpdate` time (if the file has one), or past 8 AM on the day after a 5 PM issue: SLF may have published an update that Summit does not have | With every forecast, next to the issue time |
| `remote_triggering` | The highest level for the day is 3 or 4, or `persistent_weak_layers` is among the problems | When that trigger applies |
| `aspects_elevations` | The answer said aspects or elevations aloud (steps 2 to 4), so whenever the handler reads aspects aloud | Whenever a rating or problem has aspects or elevations |
| `slope_angle` | The highest level for the day is 1 to 4 (their summaries give slope angles) | When that trigger applies |
| `avalanche_sizes` | The highest level for the day is 4 or 5 (their summaries name large or very large avalanches), or a problem in the stored file gives an avalanche size (`avalancheSize`, if SLF's CAAML has it) | Levels 3 to 5, and any problem with a size |

**Spoken short form** (Nicholas, 29 Nov; code in `BulletinBrief.swift`). Read in full, steps 2 to 4 take about a minute.
While a bulletin with a danger level is current the voice says instead, in this order: "SLF bulletin for <region>, issued
<today / yesterday / weekday and date>, <time>."; that it expires, in its last two hours; one sentence per rating, with its
subdivision "of level N", elevation and time of day; one sentence per place and time of day with the problems there (never
one list for different places: the last slopes would be heard for all of them); then the advice. Level 1: "Avalanches can
be triggered. Low is not no danger." Level 2: "Avalanches can be triggered. Choose your route carefully." With
`persistent_weak_layers`: "Avalanches can be triggered, also from a distance." **From level 3 up the level's whole
`spoken_summary` is read**, and at any level when `no_distinct_problem` is listed, because its own text asks for it. A
problem without slopes or heights says so in its own sentence, and "no distinct problem" is never tied to slopes: they are
the ones the level is given for. Nothing is shortened in step 1 (Italy, no bulletin, expired)
or when no rating has a level. The app does not show the card with the long form yet: its bulletin panel shows the level,
aspects, problems and the SLF's own comment.

Mapping notes for the data and iOS lanes:

- Danger ratings (`mainValue`) in CAAML bulletins are `low`, `moderate`, `considerable`, `high`, `very_high`; they map
  to the level ids in that order. `no_snow` and `no_rating` have no entry; a missing or expired bulletin and the
  Italian side use `no_current_bulletin` (step 1). Never say only "there is no rating"; say these fixed lines
  instead:
  - `no_rating`: "The bulletin gives no danger level for this area. That does not mean there is no avalanche danger:
    after fresh snow, wind or strong warming, slopes high up and on glaciers can still slide."
  - `no_snow`: "The bulletin reports little or no snow here. That does not mean there is no avalanche danger: snow
    higher up can still slide."
- The problem ids follow the EAWS names and should match CAAML problem types directly (`new_snow`, `wind_slab`,
  `persistent_weak_layers`, `wet_snow`, `gliding_snow`). A real SLF CAAML file (17 April 2026, seen by the voice
  reviewer) used `persistent_weak_layers`, `wet_snow` and `no_distinct_avalanche_problem`; check the other ids
  against the stored file. `cornices` has no entry here: use `hazards` → `cornice`. Map
  `no_distinct_avalanche_problem` and `favourable_situation` to the entry `no_distinct_problem` (the id is shorter
  than the CAAML name, so map it explicitly) and read it like any other problem: its `title`, then its
  `spoken_summary`, which replaces the fixed line used before round 2. Never say "no problem", and do not present
  it as stable conditions (SLF and EAWS say so explicitly).
- Speak bulletin codes as words: aspects as north, north-east and so on (never "N" or "NE"), elevations as "2600
  metres". Never read `coreZoneText` raw: it contains marks such as (2-), quote marks and "2600m".
- The SLF adds subdivisions at levels 2 to 4 (`customData.CH.subdivision`: `minus`, `neutral`, shown as =, or
  `plus`; otherwise null). Say them as "lower part", "middle" or "upper part" of the level, never as symbols. The
  levels' `key_facts` explain them on screen; a minus is still that level.
- Level colours: `colour_name` and `colour_hex` are the EAWS danger map colours (1 `#CCFF66`, 2 `#FFFF00`, 3
  `#FF9900`, 4 and 5 `#FF0000`, checked on the EAWS downloads page). Level 5 has no separate EAWS code: the
  downloads page groups High and Very high under `#FF0000`. So that level 5 never looks like level 4, Summit draws
  its own black chequer over level-5 areas and badges and always shows the number 5 and "very high". Do not call the
  chequer an EAWS colour unless someone opens a page that shows it. Use the colours for the avalanche layer, legends
  and level badges, always with the level number and name next to them, and never speak a colour name as advice.
  lane/prep's research saw a `fill` colour in SLF's GeoJSON that matched these; check the stored file.
- The slope layer's colour bands are not in the packs, because they are not settled: `context/CONTRACT.md` says red
  above 40 degrees, while lane/prep's `slope.png` follows swisstopo (40 to 45 red, over 45 purple). The packs only
  say that the layer colours slopes over 30 degrees; the map legend must show the bands.
- Extra fields: levels have `level` (number), `headline` (SLF wording), `colour_name`, `colour_hex` and `key_facts`
  (list, screen only); problems have `recognise` (list) and `where_when` (object with `where` and `when` strings);
  concepts have `key_facts` (list, screen only) instead of steps, and `no_current_bulletin` also has
  `call_for_help_if` (screen only), because in step 1 it can be the whole answer. Any entry may have `faq`, a list of
  `{q, a, sources}` for questions its spoken summary does not answer: show it on screen under the steps or key
  facts, with each answer's own sources. The model cannot pass a question, so the handler never reads `faq` aloud.

## Sources

Levels: SLF "Danger levels", the EAWS "Avalanche Danger Scale" and the SLF-led "Caution Avalanches!" leaflet (2022);
levels 2 and 3 also cite SLF "Additional load" (examples of low and high added loads), and every level cites the
EAWS downloads page for its colours.
Problems: the SLF typical avalanche problem pages (one per problem), EAWS "Avalanche Problems" and the same leaflet;
`no_distinct_problem` cites the SLF page "No distinct avalanche problem" and the SLF "Avalanche Bulletin
Interpretation Guide" (edition November 2025).
Concepts: the SLF interpretation guide, the leaflet, the EAWS "Glossary", SLF "Ausgabezeit und Gültigkeit" (the
German page on publication times and validity), EAWS "Avalanche Problems", the Valle d'Aosta snow and avalanche
bulletin (Regione Autonoma Valle d'Aosta) and the EAWS regions data that `slf_regions.geojson` comes from.
Every level and problem entry, and the concept `no_current_bulletin`, also cites the UIAA recommendation
"Electromagnetic interference in avalanche transceivers" (V1, 2023-10-26) for the phone rules in the burial line.
The original sources were opened with WebFetch on 2026-11-27. On 2026-11-28 the fixer re-opened the leaflet, SLF
"Danger levels" and EAWS "Avalanche Problems" to check the new wording, and opened SLF "Additional load" and the UIAA
recommendation. The SLF problem pages were not re-opened (the shared web-fetch budget was nearly used up), so some
new wording still needs a source check; see `REVIEW.md`. In round 2 (2026-11-28) the writer opened the SLF
interpretation guide, SLF "No distinct avalanche problem", SLF "Ausgabezeit und Gültigkeit", the EAWS "Glossary",
the EAWS downloads page and the Valle d'Aosta bulletin, and re-opened the leaflet, SLF "Danger levels" and the EAWS
"Avalanche Danger Scale". The EAWS "Avalanche Size" page was refused by the shared web-fetch budget, so the sizes
come from the SLF guide. After the round-2 review, the writer re-opened the SLF guide, SLF "Ausgabezeit und Gültigkeit"
and the leaflet to check the corrected wording.

## Gaps and judgement calls

- **Not reviewed by an expert.** An avalanche professional should check every entry. The open items from the
  2026-11-28 review are at the top of `REVIEW.md`, and round 2 adds its own at the end.
- **Statistics.** Shares of avalanche deaths per level (about 5, 30, 50, 10 and 1 percent) and how often each level
  is forecast are given by SLF, EAWS and the leaflet; the frequencies describe Switzerland and the Alps. The small
  shares at levels 4 and 5 come from how rarely those levels are forecast: SLF says the danger rises
  disproportionately with each level, and the key facts say so.
- **Slope angles.** The "about 40 / 35 / 30 degrees" limits per level combine SLF's behaviour advice ("extremely",
  "very", "moderately" steep) with the leaflet's slope classes. Following the leaflet, the angle is that of the
  steepest relevant part of the slope (about 20 x 20 m), and steep slopes above and below the route count too. The
  concept `slope_angle` explains this, and how to measure the angle, on screen.
- **Cornices** have no entry here (use `hazards` → `cornice`). SLF's "no distinct avalanche problem" has had the
  entry `no_distinct_problem` since round 2.
- **The bulletin goes out of date offline.** The app must say when the stored bulletin has expired (step 1), and
  every level's `uncertainty` says that an expired bulletin is out of date and that a higher level can apply later
  in a spring day. `bulletin_times` explains when SLF publishes and updates the bulletin.
- **Summer, autumn and early winter.** The scale and problems are written for winter bulletins. When no current
  bulletin is stored, the app reads `no_current_bulletin` (step 1). The fixed lines for `no_rating` and `no_snow`
  still live only in this README.
- **Italian side.** About 18% of the map box lies in Italy, where the Aosta Valley regional bulletin applies and the
  SLF bulletin does not. Summit does not store the Aosta Valley bulletin, so it reads `no_current_bulletin` there;
  that entry's call-for-help lines give 112 first.
- **Phones and transceivers.** Summit runs on a phone, so the burial line follows the UIAA interference advice:
  phones at least 20 cm from a sending transceiver, searchers' phones fully off (airplane mode is not enough), and
  searchers more than 10 m from any phone that is on.
- **Alpinist cases.** Since the review, every level and problem entry also says what to do when cut off (call Rega
  1414, in Valais 144, or 112), and so does `no_current_bulletin`, with 112 first; levels 1 to 3 say to keep
  spacing on a glacier with the rope. The avalanche sources do not cover these, so they are open items in
  `REVIEW.md`.

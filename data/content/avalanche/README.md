# avalanche/

Content packs for Summit's `get_avalanche_forecast(place)` tool: they explain, in speakable form, the danger
level and avalanche problems found in the stored official SLF bulletin. Built 2026-11-27 for the Big Berlin Hack and
fixed on 2026-11-28 after an accuracy, harm and voice review (every change is listed in `REVIEW.md`).

## What is inside

| File | What |
| --- | --- |
| `avalanche_danger_levels.json` | Pack `avalanche_danger_levels`, version 2026-11-28, **5 entries** (European danger scale levels 1 to 5) |
| `avalanche_problems.json` | Pack `avalanche_problems`, version 2026-11-28, **5 entries** (EAWS typical avalanche problems) |
| `avalanche.md` | Both packs laid out for human review (a generated copy; the JSON is what the app reads) |
| `REVIEW.md` | The 2026-11-28 review: open items first, then one line per reviewer issue |
| `README.md` | This file |

Level ids: `level_1_low`, `level_2_moderate`, `level_3_considerable`, `level_4_high`, `level_5_very_high`.
Problem ids: `new_snow`, `wind_slab`, `persistent_weak_layers`, `wet_snow`, `gliding_snow`.

## How the app uses it

`get_avalanche_forecast(place)` first reads the facts from the stored bulletin (`terrain/public/data/slf_bulletin.json`):
region, every danger rating with its elevation and time of day, aspects, problems, publication time and validity.
Then it speaks and shows them in this order:

1. **Check that the bulletin is current.** Compare the current time with the end of the bulletin's validity
   (`validTime.endTime`). If it has passed, say this first: "Warning: this bulletin has expired. It was issued on
   <weekday> at <time>. Conditions may have changed and the danger may now be higher." Then go on with steps 2 to 4,
   but never present its levels as today's.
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

Mapping notes for the data and iOS lanes:

- Danger ratings (`mainValue`) in CAAML bulletins are `low`, `moderate`, `considerable`, `high`, `very_high`; they map
  to the level ids in that order. `no_snow` and `no_rating` have no entry, and neither has a missing bulletin. Never
  say only "there is no rating"; say these fixed lines instead:
  - `no_rating`: "The bulletin gives no danger level for this area. That does not mean there is no avalanche danger:
    after fresh snow, wind or strong warming, slopes high up and on glaciers can still slide."
  - `no_snow`: "The bulletin reports little or no snow here. That does not mean there is no avalanche danger: snow
    higher up can still slide."
  - No current bulletin stored (for example in summer or early winter): "There is no current SLF avalanche bulletin
    for this area. That does not mean there is no avalanche danger: after fresh snow, wind or strong warming, slopes
    high up and on glaciers can still slide."
- The problem ids follow the EAWS names and should match CAAML problem types directly (`new_snow`, `wind_slab`,
  `persistent_weak_layers`, `wet_snow`, `gliding_snow`). A real SLF CAAML file (17 April 2026, seen by the voice
  reviewer) used `persistent_weak_layers`, `wet_snow` and `no_distinct_avalanche_problem`; check the other ids
  against the stored file. `cornices` has no entry here: use `hazards` → `cornice`. For
  `no_distinct_avalanche_problem` or `favourable_situation`, say exactly: "The bulletin does not single out one
  avalanche problem here. Avalanches are still possible on steep slopes." Never say "no problem", and do not present
  it as stable conditions (EAWS says so explicitly).
- Speak bulletin codes as words: aspects as north, north-east and so on (never "N" or "NE"), elevations as "2600
  metres". Never read `coreZoneText` raw: it contains marks such as (2-), quote marks and "2600m".
- The SLF adds subdivisions at levels 2 to 4 (`customData.CH.subdivision`: `minus`, `neutral`, shown as =, or
  `plus`; otherwise null). Say them as "lower part", "middle" or "upper part" of the level, never as symbols. The
  levels' `key_facts` explain them on screen; a minus is still that level.
- Extra fields: levels have `level` (number), `headline` (SLF wording) and `key_facts` (list, screen only); problems
  have `recognise` (list) and `where_when` (object with `where` and `when` strings).

## Sources

Levels: SLF "Danger levels", the EAWS "Avalanche Danger Scale" and the SLF-led "Caution Avalanches!" leaflet (2022);
levels 2 and 3 also cite SLF "Additional load" (examples of low and high added loads).
Problems: the SLF typical avalanche problem pages (one per problem), EAWS "Avalanche Problems" and the same leaflet.
Every entry also cites the UIAA recommendation "Electromagnetic interference in avalanche transceivers" (V1,
2023-10-26) for the phone rules in the burial line.
The original sources were opened with WebFetch on 2026-11-27. On 2026-11-28 the fixer re-opened the leaflet, SLF
"Danger levels" and EAWS "Avalanche Problems" to check the new wording, and opened SLF "Additional load" and the UIAA
recommendation. The SLF problem pages were not re-opened (the shared web-fetch budget was nearly used up), so some
new wording still needs a source check; see `REVIEW.md`.

## Gaps and judgement calls

- **Not reviewed by an expert.** An avalanche professional should check every entry. The open items from the
  2026-11-28 review are at the top of `REVIEW.md`.
- **Statistics.** Shares of avalanche deaths per level (about 5, 30, 50, 10 and 1 percent) and how often each level
  is forecast are given by SLF, EAWS and the leaflet; the frequencies describe Switzerland and the Alps. The small
  shares at levels 4 and 5 come from how rarely those levels are forecast: SLF says the danger rises
  disproportionately with each level, and the key facts say so.
- **Slope angles.** The "about 40 / 35 / 30 degrees" limits per level combine SLF's behaviour advice ("extremely",
  "very", "moderately" steep) with the leaflet's slope classes. Following the leaflet, the angle is that of the
  steepest relevant part of the slope (about 20 x 20 m), and steep slopes above and below the route count too.
- **Optional EAWS problems** (cornices, no distinct problem) have no entries; see the mapping notes above.
- **The bulletin goes out of date offline.** The app must say when the stored bulletin has expired (step 1), and
  every level's `uncertainty` says that an expired bulletin is out of date and that a higher level can apply later
  in a spring day.
- **Summer and early winter.** The scale and problems are written for winter bulletins. When no current bulletin is
  stored, the app says the fixed line in the mapping notes; those fixed lines live only in this README for now.
- **Phones and transceivers.** Summit runs on a phone, so the burial line follows the UIAA interference advice:
  phones at least 20 cm from a sending transceiver, searchers' phones fully off (airplane mode is not enough), and
  searchers more than 10 m from any phone that is on.
- **Alpinist cases.** Since the review, every entry also says what to do when cut off (call Rega 1414, in Valais
  144, or 112) and levels 1 to 3 say to keep spacing on a glacier with the rope; the avalanche sources do not cover
  these, so they are open items in `REVIEW.md`.

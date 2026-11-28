# hazards/

Content pack for Summit's `get_hazard_advice(hazard)` tool. Built 2026-11-27 for the Big Berlin Hack; fixes from
three independent reviews (accuracy, harm, voice) applied 2026-11-28, see `REVIEW.md`. Round 2 (also 2026-11-28)
added 21 sourced `faq` items to 8 entries and rewrote `other` so that it fits any unnamed hazard. A review of
round 2 then reworded 10 faq answers and the `other` summary.

## What is inside

| File | What |
| --- | --- |
| `hazards.json` | Pack `hazards`, version 2026-11-28, **17 entries**, one per value of the tool enum; **21 `faq` items** in 8 of them |
| `hazards.md` | The same content laid out for human review (a generated copy; the JSON is what the app reads) |
| `REVIEW.md` | The 2026-11-28 review: open items first, then one line per reviewer issue and what was done; at the end, round 2 (each faq item added or left out, and why) and the review of round 2 |
| `README.md` | This file |

Entry ids (exactly the `get_hazard_advice` enum): `crevasse`, `snow_bridge`, `cornice`, `avalanche`, `wet_snow_glide`, `rockfall`, `icefall_serac`, `slip_hard_snow_ice`, `whiteout_fog`, `lightning`, `storm_wind`, `cold`, `sun_heat`, `loose_moraine`, `glacier_stream`, `darkness_bivouac`, `other`.

## How the app uses it

- **`get_hazard_advice(hazard)`**: `hazard` is an entry `id`. Read `spoken_summary` aloud first. Show `steps`,
  `do_not`, `call_for_help_if`, `uncertainty`, the `sources` and `source_checked`. If the model cannot tell which
  hazard the user means, use `other` (get away from the danger, stop, look and listen, consider turning back;
  since round 2 it also covers water, animals and odd sounds).
- **`faq`** (optional, new in round 2): a list of `{"q", "a", "sources"}` for questions the spoken summary does
  not answer. Show them under the steps, each with its own sources (`content/SCHEMA.md`). Each `a` is at most 3
  short sentences. 21 items:
  `crevasse` 5, `snow_bridge` 1, `avalanche` 3, `slip_hard_snow_ice` 2, `storm_wind` 1, `sun_heat` 1, `darkness_bivouac` 2, `other` 6.
  The `other` items cover cows with calves,
  livestock guard dogs, Swiss trail markings, winter trails, frozen lakes and losing the path in clear weather.
- **`analyze_camera`**: `vision_prompt` is a complete prompt for the on-device vision model, one per hazard,
  with that hazard's `camera_signs` written in. It asks for one line per listed sign the model can see (sign,
  where in the image as top, middle or bottom and left, centre or right, confidence low/medium/high, with low when
  it is not sure), `No clear signs visible` or `Photo unclear`, never calls terrain safe, and always ends with
  "A photo cannot show every hazard. Check conditions on site." Rule 4 differs in three entries: `whiteout_fog`
  treats a white or grey scene as a whiteout sign, `lightning` accepts a photo of only sky and clouds, and `cold`
  drops "shows no terrain" so that close-ups of skin can be checked. `darkness_bivouac` checks a possible place to
  stop for the night. Show `photo_cannot_show` next to every vision result, including "No clear signs visible".
- **App guard for the vision model (a requirement for the iOS code, not yet confirmed as built):** do not rely on
  a 3B model to obey rules 5 and 6. The app appends "A photo cannot show every hazard. Check conditions on site."
  itself, and if the model output contains safe, safely, safety, "no hazard" or "all clear", it shows "No clear
  signs visible" instead, always together with `photo_cannot_show`.
- **`map_layers`**: values from the `set_layer` enum (`slope`, `avalanche`, `routes`, `satellite`, `topo`) that
  help with this hazard; the app can offer to switch them on.
- **`see_also`**: plain ids point to other hazard entries; `first_aid:<id>` points to the first-aid pack
  (`get_first_aid` enum). `cold` and `sun_heat` cover only the hazard and point to first aid for symptoms.
- `signs` = what you can see, hear or feel on the spot. `photo_cannot_show` = limits of judging from a photo.

## Rules followed

- No "safe", "safely" or "safety" in any text the app reads or shows. The only exception is `vision_prompt`,
  which names those words to forbid them in the vision model's output; it is never read or shown. Source titles
  may contain them.
- Every entry cites pages opened with WebFetch on 2026-11-27; no URL is guessed. The review added pages opened
  the same night: the UIAA recommendation on transceiver interference (`avalanche`), The Mountaineers on loose rock
  (`rockfall`, `loose_moraine`), the BFU/SAC leaflet for `loose_moraine` and the BMC river crossing guide for
  `snow_bridge`. All entries are `reviewed_by_expert: false`. No entry needed `status: "no_reliable_source"`.
- Round 2 faq items cite only pages opened with WebFetch on 2026-11-28 (their `accessed` date). New pages: MWIS
  wind-effect graphics, the SAC recommendations for mountain and alpine hiking, the Schweizer Wanderwege pages on
  animals and trail categories, and the BFU ice-skating page. The rewritten `other` adds the Schweizer Wanderwege
  animals page and DAV Unwetter im Gebirge to its own sources.
- faq answers are at most 3 short sentences and never use safe, safely or safety; `check_packs.py` checks that
  every item has `q`, `a` and sources.
- Spoken summaries are at most 2 sentences and 40 words; 3 to 7 steps of under 20 words each. A build script
  checked these limits, the ids, the map layers and the banned words. Phone numbers in spoken summaries are written
  digit by digit ("call Rega on 1 4 1 4"), as SCHEMA rule 6 asks.
- Emergency wording in `call_for_help_if` is always "call Rega 1414 or 112". The pack disclaimer adds that in
  Valais, including Zermatt, 144 reaches the cantonal rescue organisation KWRO directly (the emergency pack's
  `valais_note` has the sources).
- Avalanche advice points to the official SLF bulletin and its issue time (`avalanche`, `wet_snow_glide`), and
  warns that a stored copy may be out of date.

## Sources and the entries that use them

- [Technik und Taktik Hochtouren (Merkblatt, 3rd edition 2024, German)](https://www.bfu.ch/media/4nmpvai5/merkblatt_hochtouren_2024_de.pdf), Fachgruppe Sicherheit im Bergsport (SAC, Swiss Mountain Guides Association, BFU and partners): `crevasse`, `snow_bridge`, `cornice`, `rockfall`, `icefall_serac`, `slip_hard_snow_ice`, `whiteout_fog`, `lightning`, `storm_wind`, `cold`, `sun_heat`, `loose_moraine`, `darkness_bivouac`, `other`; faq in `crevasse`, `snow_bridge`, `slip_hard_snow_ice`, `sun_heat`, `darkness_bivouac`
- [EnviroTools: Phänomene auf Gletschern (glacier phenomena, 2017, German)](https://www.sac-cas.ch/fileadmin/Umwelt/Bergsport_und_Umwelt/Naturvertr%C3%A4glich_Bergsteigen/SAC-EnviroTools-Gletscherph%C3%A4nomene.pdf), Swiss Alpine Club SAC: `crevasse`, `snow_bridge`, `icefall_serac`, `whiteout_fog`, `loose_moraine`, `glacier_stream`
- [Gletschertouren: Taktik, Route, Risiko (Panorama 2/2025, German)](https://www.alpenverein.de/artikel/gletschertouren-taktik-route-risiko_f49ebf16-b537-4841-b3b4-ebf163bc17ac), German Alpine Club (DAV): `crevasse`, `snow_bridge`, `slip_hard_snow_ice`, `loose_moraine`; faq in `crevasse`, `snow_bridge`, `slip_hard_snow_ice`
- [Introducing the UIAA Alpine Summer Skills series (objective hazards extract)](https://www.theuiaa.org/introducing-the-uiaa-alpine-summer-skills-series/), UIAA (International Climbing and Mountaineering Federation): `crevasse`, `cornice`, `rockfall`, `icefall_serac`, `loose_moraine`
- [Electromagnetic interference in avalanche transceivers (UIAA recommendation, V1, 26 October 2023)](https://www.theuiaa.org/documents/safety/UIAA-Avalanche-Beacons-Recommendation.pdf), UIAA (International Climbing and Mountaineering Federation): `avalanche`
- [Unseen Danger: Navigating Snow Bridge Hazards (27 May 2021)](https://www.mountaineers.org/blog/unseen-danger-navigating-snow-bridge-hazards), The Mountaineers: `snow_bridge`
- [How To: Navigate Loose Rock](https://mountaineers.org/blog/how-to-navigate-loose-rock), The Mountaineers: `rockfall`, `loose_moraine`
- [Veränderte Bedingungen in den Alpen (Panorama 4/2023, German)](https://www.alpenverein.de/artikel/klimawandel-bedingungen-in-den-alpen_139e3058-dba7-4e3e-91f4-a6f09de24b1f), German Alpine Club (DAV): `snow_bridge`, `rockfall`, `icefall_serac`, `slip_hard_snow_ice`, `sun_heat`, `loose_moraine`, `glacier_stream`
- [Hitzesommer 2026: Folgen für den Bergsport (14 August 2026, German)](https://www.alpenverein.de/artikel/hitzesommer-2026-auswirkungen-bergsport_8b805c3d-dfce-435c-be50-af8c29d38a8e), German Alpine Club (DAV): `snow_bridge`, `rockfall`, `sun_heat`, `glacier_stream`; faq in `sun_heat`
- [Beautiful but dangerous: how cornices are formed (SLF news, 21 March 2023)](https://slf.ch/en/news/beautiful-but-dangerous-how-cornices-are-formed), WSL Institute for Snow and Avalanche Research SLF: `cornice`
- [Avalanche Problems](https://www.avalanches.org/standards/avalanche-problems/), European Avalanche Warning Services (EAWS): `cornice`, `avalanche`, `wet_snow_glide`
- [How to survive a whiteout on the hills](https://www.thebmc.co.uk/en/hill-skills-how-to-survive-a-whiteout), British Mountaineering Council (BMC): `cornice`, `whiteout_fog`, `darkness_bivouac`
- [Caution Avalanches! (avalanche leaflet, 8th edition 2022)](https://www.slf.ch/fileadmin/user_upload/SLF/Lawinen/Lawinenkunde_und_Praevention/KAT/20221218_Lawinenfolder_e-web.pdf), WSL Institute for Snow and Avalanche Research SLF with SAC, Swiss Mountain Guides, Alpine Rescue Switzerland, BFU and partners: `avalanche`, `wet_snow_glide`, `other`; faq in `avalanche`
- [Danger levels](https://www.slf.ch/en/avalanche-bulletin-and-snow-situation/about-the-avalanche-bulletin/danger-levels/), WSL Institute for Snow and Avalanche Research SLF: `avalanche`
- [Wet snow (typical avalanche problems)](https://www.slf.ch/en/avalanche-bulletin-and-snow-situation/about-the-avalanche-bulletin/typical-avalanche-problems/wet-snow-avalanches/), WSL Institute for Snow and Avalanche Research SLF: `wet_snow_glide`
- [Gliding snow (typical avalanche problems)](https://www.slf.ch/en/avalanche-bulletin-and-snow-situation/about-the-avalanche-bulletin/typical-avalanche-problems/gliding-avalanches/), WSL Institute for Snow and Avalanche Research SLF: `wet_snow_glide`
- [Rockfalls, rockslides and more: FAQ and dossier](https://www.slf.ch/en/natural-hazards/rockfalls-rockslides-and-more-faq-and-dossier/), WSL Institute for Snow and Avalanche Research SLF: `rockfall`
- [Vorsicht Rutschgefahr: Schneefelder (16 April 2025, German)](https://www.alpenverein.de/artikel/wandern-schneefelder_904a65a4-06a9-465a-9ee1-42e7e0f6f21a), German Alpine Club (DAV): `slip_hard_snow_ice`, `other`
- [Unwetter im Gebirge: Das musst du wissen (2 June 2026, German)](https://www.alpenverein.de/artikel/unwetter-im-gebirge_abf33f74-f927-48ab-975d-d297b38332cd), German Alpine Club (DAV): `lightning`, `storm_wind`, `cold`, `darkness_bivouac`, `other`
- [Lightning management for backcountry campers and hikers (John Gookin, 2012)](https://www.weather.gov/media/owlie/backcountry_lightning.pdf), US National Weather Service (hosted document; author John Gookin, NOLS): `lightning`
- [When a Safe Building or Vehicle is Nearby (lightning safety outdoors)](https://www.weather.gov/safety/lightning-outdoors), US National Weather Service (NOAA): `lightning`
- [What wind speed is dangerous in the mountains? (23 October 2026)](https://osmaps.com/discover/guides/what-wind-speed-is-dangerous-in-the-mountains/), Ordnance Survey (OS Maps Discover), quoting Scottish Mountain Rescue: `storm_wind`; faq in `storm_wind`
- [Understanding Wind Chill](https://www.weather.gov/safety/cold-wind-chill-chart), US National Weather Service (NOAA): `cold`
- [During Extremely Cold Weather](https://www.weather.gov/safety/cold-during), US National Weather Service (NOAA): `cold`
- [Radiation: Ultraviolet (UV) radiation (what is UV, factors affecting UV levels)](https://www.who.int/uv/faq/whatisuv/en/), World Health Organization (WHO): `sun_heat`
- [Hill skills: river crossings](https://www.thebmc.co.uk/hill-skills-river-crossings), British Mountaineering Council (BMC): `snow_bridge`, `glacier_stream`
- [How to go hill walking at night](https://www.thebmc.co.uk/hill-skills-how-to-go-hill-walking-at-night), British Mountaineering Council (BMC): `darkness_bivouac`
- [What to do in a hill walking emergency](https://thebmc.co.uk/en/what-to-do-in-a-hill-walking-emergency), British Mountaineering Council (BMC): `darkness_bivouac`
- [Sicher unterwegs beim Berg- und Alpinwandern: 10 Empfehlungen (German)](https://www.sac-cas.ch/de/ausbildung-und-sicherheit/sicher-unterwegs/sicher-unterwegs-beim-berg-und-alpinwandern/), Swiss Alpine Club SAC: faq in `slip_hard_snow_ice`, `other`
- [Introducing wind-effect graphics (22 January 2023)](https://mwis.org.uk/blog/post/wind-graphics), Mountain Weather Information Service (MWIS, UK): faq in `storm_wind`
- [Mutterkühe, Herdenschutzhunde, Wölfe und Bären (animals on the trail, German)](https://www.schweizer-wanderwege.ch/de/wandern/unterwegs/tiere), Swiss Hiking Federation (Schweizer Wanderwege): `other`; faq in `other`
- [Wanderwegkategorien (trail categories, German)](https://www.schweizer-wanderwege.ch/de/wissen/signalisation/wegkategorien), Swiss Hiking Federation (Schweizer Wanderwege): faq in `other`
- [Schlittschuhlaufen: Sicher auf dem Eis (ice skating, German)](https://www.bfu.ch/de/ratgeber/schlittschuhlaufen), Swiss Council for Accident Prevention (BFU): faq in `other`

## Gaps and judgement calls

- **Not reviewed by an expert.** A mountain guide should check every entry before real use. `REVIEW.md` lists
  the protective qualifiers that the review added without a direct source line.
- **German sources.** The BFU/SAC leaflet (Technik und Taktik Hochtouren), SAC EnviroTools and the DAV articles are
  German; they are paraphrased in English and translation slips are possible (the review found one: "hollows" for
  crevasse-poor ground, now removed).
- **Lightning and UV.** MeteoSwiss and natural-hazards.ch pages could not be read (JavaScript-only), so
  `lightning` uses DAV, the BFU/SAC leaflet and the US National Weather Service, and `sun_heat` uses WHO for UV.
  The NWS main page says no place outdoors is fully protected and does not teach the crouch; DAV, BFU and the
  NWS-hosted NOLS paper describe it as a last resort, and the spoken summary now says "only as a last resort".
- **Wind.** No alpine-club source gave wind-speed limits, so the `storm_wind` summary and steps give no numbers.
  Since round 2, its faq gives rough figures from the UK Mountain Weather Information Service (MWIS), converted
  from mph and rounded: wind from about 30 to 40 km/h affects balance, and from about 50 km/h strong gusts can
  knock you over (the MWIS table). It adds the Ordnance Survey point that no single number marks the limit. The entry uses an
  Ordnance Survey guide that quotes Scottish Mountain Rescue, plus the BFU/SAC leaflet and DAV. It no longer sends people to
  the lee side on snow, where cornices and drifts build.
- **Snow bridges.** No Swiss page covered crossing technique; `snow_bridge` uses The Mountaineers (US club) plus
  DAV articles and the BFU/SAC leaflet.
- **Glacier streams.** Timing and moulins come from SAC and DAV; wading technique, the rope warning and what to do
  if someone is swept away come from the BMC river crossing guide (general rivers, not glacier streams). The BMC
  page gives no depth limit, so no knee-height rule is stated.
- **Cold.** Medical content is left to the first-aid pack; `cold` only lists early warning signs and points there.
  Clothing and food advice comes from the US National Weather Service (written for cold weather in general, not
  mountains), wind and wet-clothing risks from DAV and the BFU/SAC leaflet.
- **Phones and transceivers.** The UIAA recommendation asks for more than 20 cm between a sending transceiver and
  electronics, and in search mode for phones switched completely off or more than 10 m away; the SLF leaflet gives
  no distance. `avalanche` follows the UIAA figures, because Summit itself runs on the phone.
- **Found in sources during the review:** shouting "Rock!" (The Mountaineers), the crampon position in an ice-axe
  arrest ("knees in the snow, feet in the air", BFU/SAC leaflet), and sitting on a dry rucksack or rope as an
  insulating base (DAV Unwetter im Gebirge; the first-aid and emergency packs do the same).
- **Still left out for lack of an opened source:** Alpine wind-speed thresholds (the faq uses MWIS, see Wind), a
  knee-height limit for wading,
  ventilating a snow cave, not shining a headlamp at a helicopter, distance from a cave roof in a thunderstorm, and
  when SLF publishes bulletins outside winter. Round 2 also left out (see `REVIEW.md`, Round 2): crossing a
  bergschrund or randkluft, serac sounds, hollow sounds in drifted snow, wind-built snow bridges, debris flows and
  flash floods, closures, the pink colour of winter trails, and Swiss death statistics for falls.
- **Fetch budget.** The shared web-fetch budget ran out partway through the session and again during the review,
  so a few pages (for example the WHO sun-protection fact sheet, the NOLS lightning paper and the NWS cold page)
  were not re-opened. `sun_heat` names glacier glasses or goggles and sunscreen but gives no lens category; the
  first-aid pack (`first_aid:snow_blindness`) gives category 3 or 4 and covers sunburn. In round 2 the budget ran out
  twice, so pages found by search (SAC Bergnotfallstatistik, naturgefahren.ch behaviour advice, the Schweizer
  Wanderwege winter-trail blog) were not opened.
- **Camera content is untested.** `camera_signs` and `vision_prompt` come from the sources' lists of signs and
  have not been run on the vision model. The review changed the shared rules, so `eval_vision.py` should be re-run.
- **Old draft.** `/mnt/project-files/hazard-checklists/` was left untouched. Its signs, "not visible in a photo"
  lists and all six sources were kept and re-opened. Its snow-bridge advice is now sourced to DAV and The
  Mountaineers, because the BFU/SAC leaflet does not cover snow bridges. Its vision-prompt closing line used
  the word "safety" and was replaced.

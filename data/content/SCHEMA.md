# Summit content packs: shared schema

Summit's on-device model only picks a tool. Lookup tools read a short answer aloud from these packs, and the screen shows the steps, the source and the date. The model never writes advice itself, so these packs are the advice.

## Packs and the tool enums they serve

| Pack | Folder | Tool | Enum |
| --- | --- | --- | --- |
| `hazards` | `hazards/` | `get_hazard_advice(hazard)` | crevasse, snow_bridge, cornice, avalanche, wet_snow_glide, rockfall, icefall_serac, slip_hard_snow_ice, whiteout_fog, lightning, storm_wind, cold, sun_heat, loose_moraine, glacier_stream, darkness_bivouac, other |
| `avalanche_danger_levels`, `avalanche_problems`, `avalanche_concepts` | `avalanche/` | `get_avalanche_forecast(place)` (spoken explanation of the level, the problem and the bulletin's terms) | level_1_low … level_5_very_high; new_snow, wind_slab, persistent_weak_layers, wet_snow, gliding_snow, no_distinct_problem; concepts such as aspects_elevations, slope_angle, bulletin_times, no_current_bulletin |
| `first_aid` | `first-aid/` | `get_first_aid(condition)` | bleeding, fracture, sprain, head_injury, hypothermia, frostbite, altitude_sickness, exhaustion, snow_blindness, sunburn, dehydration, heat_illness, blisters, burns, suspension_trauma, lightning_injury, avalanche_victim, unresponsive_breathing, cpr, low_blood_sugar, allergic_reaction, spine_injury, chest_pain, choking, carbon_monoxide, stroke, seizure, breathing_difficulty, other |
| `emergency` | `emergency/` | `create_emergency_report(...)` (emergency screen) | numbers, call script, alpine_distress_signal, helicopter_signals, helicopter_approach, no_signal, mark_position, waiting_for_rescue, avalanche_burial, crevasse_fall, stuck_or_lost, move_or_wait, going_for_help |
| `gear_fixes` | `gear-fixes/` | `get_gear_fix(item, problem)` | items: crampon, ice_axe, trekking_pole, harness, rope, carabiner, belay_device, prusik_cord, sling, boot, gloves, eyewear, headlamp, backpack, tent, stove, skins, ski_binding, jacket_clothing, shelter, water, phone, helmet, avalanche_gear, other. problems: broken, lost, loose, wet_or_frozen, not_working, damaged |

## File shape

```json
{
  "pack": "first_aid",
  "title": "First aid",
  "version": "2026-11-28",
  "language": "en",
  "disclaimer": "General guidance from the listed sources, not checked by a medical or mountain professional. It does not replace training, a guide or rescue services.",
  "entries": [
    {
      "id": "frostbite",
      "title": "Frostbite",
      "spoken_summary": "At most 2 sentences and 40 words. Read aloud first.",
      "steps": ["3 to 7 short imperative steps, each under 20 words"],
      "do_not": ["..."],
      "call_for_help_if": ["... call Rega 1414 or 112"],
      "uncertainty": "What the app cannot know, or when this does not apply.",
      "sources": [{"title": "...", "publisher": "...", "url": "https://...", "accessed": "2026-11-27"}],
      "source_checked": "2026-11-27",
      "reviewed_by_expert": false
    }
  ]
}
```

Pack-specific fields:

- `hazards`: `signs`, `photo_cannot_show`, `camera_signs`, `vision_prompt` (for the on-device vision model: list visible signs, never call terrain safe), `map_layers` (slope, avalanche, routes, satellite, topo).
- `first_aid`: `call_for_help_if`, `improvise_with` (substitutes from typical alpine kit, only where a source supports it), `emergency` (true = always call), `related`. Top level: `emergency_numbers`, `suggested_cards_for_incident_type`, `injury_keywords`, `injury_keyword_priority` and `card_for_injury` (which card the emergency screen shows; see `first-aid/README.md`).
- `emergency`: entries like `first_aid` (`call_for_help_if`, `faq`). Top level: `numbers`, `how_to_alert_rega`, `rescue_call_script` (template and placeholders), `suggested_cards_for_incident_type` and `suggested_cards_when_call_fails` (quick links; see `emergency/README.md`).
- `gear_fixes`: each item entry has `problems`, keyed by problem id, each with `spoken_summary`, `steps`, `do_not`, `turn_back_if`, `uncertainty`, `sources`, `techniques_used`, optional `status: "no_reliable_substitute"`. A top-level `techniques` array holds the knots and hitches the fixes use.
  Lookup: `entries[item].problems[problem]`; if that pair is missing, try the same item's `broken` for `damaged` (or `damaged` for `broken`), then `other.problems[problem]`. If the model gave no problem, don't pick one: ask which it is, naming that item's problems in plain words, and show them as buttons (same rules in `gear-fixes/README.md`).
- `avalanche_danger_levels`: also `level`, `headline`, `key_facts`, `colour_name`, `colour_hex` (EAWS map colours).
- `avalanche_concepts`: `key_facts` instead of steps; the forecast handler reads them when the bulletin uses the term (see `avalanche/README.md`).
- Any entry may carry `faq`: a list of `{"q", "a", "sources"}` for questions the spoken summary does not answer. `a` is at most 3 short sentences; the screen shows them under the steps.
- Any entry that cannot be sourced reliably carries `"status": "no_reliable_source"` and tells the user to turn back or call for help.

## Rules

1. Never use "safe", "safely" or "safety" in text the app reads or shows. Source titles may contain them.
2. Every entry cites at least one real page that was opened when the entry was written. No guessed URLs.
3. Paraphrased, short and speakable.
4. Swiss numbers: Rega 1414 (air rescue), 112 (European emergency), 144 (ambulance).
5. `reviewed_by_expert` stays `false` until a qualified person has checked the entry.
6. In `spoken_summary`, write phone numbers digit by digit with spaces ("call Rega on 1 4 1 4", "1 1 2", "1 4 4"),
   because a voice reads 1414 as "fourteen fourteen". Screen text (steps and the rest) keeps the normal form, 1414.

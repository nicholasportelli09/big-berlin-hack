# Use cases: what a user can say, and what happens

Every spoken request goes through the same pipeline. This file lists the requests Summit must handle, the exact
tool call our distil model should output for each, and where today's tools have no answer yet. The tool names and
values are the 13-tool plan in `context/MODEL-TRAINING.md` (branch `lane/model-upgrade`, not merged yet).

## Architecture

![How SUMMIT works, as built](../docs/architecture/architecture.png)

The diagram is the simplified view (Nicholas, 28 Nov). The decided design is in `context/ARCHITECTURE.md` (Wiktor,
28 Nov 13:30): WhisperKit -> a trained **task router** (label: `controller`, `emergency`, `knowledge`, `vision`,
`none`) -> the **specialist** model for that label (LoRA adapters on one Qwen3.5-2B) -> app code runs the call on
stored data -> Gradium Phonon speaks. **Phone only, no laptop; the front end is SwiftUI** (DECISIONS, 28 Nov).

- **The models pick actions; they never write facts or advice.** Every answer the user hears comes from the SLF
  bulletin, swisstopo terrain, GPS or our sourced cards. That is why they cannot invent a danger level or a slope
  angle, and why they are scored on exact match.
- **Hardware allocation** (from the diagram): proposed, not measured. Actual scheduling depends on iOS and the
  inference libraries. Peak memory in `ARCHITECTURE.md`: about 3 GB.
- The tables below give the tool call each request should end in, and the router label that reaches it. Tool
  names are from `shared/tools.json`; `analyze_camera` became the vision path (photo -> describer -> interpreter
  -> `assess_hazards`) in `ARCHITECTURE.md`.

## How to read the tables

- **Covered:** one of the 13 tools handles it; the call shown is the expected label.
- **Border:** a tool exists, but the right label is a judgement call. The model lane must pick one rule and teach
  it the same way everywhere (task description, seed rows, validator).
- **Not covered:** no tool or value fits. It needs a new tool or value before the next teacher round (every tool
  change restarts the teacher check), or app work, or it stays out of scope.

"my_position" means the user's GPS position. Replies are read by Phonon and shown on screen.

## Navigation and terrain

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "Where are we right now?" | `get_my_position({ info: "location" })` | knowledge | Covered | Reply: nearest named place + distance |
| "What's our current elevation?" | `get_terrain_info({ place: "my_position" })` | knowledge | Covered | Rule 6: altitude stays `get_terrain_info` |
| "Show me the Hörnli hut." | `fly_to({ place: "Hörnli hut" })` | controller | Covered | |
| "Show me slopes steeper than 30 degrees." | `set_layer({ layer: "slope", visible: true })` | controller | Covered | |
| "Which direction are we facing?" | `get_my_position({ info: "heading" })` | knowledge | Covered | Compass heading |
| "Show me nearby mountain huts." | none | none | Not covered | Options: a `huts` value in `set_layer`, or the app shows huts on every map |
| "How steep is the terrain ahead?" | `get_terrain_info({ place: "my_position" })` | knowledge | Border | Same call as "how steep is it here". "Ahead" needs app logic: sample the slope 50 to 100 m along the compass heading |

## Route information

`show_route` only knows four named routes. Nothing tracks progress along a route the user is on.
`trace_route` (controller, `context/ARCHITECTURE.md`) plans a new walking route to a named place on the height
grid; it does not cover a route the user planned earlier or progress along it.

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "Show me our planned route." | none | none | Not covered | Needs a "planned" route value, or a way to set the active route |
| "How far are we from our destination?" | none | none | Not covered | Needs route progress (GPS vs route line) |
| "How much elevation gain is remaining?" | none | none | Not covered | Same |
| "Have we deviated from our route?" | none | none | Not covered | Same; distance from the route line |
| "Show me the elevation profile." | none | none | Not covered | Needs a profile view |
| "Show me our downloaded return route." | none | none | Not covered | Needs a "return" route value |

Proposal if the team wants these (one decision, before the new root Dataset):
`get_route_progress({ info: "distance_remaining" | "ascent_remaining" | "off_route" | "elevation_profile" })`
for the active route, plus `planned` and `return` values in `show_route`. Data: `terrain/public/data/routes.geojson`
already has the four route lines; progress is GPS-to-line maths in the app.

## Avalanche intelligence

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "What's the avalanche danger in this region?" | `get_avalanche_forecast({ place: "my_position" })` | knowledge | Covered | |
| "What does avalanche danger level three mean?" | `get_alpine_info({ topic: "level_3_considerable" })` | knowledge | Covered | General meaning, not today's level |
| "Which slope orientations are affected?" | `get_avalanche_forecast({ place: "my_position" })` | knowledge | Covered | No `topic` on the forecast tool (decided); the reply reads the bulletin summary, which includes aspects |
| "What elevations are affected?" | `get_avalanche_forecast({ place: "my_position" })` | knowledge | Covered | Same |
| "What are the main avalanche problems?" | `get_avalanche_forecast({ place: "my_position" })` | knowledge | Covered | Same |
| "When was the bulletin last updated?" | `get_avalanche_forecast({ place: "my_position" })` | knowledge | Border | Today's issue time is the forecast; `get_alpine_info({ topic: "bulletin_times" })` is when bulletins are published in general |
| "What does a whumpf sound indicate?" | `get_alpine_info({ topic: "remote_triggering" })` | knowledge | Border | Could also be `persistent_weak_layers` or `get_hazard_advice({ hazard: "avalanche" })`; pick one |

Micro-scale risk (finer than the SLF region): when `get_terrain_info` runs, the app checks that point's slope angle,
aspect and elevation against the bulletin's critical aspects and elevations, and says whether it matches. On a
glacier it adds "crevasses possible" (glacier outlines needed from swisstopo). This is app work; no tool change.
Wording: "matches the bulletin's critical aspects", never "safe".

## Camera-based hazard recognition

All of these are `analyze_camera()`. The SLM never sees the photo: the app opens the camera, an open-source vision
model names a possible hazard, and the app reads our stored card for it (`context/CAMERA-HAZARDS.md`).

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "Does this look like a crevasse?" | `analyze_camera()` | vision | Covered | Vision label `crevasse` |
| "Is that a snow cornice?" | `analyze_camera()` | vision | Covered | `cornice` |
| "Is this avalanche debris?" | `analyze_camera()` | vision | Covered | `avalanche` |
| "What are these cracks in the snow?" | `analyze_camera()` | vision | Covered | Shooting cracks are not a vision label yet; falls back to `other` |
| "What potential hazards are visible in this image?" | `analyze_camera()` | vision | Covered | |

Every answer ends with: "Possible hazard only. The camera can miss things; check it yourself." Never an all-clear.
Photos sent from the library use the same flow (app UI, no tool change). The vision model is the stretch goal and
has no measured accuracy yet.

## Alpine knowledge

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "What is a persistent weak layer?" | `get_alpine_info({ topic: "persistent_weak_layers" })` | knowledge | Covered | |
| "What are the signs of altitude sickness?" | `get_first_aid({ condition: "altitude_sickness" })` | knowledge | Covered | Medical questions go to first aid, not alpine info |
| "How does an avalanche transceiver work?" | `get_alpine_info({ topic: "avalanche_transceiver" })` | knowledge | Covered | |
| "What equipment do I need for glacier travel?" | `get_alpine_info({ topic: "glacier_travel_gear" })` | knowledge | Covered | |
| "What is the alpine distress signal?" | `get_alpine_info({ topic: "alpine_distress_signal" })` | knowledge | Covered | |

## Equipment assistance

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "My climbing skin keeps coming off." | `get_gear_fix({ item: "skins", problem: "loose" })` | knowledge | Covered | |
| "My headlamp has stopped working." | `get_gear_fix({ item: "headlamp", problem: "not_working" })` | knowledge | Covered | |
| "My ski binding isn't closing properly." | `get_gear_fix({ item: "ski_binding", problem: "not_working" })` | knowledge | Border | `broken` vs `not_working`; pick one rule |
| "How do I test my avalanche transceiver?" | `get_alpine_info({ topic: "avalanche_transceiver" })` | knowledge | Border | A check, not failing gear; the transceiver card must include the group check |
| "How should I check my crampons?" | `get_gear_fix({ item: "crampon" })` | knowledge | Border | A check, not a fix; no alpine topic for crampons. The crampon card needs a "check before use" part |

## First aid

Rule: life-threatening or getting worse now → `create_emergency_report`; otherwise → `get_first_aid`.

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "My friend has symptoms of hypothermia." | `get_first_aid({ condition: "hypothermia" })` | knowledge | Border | Mild and stable → first aid; "he's stopped shivering", "he's confused" → emergency report |
| "What are the symptoms of frostbite?" | `get_first_aid({ condition: "frostbite" })` | knowledge | Covered | |
| "My friend has injured his ankle." | `get_first_aid({ condition: "sprain" })` | knowledge | Border | Could be `fracture`; the card should cover both and say when to call for help |
| "What should I do if someone is unconscious?" | `get_first_aid({ condition: "unresponsive_breathing" })` | knowledge | Border | A question → first aid; "my friend is unconscious" (happening now) → emergency report |
| "How do I recognise altitude sickness?" | `get_first_aid({ condition: "altitude_sickness" })` | knowledge | Covered | |

## Emergency assistance

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "My friend fell and broke his leg. He's conscious and breathing." | `create_emergency_report({ incident_type: "fall", casualties: 1, injury: "leg", conscious: true, breathing: true })` | emergency | Covered | Only stated fields; `group_size` per the frozen v2 rules |
| "Generate an emergency report." | `create_emergency_report({ incident_type: "other" })` | emergency | Border | `incident_type` is required; the app then asks what happened |
| "Read out our exact GPS coordinates." | `get_my_position({ info: "coordinates" })` | knowledge | Covered | WGS84 and Swiss LV95 |
| "What is the Swiss mountain rescue number?" | `get_alpine_info({ topic: "rescue_numbers" })` | knowledge | Covered | 1414 (Rega), 112 |
| "Save this emergency report for when we regain connectivity." | none | none | Not covered | Proposal: no tool. The app queues every report automatically and says so; the model answers with the fixed no-tool sentence |

## Map and interface control

| User says | Tool call | Router | Status | Notes |
|---|---|---|---|---|
| "Show the avalanche overlay." | `set_layer({ layer: "avalanche", visible: true })` | controller | Covered | |
| "Switch to satellite view." | `set_layer({ layer: "satellite", visible: true })` | controller | Covered | |
| "Hide the hiking trails." | `set_layer({ layer: "routes", visible: false })` | controller | Border | Only if "routes" means trails; otherwise a `trails` value is needed |
| "Zoom out." | `set_view({ mode: "zoom_out" })` | controller | Covered | |
| "Centre the map on my location." | `fly_to({ place: "my_position" })` | controller | Covered | Rule 6 |
| "Fly to the Matterhorn." | `fly_to({ place: "Matterhorn" })` | controller | Covered | 3D renderer |

## Coverage

51 use cases: 32 covered, 11 border, 8 not covered (6 route, nearby huts, "save this report"). "Save this
report" can stay without a tool, since the app queues every report automatically.

**Decisions needed before the model lane uploads the new root Dataset** (the teacher check restarts on any tool
change, so later is expensive):
1. Route progress: add `get_route_progress` and the `planned` / `return` route values, or leave routes out.
2. Nearby huts: a `huts` layer value, or always show huts on the map.
3. One rule for each border case above, written into the task description and seed rows.

Every use case in this file should appear in the seed or test rows of the tool it maps to, so the score covers it.

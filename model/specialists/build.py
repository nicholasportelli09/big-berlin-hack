"""Build one distil labs Dataset per SUMMIT model: the task router and the tool specialists.

Architecture: context/ARCHITECTURE.md. One seed pool (model/seed/*.jsonl) feeds every model:
  router      transcript -> label(s): controller | emergency | knowledge | vision | none  (question-answering)
  controller  map actions: fly_to, set_layer, set_view, show_route, trace_route          (chat-completion)
  emergency   create_emergency_report                                                   (chat-completion)
  knowledge   lookups: bulletin, terrain, hazard, first aid, gear, position, alpine info (chat-completion)
A seed row goes to the router with the label(s) of its calls, and to each specialist that owns one of its
calls, with only that specialist's calls (a two-part sentence teaches each specialist to do only its part).
The vision interpreter (assess_hazards) needs real photo descriptions first; it is built separately.

Run: python3 model/specialists/build.py [router controller emergency knowledge]
Writes model/specialists/<name>/upload/{config.yaml,job_description.json,train.jsonl,test.jsonl} and
model/specialists/<name>/test_groups.json. Checks every call against shared/tools.json and duplicates across
splits. model/seed/test.jsonl (the team's 50) stays frozen and test-only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "model" / "seed"
HERE = ROOT / "model" / "specialists"
TOOLS = {t["function"]["name"]: t for t in json.loads((ROOT / "shared" / "tools.json").read_text())}
NO_TOOL_REPLY = "I can help with the map, the avalanche bulletin, terrain and emergencies."
GROUPS = ("team", "lookup", "two_calls", "info", "lang", "route", "recorded", "via_avoid")
SEED_FILE = {"team": "{s}.jsonl", "lookup": "lookup_{s}.jsonl", "two_calls": "multi_{s}.jsonl",
             "info": "info_{s}.jsonl", "lang": "lang_{s}.jsonl", "route": "route_{s}.jsonl",
             "recorded": "recorded_{s}.jsonl", "via_avoid": "via_avoid_{s}.jsonl"}

OWNER = {
    "fly_to": "controller", "set_layer": "controller", "set_view": "controller", "show_route": "controller",
    "trace_route": "controller",
    "create_emergency_report": "emergency",
    "get_avalanche_forecast": "knowledge", "get_terrain_info": "knowledge", "get_hazard_advice": "knowledge",
    "get_first_aid": "knowledge", "get_gear_fix": "knowledge", "get_my_position": "knowledge",
    "get_alpine_info": "knowledge",
    "analyze_camera": "vision",
}
SPECIALIST_TOOLS = {s: [t for t, o in OWNER.items() if o == s] for s in ("controller", "emergency", "knowledge")}

INTRO = (
    "The user's message is a speech-recognition transcript in English, German, French or Italian: lowercase, "
    "little punctuation, filler words, misspelled or misheard place names. "
)
PLACES = (
    "Map place and route names to the canonical enum value in the tool schema, whatever the language "
    "('hornli hut', 'Hörnlihütte', 'cabane du Hörnli', 'capanna Hörnli' -> 'Hörnli hut'; 'Cervin', 'Cervino' -> "
    "'Matterhorn'; 'Glacier Paradise', 'kleines Matterhorn', 'Petit Cervin', 'Piccolo Cervino' -> 'Klein "
    "Matterhorn'). Tool names, every enum value and the fixed reply are always in English. Use 'my_position' "
    "when the user says here, where I am, this slope, or names no place. "
)

TASK = {
    "router": (
        "You are the task router of SUMMIT, an offline voice assistant for the Zermatt / Matterhorn mountains. "
        + INTRO +
        "Answer with the label of the assistant that must handle the message. Labels: "
        "controller: moving or changing the 3D map: fly to a place, show or hide a map layer (slope, avalanche, "
        "routes, satellite, topo), change the view, show one of the four known routes (Hörnli ridge, Breithorn "
        "normal route, Monte Rosa hut trail, Gornergrat to Riffelsee) or draw a walking route to a place, also "
        "around a hazard or avoiding steep slopes. "
        "emergency: anything happening now that is life-threatening or getting worse: a person who fell, is "
        "caught or buried, is hanging in a crevasse, has collapsed or is not responding, is not breathing, is "
        "bleeding heavily, cannot move or walk, or is seriously ill, or a group that is lost, stuck or trapped by "
        "weather. "
        "knowledge: a question answered from stored information: today's avalanche danger or bulletin for a "
        "place, altitude, steepness or aspect of a place, how to recognise or deal with a mountain hazard, first "
        "aid for a minor or stable injury, own mild symptoms or a first-aid technique, broken, lost or failing "
        "gear, where the user is, their coordinates or heading, or what an avalanche term, danger level, signal, "
        "rescue number or piece of safety equipment means. "
        "vision: the user asks to look at, check or scan something with the camera. "
        "none: nothing fits (small talk, the weather, general questions). "
        "Borders: showing where the steep slopes are, showing the user on the map, moving the view closer or "
        "further away, 'follow me' (the map follows the user) and questions about one of the four known routes "
        "(length, climbing, difficulty) are controller. A hazard around the user while nobody is hurt or trapped "
        "(stones falling, strong wind, a storm coming, a whiteout, heat), or a worry that conditions are too "
        "dangerous, is knowledge. Any fall, broken bone or knock to the head happening now is emergency, even "
        "when the person is conscious or otherwise okay; first aid in knowledge is only for minor problems or "
        "how-to questions. Shopping advice, food and training tips are none. Asking the camera to check or "
        "identify something is vision alone. "
        "When one sentence asks two separate things that need two different assistants, answer both labels "
        "separated by one space, in the order said (for example 'controller knowledge', or 'knowledge "
        "controller' when the question comes first). An emergency is always 'emergency' alone. Answer with the "
        "label only."
    ),
    "controller": (
        "You are the map controller of SUMMIT, an offline voice assistant for the Zermatt / Matterhorn "
        "mountains. " + INTRO +
        "Answer with the tool calls that do what the user asked of the 3D map: exactly one, or two when the user "
        "asks for two separate map actions in one sentence, in the order they were said. If the sentence also "
        "asks a question or reports an emergency, another assistant handles that part: do only the map part. "
        "Rules: (1) " + PLACES +
        "(2) Asking to see avalanche danger or steep slopes ON THE MAP calls set_layer avalanche or set_layer "
        "slope; hiding a layer is visible false. "
        "(3) set_view: looking straight down from above is top_down; seeing the whole area at once is overview; "
        "moving the camera closer is zoom_in; moving it back or further away to see more around is zoom_out; "
        "seeing it as if standing there is first_person; following the user while they move is follow_me. "
        "(4) Moving the map camera to a place ('fly to', 'take me to', 'go to', 'show me' a place) is fly_to. "
        "show_route shows one of the four known routes, also when the user asks about it: Hörnli ridge, "
        "Breithorn normal route, Monte Rosa hut trail, Gornergrat to Riffelsee. Asking for a way, path or "
        "walking route to any other place, or for any route that goes around a hazard, avoids steep slopes or "
        "goes through or keeps away from a named place, is trace_route: avoid_marked_hazards true when the user "
        "asks to go around a hazard or the danger they saw; max_slope_deg 30 when they ask to avoid steep "
        "slopes, or the angle they name (25 or 35); via is a named place the route must go through ('through', "
        "'via', 'over', 'passing', 'über', 'par', 'en passant par', 'passando per'); avoid is a named place the "
        "route must keep away from ('not through', 'avoid', 'keep away from', 'nicht über', 'sans passer par', "
        "'evitando'). via and avoid only ever take a place from the enum: avoiding steep slopes is still "
        "max_slope_deg, avoiding a hazard or the danger is still avoid_marked_hazards, and the Italian 'via' "
        "meaning way ('la via per') is not via; leave via and avoid out when the user names no such place. "
        "Leave from out when the route starts where the user is. A way or path to the Monte Rosa hut, or "
        "between Gornergrat and Riffelsee, is the known route (show_route) unless the user asks to avoid a "
        "hazard or steep slopes, or names a place to go through or keep away from. "
        "(5) Make only the calls the user asked for: going back to a place is fly_to alone; 'around here' does "
        "not add a fly_to; 'how steep is' a place is a question for another assistant, not the slope layer. Two "
        "map actions joined by 'and' or 'then' are always two calls, even when the second is a single word "
        "such as 'overview'. "
        "(6) If nothing in the message is a map action, do not call a tool and reply exactly: "
        f"\"{NO_TOOL_REPLY}\" Answer with the tool calls only."
    ),
    "emergency": (
        "You are the emergency assistant of SUMMIT, an offline voice assistant for the Zermatt / Matterhorn "
        "mountains. " + INTRO +
        "Someone reports an emergency happening now. Answer with exactly one create_emergency_report call and "
        "nothing else. Rules: (1) incident_type: fall = a slip or fall, also into a crevasse; avalanche = anyone "
        "caught or buried; injury = hurt without a fall; illness = a medical problem (altitude sickness, chest "
        "pain, choking, a seizure, signs of a stroke, a bad asthma attack, stove fumes); lost; stuck = cannot "
        "move up or down; weather = storm, whiteout or darkness trapping the group; other. (2) Fill only the "
        "fields the user states or clearly implies; never guess a count, injury, consciousness or breathing "
        "that was not said. casualties counts the people hurt, ill, caught or buried ('my friend' = 1). "
        "group_size only when the user says how many are in the group ('there are two of us', 'three people'), "
        "never from the casualties or from who is with them. conscious is true when the person is said to be "
        "awake, talking, responding or okay, false when unconscious or not responding. breathing is true when "
        "the user says the person breathes, also badly or with difficulty (gasping, struggling for air), false "
        "when not breathing; leave it out when the user says nothing about breathing. injury is the main injury "
        "or condition, only if stated (ankle, knee, leg -> leg; wrist, shoulder, arm -> arm; buried -> buried). "
        "When the user names a serious condition that is not in the injury list (choking, a seizure, a stroke, "
        "an allergic reaction), injury is other; when they name no condition or only a cause (collapsed, "
        "lightning, a falling rock), leave injury out. (3) Every enum value is the English value in the tool "
        "schema, whatever the language. Answer with the tool call only."
    ),
    "knowledge": (
        "You are the knowledge assistant of SUMMIT, an offline voice assistant for the Zermatt / Matterhorn "
        "mountains. " + INTRO +
        "The app reads stored, checked answers aloud: you pick the lookup. Answer with the tool calls: exactly "
        "one, or two when the user asks two separate questions in one sentence, in the order asked. If the "
        "sentence also asks for a map action or reports an emergency, another assistant handles that part: do "
        "only the question part. Rules: (1) " + PLACES +
        "(2) Questions about avalanche danger, the bulletin, risky aspects or avalanche problems for a place "
        "call get_avalanche_forecast. Questions about altitude, steepness, slope angle or which way a slope "
        "faces call get_terrain_info. "
        "(3) get_hazard_advice: how to recognise or deal with a mountain hazard described in words. "
        "get_first_aid: how to treat a minor or stable injury or illness, the user's own mild symptoms, or how "
        "to do a first-aid technique such as CPR or the recovery position. get_gear_fix: a piece of equipment "
        "is broken, lost, loose, wet, frozen or not working and the user wants a fix or a substitute. Use the "
        "value other when nothing else in an enum fits. Set problem only when the user says what is wrong with "
        "the item (broken, lost, loose, wet or frozen, not working, damaged), never when they only say it is a "
        "problem or giving trouble; split, snapped or cracked is broken. A worry about conditions, a bad feeling "
        "about the tour, or any other danger on the way (an animal, heat, strong wind) is get_hazard_advice, with "
        "other when no hazard fits. Asking where to stand or go to keep clear of a hazard is get_hazard_advice, "
        "not get_my_position, and a place named in passing adds no second call. Stove fumes or carbon monoxide "
        "in a tent or hut is get_first_aid carbon_monoxide. "
        "(4) get_my_position reads out where the user is: the nearest named place (location), exact GPS "
        "coordinates (coordinates) or which way they are facing (heading); their altitude is get_terrain_info. "
        "get_alpine_info explains general mountain knowledge: what a danger level or an avalanche problem "
        "means, bulletin concepts, the alpine distress signal, helicopter signals, rescue numbers, how an "
        "avalanche transceiver works or is checked, glacier travel gear; today's bulletin for a place is "
        "get_avalanche_forecast and broken gear is get_gear_fix. "
        "(5) If no lookup fits, do not call a tool and reply exactly: "
        f"\"{NO_TOOL_REPLY}\" Answer with the tool calls only."
    ),
}

SPEECH = (
    ["a clean transcript",
     "a transcript with filler words (um, uh, like, okay so) and no punctuation",
     "a transcript with a misspelled or anglicised Swiss place name (hornli, zermat, gornegrat, teodul)",
     "a short clipped command of one to four words, as said with gloves on in the wind",
     "a transcript where speech recognition garbled a Swiss place name (hunley heart for Hörnli hut, bright or for Breithorn, horneux or orli for Hörnli)"],
    [2, 2, 2, 1, 1],
)
LANGUAGE = (
    ["a message spoken in English",
     "a message spoken in German (place names as German speakers say them, such as Hörnlihütte, kleines Matterhorn)",
     "a message spoken in French (place names such as cabane du Hörnli, Cervin, Petit Cervin)",
     "a message spoken in Italian (place names such as capanna Hörnli, Cervino, Piccolo Cervino)"],
    [5, 2, 2, 1],
)
FIRST = {
    "router": (
        "case",
        ["a message whose correct label is controller: a request to move or change the 3D map",
         "a message whose correct label is controller: a request for a walking route to a place, around a hazard or avoiding steep slopes",
         "a message whose correct label is emergency: someone is hurt, ill, caught, buried, lost, stuck or trapped by weather right now",
         "a message whose correct label is knowledge: a question about today's avalanche danger, a place's terrain, the user's position or what an alpine term means",
         "a message whose correct label is knowledge: a question about a hazard, first aid for a minor or stable problem, or broken or lost gear",
         "a message on the border between emergency and knowledge: a minor or stable problem asked about (knowledge), or one happening now that is life-threatening or getting worse (emergency)",
         "a message whose correct label is vision: the user asks to look at, check or scan something with the camera",
         "a message whose correct label is none: small talk, the weather or a general question",
         "one sentence with a map request and a question, labelled 'controller knowledge' or 'knowledge controller' in the order said"],
        [3, 1, 3, 4, 4, 2, 1, 1, 2],
    ),
    "controller": (
        "tool",
        ["a spoken request that calls set_layer", "a spoken request that calls fly_to",
         "a spoken request that calls set_view", "a spoken request or question about one of the four known routes that calls show_route",
         "a spoken request for a walking route to a place that is not one of the four known routes, that calls trace_route",
         "a spoken request for a route that avoids steep slopes, that calls trace_route with max_slope_deg",
         "a spoken request to go around a hazard the user saw, that calls trace_route with avoid_marked_hazards true",
         "one spoken sentence that asks for two separate map actions, so the assistant makes two calls in the order they were said",
         "one spoken sentence with a map action and a question, so the assistant makes only the map call",
         "a spoken message with no map action, answered with the fixed sentence",
         "a spoken request for a walking route to a place through or via another named place, that calls trace_route with via",
         "a spoken request for a walking route to a place that keeps away from or does not go through another named place, that calls trace_route with avoid"],
        [3, 3, 2, 2, 2, 1, 1, 2, 1, 1, 1, 1],
    ),
    "emergency": (
        "incident",
        ["a panicked report of a fall or a slip, also into a crevasse", "a report of people caught or buried by an avalanche",
         "a report of someone hurt without a fall", "a report of a serious illness happening now (altitude sickness, chest pain, choking, a seizure, a stroke, stove fumes)",
         "a group that is lost", "a group that is stuck and cannot move up or down",
         "a group trapped by a storm, whiteout or darkness", "an emergency that fits no other type"],
        [3, 2, 2, 2, 1, 1, 1, 1],
    ),
    "knowledge": (
        "tool",
        ["a spoken question that calls get_avalanche_forecast", "a spoken question that calls get_terrain_info",
         "a spoken question about a mountain hazard that calls get_hazard_advice",
         "a spoken first-aid question or a minor injury that calls get_first_aid",
         "a spoken report of broken, lost or failing gear that calls get_gear_fix",
         "a spoken question about where the user is, their GPS coordinates or which way they face, that calls get_my_position",
         "a spoken question about what an avalanche term, danger level, signal, rescue number or piece of safety equipment means, that calls get_alpine_info",
         "one spoken sentence that asks two separate questions, so the assistant makes two calls in the order asked",
         "one spoken sentence with a question and a map action, so the assistant makes only the lookup call",
         "a spoken message no lookup answers, answered with the fixed sentence"],
        [1, 1, 4, 5, 4, 2, 3, 1, 1, 1],
    ),
}
EMERGENCY_DETAILS = (
    "details",
    ["the speaker says only what happened, no count or condition",
     "the speaker says how many people are in the group",
     "the speaker says whether the person is conscious, awake or talking",
     "the speaker says whether the person is breathing, possibly with difficulty",
     "the speaker names the injured body part or the condition",
     "the speaker mentions a companion (my wife, my friend, my partner) without saying how many are in the group",
     "the speaker gives several details at once"],
    [2, 1, 1, 1, 2, 2, 2],
)

GENERATE = {
    "controller": (
        "Each example is one user message and one assistant turn. The assistant turn is only the tool calls, with "
        "no text: never write sentences such as 'Flying you to the Hörnli hut' or 'I've drawn a route'. The only "
        "text answer is the exact fixed sentence, for a message that asks for no map action at all."
    ),
    "emergency": (
        "Each example is one user message and one assistant turn. The assistant turn is exactly one "
        "create_emergency_report call and no text, never a sentence such as 'Emergency report created'. Many "
        "messages are short and broken, as people speak in panic, out of breath or with gloves on. A lightning "
        "strike that hurt someone is incident_type injury."
    ),
    "knowledge": (
        "Each example is one user message and one assistant turn. The assistant turn is only the tool calls, with "
        "no text: never write the answer itself. The only text answer is the exact fixed sentence, for a message "
        "that no lookup answers."
    ),
}

VALIDATE = {
    "router": (
        "Decide the label yourself from the task description before reading the answer. Reject the example if "
        "your label differs, if the answer is anything other than one label or two labels separated by one space, "
        "if emergency or none is combined with another label, if a two-part sentence does not keep the order it "
        "was said, or if the message names its own label or says which assistant should handle it."
    ),
    "controller": (
        "Work out the correct map tool calls for the user's message yourself from the task description and the "
        "tool schema, then compare them with the assistant turn. Reject the example if: (1) a tool differs from "
        "yours; (2) a place or route is not the canonical English enum value for what the user said, or a named "
        "place was replaced by my_position or the reverse; (3) fly_to, show_route and trace_route are mixed up "
        "(camera move vs one of the four known routes vs a new walking route); (4) trace_route has "
        "avoid_marked_hazards or max_slope_deg the user did not ask for, or misses one they asked for; (5) there "
        "are two calls for one map action, one call for two, more than two, or a different order from the "
        "request; (6) a question or emergency in the message got a call or an answer instead of being left out; "
        "(7) a message with no map action got a call or anything but the exact fixed sentence; (8) there is any "
        "text next to the tool calls; (9) the assistant answers with text instead of tool calls (such as 'Flying "
        "you to ...' or 'I've drawn a route ...'): a map action is always the tool calls only; (10) trace_route "
        "has via or avoid the user did not ask for, misses a place the user named to go through or keep away "
        "from, swaps the two, or puts steep slopes or a hazard in avoid instead of max_slope_deg or "
        "avoid_marked_hazards. Otherwise accept."
    ),
    "emergency": (
        "Work out the correct create_emergency_report call for the user's message yourself from the task "
        "description and the tool schema, then compare it with the assistant turn. Reject the example if: (1) "
        "incident_type differs from yours; (2) casualties, group_size, injury, conscious or breathing is set but "
        "the user did not state or clearly imply it, or the user stated it and it is missing; (3) group_size was "
        "taken from the casualties or from a companion; (4) breathing is false for someone breathing with "
        "difficulty; (5) injury is not the canonical enum for the stated body part or condition; (6) a value is "
        "not the English enum value; (7) there is not exactly one call, or there is text next to it or instead of it "
        "(such as 'Emergency report created'); (8) the message is not an emergency happening now; (9) a lightning "
        "strike that hurt someone is not incident_type injury. Otherwise accept."
    ),
    "knowledge": (
        "Work out the correct lookup calls for the user's message yourself from the task description and the "
        "tool schema, then compare them with the assistant turn. Reject the example if: (1) a tool differs from "
        "yours; (2) a place is not the canonical English enum value for what the user said, or a named place was "
        "replaced by my_position or the reverse; (3) avalanche danger and terrain questions are mixed up; (4) a "
        "hazard, condition, item, problem, info or topic value does not fit what the user said; (5) today's "
        "bulletin went to get_alpine_info or a general explanation to get_avalanche_forecast; (6) there are two "
        "calls for one question, one call for two, more than two, or a different order from the question; (7) a "
        "map action or an emergency in the message got a call instead of being left out; (8) a message no lookup "
        "answers got a call or anything but the exact fixed sentence; (9) there is any text next to the tool "
        "calls, or text instead of them (such as 'Here is the avalanche bulletin ...'). Otherwise accept."
    ),
}


def q(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def config_yaml(name: str) -> str:
    qa = name == "router"
    lines = [
        f"# distil labs config for SUMMIT's {name} (context/ARCHITECTURE.md); built by model/specialists/build.py.",
        "# Values from hackathon.md 'Settings for the weekend'. Student: the one shared base on the phone.",
        "base:",
        f"  task: {'question-answering' if qa else 'chat-completion'}",
        "  student_model_name: Qwen3.5-2B",
        "  teacher_model_name: zai.glm-5.3-low-thinking",
        "  llm_num_parallel_requests: 32",
        "tuning:",
        "  num_train_epochs: 3",
        f"  per_device_train_batch_size: {16 if qa else 4}",
        f"  gradient_accumulation_steps: {1 if qa else 4}",
        "  learning_rate: 0.0002",
        "evaluation:",
        "  llm_as_a_judge_model_name: zai.glm-5.3-low-thinking",
        "synthgen:",
        "  train_generation_target: 1500",
    ]
    if not qa:
        lines.append(f"  max_tool_calls_per_turn: {1 if name == 'emergency' else 2}")
    speech = (SPEECH[0], [2, 2, 2, 2, 1]) if name == "emergency" else SPEECH
    mutators = [FIRST[name]] + ([EMERGENCY_DETAILS] if name == "emergency" else []) + [("speech",) + speech, ("language",) + LANGUAGE]
    lines.append("  mutators:")
    for mname, values, weights in mutators:
        lines.append(f"  - name: {mname}")
        lines.append("    values:")
        lines += [f"    - {q(v)}" for v in values]
        lines.append(f"    target_distribution: {json.dumps(weights)}")
    lines.append(f"  validation_instructions: {q(VALIDATE[name])}")
    return "\n".join(lines) + "\n"


def check_call(call: dict) -> list[str]:
    name, args = call["name"], call["arguments"]
    if name not in TOOLS:
        return [f"unknown tool {name}"]
    schema = TOOLS[name]["function"]["parameters"]
    props = schema.get("properties", {})
    errs = [f"{name}: missing {k}" for k in schema.get("required", []) if k not in args]
    types = {"string": str, "integer": int, "boolean": bool}
    for k, v in args.items():
        if k not in props:
            errs.append(f"{name}: unknown arg {k}")
            continue
        want = types.get(props[k].get("type", ""))
        if want and type(v) is not want:
            errs.append(f"{name}.{k}: {v!r} is not {props[k]['type']}")
        if "enum" in props[k] and v not in props[k]["enum"]:
            errs.append(f"{name}.{k}: {v!r} not in enum")
    return errs


def calls_of(seed: dict) -> list[dict]:
    if "calls" in seed:
        return seed["calls"]
    return [] if seed.get("call") is None else [seed["call"]]


def router_label(calls: list[dict]) -> str:
    labels: list[str] = []
    for c in calls:
        if OWNER[c["name"]] not in labels:
            labels.append(OWNER[c["name"]])
    return " ".join(labels) or "none"


def load(split: str) -> list[tuple[str, dict]]:
    rows = []
    for group in GROUPS:
        path = SEED / SEED_FILE[group].format(s=split)
        if path.exists():
            rows += [(group, json.loads(line)) for line in path.read_text().splitlines() if line.strip()]
    return rows


def rows_for(name: str, seeds: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
    out = []
    for group, seed in seeds:
        calls = calls_of(seed)
        if name == "router":
            msg = [{"role": "user", "content": seed["utterance"]},
                   {"role": "assistant", "content": router_label(calls)}]
            out.append((group, {"messages": msg}))
            continue
        tools = [TOOLS[t] for t in SPECIALIST_TOOLS[name]]
        mine = [c for c in calls if OWNER[c["name"]] == name]
        if not mine and (calls or name == "emergency"):
            continue  # not this specialist's row (no-tool rows teach the fixed reply to controller and knowledge)
        if mine:
            assistant = {"role": "assistant", "tool_calls": [
                {"id": f"call_{i}", "type": "function", "function": c} for i, c in enumerate(mine, 1)]}
        else:
            assistant = {"role": "assistant", "content": seed.get("reply", NO_TOOL_REPLY)}
        out.append((group, {"messages": [{"role": "user", "content": seed["utterance"]}, assistant], "tools": tools}))
    return out


def main(names: list[str]) -> int:
    errors: list[str] = []
    seeds = {s: load(s) for s in ("train", "test")}
    seen: dict[str, str] = {}
    for split, rows in seeds.items():
        for group, r in rows:
            u = " ".join(r["utterance"].lower().split())
            if u in seen and seen[u] != f"{split}/{group}":
                errors.append(f"duplicate utterance in {seen[u]} and {split}/{group}: {u}")
            seen[u] = f"{split}/{group}"
            calls = calls_of(r)
            if len(calls) > 2:
                errors.append(f"{split}/{group}: more than two calls <- {r['utterance']}")
            if len(calls) > 1 and any(OWNER[c["name"]] == "emergency" for c in calls):
                errors.append(f"{split}/{group}: emergency combined with another call <- {r['utterance']}")
            for c in calls:
                errors += [f"{split}/{group}: {e} <- {r['utterance']}" for e in check_call(c)]
    for name in names:
        out = HERE / name / "upload"
        out.mkdir(parents=True, exist_ok=True)
        groups: list[str] = []
        for split in ("train", "test"):
            rows = rows_for(name, seeds[split])
            (out / f"{split}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for _, r in rows))
            counts: dict[str, int] = {}
            for g, _ in rows:
                counts[g] = counts.get(g, 0) + 1
            if split == "test":
                groups = [g for g, _ in rows]
            labels: dict[str, int] = {}
            for _, r in rows:
                a = r["messages"][1]
                key = a.get("content") if name == "router" else (
                    "+".join(c["function"]["name"] for c in a["tool_calls"]) if "tool_calls" in a else "no_tool")
                labels[key] = labels.get(key, 0) + 1
            print(f"{name} {split}: {len(rows)} rows | groups {counts} | answers {dict(sorted(labels.items()))}")
        job = {"task_description": TASK[name]}
        if name != "router":
            job["tools"] = [TOOLS[t] for t in SPECIALIST_TOOLS[name]]
            job["synthetic_data_generation_instructions"] = GENERATE[name]
        (out / "job_description.json").write_text(json.dumps(job, indent=2, ensure_ascii=False) + "\n")
        (out / "config.yaml").write_text(config_yaml(name))
        (HERE / name / "test_groups.json").write_text(json.dumps(groups) + "\n")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["router", "controller", "emergency", "knowledge"]))

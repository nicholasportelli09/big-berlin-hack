"""Build the distil labs Dataset folder model/distil/ from shared/tools.json + model/seed/*.jsonl.

Run: python3 model/build_distil.py
Seed files per split (train, test), in this order: <split>.jsonl (the team's hand-written rows; test.jsonl is
frozen), lookup_<split>.jsonl (the three lookup tools and their boundaries, from data/content/router-extension/),
multi_<split>.jsonl (two commands in one sentence), info_<split>.jsonl (get_my_position and get_alpine_info),
lang_<split>.jsonl (German, French and Italian commands) and recorded_test.jsonl (real recordings, test only). A seed row has "call" (one call, or null for the fixed reply)
or "calls" (a list of two). Also writes model/test_groups.json: the group of each test row, for eval_local.py.
Validates every seed call against the tool schema (names, enums, types, required) so uploads don't bounce.
Format follows github.com/distil-labs/hackathon examples/tool-calling (chat-completion, tools per row).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "model" / "seed"
OUT = ROOT / "model" / "distil"
TOOLS = json.loads((ROOT / "shared" / "tools.json").read_text())
SCHEMAS = {t["function"]["name"]: t["function"]["parameters"] for t in TOOLS}
NO_TOOL_REPLY = "I can help with the map, the avalanche bulletin, terrain and emergencies."

TASK_DESCRIPTION = (
    "You are SUMMIT, the offline voice assistant of a mountain app for the Zermatt / Matterhorn region. "
    "The user's message is a speech-recognition transcript in English, German, French or Italian: lowercase, "
    "little punctuation, filler words, misspelled place names. Answer with the tool call that does what the user asked: exactly one, or two "
    "when the user asks for two separate things in one sentence, in the order they were said. "
    "Rules: (1) Map place and route names to the canonical enum value in the tool schema, whatever the language "
    "('hornli hut', 'Hörnlihütte', 'cabane du Hörnli', 'capanna Hörnli' -> 'Hörnli hut'; 'Cervin', 'Cervino' -> "
    "'Matterhorn'; 'Glacier Paradise', 'kleines Matterhorn', 'Petit Cervin', 'Piccolo Cervino' -> 'Klein "
    "Matterhorn'). Tool names, every enum value and the reply in rule 7 are always in English. "
    "Use 'my_position' when the user says here, where I am, this slope, or names no place. "
    "(2) Questions about avalanche danger, the bulletin, risky aspects or avalanche problems call "
    "get_avalanche_forecast; asking to see avalanche danger ON THE MAP calls set_layer avalanche. "
    "Questions about altitude, steepness, slope angle or which way a slope faces call get_terrain_info; asking "
    "to see steep slopes on the map calls set_layer slope. "
    "(3) Anything happening now that is life-threatening or getting worse calls create_emergency_report: a "
    "person who fell, is caught or buried, is hanging in a crevasse, has collapsed or is not responding, is "
    "not breathing, is bleeding heavily, cannot move or walk, or is seriously ill, or a group that is lost, "
    "stuck or trapped by weather. Serious illness happening now (vomiting with altitude sickness, choking, a "
    "seizure, signs of a stroke, a bad asthma attack, stove fumes) is incident_type illness, with injury "
    "other when the condition is not in the injury list. An emergency is always one call on its own. Fill only the fields the user states or clearly implies; never guess a count, "
    "injury, consciousness or breathing that was not said. "
    "(4) Asking to look at, check or scan something in front of them with the camera calls analyze_camera. "
    "(5) Three lookup tools read saved, sourced advice aloud. get_hazard_advice: the user asks how to "
    "recognise or deal with a mountain hazard described in words. get_first_aid: the user asks how to treat a "
    "minor or stable injury or illness, their own mild symptoms, or how to do a first-aid technique such as "
    "CPR or the recovery position. get_gear_fix: a piece of equipment is broken, lost, loose, wet, frozen or "
    "not working and the user wants a fix or a substitute. A photo or the camera is still analyze_camera, and "
    "the bulletin for a place is still get_avalanche_forecast. Use the value other when nothing else in an "
    "enum fits. "
    "(6) get_my_position reads out where the user is: the nearest named place (location), exact GPS coordinates "
    "(coordinates) or which way they are facing (heading); showing or centring them on the map is still fly_to "
    "my_position, and their altitude is still get_terrain_info. get_alpine_info explains general mountain "
    "knowledge: what a danger level or an avalanche problem means, bulletin concepts, the alpine distress signal, "
    "helicopter signals, rescue numbers, how an avalanche transceiver works or is checked, glacier travel gear; "
    "today's bulletin for a place is still get_avalanche_forecast and broken gear is still get_gear_fix. "
    "(7) If no tool fits (small talk, weather, general questions), do not call a tool and reply exactly: "
    f"\"{NO_TOOL_REPLY}\" "
    "Answer with the tool calls only."
)


def check_call(call: dict) -> list[str]:
    name, args = call["name"], call["arguments"]
    if name not in SCHEMAS:
        return [f"unknown tool {name}"]
    schema = SCHEMAS[name]
    props = schema.get("properties", {})
    errs = [f"{name}: missing {k}" for k in schema.get("required", []) if k not in args]
    types = {"string": str, "integer": int, "boolean": bool}
    for k, v in args.items():
        if k not in props:
            errs.append(f"{name}: unknown arg {k}")
            continue
        p = props[k]
        want = types.get(p.get("type", ""))
        if want and (type(v) is not want):
            errs.append(f"{name}.{k}: {v!r} is not {p['type']}")
        if "enum" in p and v not in p["enum"]:
            errs.append(f"{name}.{k}: {v!r} not in enum")
    return errs


def calls_of(seed: dict) -> list[dict]:
    if "calls" in seed:
        return seed["calls"]
    return [] if seed["call"] is None else [seed["call"]]


def to_row(seed: dict) -> dict:
    user = {"role": "user", "content": seed["utterance"]}
    calls = calls_of(seed)
    if not calls:
        assistant = {"role": "assistant", "content": seed.get("reply", NO_TOOL_REPLY)}
    else:
        assistant = {
            "role": "assistant",
            "tool_calls": [{"id": f"call_{i}", "type": "function", "function": c} for i, c in enumerate(calls, 1)],
        }
    return {"messages": [user, assistant], "tools": TOOLS}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    seen: dict[str, str] = {}
    errors: list[str] = []
    groups: list[str] = []
    for split in ("train", "test"):
        rows, counts = [], {}
        for group, name in (("team", f"{split}.jsonl"), ("lookup", f"lookup_{split}.jsonl"),
                            ("two_calls", f"multi_{split}.jsonl"), ("info", f"info_{split}.jsonl"),
                            ("lang", f"lang_{split}.jsonl"), ("recorded", f"recorded_{split}.jsonl")):
            path = SEED / name
            part = [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
            counts[group] = len(part)
            for r in part:
                u = " ".join(r["utterance"].lower().split())
                if u in seen:
                    errors.append(f"duplicate utterance in {seen[u]} and {split}/{group}: {u}")
                seen[u] = f"{split}/{group}"
                calls = calls_of(r)
                if len(calls) > 2:
                    errors.append(f"{split}/{group}: more than two calls <- {r['utterance']}")
                for c in calls:
                    errors += [f"{split}/{group}: {e} <- {r['utterance']}" for e in check_call(c)]
                if split == "test":
                    groups.append(group)
            rows += part
        (OUT / f"{split}.jsonl").write_text("".join(json.dumps(to_row(r), ensure_ascii=False) + "\n" for r in rows))
        print(f"{split}: {len(rows)} rows ({', '.join(f'{k} {v}' for k, v in counts.items())})")
    (ROOT / "model" / "test_groups.json").write_text(json.dumps(groups) + "\n")
    job = {"task_description": TASK_DESCRIPTION, "tools": TOOLS}
    (OUT / "job_description.json").write_text(json.dumps(job, indent=2, ensure_ascii=False) + "\n")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

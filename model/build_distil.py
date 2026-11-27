"""Build the distil labs Dataset folder model/distil/ from shared/tools.json + model/seed/*.jsonl.

Run: python3 model/build_distil.py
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
    "The user's message is a speech-recognition transcript: lowercase, little punctuation, filler words, "
    "misspelled place names. Answer with exactly one tool call that does what the user asked. "
    "Rules: (1) Map place and route names to the canonical enum value in the tool schema "
    "('hornli hut' -> 'Hörnli hut', 'Cervino' -> 'Matterhorn', 'Glacier Paradise' -> 'Klein Matterhorn'). "
    "Use 'my_position' when the user says here, where I am, this slope, or names no place. "
    "(2) Questions about avalanche danger, the bulletin, risky aspects or avalanche problems call "
    "get_avalanche_forecast; asking to see avalanche danger ON THE MAP calls set_layer avalanche. "
    "Questions about altitude, steepness, slope angle or which way a slope faces call get_terrain_info; asking "
    "to see steep slopes on the map calls set_layer slope. "
    "(3) Any report of a person hurt, ill, caught, buried, lost, stuck or trapped by weather calls "
    "create_emergency_report. Fill only the fields the user states or clearly implies; never guess a count, "
    "injury, consciousness or breathing that was not said. "
    "(4) Asking to look at, check or scan something in front of them with the camera calls analyze_camera. "
    "(5) If no tool fits (small talk, weather, general questions), do not call a tool and reply exactly: "
    f"\"{NO_TOOL_REPLY}\" "
    "Answer with the tool call only."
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


def to_row(seed: dict) -> dict:
    user = {"role": "user", "content": seed["utterance"]}
    if seed["call"] is None:
        assistant = {"role": "assistant", "content": seed.get("reply", NO_TOOL_REPLY)}
    else:
        assistant = {
            "role": "assistant",
            "tool_calls": [{"id": "call_1", "type": "function", "function": seed["call"]}],
        }
    return {"messages": [user, assistant], "tools": TOOLS}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    seen: dict[str, str] = {}
    errors: list[str] = []
    for split in ("train", "test"):
        rows = [json.loads(line) for line in (SEED / f"{split}.jsonl").read_text().splitlines() if line.strip()]
        for r in rows:
            u = r["utterance"].strip().lower()
            if u in seen:
                errors.append(f"duplicate utterance in {seen[u]} and {split}: {u}")
            seen[u] = split
            if r["call"] is not None:
                errors += [f"{split}: {e} <- {r['utterance']}" for e in check_call(r["call"])]
        (OUT / f"{split}.jsonl").write_text("".join(json.dumps(to_row(r), ensure_ascii=False) + "\n" for r in rows))
        print(f"{split}: {len(rows)} rows")
    job = {"task_description": TASK_DESCRIPTION, "tools": TOOLS}
    (OUT / "job_description.json").write_text(json.dumps(job, indent=2, ensure_ascii=False) + "\n")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

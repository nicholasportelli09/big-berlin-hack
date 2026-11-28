"""Build dataset B: the team's seed set (model/seed/) plus the lookup-tool rows in this folder, 11 tools.

Run from the repo root:   python3 data/content/router-extension/build_dataset_b.py
Writes data/content/router-extension/dataset-b/ (train.jsonl, test.jsonl, job_description.json, config.yaml) in the
same format as model/distil/ (python3 model/build_distil.py), so it uploads the same way. Standard library only.

- Tools: shared/tools.json; if it lacks the three lookup tools, they are added from tools_extension.json.
- Task description: model/build_distil.py's, with rule 3 narrowed to emergencies happening now and a new rule for
  the lookup tools (see b_task_description below).
- config.yaml: model/distil/config.yaml plus three tool-mutator values and two validation rules.
- Checks every call against the schema (tool, required, types, enums), duplicate utterances across all four seed
  files, and that no test utterance is in train. model/seed/test.jsonl is read, never changed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "dataset-b"
LOOKUP = ("get_hazard_advice", "get_first_aid", "get_gear_fix")

sys.path.insert(0, str(ROOT / "model"))
import build_distil as base  # noqa: E402  (main's builder: TASK_DESCRIPTION, NO_TOOL_REPLY, row format)


def tools() -> list:
    shared = json.loads((ROOT / "shared" / "tools.json").read_text(encoding="utf-8"))
    names = {t["function"]["name"] for t in shared}
    extra = [t for t in json.loads((HERE / "tools_extension.json").read_text(encoding="utf-8"))
             if t["function"]["name"] not in names]
    return shared + extra


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"build_distil.py changed; cannot find: {old[:60]}...")
    return text.replace(old, new)


def b_task_description() -> str:
    t = base.TASK_DESCRIPTION
    t = replace_once(
        t,
        "(3) Any report of a person hurt, ill, caught, buried, lost, stuck or trapped by weather calls "
        "create_emergency_report.",
        "(3) Anything happening now that is life-threatening or getting worse calls create_emergency_report: a "
        "person who fell, is caught or buried, is hanging in a crevasse, has collapsed or is not responding, is "
        "not breathing, is bleeding heavily, cannot move or walk, or is seriously ill, or a group that is lost, "
        "stuck or trapped by weather. Serious illness happening now (vomiting with altitude sickness, choking, a "
        "seizure, signs of a stroke, a bad asthma attack, stove fumes) is incident_type illness, with injury "
        "other when the condition is not in the injury list.",
    )
    t = replace_once(
        t,
        "(5) If no tool fits",
        "(5) Three lookup tools read saved, sourced advice aloud. get_hazard_advice: the user asks how to "
        "recognise or deal with a mountain hazard described in words. get_first_aid: the user asks how to treat a "
        "minor or stable injury or illness, their own mild symptoms, or how to do a first-aid technique such as "
        "CPR or the recovery position. get_gear_fix: a piece of equipment is broken, lost, loose, wet, frozen or "
        "not working and the user wants a fix or a substitute. A photo or the camera is still analyze_camera, and "
        "the bulletin for a place is still get_avalanche_forecast. Use the value other when nothing else in an "
        "enum fits. (6) If no tool fits",
    )
    return t


def b_config() -> str:
    c = (ROOT / "model" / "distil" / "config.yaml").read_text(encoding="utf-8")
    c = replace_once(
        c,
        "    - a spoken message where no tool fits and the assistant replies with the fixed sentence\n",
        "    - a spoken message where no tool fits and the assistant replies with the fixed sentence\n"
        "    - a spoken question about a mountain hazard that calls get_hazard_advice\n"
        "    - a spoken first-aid question or a minor injury that calls get_first_aid\n"
        "    - a spoken report of broken, lost or failing gear that calls get_gear_fix\n",
    )
    c = replace_once(c, "target_distribution: [3, 3, 2, 2, 3, 2, 1, 4, 1]\n",
                     "target_distribution: [3, 3, 2, 2, 3, 2, 1, 4, 1, 3, 3, 3]\n")
    c = replace_once(
        c,
        " Otherwise accept.",
        " (7) a question about a mountain hazard, a minor or stable injury or illness, a first-aid technique, or\n"
        "    broken, lost or failing gear did not call get_hazard_advice, get_first_aid or get_gear_fix, or its\n"
        "    hazard, condition, item or problem value does not fit what the user said; (8) something happening now\n"
        "    that is life-threatening or getting worse called a lookup tool instead of create_emergency_report.\n"
        "    Otherwise accept.",
    )
    return "# Dataset B: model/distil/config.yaml plus the three lookup tools (built by build_dataset_b.py).\n" + c


def check_call(schemas: dict, call: dict) -> list[str]:
    name, args = call["name"], call["arguments"]
    if name not in schemas:
        return [f"unknown tool {name}"]
    props = schemas[name].get("properties", {})
    errs = [f"{name}: missing {k}" for k in schemas[name].get("required", []) if k not in args]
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


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    all_tools = tools()
    schemas = {t["function"]["name"]: t["function"]["parameters"] for t in all_tools}
    sources = {split: [("team", ROOT / "model" / "seed" / f"{split}.jsonl"), ("lookup", HERE / f"seed_{split}.jsonl")]
               for split in ("train", "test")}
    seen: dict[str, str] = {}
    errors: list[str] = []
    OUT.mkdir(exist_ok=True)
    for split, files in sources.items():
        rows, counts = [], {}
        for label, path in files:
            part = read(path)
            counts[label] = len(part)
            for r in part:
                u = " ".join(r["utterance"].lower().split())
                if u in seen:
                    errors.append(f"duplicate utterance ({seen[u]} and {split}/{label}): {r['utterance']}")
                seen[u] = f"{split}/{label}"
                if r["call"] is not None:
                    errors += [f"{split}/{label}: {e} <- {r['utterance']}" for e in check_call(schemas, r["call"])]
            rows += part
        lines = []
        for r in rows:
            row = base.to_row(r)
            row["tools"] = all_tools
            lines.append(json.dumps(row, ensure_ascii=False) + "\n")
        (OUT / f"{split}.jsonl").write_text("".join(lines), encoding="utf-8")
        print(f"{split}: {len(rows)} rows ({counts['team']} team seed + {counts['lookup']} lookup-tool rows)")
    job = {"task_description": b_task_description(), "tools": all_tools}
    (OUT / "job_description.json").write_text(json.dumps(job, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "config.yaml").write_text(b_config(), encoding="utf-8")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"wrote {OUT.relative_to(ROOT)} ({len(all_tools)} tools)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

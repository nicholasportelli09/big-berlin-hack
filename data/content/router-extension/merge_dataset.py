#!/usr/bin/env python3
"""Merge Summit's router extension into an existing distil labs dataset folder.

Usage:
  python3 merge_dataset.py BASE_DIR OUT_DIR   # BASE_DIR = dataset built for shared/tools.json (8 tools)
  python3 merge_dataset.py --check DIR        # only validate a dataset folder

BASE_DIR holds config.yaml, job_description.json, train.jsonl and test.jsonl. OUT_DIR gets the same files with
the three lookup tools added (11 tools in total), the routing rules from task_description_addendum.txt appended to
the task description, and the rows from extra_train.jsonl / extra_test.jsonl appended.
Then upload (free): distil dataset create --data OUT_DIR
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = {"string": str, "boolean": bool, "integer": int, "number": (int, float)}


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def validate(rows, tools, label):
    """Return a list of problems: one tool call per row, known tool, required args, enum and type checks."""
    by_name = {t["function"]["name"]: t["function"]["parameters"] for t in tools}
    errors = []
    for i, row in enumerate(rows, 1):
        msgs = row.get("messages", [])
        if len(msgs) != 2 or msgs[0].get("role") != "user" or not msgs[0].get("content"):
            errors.append(f"{label}:{i} needs one user message then one assistant message")
            continue
        calls = msgs[1].get("tool_calls") or []
        if len(calls) != 1:
            errors.append(f"{label}:{i} needs exactly one tool call")
            continue
        fn = calls[0].get("function", {})
        name, args = fn.get("name"), fn.get("arguments")
        if isinstance(args, str):
            args = json.loads(args)
        if name not in by_name:
            errors.append(f"{label}:{i} unknown tool {name}")
            continue
        props = by_name[name].get("properties", {})
        for req in by_name[name].get("required", []):
            if req not in args:
                errors.append(f"{label}:{i} {name} is missing {req}")
        for key, value in args.items():
            spec = props.get(key)
            if spec is None:
                errors.append(f"{label}:{i} {name} has unknown argument {key}")
                continue
            want = TYPES.get(spec.get("type"))
            if want and (not isinstance(value, want) or (want is int and isinstance(value, bool))):
                errors.append(f"{label}:{i} {name}.{key} should be {spec['type']}")
            if "enum" in spec and value not in spec["enum"]:
                errors.append(f"{label}:{i} {name}.{key}={value!r} is not in the enum")
    return errors


def user_text(row):
    return row["messages"][0]["content"].strip().lower()


def check(folder):
    job = json.load(open(os.path.join(folder, "job_description.json"), encoding="utf-8"))
    train = load_jsonl(os.path.join(folder, "train.jsonl"))
    test = load_jsonl(os.path.join(folder, "test.jsonl"))
    errors = validate(train, job["tools"], "train") + validate(test, job["tools"], "test")
    leaks = {user_text(r) for r in train} & {user_text(r) for r in test}
    errors += [f"test row also in train: {t!r}" for t in sorted(leaks)]
    config = open(os.path.join(folder, "config.yaml"), encoding="utf-8").read()
    if "max_tool_calls_per_turn: 1" not in config:
        errors.append("config.yaml should set synthgen.max_tool_calls_per_turn: 1 (one call per command)")
    print(f"{folder}: {len(job['tools'])} tools, {len(train)} train rows, {len(test)} test rows")
    return errors


def merge(base, out):
    os.makedirs(out, exist_ok=True)
    shutil.copy(os.path.join(base, "config.yaml"), os.path.join(out, "config.yaml"))
    job = json.load(open(os.path.join(base, "job_description.json"), encoding="utf-8"))
    extra_tools = json.load(open(os.path.join(HERE, "tools_extension.json"), encoding="utf-8"))
    names = {t["function"]["name"] for t in job["tools"]}
    job["tools"] += [t for t in extra_tools if t["function"]["name"] not in names]
    addendum = open(os.path.join(HERE, "task_description_addendum.txt"), encoding="utf-8").read().strip()
    if addendum not in job["task_description"]:
        job["task_description"] = job["task_description"].rstrip() + "\n\n" + addendum
    with open(os.path.join(out, "job_description.json"), "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
    for split in ("train", "test"):
        rows = load_jsonl(os.path.join(base, f"{split}.jsonl"))
        seen = {user_text(r) for r in rows}
        extra = [r for r in load_jsonl(os.path.join(HERE, f"extra_{split}.jsonl")) if user_text(r) not in seen]
        write_jsonl(os.path.join(out, f"{split}.jsonl"), rows + extra)
        print(f"{split}: {len(rows)} base rows + {len(extra)} extension rows")


def main(argv):
    if len(argv) == 3 and argv[1] == "--check":
        folder = argv[2]
    elif len(argv) == 3:
        merge(argv[1], argv[2])
        folder = argv[2]
    else:
        print(__doc__)
        return 2
    errors = check(folder)
    for e in errors:
        print("ERROR", e)
    print("OK" if not errors else f"{len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

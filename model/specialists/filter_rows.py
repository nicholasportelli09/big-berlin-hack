"""Keep only valid generated rows, then upload them as the Dataset a specialist trains on (skill: make-rows Step 6).

Run: python3 model/specialists/filter_rows.py <name> <run> [--upload]
Reads model/specialists/<name>/synthetic-data-generation-train/<run>/output/train.jsonl, drops rows whose answer
is wrong in form (router: anything but one or two valid labels; controller/knowledge: text other than the exact
fixed sentence, calls outside the model's tools, calls that break the schema, more than two calls; emergency:
anything but exactly one valid create_emergency_report call) and train rows whose message is also a test message.
Strips the system line distil adds to generated rows. Writes
model/specialists/<name>/dataset-uploads/<run>-filtered/ with the model's config, job description and the
original test.jsonl; with --upload, creates the Dataset and stores its id in filtered_dataset_id.txt.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

LABELS = {"controller", "emergency", "knowledge", "vision", "none"}


def problem(name: str, row: dict) -> str | None:
    a = row["messages"][-1]
    if name == "router":
        labels = (a.get("content") or "").split()
        if not labels or len(labels) > 2 or not set(labels) <= LABELS or len(set(labels)) != len(labels):
            return "bad label"
        if len(labels) == 2 and ({"emergency", "none"} & set(labels)):
            return "emergency or none combined"
        return None
    calls = [c["function"] for c in a.get("tool_calls") or []]
    allowed = ["assess_hazards"] if name == "vision" else build.SPECIALIST_TOOLS[name]
    if not calls:
        if name not in ("emergency", "vision") and (a.get("content") or "").strip() == build.NO_TOOL_REPLY:
            return None
        return "text instead of calls"
    if (a.get("content") or "").strip():
        return "text next to calls"
    if len(calls) > (1 if name in ("emergency", "vision") else 2):
        return "too many calls"
    for c in calls:
        if c["name"] not in allowed:
            return f"tool {c['name']} not this model's"
        args = c["arguments"] if isinstance(c["arguments"], dict) else None
        if args is None:
            return "arguments not an object"
        if build.check_call({"name": c["name"], "arguments": args}):
            return "breaks the schema"
    return None


def main() -> int:
    name, run = sys.argv[1], sys.argv[2]
    src = HERE / name / "synthetic-data-generation-train" / run / "output" / "train.jsonl"
    test_file = HERE / name / "upload" / ("test_full.jsonl" if (HERE / name / "upload" / "test_full.jsonl").exists() else "test.jsonl")
    test_rows = [json.loads(l) for l in test_file.open()]
    test_msgs = {" ".join(r["messages"][0]["content"].lower().split()) for r in test_rows}
    kept, why = [], Counter()
    for line in src.open():
        row = json.loads(line)
        row["messages"] = [m for m in row["messages"] if m["role"] != "system"]
        msg = " ".join(row["messages"][0]["content"].lower().split())
        reason = "same message as a test row" if msg in test_msgs else problem(name, row)
        if reason:
            why[reason] += 1
            continue
        kept.append(row)
    total = sum(why.values()) + len(kept)
    print(f"{name} {run}: kept {len(kept)} of {total} rows; dropped {dict(why)}")
    out = HERE / name / "dataset-uploads" / f"{run}-filtered"
    out.mkdir(parents=True, exist_ok=True)
    (out / "train.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept))
    for f in ("config.yaml", "job_description.json"):
        shutil.copy(HERE / name / "upload" / f, out / f)
    shutil.copy(test_file, out / "test.jsonl")
    (out / "run.md").write_text(f"Filtered from {src.relative_to(HERE.parents[1])} by filter_rows.py: kept {len(kept)} "
                                f"of {total}; dropped {dict(why)}.\n")
    if "--upload" in sys.argv:
        res = subprocess.run(["distil", "dataset", "create", "--data", str(out)], capture_output=True, text=True)
        ds = next((w for w in res.stdout.split() if w.count("-") == 4), None)
        if not ds:
            print(res.stdout, res.stderr)
            return 1
        (out / "filtered_dataset_id.txt").write_text(ds + "\n")
        print(f"uploaded {ds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Combine a model's best Dataset with new generation runs into one upload, every row with the CURRENT tool schema.

Run: python3 model/specialists/combine_rows.py <name> <out-run> <base-upload-dir> <gen-run> [<gen-run> ...] [--upload]
  e.g. python3 model/specialists/combine_rows.py controller via-c4 \
         model/specialists/controller/dataset-uploads/topup-1-filtered via-smoke-1 via-topup-1 --upload
Rows: the base Dataset's train rows, the model's seed rows (upload/train.jsonl, built by build.py), then the new rows
of each generation run (its output/train.jsonl minus the seeds), each checked by filter_rows.problem(). Every row's
"tools" is replaced by the current schema (build.TOOLS), duplicates by message are dropped (first kept), and so is
any train row whose message is a test message. Writes model/specialists/<name>/dataset-uploads/<out-run>/ with the
model's current config, job description and test.jsonl; with --upload, creates the Dataset (id in
filtered_dataset_id.txt). Used when a schema change (trace_route via / avoid, job description v3) must reach the
rows the model was trained on before.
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
from filter_rows import problem  # noqa: E402


def norm(text: str) -> str:
    return " ".join(text.lower().split())


def user(row: dict) -> str:
    return next(m["content"] for m in row["messages"] if m["role"] == "user")


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--upload"]
    name, out_run, base_dir, runs = args[0], args[1], Path(args[2]), args[3:]
    tools = [build.TOOLS[t] for t in build.SPECIALIST_TOOLS[name]]
    upload = HERE / name / "upload"
    test_msgs = {norm(user(json.loads(l))) for l in (upload / "test.jsonl").open()}
    seeds = [json.loads(l) for l in (upload / "train.jsonl").open()]
    seed_msgs = {norm(user(r)) for r in seeds}
    sources = [("base", [json.loads(l) for l in (base_dir / "train.jsonl").open()]), ("seeds", seeds)]
    for run in runs:
        out = HERE / name / "synthetic-data-generation-train" / run / "output" / "train.jsonl"
        sources.append((run, [r for r in map(json.loads, out.open()) if norm(user(r)) not in seed_msgs]))
    kept, seen, why = [], set(), Counter()
    counts = Counter()
    for label, rows in sources:
        for row in rows:
            row = {"messages": [m for m in row["messages"] if m["role"] != "system"], "tools": tools}
            msg = norm(user(row))
            reason = ("duplicate message" if msg in seen else "same message as a test row" if msg in test_msgs
                      else problem(name, row))
            if reason:
                why[f"{label}: {reason}"] += 1
                continue
            seen.add(msg)
            kept.append(row)
            counts[label] += 1
    d = HERE / name / "dataset-uploads" / out_run
    d.mkdir(parents=True, exist_ok=True)
    (d / "train.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept))
    for f in ("config.yaml", "job_description.json", "test.jsonl"):
        shutil.copy(upload / f, d / f)
    summary = f"kept {len(kept)} rows {dict(counts)}; dropped {dict(why)}"
    (d / "run.md").write_text(f"combine_rows.py {name} {out_run} {base_dir} {' '.join(runs)}: {summary}\n")
    print(f"{name} {out_run}: {summary}")
    if "--upload" in sys.argv:
        res = subprocess.run(["distil", "dataset", "create", "--output", "json", "--data", str(d)],
                             capture_output=True, text=True)
        try:
            ds = json.loads(res.stdout)["id"]
        except (json.JSONDecodeError, KeyError):
            print(res.stdout, res.stderr)
            return 1
        (d / "filtered_dataset_id.txt").write_text(ds + "\n")
        print(f"uploaded {ds}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Score a locally served model on model/distil/test.jsonl: exact tool-call match, per tool, plus latency.

Serve a model first (Wi-Fi can be off), e.g.:
  llama-server -m ~/summit-models/base-gguf/Qwen3.5-2B-Q4_K_M.gguf --jinja --port 8080 \
    --chat-template-kwargs '{"enable_thinking": false}'
Then:  python3 model/eval_local.py --label base-2B [--port 8080] [--show]
Results are appended to model/results.jsonl so the pitch slide uses measured numbers only.
A row is correct when every call matches exactly, in order: tool name and every argument (two-command rows need
both calls; no-tool rows: no call and the fixed reply). Scores are also reported per group of test rows
(model/test_groups.json, written by build_distil.py): team = the hand-written 50, lookup, two_calls.
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "distil"


def ask(port: str, system: str, tools: list, user: str, max_tokens: int) -> dict:
    body = {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "tools": tools,
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]


def parse_calls(msg: dict) -> list[dict]:
    calls = []
    for c in msg.get("tool_calls") or []:
        args = c["function"].get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"__unparsed__": args}
        calls.append({"name": c["function"]["name"], "arguments": args})
    return calls


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="e.g. base-2B, tuned-2B-it1")
    ap.add_argument("--port", default="8080")
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--show", action="store_true", help="print every miss")
    a = ap.parse_args()

    job = json.loads((DATASET / "job_description.json").read_text())
    rows = [json.loads(l) for l in (DATASET / "test.jsonl").read_text().splitlines() if l.strip()]
    gpath = ROOT / "test_groups.json"
    groups = json.loads(gpath.read_text()) if gpath.exists() else ["all"] * len(rows)
    if len(groups) != len(rows):
        raise SystemExit("model/test_groups.json is out of date: run python3 model/build_distil.py")
    per_tool: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    per_group: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    name_ok = correct = 0
    latencies = []
    for row, group in zip(rows, groups):
        user = row["messages"][0]["content"]
        ref_msg = row["messages"][1]
        ref = [c["function"] for c in ref_msg.get("tool_calls", [])]
        key = "two_calls" if len(ref) > 1 else (ref[0]["name"] if ref else "no_tool")
        t0 = time.perf_counter()
        out = ask(a.port, job["task_description"], job["tools"], user, a.max_tokens)
        latencies.append(time.perf_counter() - t0)
        got = parse_calls(out)
        if ref:
            ok = got == [{"name": c["name"], "arguments": c["arguments"]} for c in ref]
            name_ok += [c["name"] for c in got] == [c["name"] for c in ref]
        else:
            ok = not got and (out.get("content") or "").strip() == ref_msg["content"]
            name_ok += not got
        correct += ok
        per_tool[key][0] += ok
        per_tool[key][1] += 1
        per_group[group][0] += ok
        per_group[group][1] += 1
        if a.show and not ok:
            print(f"MISS {user!r}\n  want {ref or ref_msg['content']}\n  got  {got or out.get('content')}")

    n = len(rows)
    latencies.sort()
    result = {
        "label": a.label,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n": n,
        "exact_match": round(correct / n, 3),
        "tool_name_match": round(name_ok / n, 3),
        "per_group": {k: f"{v[0]}/{v[1]}" for k, v in per_group.items()},
        "per_tool": {k: f"{v[0]}/{v[1]}" for k, v in sorted(per_tool.items())},
        "median_latency_s": round(latencies[n // 2], 3),
    }
    print(json.dumps(result, indent=2))
    with (ROOT / "results.jsonl").open("a") as f:
        f.write(json.dumps(result) + "\n")


if __name__ == "__main__":
    main()

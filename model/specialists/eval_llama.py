"""Lift on the same runtime as the phone: score base vs fine-tuned specialists with llama.cpp (llama-server).

Criterion 1 (context/DECISIONS.md): fine-tuned vs untrained base, same held-out test set, same GGUF quantization,
same runtime. One llama-server holds the shared base and every adapter, like the phone:
  llama-server -m Qwen3.5-2B-Q4_K_M.gguf --jinja --port 8080 --chat-template-kwargs '{"enable_thinking": false}' \
    --lora-init-without-apply --lora router.gguf --lora controller.gguf --lora emergency.gguf ...
Adapter ids follow the --lora order (see GET /lora-adapters). Per model:
  python3 model/specialists/eval_llama.py router --label base-2B-q4                 # no adapter = the base
  python3 model/specialists/eval_llama.py router --label tuned-2B-q4 --lora 0       # adapter id 0
End to end through the router (every seed test row, router -> specialist(s) -> calls):
  python3 model/specialists/eval_llama.py e2e --label tuned-2B-q4 --lora-map router=0,controller=1,emergency=2
  (models missing from --lora-map run as the plain base with their prompt, as the app does before training)
Rows are scored like distil: router = exact label; specialists = every call exact and in order, an argument
left at its schema default counts as given; no-tool rows = the exact fixed sentence. Per group too
(test_groups.json). Also records tokens per second and latency from llama-server's timings. Appends to
model/specialists/results.jsonl. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

sys.path.insert(0, str(HERE / "vision"))
import build_vision  # noqa: E402

TASKS = dict(build.TASK, vision=build_vision.TASK)
TOOLSETS = {**{k: [build.TOOLS[t] for t in v] for k, v in build.SPECIALIST_TOOLS.items()}, "vision": [build_vision.TOOL]}

DEFAULTS = {name: {k: v["default"] for k, v in t["function"]["parameters"]["properties"].items() if "default" in v}
            for name, t in build.TOOLS.items()}


_N_ADAPTERS: dict[str, int] = {}


def n_adapters(port: str) -> int:
    if port not in _N_ADAPTERS:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/lora-adapters", timeout=10) as r:
                _N_ADAPTERS[port] = len(json.load(r))
        except Exception:
            _N_ADAPTERS[port] = 0
    return _N_ADAPTERS[port]


def ask(port: str, system: str, user: str, tools: list | None, lora: int | None, max_tokens: int = 256) -> tuple[dict, dict, float]:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0, "max_tokens": max_tokens}
    if tools:
        body["tools"] = tools
    n = n_adapters(port)
    if n:  # every adapter's scale is set on every request: all 0 = the plain base, one at 1 = that specialist
        body["lora"] = [{"id": i, "scale": 1.0 if i == lora else 0.0} for i in range(n)]
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=300) as r:
        out = json.load(r)
    return out["choices"][0]["message"], out.get("timings", {}), time.perf_counter() - t


def norm(calls: list[dict]) -> list[dict]:
    out = []
    for c in calls:
        args = c.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"__unparsed__": args}
        d = DEFAULTS.get(c["name"], {})
        out.append({"name": c["name"], "arguments": {k: v for k, v in args.items() if not (k in d and d[k] == v)}})
    return out


def run_model(name: str, user: str, port: str, lora: int | None) -> tuple[str | list, dict, float]:
    tools = None if name == "router" else TOOLSETS[name]
    msg, timings, secs = ask(port, TASKS[name], user, tools, lora)
    if name == "router":
        return (msg.get("content") or "").strip(), timings, secs
    calls = norm([c["function"] for c in msg.get("tool_calls") or []])
    return (calls or (msg.get("content") or "").strip()), timings, secs


def expected(name: str, row: dict) -> str | list:
    a = row["messages"][-1]
    if name == "router":
        return a["content"].strip()
    return norm([c["function"] for c in a["tool_calls"]]) if a.get("tool_calls") else a["content"].strip()


def summary(label: str, model: str, rows_ok: list[tuple[str, bool]], timings: list[dict], secs: list[float]) -> dict:
    groups: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for g, ok in rows_ok:
        groups[g][0] += ok
        groups[g][1] += 1
    n = len(rows_ok)
    secs = sorted(secs)
    tps = sorted(t.get("predicted_per_second", 0) for t in timings if t)
    pp = sorted(t.get("prompt_per_second", 0) for t in timings if t)
    return {"model": model, "label": label, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "n": n,
            "exact_match": round(sum(ok for _, ok in rows_ok) / n, 3),
            "per_group": {g: f"{a}/{b}" for g, (a, b) in groups.items()},
            "median_latency_s": round(secs[n // 2], 3) if secs else None,
            "median_gen_tok_s": round(tps[len(tps) // 2], 1) if tps else None,
            "median_prompt_tok_s": round(pp[len(pp) // 2], 1) if pp else None}


def eval_model(name: str, a) -> dict:
    test = HERE / name / "upload" / ("test_full.jsonl" if (HERE / name / "upload" / "test_full.jsonl").exists() else "test.jsonl")
    rows = [json.loads(l) for l in test.open()]
    groups = json.loads((HERE / name / "test_groups.json").read_text())
    res, timings, secs, preds = [], [], [], []
    for row, g in zip(rows, groups):
        got, t, s = run_model(name, row["messages"][0]["content"], a.port, a.lora)
        ok = got == expected(name, row)
        res.append((g, ok)); timings.append(t); secs.append(s)
        preds.append({"group": g, "user": row["messages"][0]["content"], "want": expected(name, row), "got": got, "ok": ok})
        if a.show and not ok:
            print(f"MISS {row['messages'][0]['content']!r}\n  want {expected(name, row)}\n  got  {got}")
    if a.save_preds:
        Path(a.save_preds).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in preds))
    return summary(a.label, name, res, timings, secs)


def eval_e2e(a) -> dict:
    lmap = dict(kv.split("=") for kv in a.lora_map.split(",")) if a.lora_map else {}
    seeds = build.load("test")
    res, timings, secs = [], [], []
    for group, seed in seeds:
        user, ref = seed["utterance"], norm(build.calls_of(seed))
        t0 = time.perf_counter()
        label, t, _ = run_model("router", user, a.port, int(lmap["router"]) if "router" in lmap else None)
        timings.append(t)
        labels = label.split() if label else []
        got: list = []
        if labels == ["none"]:
            got = build.NO_TOOL_REPLY
        for lab in labels:
            if lab == "vision":
                got.append({"name": "analyze_camera", "arguments": {}})   # the app opens the camera
            elif lab in build.SPECIALIST_TOOLS:
                out, t, _ = run_model(lab, user, a.port, int(lmap[lab]) if lab in lmap else None)
                timings.append(t)
                if isinstance(out, list):
                    got += out
        ok = (got == build.NO_TOOL_REPLY) if not ref else (got == ref)
        secs.append(time.perf_counter() - t0)
        res.append((group, ok))
        if a.show and not ok:
            print(f"MISS {user!r} (router: {label})\n  want {ref or build.NO_TOOL_REPLY}\n  got  {got}")
    return summary(a.label, "e2e", res, timings, secs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["router", "controller", "emergency", "knowledge", "vision", "e2e"])
    ap.add_argument("--label", required=True)
    ap.add_argument("--port", default="8080")
    ap.add_argument("--lora", type=int, default=None, help="adapter id for this model (none = base)")
    ap.add_argument("--lora-map", default="", help="e2e only: router=0,controller=1,...")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--save-preds", default="", help="write one JSON line per test row (want, got, ok)")
    a = ap.parse_args()
    result = eval_e2e(a) if a.model == "e2e" else eval_model(a.model, a)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    with (HERE / "results.jsonl").open("a") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()

"""Camera-path scores from saved per-row predictions (camera_path.py --save-preds), optionally for a subset of photos.

Run: python3 model/specialists/vision/score_preds.py <preds.jsonl> [--ids <ids.json>]
Prints exact, hazard, action (level + action + reroute_to), no_warning (hazard photos answered hazard none or no
call) and false_alarm (hazard-free photos answered with level avoid or caution), like camera_path.py.
"""
from __future__ import annotations

import json
import sys


def first(calls):
    return calls[0]["arguments"] if isinstance(calls, list) and calls else None


def score(preds: list[dict]) -> dict:
    exact = hazard = action = missed = alarms = hz_rows = none_rows = 0
    for p in preds:
        w, g = first(p["want"]), first(p["got"])
        exact += p["want"] == p["got"]
        hazard += (g or {}).get("hazard") == w.get("hazard")
        action += {k: v for k, v in (g or {}).items() if k != "hazard"} == {k: v for k, v in w.items() if k != "hazard"}
        if w.get("hazard") == "none":
            none_rows += 1
            alarms += (g or {}).get("level") in ("avoid", "caution")
        else:
            hz_rows += 1
            missed += (g or {}).get("hazard") in ("none", None)
    n = len(preds)
    return {"rows": n, "exact": f"{exact}/{n}", "hazard": f"{hazard}/{n}", "action": f"{action}/{n}",
            "no_warning": f"{missed}/{hz_rows}", "false_alarm": f"{alarms}/{none_rows}"}


def main() -> int:
    preds = [json.loads(l) for l in open(sys.argv[1])]
    if "--ids" in sys.argv:
        ids = set(json.load(open(sys.argv[sys.argv.index("--ids") + 1])))
        preds = [p for p in preds if p["photo"] in ids]
    print(json.dumps(score(preds)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The whole camera path on the 25 real photos: a describer's output -> the tuned vision interpreter (llama.cpp).

Builds the 50 real_photo rows exactly as build_vision.py does (each photo in two contexts, labelled with the photo's
TRUE class) from any descriptions file, runs the interpreter through llama-server, and scores exact match (the
real_photo group of the vision test set: 21/50 with the 0.8B describer) and the hazard alone.
Run (llama-server on --port with the 2B base and the adapters; --lora = the vision adapter's id):
  python3 model/specialists/vision/camera_path.py model/specialists/vision/descriptions_D_structured.jsonl \
      --port 8093 --lora 4 --label camera-0.8B-llama
Appends to model/specialists/results.jsonl (model "vision-camera-path").
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import eval_llama as E  # noqa: E402
import build_vision as V  # noqa: E402


def hazard(calls) -> str | None:
    return calls[0]["arguments"].get("hazard") if isinstance(calls, list) and calls else None


def action(calls) -> dict | None:
    """What the user is told to do (level, action, reroute_to), whatever the hazard is called."""
    if not (isinstance(calls, list) and calls):
        return None
    return {k: v for k, v in calls[0]["arguments"].items() if k != "hazard"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("descriptions")
    ap.add_argument("--port", default="8093")
    ap.add_argument("--lora", type=int, default=4, help="the vision adapter's id on the server")
    ap.add_argument("--label", required=True)
    ap.add_argument("--save-preds", default="", help="write one JSON line per row (photo, class, want, got, ok)")
    a = ap.parse_args()
    descs = [json.loads(l) for l in Path(a.descriptions).open()]
    rows = V.real_rows(descs)
    res, timings, secs, hazard_ok, action_ok, missed, alarms = [], [], [], 0, 0, 0, 0
    hazard_rows = none_rows = 0
    preds = []
    for i, row in enumerate(rows):
        got, t, s = E.run_model("vision", row["messages"][0]["content"], a.port, a.lora)
        want = E.expected("vision", row)
        d = descs[i // 2]
        preds.append({"photo": d.get("file") or d.get("id"), "class": d["class"], "user": row["messages"][0]["content"],
                      "want": want, "got": got, "ok": got == want})
        res.append(("real_photo", got == want)); timings.append(t); secs.append(s)
        hazard_ok += hazard(got) == hazard(want)
        action_ok += action(got) == action(want)
        if hazard(want) == "none":       # a hazard-free photo: any avoid / caution level is a false alarm
            none_rows += 1
            alarms += isinstance(got, list) and bool(got) and got[0]["arguments"].get("level") in ("avoid", "caution")
        else:                            # a real hazard: hazard "none" (or no call) means no warning at all
            hazard_rows += 1
            missed += hazard(got) in ("none", None)
        if i % 2 == 1:  # one line per photo: its two rows
            d = descs[i // 2]
            print(f"{d['class']:16} first shape {d.get('first_shape_class', '?'):16} -> hazard {hazard(got)!s:14} "
                  f"rows ok {int(res[-2][1]) + int(res[-1][1])}/2")
    out = E.summary(a.label, "vision-camera-path", res, timings, secs)
    out["hazard_match"] = f"{hazard_ok}/{len(rows)}"
    out["action_match"] = f"{action_ok}/{len(rows)}"   # right level + action + reroute_to, hazard name aside
    out["no_warning"] = f"{missed}/{hazard_rows}"       # rows of hazard photos with no warning
    out["false_alarm"] = f"{alarms}/{none_rows}"        # rows of hazard-free photos warned avoid / caution
    out["descriptions"] = Path(a.descriptions).name
    if a.save_preds:
        Path(a.save_preds).write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in preds))
    print(json.dumps(out, ensure_ascii=False))
    with (E.HERE / "results.jsonl").open("a") as f:
        f.write(json.dumps(out, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

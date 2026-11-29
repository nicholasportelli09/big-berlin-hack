"""Ask the local vision models yes/no and multiple-choice questions about every stored photo (no cloud API).

Two llama-servers on this Mac, used as is: the app's 0.8B describer (Qwen3.5-0.8B Q8 + mmproj) and the 2B base
(Qwen3.5-2B Q4_K_M + mmproj). A probe on 72 of the team's 321 eye-checked photos (28 Nov) showed they classify
poorly (argmax 53-68%) but verify well: P(yes) for "does it show <the photo's class>" separates the true class
from the others with AUC 0.81-0.98 and from no-hazard photos with 0.95-1.00. So each photo gets:
  - 2B and 0.8B: the yes/no question for the class it was collected as (source label);
  - 'none' candidates, 2B: the yes/no question for every hazard class (is anything hazardous in view?);
  - 0.8B: real photo? mountain terrain? a person as the main subject?
  - second pass (--phase conditions), only for the photos finalize.py kept: multiple choice for weather and
    visibility (2B) and season and viewpoint (0.8B), letter probabilities from the logprobs.
The team's eye-checked photos (vision/hazard-photos, known classes) get the full battery once, as the calibration
set finalize.py uses to set per-class thresholds. Answers go to <VISION_DATA>/vlm.jsonl (one row per photo).
Servers (ports 8097 and 8098):
  llama-server -m ~/summit-assets/models/vision/Qwen3.5-0.8B-Q8_0.gguf --mmproj ~/summit-assets/models/vision/mmproj-F16.gguf \
      --jinja --chat-template-kwargs '{"enable_thinking": false}' --port 8097 -np 4 -c 32768
  llama-server -m ~/summit-assets/models/base-2B/Qwen3.5-2B-Q4_K_M.gguf --mmproj ~/summit-assets/models/base-2B/mmproj-F16.gguf \
      --jinja --chat-template-kwargs '{"enable_thinking": false}' --port 8098 -np 4 -c 32768
Run: python3 -I model/specialists/vision/data/label_vlm.py [--follow] [--calibrate 0] [--workers 6]
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import math
import sys
import threading
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import finalize as F  # noqa: E402
import taxonomy as T  # noqa: E402

PORTS = {"0.8B": 8097, "2B": 8098}
SIDE = 512
YES_NO = " Answer yes or no."
HAZ_Q = {
    "crevasse": "Does this photo show a crevasse (a crack or slot in glacier ice or snow)?",
    "serac_icefall": "Does this photo show seracs or an icefall (towers or blocks of glacier ice)?",
    "cornice": "Does this photo show an overhanging snow cornice on a ridge?",
    "avalanche_debris": "Does this photo show avalanche debris (piled, broken snow below a slope)?",
    "rockfall": "Does this photo show fallen rocks or rockfall debris?",
    "glacier_stream": "Does this photo show water flowing on or through glacier ice (a meltwater stream or a moulin)?",
    "whiteout_fog": "Is the view in this photo mostly hidden by fog, cloud or a whiteout?",
    "loose_moraine": "Does this photo show a slope of loose gravel, scree or moraine rubble?",
    "wet_snow_glide": "Does this photo show glide cracks (cracks opening in the snow cover of a grassy or rocky slope)?",
    "slip_hard_snow_ice": "Does this photo show a steep slope of hard, icy snow or bare ice?",
}
FILTER_Q = {
    "photo": "Is this a real photograph (not a drawing, painting, map, diagram or screenshot)?",
    "mountain": "Does this photo show mountains, glaciers, snow slopes, rock faces or other alpine terrain?",
    "person": "Is a person or a group of people the main subject of this photo, as in a portrait or a posed photo?",
}
MAIN5 = ("crevasse", "serac_icefall", "cornice", "avalanche_debris", "rockfall")
NONE_MODEL = {k: ("2B" if k in MAIN5 else "0.8B") for k in HAZ_Q}
MCQ = {
    "weather": ["clear or sunny", "cloudy or overcast", "snow falling", "rain", "fog or mist", "wind blowing snow",
                "a storm"],
    "visibility": ["good light and a clear, far view", "flat grey light with few shadows", "fog",
                   "a whiteout: almost nothing visible", "dusk, sunset or sunrise", "night"],
    "season": ["winter", "spring", "summer", "autumn"],
    "viewpoint": ["a close-up of the ground or of a feature a few metres away",
                  "at ground level, with the main feature some way off", "a distant view of a mountainside or range",
                  "from the air (an aerial photo)"],
}
MCQ_KEYS = {"weather": ["clear", "overcast", "snowfall", "rain", "fog", "wind_blown_snow", "storm"],
            "visibility": ["good", "flat_light", "fog", "whiteout", "dusk", "night"],
            "season": ["winter", "spring", "summer", "autumn"],
            "viewpoint": ["close_up", "ground_level", "distant", "aerial"]}
MCQ_TEXT = {"weather": "What is the weather in this mountain photo?",
            "visibility": "What are the light and visibility in this photo?",
            "season": "Which season does this mountain photo most look like?",
            "viewpoint": "From where is this photo taken?"}
LETTERS = "ABCDEFG"


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def b64(path: Path) -> str:
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((SIDE, SIDE), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


def ask(model: str, img: str, text: str) -> dict[str, float]:
    """First-token probabilities (top 20, summed over spellings) for one question about the photo."""
    body = {"messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img}"}},
        {"type": "text", "text": text}]}],
        "temperature": 0, "max_tokens": 1, "logprobs": True, "top_logprobs": 20}
    req = urllib.request.Request(f"http://127.0.0.1:{PORTS[model]}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read())
            out: dict[str, float] = defaultdict(float)
            for x in d["choices"][0]["logprobs"]["content"][0]["top_logprobs"]:
                out[x["token"].strip().lower()] += math.exp(x["logprob"])
            return out
        except Exception as e:  # noqa: BLE001
            log(f"  {model} request failed ({type(e).__name__}: {str(e)[:80]}), retry {attempt + 1}")
            time.sleep(5 * (attempt + 1))
    return {}


def p_yes(model: str, img: str, q: str) -> float:
    p = ask(model, img, q + YES_NO)
    y, n = p.get("yes", 0.0), p.get("no", 0.0)
    return round(y / (y + n), 4) if y + n > 0.05 else 0.5


def mcq(model: str, img: str, key: str) -> dict[str, float]:
    opts = MCQ[key]
    text = MCQ_TEXT[key] + "\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(opts)) + \
        "\nAnswer with the letter only."
    p = ask(model, img, text)
    raw = {MCQ_KEYS[key][i]: p.get(LETTERS[i].lower(), 0.0) for i in range(len(opts))}
    s = sum(raw.values())
    return {k: round(v / s, 3) for k, v in raw.items()} if s > 0.05 else {}


def battery(item: dict) -> dict:
    img = b64(item["path"])
    cls = item["class"]
    out = {"2B": {}, "0.8B": {}}
    t = time.time()
    if item["calibration"]:
        for k, q in HAZ_Q.items():
            out["2B"][k] = p_yes("2B", img, q)
            out["0.8B"][k] = p_yes("0.8B", img, q)
        for k, q in FILTER_Q.items():
            out["0.8B"][k] = p_yes("0.8B", img, q)
    else:
        # Split the questions so both servers stay busy (the 2B is about twice as slow per question).
        if cls == "none":   # no-hazard check: the 2B for the five main hazards (its best case), the 0.8B for the rest
            for k, q in HAZ_Q.items():
                m = NONE_MODEL[k]
                out[m][k] = p_yes(m, img, q)
        else:
            out["2B"][cls] = p_yes("2B", img, HAZ_Q[cls])
            out["0.8B"][cls] = p_yes("0.8B", img, HAZ_Q[cls])
        for k, q in FILTER_Q.items():
            out["0.8B"][k] = p_yes("0.8B", img, q)
    return {"id": item["id"], "class_asked": cls, "calibration": item["calibration"], "side": SIDE,
            "answers": out, "seconds": round(time.time() - t, 2), "at": C.now_iso()}


def condition_battery(item: dict) -> dict:
    """Second pass, only for photos finalize.py kept: weather and visibility (2B), season and viewpoint (0.8B)."""
    img = b64(item["path"])
    out = {"2B": {}, "0.8B": {}}
    t = time.time()
    for k in ("weather", "visibility", "season", "viewpoint"):   # the 0.8B only: the GPU is shared with other lanes
        out["0.8B"][k] = mcq("0.8B", img, k)
    return {"id": item["id"], "class_asked": item["class"], "calibration": False, "side": SIDE, "phase": "conditions",
            "answers": out, "seconds": round(time.time() - t, 2), "at": C.now_iso()}


def calibration_items(n_per_class: int) -> list[dict]:
    root = C.REPO / "vision" / "hazard-photos"
    rows = C.read_jsonl(root / "manifest.jsonl")
    name = {"rockfall_debris": "rockfall", "no_hazard": "none"}
    per = defaultdict(list)
    for r in sorted(rows, key=lambda r: r["id"]):
        c = name.get(r["class"], r["class"])
        if len(per[c]) < n_per_class:
            per[c].append({"id": "cal:" + r["id"], "path": root / r["file"], "class": c, "calibration": True})
    return [x for v in per.values() for x in v]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--follow", action="store_true")
    ap.add_argument("--calibrate", type=int, default=30, help="eye-checked photos per class to calibrate on (0 = none)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--phase", choices=["verify", "conditions"], default="verify",
                    help="verify: class + filters for every photo (best sources first); conditions: weather, "
                         "visibility, season, viewpoint for the photos finalize.py kept (all_photos.jsonl)")
    a = ap.parse_args()
    rows_now = C.read_jsonl(C.VLM)
    if a.phase == "conditions":
        done = {r["id"] for r in rows_now if "weather" in r["answers"]["2B"] or "weather" in r["answers"]["0.8B"]}
    else:
        done = {r["id"] for r in rows_now if r.get("phase") != "conditions"}
    lock = threading.Lock()
    stats = {"n": 0, "t0": time.time()}

    def run(item):
        try:
            row = condition_battery(item) if a.phase == "conditions" else battery(item)
        except Exception as e:  # noqa: BLE001
            log(f"  failed on {item['id']}: {type(e).__name__}: {e}")
            return
        C.append_jsonl(C.VLM, row)
        with lock:
            done.add(item["id"])
            stats["n"] += 1
            if stats["n"] % 100 == 0:
                rate = stats["n"] / (time.time() - stats["t0"]) * 3600
                log(f"labelled {stats['n']} photos this run ({rate:.0f}/h)")

    cal = [x for x in calibration_items(a.calibrate) if x["id"] not in done] if a.calibrate else []
    idle = 0
    with ThreadPoolExecutor(a.workers) as ex:
        while True:
            todo = []
            keep = {r["id"] for r in C.read_jsonl(C.ROOT / "all_photos.jsonl") if r.get("status") == "keep"} \
                if a.phase == "conditions" else None
            for r in C.read_jsonl(C.DOWNLOADS):
                if r["id"] in done or (keep is not None and r["id"] not in keep):
                    continue
                if keep is None and F.text_verdict(r):   # the text alone drops it: no GPU time
                    continue
                todo.append({"id": r["id"], "path": C.ROOT / r["file"], "class": T.cls_name(r["query_class"]),
                             "calibration": False, "prior": r.get("prior", 0.4) + (0.5 if F.named(r) else 0.0)})
            # inside a class: photos whose title names their class first, then the most precise sources; across
            # classes a weighted round-robin (no-hazard photos pass ~2.5x as often, so they get fewer turns)
            by_class = defaultdict(list)
            for x in sorted(todo, key=lambda x: -x["prior"]):
                by_class[x["class"]].append(x)
            todo, weight = [], {"none": 3}
            while by_class:
                for k in list(by_class):
                    for _ in range(weight.get(k, 2)):
                        if by_class[k]:
                            todo.append(by_class[k].pop(0))
                    if not by_class[k]:
                        del by_class[k]
            if a.phase == "conditions":
                cal = []
            if cal:   # interleave calibration photos with the first real ones
                mixed = []
                for i in range(max(len(todo), len(cal))):
                    if i < len(cal):
                        mixed.append(cal[i])
                    if i < len(todo):
                        mixed.append(todo[i])
                todo, cal = mixed, []
            if not todo:
                if not a.follow or idle > 60:
                    break
                idle += 1
                time.sleep(60)
                continue
            idle = 0
            log(f"{len(todo)} photos to label")
            list(ex.map(run, todo[:400]))
    log(f"done: {stats['n']} photos labelled this run")
    return 0


if __name__ == "__main__":
    sys.exit(main())

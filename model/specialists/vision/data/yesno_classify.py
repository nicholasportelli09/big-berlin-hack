"""Fast track (29 Nov): the shipped 0.8B describer as a per-class yes/no classifier, fed to the vision interpreter.

For every photo the 0.8B (llama.cpp Q8 + projector, as on the phone; port 8097) answers one yes/no question per
class that has train photos, plus "no hazard". P(yes) is calibrated per class on TRAIN photos only (Platt
scaling: a 1-D logistic regression on logit P(yes), one-vs-rest), the best calibrated class wins, and it becomes
a describer-style answer ("ground: ...", "shapes: <the interpreter's sign words for that class>", "people:
none") that goes to the tuned vision interpreter (2B Q4_K_M + vision-it1, port 8093) exactly as
vision/camera_path.py does: each photo in two contexts, scored against its TRUE class.
Held-out sets: the 25 test photos (~/summit-assets/hazard-photos, camera_path.py unchanged, comparable with the
describer's 21/50), the eye-confirmed photos of manifest_test.csv, hazard-free photos (false alarms) and the team
set's val split. Train = manifest_train.csv + the team set's train split.
Run: python3 -I model/specialists/vision/data/yesno_classify.py [--side 512] [--workers 4]
Writes <VISION_DATA>/yesno/ (answers cache, descriptions) and model/specialists/vision/data/yesno_results.json.
"""
from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import math
import subprocess
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1]))
import common as C  # noqa: E402
import label_vlm as LV  # noqa: E402

OUT = C.ROOT / "yesno"
TEST25 = Path.home() / "summit-assets" / "hazard-photos"
TEAM = C.REPO / "vision" / "hazard-photos"
TEAM_CLASS = {"rockfall_debris": "rockfall", "no_hazard": "none"}
K = ["crevasse", "serac_icefall", "cornice", "avalanche_debris", "rockfall", "glacier_stream", "whiteout_fog",
     "loose_moraine", "none"]
QUESTION = {**{k: LV.HAZ_Q[k] for k in K if k != "none"},
            "none": "Does this photo show only ordinary mountain scenery, with no visible hazard?"}
SIGNS = {  # the interpreter's sign words (main, 29 Nov)
    "crevasse": "a crack or slot in the snow or ice", "serac_icefall": "a wall or tower of ice blocks",
    "cornice": "an overhanging lip of snow on a ridge", "avalanche_debris": "a pile of broken snow below a slope",
    "rockfall": "fallen rocks on the snow or path", "glacier_stream": "water running on the ice",
    "whiteout_fog": "fog, no horizon", "loose_moraine": "a slope of loose rubble", "none": "none"}
GROUND = {"crevasse": "glacier ice and snow", "serac_icefall": "glacier ice", "cornice": "snow",
          "avalanche_debris": "snow", "rockfall": "rock and snow", "glacier_stream": "glacier ice",
          "whiteout_fog": "snow", "loose_moraine": "gravel and rock", "none": "snow and rock"}
ASSESS = {"serac_icefall": "icefall_serac", "avalanche_debris": "avalanche"}
NONE_MIN = 0.5   # 'none' only at P(none) >= 0.5: train-only 5-fold CV 0.740 right, 4.4 % hazards called none (0.736, 5.7 % at 0)


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ---------------------------------------------------------------- photo sets

def _norm(title: str) -> str:
    return title.replace("_", " ").strip().lower()


def _phash(path: Path) -> int:
    import download
    with Image.open(path) as im:
        return download.phash(im.convert("RGB"))

def sets() -> dict[str, list[dict]]:
    out = defaultdict(list)
    with (C.ROOT / "manifest_train.csv").open() as f:
        for r in csv.DictReader(f):
            out["train"].append({"key": r["file"], "path": C.ROOT / r["file"], "class": r["class"]})
    eye = {}
    if (C.ROOT / "eye_check.csv").exists():
        with (C.ROOT / "eye_check.csv").open() as f:
            eye = {r["id"]: r["verdict"] for r in csv.DictReader(f)}
    with (C.ROOT / "manifest_test.csv").open() as f:
        for r in csv.DictReader(f):
            if eye.get(Path(r["file"]).stem, "").startswith(("agree", "relabel")):
                item = {"key": r["file"], "path": C.ROOT / r["file"], "class": r["class"]}
                out["mytest_eye"].append(item)
                if r["class"] == "none":
                    out["hazard_free"].append(item)
    for r in C.read_jsonl(TEAM / "manifest.jsonl"):
        item = {"key": "team/" + r["file"], "path": TEAM / r["file"], "class": TEAM_CLASS.get(r["class"], r["class"])}
        if r["split"] == "train":
            out["train"].append(item)
        else:
            out["team_val"].append(item)
            if item["class"] == "none":
                out["hazard_free"].append(item)
    team_by_id = {r["id"]: r for r in C.read_jsonl(TEAM / "manifest.jsonl")}
    for line in (C.ROOT / "distil" / "test.jsonl").open():   # the 114 test rows agreed with main (export order)
        m = json.loads(line)["messages"]
        ident = m[0]["content"].split("Photo ", 1)[1].split(".", 1)[0]
        if ident.startswith("team-"):
            t = team_by_id[ident[5:]]
            item = {"key": "team/" + t["file"], "path": TEAM / t["file"], "class": m[1]["content"], "id": ident,
                    "eye": True}
        else:
            item = {"key": f"images/{ident}.jpg", "path": C.ROOT / "images" / f"{ident}.jpg", "class": m[1]["content"],
                    "id": ident, "eye": eye.get(ident, "").startswith(("agree", "relabel"))}
        out["test114"].append(item)
    held = {x["key"] for x in out["test114"]}
    out["train"] = [x for x in out["train"] if x["key"] not in held]   # never calibrate on a test photo
    # The team set reuses the 25 test photos (18 in its train split, 29 Nov): drop them by title and pHash.
    t25 = {_norm(r["title"]) for r in csv.DictReader((TEST25 / "manifest.csv").open())}
    leak_titles = {"team/" + r["file"] for r in C.read_jsonl(TEAM / "manifest.jsonl") if _norm(r["title"]) in t25}
    ph25 = [_phash(TEST25 / r["file"]) for r in csv.DictReader((TEST25 / "manifest.csv").open())]
    out["train"] = [x for x in out["train"] if x["key"] not in leak_titles and
                    not (x["key"].startswith("team/") and min(bin(_phash(x["path"]) ^ h).count("1") for h in ph25) <= 8)]
    with (TEST25 / "manifest.csv").open() as f:   # order = vision/descriptions_D_structured.jsonl (real_rows)
        for r in csv.DictReader(f):
            out["test25"].append({"key": "test25/" + r["file"], "path": TEST25 / r["file"], "class": r["class"],
                                  "file": r["file"]})
    return out


# ---------------------------------------------------------------- the describer's answers

def answers(items: list[dict], side: int, workers: int) -> dict[str, dict]:
    OUT.mkdir(parents=True, exist_ok=True)
    cache_path = OUT / f"answers_{side}.jsonl"
    cache = {r["key"]: r for r in C.read_jsonl(cache_path)}
    todo = [x for x in {x["key"]: x for x in items}.values() if x["key"] not in cache]

    def run(x):
        with Image.open(x["path"]) as im:
            im = im.convert("RGB")
            im.thumbnail((side, side), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=90)
        img = base64.b64encode(buf.getvalue()).decode()
        t = time.time()
        p = {k: LV.p_yes("0.8B", img, q) for k, q in QUESTION.items()}
        row = {"key": x["key"], "p": p, "seconds": round(time.time() - t, 3), "side": side}
        C.append_jsonl(cache_path, row)
        return row

    log(f"{len(todo)} photos to ask ({len(cache)} cached)")
    with ThreadPoolExecutor(workers) as ex:
        for row in ex.map(run, todo):
            cache[row["key"]] = row
    return cache


# ---------------------------------------------------------------- calibration

def logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def platt(x: np.ndarray, y: np.ndarray, l2: float = 1e-2) -> tuple[float, float]:
    """1-D logistic regression (Newton) of y on x."""
    a, b = 1.0, 0.0
    for _ in range(50):
        z = np.clip(a * x + b, -30, 30)
        s = 1 / (1 + np.exp(-z))
        g = np.array([np.sum((s - y) * x) + l2 * a, np.sum(s - y)])
        w = s * (1 - s)
        h = np.array([[np.sum(w * x * x) + l2, np.sum(w * x)], [np.sum(w * x), np.sum(w) + 1e-9]])
        step = np.linalg.solve(h, g)
        a, b = a - step[0], b - step[1]
        if np.abs(step).max() < 1e-6:
            break
    return float(a), float(b)


def fit(train: list[dict], ans: dict) -> dict[str, tuple[float, float]]:
    out = {}
    for k in K:
        x = np.array([logit(ans[t["key"]]["p"][k]) for t in train])
        y = np.array([1.0 if t["class"] == k else 0.0 for t in train])
        out[k] = platt(x, y)
    return out


def fit_softmax(train: list[dict], ans: dict, l2: float = 1.0, steps: int = 300, lr: float = 0.5) -> np.ndarray:
    """Joint calibration: multinomial logistic regression on the 9 logits (train photos only). 5-fold CV on the
    train photos (29 Nov): 0.735 right class vs 0.628 for per-class Platt, so this is the default."""
    X = np.array([[logit(ans[t["key"]]["p"][k]) for k in K] for t in train])
    Y = np.eye(len(K))[[K.index(t["class"]) for t in train]]
    Xb = np.hstack([X, np.ones((len(X), 1))])
    W = np.zeros((Xb.shape[1], len(K)))
    for _ in range(steps):
        Z = Xb @ W
        Z -= Z.max(1, keepdims=True)
        P = np.exp(Z)
        P /= P.sum(1, keepdims=True)
        W -= lr * (Xb.T @ (P - Y) / len(X) + l2 * np.vstack([W[:-1], np.zeros((1, len(K)))]) / len(X))
    return W


def predict(p: dict, cal) -> tuple[str, dict]:
    if isinstance(cal, np.ndarray):   # softmax
        z = np.array([logit(p[k]) for k in K] + [1.0]) @ cal
        z = np.exp(z - z.max())
        s = dict(zip(K, (z / z.sum()).tolist()))
    else:                             # per-class Platt
        s = {k: 1 / (1 + math.exp(-max(min(cal[k][0] * logit(p[k]) + cal[k][1], 30), -30))) for k in K}
    best = max(s, key=s.get)
    if best == "none" and s["none"] < NONE_MIN:   # not sure enough there is no hazard: name the likeliest hazard
        best = max((k for k in K if k != "none"), key=s.get)
    return best, s


def description(cls: str) -> str:
    return f"ground: {GROUND[cls]}\nshapes: {SIGNS[cls]}\npeople: none"


# ---------------------------------------------------------------- the interpreter (camera path)

def camera_rows(items: list[dict], preds: dict, port: str, lora: int) -> dict:
    """camera_path.py's real_rows + scoring, with every class (assess_hazards ids) and false alarms."""
    import build_vision as V
    import eval_llama as E
    res, hz, act, missed, alarms, n_free, secs = [], 0, 0, 0, 0, 0, []
    for i, x in enumerate(items):
        photo = " | ".join(line.strip() for line in description(preds[x["key"]]).splitlines() if line.strip())
        true = ASSESS.get(x["class"], x["class"])
        near, goal, came = V.CONTEXTS[i % len(V.CONTEXTS)]
        for said, g in ((V.SAID[i % len(V.SAID)], goal), (V.SAID[(i + 3) % len(V.SAID)], None)):
            row = V.row(said, photo, near, g, came, 3, true)
            got, _, s = E.run_model("vision", row["messages"][0]["content"], port, lora)
            want = E.expected("vision", row)
            secs.append(s)
            res.append(got == want)
            gh = got[0]["arguments"].get("hazard") if isinstance(got, list) and got else None
            wh = want[0]["arguments"].get("hazard") if isinstance(want, list) and want else None
            hz += gh == wh
            act += ({k: v for k, v in got[0]["arguments"].items() if k != "hazard"} ==
                    {k: v for k, v in want[0]["arguments"].items() if k != "hazard"}) if gh and wh else 0
            if true == "none":
                n_free += 1
                alarms += gh not in (None, "none")
            else:
                missed += gh == "none"
    n = len(res)
    return {"rows": n, "exact": f"{sum(res)}/{n}", "hazard_match": f"{hz}/{n}", "action_match": f"{act}/{n}",
            "no_warning_on_hazard": f"{missed}/{n - n_free}", "false_alarm_rows": f"{alarms}/{n_free}",
            "median_interpreter_s": round(float(np.median(secs)), 3) if secs else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--side", type=int, default=512)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--port", default="8093")
    ap.add_argument("--lora", type=int, default=0)
    ap.add_argument("--camera-path", default="", help="camera_path.py to use (main's lane/model 7fcd2fa)")
    ap.add_argument("--method", choices=["softmax", "platt"], default="softmax")
    ap.add_argument("--none-min", type=float, default=0.5)
    ap.add_argument("--sets", default="", help="comma-separated set names (default: all)")
    a = ap.parse_args()
    global NONE_MIN
    NONE_MIN = a.none_min
    S = sets()
    log({k: len(v) for k, v in S.items()})
    ans = answers([x for v in S.values() for x in v], a.side, a.workers)
    cal = fit(S["train"], ans) if a.method == "platt" else fit_softmax(S["train"], ans)
    results = {"at": C.now_iso(), "side": a.side, "classes": K, "method": a.method, "none_min": a.none_min,
               "calibration": ({k: [round(v[0], 3), round(v[1], 3)] for k, v in cal.items()} if a.method == "platt"
                               else np.round(cal, 3).tolist()),
               "train_photos": len(S["train"]), "train_classes": dict(Counter(t["class"] for t in S["train"]))}
    S["test114_eye"] = [x for x in S["test114"] if x["eye"]]
    overlap_file = C.ROOT / "distil" / "test_creator_overlap_ids.json"   # team-val photos whose creator also trains
    overlap = set(json.loads(overlap_file.read_text())) if overlap_file.exists() else set()
    S["test114_creator_clean"] = [x for x in S["test114"] if x.get("id") not in overlap]
    names = a.sets.split(",") if a.sets else ["test25", "test114", "test114_eye", "test114_creator_clean",
                                              "mytest_eye", "hazard_free", "team_val"]
    results_path = HERE / f"yesno_results_{a.method}_none{a.none_min}.json"
    if a.sets and results_path.exists():   # add to an earlier run of the same operating point
        old = json.loads(results_path.read_text())
        results = {**old, **{k: v for k, v in results.items() if k not in old}}
    for name in names:
        items = S[name]
        preds = {x["key"]: predict(ans[x["key"]]["p"], cal)[0] for x in items}
        with (OUT / f"predictions_{a.method}_n{a.none_min}_{name}.jsonl").open("w") as f:   # per photo, for review
            for x in items:
                best, sc = predict(ans[x["key"]]["p"], cal)
                f.write(json.dumps({"key": x["key"], "true": x["class"], "pred": best,
                                    "p_none": round(sc["none"], 4), "p_yes": ans[x["key"]]["p"]}) + "\n")
        ok = sum(preds[x["key"]] == x["class"] for x in items)
        conf = Counter((x["class"], preds[x["key"]]) for x in items)
        per = {c: f"{sum(1 for x in items if x['class'] == c and preds[x['key']] == c)}/"
                  f"{sum(1 for x in items if x['class'] == c)}" for c in sorted({x['class'] for x in items})}
        free = [x for x in items if x["class"] == "none"]
        r = {"photos": len(items), "right_class": f"{ok}/{len(items)}", "per_class": per,
             "confusions": {f"{t}->{p}": n for (t, p), n in conf.most_common() if t != p},
             "describer_seconds_per_photo": round(float(np.median([ans[x["key"]]["seconds"] for x in items])), 2)}
        if free:
            r["false_alarms"] = f"{sum(preds[x['key']] != 'none' for x in free)}/{len(free)}"
        if name in ("test25", "test114", "test114_eye", "test114_creator_clean"):   # camera_path.py as is
            desc = OUT / f"descriptions_yesno_{a.method}_n{a.none_min}_{name}_{a.side}.jsonl"
            with desc.open("w") as f:
                for x in items:
                    f.write(json.dumps({"file": x.get("file") or x["key"], "class": x["class"],
                                        "description": description(preds[x["key"]])}) + "\n")
            script = Path(a.camera_path) if a.camera_path else HERE.parent / "camera_path.py"
            cmd = [sys.executable, "-I", str(script), str(desc), "--port", a.port,
                   "--lora", str(a.lora), "--label", f"camera-yesno-0.8B-{a.method}-{a.side}-{name}"]
            out = subprocess.run(cmd, capture_output=True, text=True).stdout.strip().splitlines()
            r["camera_path"] = json.loads(out[-1]) if out else None
            subprocess.run(["git", "-C", str(script.parents[3]), "checkout", "--", "model/specialists/results.jsonl"])
        results[name] = r
        log(f"{name}: {json.dumps(r)[:400]}")
    results_path.write_text(json.dumps(results, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

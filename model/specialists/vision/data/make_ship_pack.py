"""Write the ship pack for the yes/no photo check: ship/{prompts.json, calibration.json, expected_test25.json}.

The weights are fitted exactly as in yesno_classify.py (same train photos, same deterministic fit), so they match
the measured runs; the metrics come from yesno_results_softmax_none{0.5,0.9}.json. Run after yesno_classify.py:
  python3 -I model/specialists/vision/data/make_ship_pack.py [--server http://127.0.0.1:8097]
With --server it also stores the prompt as the server renders it (POST /apply-template).
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import yesno_classify as Y  # noqa: E402

SHIP = HERE / "ship"
POINTS = {"default": 0.5, "strict": 0.94}


def metrics(none_min: float) -> dict:
    r = json.loads((HERE / f"yesno_results_softmax_none{none_min}.json").read_text())
    out = {}
    for name in ("test25", "test114", "test114_eye"):
        c = r[name]["camera_path"]
        out[name] = {"right_class": r[name]["right_class"], "exact": c["per_group"]["real_photo"],
                     "action": c["action_match"], "no_warning": c["no_warning"], "false_alarm": c["false_alarm"]}
    out["hazard_free_photos_false_alarms"] = r["hazard_free"]["false_alarms"]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default="")
    a = ap.parse_args()
    SHIP.mkdir(exist_ok=True)
    S = Y.sets()
    ans = {r["key"]: r for r in C.read_jsonl(Y.OUT / "answers_512.jsonl")}
    W = Y.fit_softmax(S["train"], ans)
    questions = [{"class": k, "text": Y.QUESTION[k] + Y.LV.YES_NO} for k in Y.K]
    prompts = {
        "model": "the shipped describer: Qwen3.5-0.8B-Q8_0.gguf + mmproj-F16.gguf on llama.cpp build 12359 (b1b770d90), "
                 "chat template from the GGUF (--jinja) with enable_thinking false",
        "image": {"longest_side": Y.LV.SIDE, "resample": "Lanczos (PIL Image.thumbnail)", "jpeg_quality": 90,
                  "note": "the photo is shrunk so its longest side is 512 px, then handed to the projector"},
        "request": {"messages": "one user message: the image first, then the question text", "temperature": 0,
                    "max_tokens": 1, "top_logprobs": 20},
        "p_yes": "take the 20 most probable first answer tokens; y = sum of the probabilities of those whose text, "
                 "trimmed and lowercased, is 'yes', n = the same for 'no'; p_yes = y / (y + n), or 0.5 when "
                 "y + n <= 0.05; rounded to 4 decimals",
        "questions": questions,
    }
    if a.server:   # the exact prompt string the server feeds the model (image as a media marker)
        body = {"messages": [{"role": "user", "content": "<__media__>" + questions[0]["text"]}]}
        req = urllib.request.Request(f"{a.server}/apply-template", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            prompts["rendered_prompt_example"] = json.loads(r.read()).get("prompt")
        prompts["rendered_prompt_note"] = ("<__media__> is llama.cpp's mtmd media marker: mtmd_tokenize puts the "
                                           "image embedding there (with the model's vision start/end tokens)")
    (SHIP / "prompts.json").write_text(json.dumps(prompts, indent=1, ensure_ascii=False) + "\n")
    cal = {
        "version": "yesno-0.8B-2026-11-29",
        "classes": Y.K,
        "features": "x = [logit(clip(p_yes[k], 1e-4, 1 - 1e-4)) for k in classes] + [1.0]",
        "weights": [[round(float(v), 6) for v in row] for row in W],
        "weights_shape": "10 rows (the 9 logits in classes order, then the bias) x 9 columns (classes)",
        "decision": "probs = softmax(x . weights); best = argmax(probs); if best == 'none' and probs['none'] < "
                    "none_min: best = argmax over the 8 hazard classes",
        "operating_points": {
            name: {"none_min": t, **({"chosen_by": "5-fold CV on train photos grouped by creator: same accuracy "
                                                   "as no threshold (0.714) with fewer hazards called none (6.4 % vs "
                                                   "6.7 %)"} if name == "default" else
                                     {"chosen_by": "5-fold CV on train photos grouped by creator: lowest none_min "
                                                   "whose missed-hazard rate is <= the current describer path's "
                                                   "2/156 (CV: 0.67 % missed, 57 % false alarms)"}),
                   "measured_on_held_out_photos": metrics(t)}
            for name, t in POINTS.items()},
        "assess_hazards_id": {k: Y.ASSESS.get(k, k) for k in Y.K},
        "describer_line": {k: {"ground": Y.GROUND[k], "shapes": Y.SIGNS[k]} for k in Y.K},
        "train": {"photos": len(S["train"]), "from": "manifest_train.csv (vision-data) + vision/hazard-photos train "
                  "split, minus the 18 test photos that split contains; none of the 25 test photos or the 114 "
                  "agreed test rows",
                  "classes": dict(sorted({t["class"]: sum(1 for u in S["train"] if u["class"] == t["class"])
                                          for t in S["train"]}.items()))},
        "not_covered": "wet_snow_glide, slip_hard_snow_ice (no train photos): the check never answers them",
    }
    (SHIP / "calibration.json").write_text(json.dumps(cal, indent=1) + "\n")
    rows = []
    for x in S["test25"]:
        p = ans[x["key"]]["p"]
        exp = {}
        for name, t in POINTS.items():
            Y.NONE_MIN = t
            best, probs = Y.predict(p, W)
            exp[name] = {"class": best, "description": Y.description(best),
                         "probs": {k: round(v, 4) for k, v in probs.items()}}
        rows.append({"file": x["file"], "true_class": x["class"], "p_yes": p, "expected": exp})
    (SHIP / "expected_test25.json").write_text(json.dumps(
        {"photos_dir": "~/summit-assets/hazard-photos (the 25 Wikimedia test photos, manifest.csv order)",
         "note": "p_yes = what llama.cpp b12359 answered on this Mac (512 px). Parity: classify(p_yes) must give "
                 "expected.<point>.class exactly; a port's own p_yes should be within ~0.02 of these.",
         "photos": rows}, indent=1) + "\n")
    print("wrote", sorted(p.name for p in SHIP.iterdir()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

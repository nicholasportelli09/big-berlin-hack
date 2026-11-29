"""Reference implementation of SUMMIT's yes/no photo check (29 Nov): the shipped 0.8B describer answers 9 yes/no
questions, a 10 x 9 matrix turns the answers into one class, and the class becomes the describer-style line the
vision interpreter (assess_hazards) already reads. Port this to Swift; check parity with expected_test25.json.

  python3 reference.py photo.jpg [--server http://127.0.0.1:8097] [--point default|strict]   # one photo, needs
      llama-server with Qwen3.5-0.8B-Q8_0.gguf + mmproj-F16.gguf (--jinja, enable_thinking false)
  python3 reference.py --check      # decision parity only: recompute every class in expected_test25.json from its
                                    # stored answers (no model needed)
Standard library + Pillow. Everything runs locally.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import math
import sys
import urllib.request
from pathlib import Path

PACK = Path(__file__).resolve().parent
PROMPTS = json.loads((PACK / "prompts.json").read_text())
CAL = json.loads((PACK / "calibration.json").read_text())
CLASSES = CAL["classes"]


def image_b64(path: Path, side: int = PROMPTS["image"]["longest_side"]) -> str:
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=PROMPTS["image"]["jpeg_quality"])
    return base64.b64encode(buf.getvalue()).decode()


def p_yes(server: str, img: str, question: str) -> float:
    """P(yes) for one question: the first answer token's probabilities, 'yes' vs 'no' in any spelling."""
    body = {"messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img}"}},
        {"type": "text", "text": question}]}],
        "temperature": 0, "max_tokens": 1, "logprobs": True, "top_logprobs": 20}
    req = urllib.request.Request(f"{server}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        top = json.loads(r.read())["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    y = sum(math.exp(t["logprob"]) for t in top if t["token"].strip().lower() == "yes")
    n = sum(math.exp(t["logprob"]) for t in top if t["token"].strip().lower() == "no")
    return round(y / (y + n), 4) if y + n > 0.05 else 0.5


def classify(p: dict[str, float], point: str = "default") -> tuple[str, dict[str, float]]:
    """The 9 P(yes) answers -> (class, probability per class)."""
    x = [math.log(min(max(p[k], 1e-4), 1 - 1e-4) / (1 - min(max(p[k], 1e-4), 1 - 1e-4))) for k in CLASSES] + [1.0]
    W = CAL["weights"]   # rows: the 9 logits in CLASSES order, then the bias; columns: CLASSES
    z = [sum(x[i] * W[i][j] for i in range(len(x))) for j in range(len(CLASSES))]
    m = max(z)
    e = [math.exp(v - m) for v in z]
    probs = {k: e[j] / sum(e) for j, k in enumerate(CLASSES)}
    best = max(probs, key=probs.get)
    if best == "none" and probs["none"] < CAL["operating_points"][point]["none_min"]:
        best = max((k for k in CLASSES if k != "none"), key=probs.get)   # not sure enough: name the likeliest hazard
    return best, probs


def describe(cls: str) -> str:
    """The describer-style answer the interpreter reads (the app joins the lines with ' | ')."""
    d = CAL["describer_line"][cls]
    return f"ground: {d['ground']}\nshapes: {d['shapes']}\npeople: none"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("photo", nargs="?")
    ap.add_argument("--server", default="http://127.0.0.1:8097")
    ap.add_argument("--point", choices=list(CAL["operating_points"]), default="default")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        rows = json.loads((PACK / "expected_test25.json").read_text())["photos"]
        bad = [r["file"] for r in rows for pt in CAL["operating_points"]
               if classify(r["p_yes"], pt)[0] != r["expected"][pt]["class"]]
        print(f"{len(rows)} photos x {len(CAL['operating_points'])} operating points: "
              f"{'all classes match' if not bad else 'MISMATCH ' + str(bad)}")
        return 1 if bad else 0
    img = image_b64(Path(a.photo))
    p = {q["class"]: p_yes(a.server, img, q["text"]) for q in PROMPTS["questions"]}
    cls, probs = classify(p, a.point)
    print(json.dumps({"class": cls, "assess_hazards": CAL["assess_hazards_id"][cls], "description": describe(cls),
                      "p_yes": p, "probs": {k: round(v, 4) for k, v in probs.items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Test a local vision model (Ollama) on Summit's hazard photo set. Standard library only.

    python3 eval_vision.py                       # both modes, qwen2.5vl:3b on http://127.0.0.1:11434
    python3 eval_vision.py --modes classify --limit 5 --model qwen2.5vl:3b

Modes:
  classify  one prompt per photo that names the five hazard classes and asks for JSON.
  pack      the hazards pack's own vision_prompt for the photo's class; no_hazard photos get the five prompts
            of the classify set, so false alarms show up. A class folder named after another hazard id in the
            pack (for example wet_snow_glide) is tested in pack mode only.
Writes vision_results.csv next to this file (or --out) and prints hit and false-alarm rates per class.
"""
import argparse
import base64
import csv
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(HERE, "..", "hazards", "hazards.json")
CLASS_TO_HAZARD = {"crevasse": "crevasse", "serac_icefall": "icefall_serac", "cornice": "cornice",
                   "avalanche_debris": "avalanche", "rockfall_debris": "rockfall", "no_hazard": None}
WORDS = {"crevasse": "crevasse", "icefall_serac": "serac", "cornice": "cornice", "avalanche": "avalanche",
         "rockfall": "rockfall"}
CLASSIFY = (
    "You are checking a photo taken by a mountaineer. Which of these are clearly visible in it? "
    "crevasse (open cracks or gaps in a glacier), serac (leaning ice towers, an ice cliff or an icefall), "
    "cornice (an overhanging lip of snow on a ridge), avalanche (avalanche debris or a fracture line on a slope), "
    "rockfall (fresh rock debris on snow, or a debris cone below a gully). "
    'Answer only with JSON like {"visible": ["crevasse"], "reason": "one short sentence"}, using only those five '
    "words. Use an empty list if none of them is clearly visible.")
NO_SIGNS, UNCLEAR = "no clear signs visible", "photo unclear"


def ask(host, model, prompt, image_path, timeout):
    image = base64.b64encode(open(image_path, "rb").read()).decode()
    body = {"model": model, "stream": False, "options": {"temperature": 0},
            "messages": [{"role": "user", "content": prompt, "images": [image]}]}
    req = urllib.request.Request(host.rstrip("/") + "/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    start = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        answer = json.load(resp)["message"]["content"]
    return answer, time.time() - start


def parse_classify(answer):
    text = answer.strip()
    if "{" in text:
        text = text[text.index("{"):text.rindex("}") + 1]
    try:
        seen = {str(v).lower() for v in json.loads(text).get("visible", [])}
    except ValueError:
        seen = {w for w in WORDS.values() if w in answer.lower()}
    return {h for h, w in WORDS.items() if w in seen}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="http://127.0.0.1:11434")
    ap.add_argument("--model", default="qwen2.5vl:3b")
    ap.add_argument("--modes", default="classify,pack")
    ap.add_argument("--limit", type=int, default=0, help="only the first N photos")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--out", default=os.path.join(HERE, "vision_results.csv"))
    args = ap.parse_args()

    photos = list(csv.DictReader(open(os.path.join(HERE, "manifest.csv"), encoding="utf-8")))
    if args.limit:
        photos = photos[:args.limit]
    prompts = {e["id"]: e["vision_prompt"] for e in json.load(open(PACK, encoding="utf-8"))["entries"]
               if e.get("vision_prompt")}
    rows = []
    for n, p in enumerate(photos, 1):
        truth = CLASS_TO_HAZARD.get(p["class"], p["class"])
        path = os.path.join(HERE, p["file"])
        jobs = []
        if "classify" in args.modes and (truth is None or truth in WORDS):
            jobs.append(("classify", "classify", CLASSIFY))
        if "pack" in args.modes:
            ids = [truth] if truth else [h for h in WORDS if h in prompts]
            jobs += [("pack", h, prompts[h]) for h in ids if h in prompts]
        for mode, prompt_id, prompt in jobs:
            try:
                answer, secs = ask(args.host, args.model, prompt, path, args.timeout)
            except Exception as e:  # keep going; the row records the failure
                answer, secs = f"ERROR {e}", 0.0
            if mode == "classify":
                found = parse_classify(answer)
                hit = (truth in found) if truth else not found
                predicted = ",".join(sorted(found)) or "none"
            else:
                low = answer.lower()
                flagged = not answer.startswith("ERROR") and NO_SIGNS not in low and UNCLEAR not in low
                hit = flagged if truth else not flagged
                predicted = "flagged" if flagged else "none"
            rows.append({"file": p["file"], "class": p["class"], "mode": mode, "prompt": prompt_id,
                         "predicted": predicted, "correct": int(hit), "seconds": round(secs, 1),
                         "answer": " ".join(answer.split())[:500]})
            print(f"[{n}/{len(photos)}] {p['file']} {mode}:{prompt_id} -> {predicted} ({'ok' if hit else 'miss'}, "
                  f"{secs:.1f} s)", flush=True)

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["file"])
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {args.out}")
    for mode in ("classify", "pack"):
        part = [r for r in rows if r["mode"] == mode]
        if not part:
            continue
        print(f"\n{mode}: {sum(r['correct'] for r in part)}/{len(part)} correct, "
              f"{sum(r['seconds'] for r in part) / len(part):.1f} s per prompt")
        for cls in sorted({r["class"] for r in part}):
            c = [r for r in part if r["class"] == cls]
            if c:
                label = "no false alarm" if cls == "no_hazard" else "found"
                print(f"  {cls:17} {label}: {sum(r['correct'] for r in c)}/{len(c)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

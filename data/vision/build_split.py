"""Build the checked hazard photo set: image folders + manifest, with a fixed train/val split.

Inputs (all in data/vision/):
  candidates.jsonl   rows from collect_commons.py (class, title, author, licence, ... , id)
  review.csv         id,decision,label,note   decision = keep | drop; label overrides the class when set
  raw/<class>/<id>.jpg
  legacy/            the first 25 checked photos (old manifest.csv + <class>/<file>.jpg), all kept

Outputs:
  hazard-photos/<split>/<class>/<id>.jpg   (ImageFolder layout: torchvision, HF `imagefolder`, timm)
  hazard-photos/manifest.csv and manifest.jsonl, one row per photo with split and full credit

Split: about 80/20 per class, chosen by a hash of the Commons title, so it never changes when photos are added.
Photos of the same place by the same author go to the same split (no near-duplicates across train and val).
"""
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "hazard-photos"
FIELDS = ["id", "file", "split", "class", "assess_hazards_id", "title", "author", "licence", "licence_url",
          "source_page_url", "notes"]
# dataset class -> hazard id in shared/tools.json assess_hazards / data/content/hazards/hazards.json
TO_HAZARD = {"crevasse": "crevasse", "cornice": "cornice", "serac_icefall": "icefall_serac",
             "avalanche_debris": "avalanche", "rockfall_debris": "rockfall", "no_hazard": "none"}


def group_key(r):
    # same author + same first word of the title = same place / series
    first = re.split(r"[\s_,.-]+", r["title"].lower())[0]
    return f"{r['author'].lower()}|{first}"


def split_of(r):
    h = int(hashlib.sha1(group_key(r).encode()).hexdigest(), 16) % 100
    return "val" if h < 20 else "train"


def main():
    rows = []
    review = {}
    if (HERE / "review.csv").exists():
        review = {r["id"]: r for r in csv.DictReader((HERE / "review.csv").open())}
    if (HERE / "candidates.jsonl").exists():
        for line in (HERE / "candidates.jsonl").open():
            c = json.loads(line)
            rv = review.get(c.get("id"))
            if not rv or rv["decision"] != "keep":
                continue
            src = HERE / "raw" / c["class"] / f"{c['id']}.jpg"
            if not src.exists():
                continue
            c["class"] = rv.get("label") or c["class"]
            c["notes"] = rv.get("note", "")
            c["src"] = src
            rows.append(c)
    legacy = HERE / "legacy" / "manifest.csv"
    if legacy.exists():
        for i, r in enumerate(csv.DictReader(legacy.open())):
            r["id"] = f"{r['class']}_L{i:02d}"
            r["src"] = HERE / "legacy" / r["file"]
            rows.append(r)

    if OUT.exists():
        shutil.rmtree(OUT)
    seen_titles = set()
    out_rows = []
    for r in rows:
        if r["title"] in seen_titles:
            continue
        seen_titles.add(r["title"])
        split = split_of(r)
        dst = OUT / split / r["class"] / f"{r['id']}.jpg"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(r["src"], dst)
        out_rows.append({**{k: r.get(k, "") for k in FIELDS}, "file": str(dst.relative_to(OUT)), "split": split,
                         "assess_hazards_id": TO_HAZARD[r["class"]]})
    out_rows.sort(key=lambda r: (r["split"], r["class"], r["id"]))
    with (OUT / "manifest.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out_rows)
    with (OUT / "manifest.jsonl").open("w") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    counts = {}
    for r in out_rows:
        counts.setdefault(r["class"], {"train": 0, "val": 0})[r["split"]] += 1
    for k, v in sorted(counts.items()):
        print(f"{k:18s} train {v['train']:3d}  val {v['val']:3d}")
    print("total", len(out_rows))


if __name__ == "__main__":
    main()

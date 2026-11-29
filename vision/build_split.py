"""Build the checked hazard photo set: image folders + manifest, with a fixed train/val split.

Inputs (all in vision/):
  candidates.jsonl   rows from collect_commons.py (class, title, author, licence, ... , id)
  review.csv         id,decision,label,note   decision = keep | drop; label overrides the class when set
  raw/<class>/<id>.jpg
  legacy/            the first 25 checked photos (old manifest.csv + <class>/<file>.jpg), all kept

Outputs:
  hazard-photos/<split>/<class>/<id>.jpg   (ImageFolder layout: torchvision, HF `imagefolder`, timm)
  hazard-photos/manifest.csv and manifest.jsonl, one row per photo with split and full credit

Split: about 80/20 per class; whole groups are assigned in a fixed hash order.
Photos of the same place by the same author go to the same split (no near-duplicates across train and val).
"""
import csv
import hashlib
import json
import re
import shutil

from PIL import Image
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "hazard-photos"
FIELDS = ["id", "file", "split", "class", "assess_hazards_id", "title", "author", "licence", "licence_url",
          "source_page_url", "notes"]
# dataset class -> hazard id in shared/tools.json assess_hazards / data/content/hazards/hazards.json
TO_HAZARD = {"crevasse": "crevasse", "cornice": "cornice", "serac_icefall": "icefall_serac",
             "avalanche_debris": "avalanche", "rockfall_debris": "rockfall", "no_hazard": "none"}


def licence_url(lic, url):
    if url:
        return url
    m = re.match(r"(?i)cc[- ](by(?:-sa)?)[- ]([\d.]+)", lic)
    if m:
        return f"https://creativecommons.org/licenses/{m.group(1).lower()}/{m.group(2)}"
    if lic.lower().startswith("cc0"):
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    return "https://creativecommons.org/publicdomain/mark/1.0/"  # public domain


def group_key(r):
    # same author + same first word of the title = same place / series
    first = re.split(r"[\s_,.-]+", r["title"].lower())[0]
    return f"{r['author'].lower()}|{first}"


def assign_splits(rows):
    """Per class, walk the photo groups in a fixed hash order and put whole groups into val until it holds 20%."""
    out = {}
    for cls in sorted({r["class"] for r in rows}):
        groups = {}
        for r in rows:
            if r["class"] == cls:
                groups.setdefault(group_key(r), []).append(r)
        order = sorted(groups, key=lambda g: hashlib.sha1(g.encode()).hexdigest())
        total, val = sum(len(v) for v in groups.values()), 0
        for g in order:
            to_val = val < round(total * 0.2)
            val += len(groups[g]) if to_val else 0
            for r in groups[g]:
                out[r["title"]] = "val" if to_val else "train"
    return out


def checked(row):
    """A row's class and id become a folder and a file name: only known classes and plain ids."""
    if row.get("class") not in TO_HAZARD or not re.fullmatch(r"[\w-]+", str(row.get("id", ""))):
        raise ValueError(f"unexpected class or id: {row.get('class')!r}, {row.get('id')!r}")
    return row


def inside(folder, name):
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError(f"{name!r} is outside {folder.name}")
    return path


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
            checked(c)
            src = HERE / "raw" / c["class"] / f"{c['id']}.jpg"
            if not src.exists():
                continue
            c["class"] = rv.get("label") or c["class"]
            c["notes"] = rv.get("note", "")
            c["src"] = src
            rows.append(checked(c))
    legacy = HERE / "legacy" / "manifest.csv"
    if legacy.exists():
        for i, r in enumerate(csv.DictReader(legacy.open())):
            r["id"] = f"{r['class']}_L{i:02d}"
            r["src"] = inside(HERE / "legacy", r["file"])
            rows.append(checked(r))

    if OUT.exists():
        shutil.rmtree(OUT)
    seen_titles = set()
    unique = []
    for r in rows:
        if r["title"] not in seen_titles:
            seen_titles.add(r["title"])
            unique.append(r)
    splits = assign_splits(unique)
    out_rows = []
    for r in unique:
        split = splits[r["title"]]
        dst = OUT / split / r["class"] / f"{r['id']}.jpg"
        dst.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(r["src"]).convert("RGB")
        im.thumbnail((1024, 1024))  # distil stores at most 1024 px on the long side
        im.save(dst, "JPEG", quality=82)
        out_rows.append({**{k: r.get(k, "") for k in FIELDS}, "file": str(dst.relative_to(OUT)), "split": split,
                         "assess_hazards_id": TO_HAZARD[r["class"]],
                         "licence_url": licence_url(r.get("licence", ""), r.get("licence_url", ""))})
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

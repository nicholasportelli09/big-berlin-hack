"""Export the kept photos in distil labs' vision format (task question-answering, base.visual_task: true).

python3 -I model/specialists/vision/data/export_distil.py [--with-team] [--min-conf 0.8]
-> <VISION_DATA>/distil/{train,test,train-traces,test-traces}.jsonl (large, outside git)

- Rows (same format as vision/export_distil.py, see vision/RESEARCH.md):
  train/test: {"messages":[{"role":"user","content":TEXT,"images":[DATA_URI]},{"role":"assistant","content":CLASS}]}
  traces:     {"messages":[{"role":"user","content":[{"type":"text","text":TEXT},{"type":"image_url",...}]}]}
  The photo id is in TEXT (distil's train/test overlap check ignores images); images are data URIs, <= 1024 px.
- Split: manifest_train.csv / manifest_test.csv (whole source groups, no creator on both sides).
- --with-team adds the team's 321 eye-checked photos (vision/hazard-photos: their train -> train, val -> test,
  class names mapped). finalize.py already puts my photos of a creator on the side the team set uses; the team
  set's own split groups by author AND place, so some of its creators are on both sides (printed as a note).
- --min-conf keeps only photos at or above that label confidence (eye-checked photos have 1.0).
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import sys
from collections import Counter
from io import BytesIO
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import finalize as F  # noqa: E402
import taxonomy as T  # noqa: E402

TEAM = C.REPO / "vision" / "hazard-photos"
TEAM_CLASS = {"rockfall_debris": "rockfall", "no_hazard": "none"}
QUESTION = ("Photo {id}. You see one photo from a mountaineer's phone. Which hazard is the main one visible? "
            "Answer with exactly one id: " + ", ".join(T.CLASSES) + ". Use none when no listed hazard is clearly "
            "visible.")


def data_uri(path: Path) -> str:
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((1024, 1024))
        buf = BytesIO()
        im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def creator_key(name: str) -> str:
    return F.creator_norm({"creator": name, "id": ""})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-team", action="store_true")
    ap.add_argument("--min-conf", type=float, default=0.0)
    a = ap.parse_args()
    conf = {r["file"]: r["label"]["conf"] for r in C.read_jsonl(C.MANIFEST)}
    items = []   # (split, id, path, class, creator)
    for split in ("train", "test"):
        with (C.ROOT / f"manifest_{split}.csv").open() as f:
            for r in csv.DictReader(f):
                if conf.get(r["file"], 1.0) >= a.min_conf:
                    items.append((split, Path(r["file"]).stem, C.ROOT / r["file"], r["class"], r["author"]))
    if a.with_team:   # the team set reuses the 25 test photos (18 in its train split): never export those
        t25 = {r["title"].replace("_", " ").strip().lower()
               for r in csv.DictReader((Path.home() / "summit-assets" / "hazard-photos" / "manifest.csv").open())}
        for r in C.read_jsonl(TEAM / "manifest.jsonl"):
            if r["title"].replace("_", " ").strip().lower() in t25:
                continue
            items.append(("test" if r["split"] == "val" else "train", "team-" + r["id"], TEAM / r["file"],
                          TEAM_CLASS.get(r["class"], r["class"]), r["author"]))
    sides, team_sides = {}, {}
    for split, ident, _, _, who in items:
        sides.setdefault(creator_key(who), set()).add(split)
        if ident.startswith("team-"):
            team_sides.setdefault(creator_key(who), set()).add(split)
    both = sorted(k for k, v in sides.items() if len(v) > 1)
    inside_team = [k for k in both if len(team_sides.get(k, ())) > 1]
    if inside_team:
        print(f"note: {len(inside_team)} creators are on both sides inside the team set itself (its split groups by "
              f"author AND place): {inside_team[:10]}")
    rest = [k for k in both if k not in inside_team]
    if rest:
        print(f"WARNING: {len(rest)} creators on both sides between the two sets: {rest[:15]}")
    out = C.ROOT / "distil"
    out.mkdir(exist_ok=True)
    files = {n: (out / n).open("w") for n in ("train.jsonl", "test.jsonl", "train-traces.jsonl", "test-traces.jsonl")}
    counts = Counter()
    for split, ident, path, cls, _ in items:
        uri = data_uri(path)
        text = QUESTION.format(id=ident)
        files[f"{split}.jsonl"].write(json.dumps({"messages": [
            {"role": "user", "content": text, "images": [uri]},
            {"role": "assistant", "content": cls}]}) + "\n")
        files[f"{split}-traces.jsonl"].write(json.dumps({"messages": [{"role": "user", "content": [
            {"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": uri}}]}]}) + "\n")
        counts[(split, cls)] += 1
    for f in files.values():
        f.close()
    for split in ("train", "test"):
        print(split, {c: counts[(split, c)] for c in T.CLASSES if counts[(split, c)]})
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Contact sheets for the eye check: a sample of kept photos, spread over classes, sources and conditions.

The coordinator allowed (29 Nov 08:20) an eye check of at most ~300 kept photos on contact sheets; nothing else
leaves the Mac. Each sheet shows 12 numbered thumbnails that all claim the same class. The verdicts go into
<VISION_DATA>/eye_check.csv (id, claimed, verdict, note) with verdict agree | disagree | unsure | relabel:<class>;
finalize.py merges them (eye_checked field; anything but agree / relabel is left out) and reports the precision.
Run: python3 -I model/specialists/vision/data/contact_sheet.py [--total 300] [--per-class 30]
Writes <VISION_DATA>/eyecheck/<class>_<n>.jpg and eyecheck/sheets.json (sheet -> ids in order).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import taxonomy as T  # noqa: E402

OUT = C.ROOT / "eyecheck"
CHECKS = C.ROOT / "eye_check.csv"
TILE = (360, 270)
COLS, ROWS = 4, 3


def checked() -> dict[str, dict]:
    if not CHECKS.exists():
        return {}
    with CHECKS.open() as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def sample(rows: list[dict], total: int, per_class: int, done: set[str]) -> dict[str, list[dict]]:
    """Per class: round-robin over (source, season, weather, visibility) buckets, in a fixed pseudo-random order."""
    by_class = defaultdict(list)
    for r in rows:
        by_class[r["label"]["class"]].append(r)
    budget = {c: per_class for c in T.CLASSES}
    left = total - sum(1 for r in rows if r["id"] in done)
    out = {}
    for c in T.CLASSES:
        have = [r for r in by_class.get(c, []) if r["id"] not in done]
        n_done = sum(1 for r in by_class.get(c, []) if r["id"] in done)
        k = max(0, min(budget[c] - n_done, len(have), left))
        buckets = defaultdict(list)
        for r in sorted(have, key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest()):
            cd = r["conditions"]
            buckets[(r["source"], cd["season"]["value"], cd["weather"]["value"], cd["visibility"]["value"])].append(r)
        pick, keys = [], sorted(buckets, key=str)
        while len(pick) < k and keys:
            for key in list(keys):
                if buckets[key] and len(pick) < k:
                    pick.append(buckets[key].pop())
                if not buckets[key]:
                    keys.remove(key)
        if pick:
            out[c] = pick
            left -= len(pick)
    return out


def sheet(c: str, n: int, rows: list[dict]) -> Path:
    W, H = COLS * TILE[0], ROWS * TILE[1] + 44
    im = Image.new("RGB", (W, H), (30, 30, 30))
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=26)
    small = ImageFont.load_default(size=22)
    d.text((10, 8), f"claimed class: {c}   (sheet {n})", fill=(255, 255, 255), font=font)
    for i, r in enumerate(rows):
        x, y = (i % COLS) * TILE[0], 44 + (i // COLS) * TILE[1]
        with Image.open(C.ROOT / r["file"]) as t:
            t = t.convert("RGB")
            t.thumbnail((TILE[0] - 6, TILE[1] - 6), Image.Resampling.LANCZOS)
            im.paste(t, (x + (TILE[0] - t.width) // 2, y + (TILE[1] - t.height) // 2))
        d.rectangle([x + 4, y + 4, x + 40, y + 34], fill=(255, 220, 0))
        d.text((x + 9, y + 6), str(i + 1), fill=(0, 0, 0), font=small)
    path = OUT / f"{c}_{n:02d}.jpg"
    im.save(path, "JPEG", quality=85)
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--total", type=int, default=300)
    ap.add_argument("--per-class", type=int, default=30)
    ap.add_argument("--status", default="keep", help="keep (kept photos) or unclear (to test the thresholds)")
    ap.add_argument("--classes", default="", help="comma-separated, default all")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    done = set(checked())
    if a.status == "keep":
        rows = C.read_jsonl(C.MANIFEST)
    else:   # photos the rules left out: same sheet layout, tagged in the file name
        st = {x["id"]: x for x in C.read_jsonl(C.ROOT / "all_photos.jsonl") if x.get("status") == a.status}
        none_cd = {"season": {"value": None}, "weather": {"value": None}, "visibility": {"value": None}}
        rows = [{**r, "label": {"class": st[r["id"]]["class"]}, "conditions": none_cd}
                for r in C.read_jsonl(C.DOWNLOADS) if r["id"] in st]
    if a.classes:
        rows = [r for r in rows if r["label"]["class"] in a.classes.split(",")]
    picks = sample(rows, a.total, a.per_class, done)
    index = json.loads((OUT / "sheets.json").read_text()) if (OUT / "sheets.json").exists() else {}
    for c, rs in picks.items():
        c = c if a.status == "keep" else f"{c}-{a.status}"
        n0 = 1 + max([int(k.rsplit("_", 1)[1]) for k in index if k.rsplit("_", 1)[0] == c] or [0])
        for j in range(0, len(rs), COLS * ROWS):
            chunk = rs[j:j + COLS * ROWS]
            p = sheet(c, n0 + j // (COLS * ROWS), chunk)
            index[p.stem] = [r["id"] for r in chunk]
            print(p, len(chunk))
    (OUT / "sheets.json").write_text(json.dumps(index, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

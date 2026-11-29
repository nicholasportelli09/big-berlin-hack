"""Collect candidate photos from Openverse (api.openverse.org) for every class in taxonomy.SOURCES.

Anonymous API: 20 results a page, 240 a query, about 100 requests a minute and 1,000 a day; the script reads the
rate-limit headers and stops with a reserve left. Licences cc0, pdm, by, by-sa only; sources Flickr and Geograph
only (Wikimedia comes direct from Commons; stock sites such as rawpixel or stocksnap are excluded on purpose).
Pass 1 takes the first pages of every query (classes interleaved), pass 2 the deeper pages while budget remains.
Output: <VISION_DATA>/candidates/openverse.jsonl (append-only; candidates/openverse_done.json skips pages done).
Run: python3 -I model/specialists/vision/data/collect_openverse.py [--reserve 80] [--first-pages 5]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import taxonomy as T  # noqa: E402

API = "https://api.openverse.org/v1/images/"
OUT = C.CANDIDATES / "openverse.jsonl"
DONE = C.CANDIDATES / "openverse_done.json"
LIMIT = C.Limiter(1.0)
FLICKR = re.compile(r"flickr\.com/photos/[^/]+/(\d+)")


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def record(r: dict, cls: str, query: str) -> tuple[dict | None, str | None]:
    code, short, ver, url = C.openverse_licence(r)
    if not code:
        return None, "licence"
    if r.get("mature"):
        return None, "mature"
    if (r.get("filetype") or "jpg").lower() not in ("jpg", "jpeg", "png", "webp", ""):
        return None, "filetype"
    w, h = r.get("width") or 0, r.get("height") or 0
    if w and h and max(w, h) < 500:
        return None, "too_small"
    creator = (r.get("creator") or "").strip()
    if not creator and code in ("by", "by-sa"):
        return None, "no_author"
    tags = [t.get("name", "") for t in (r.get("tags") or []) if t.get("name")]
    matched = r.get("fields_matched") or []
    m = FLICKR.search(r.get("foreign_landing_url") or "")
    return {
        "cand_id": f"ov:{r['id']}",
        "api": "openverse", "source": r.get("source") or r.get("provider"),
        "openverse_id": r["id"],
        "title": (r.get("title") or "")[:300],
        "description": "",
        "page_url": r.get("foreign_landing_url"),
        "source_url": r.get("url"),
        "download_url": r.get("url"),
        "openverse_url": r.get("detail_url"),
        "width": w or None, "height": h or None, "mime": "",
        "creator": creator, "creator_url": r.get("creator_url"),
        "creator_key": f"{r.get('source')}:{creator.lower()[:80]}",
        "licence": short, "licence_code": code, "licence_version": ver, "licence_url": url,
        "attribution": (r.get("attribution") or "")[:400],
        "categories": [], "tags": tags[:40],
        "date_taken": "", "lat": None, "lon": None,
        "flickr_id": m.group(1) if m else None,
        "query_class": cls, "query_kind": "openverse", "query": query,
        "prior": T.PRIOR["openverse_title" if ("title" in matched or "tags.name" in matched) else "openverse"],
        "fields_matched": matched,
        "retrieved_at": C.now_iso(),
    }, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reserve", type=int, default=80, help="stop when this many daily requests are left")
    ap.add_argument("--first-pages", type=int, default=5)
    ap.add_argument("--max-pages", type=int, default=12)
    ap.add_argument("--sources", default="flickr,geographorguk")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    C.CANDIDATES.mkdir(parents=True, exist_ok=True)
    done = json.loads(DONE.read_text()) if DONE.exists() else {}
    seen = {r["cand_id"] for r in C.read_jsonl(OUT)}
    only = set(filter(None, a.only.split(",")))
    queries, same = [], set()
    for i in range(30):
        for cls, src in T.SOURCES.items():
            if only and cls not in only:
                continue
            if i < len(src.get("openverse", [])):
                q = src["openverse"][i]
                key = " ".join(sorted(w.lower().rstrip("s") for w in q.split()))   # the API stems and ANDs words
                if key not in same:
                    same.add(key)
                    queries.append((cls, q))
    left = None
    for lo, hi in ((1, a.first_pages), (a.first_pages + 1, a.max_pages)):
        for cls, q in queries:
            if any(done.get(f"{q}|{p}", {}).get("last") for p in range(1, lo)):
                continue   # this query had no more pages in pass 1
            for page in range(lo, hi + 1):
                key = f"{q}|{page}"
                if key in done:
                    if done[key].get("last"):
                        break
                    continue
                if left is not None and left <= a.reserve:
                    log(f"daily budget reserve reached ({left} left); stopping")
                    return 0
                url = C.qs(API, {"q": q, "license": "cc0,pdm,by,by-sa", "source": a.sources, "page_size": 20,
                                 "page": page})
                try:
                    data, headers = C.get_json(url, LIMIT, log=log)
                except C.HttpError as e:
                    log(f"  {q!r} page {page}: {e}")
                    done[key] = {"error": str(e), "last": True}
                    break
                left = int(headers.get("x-ratelimit-available-anon_sustained", left or 999))
                results = data.get("results") or []
                rows, skipped = [], {}
                for r in results:
                    rec, why = record(r, cls, q)
                    if rec is None:
                        skipped[why] = skipped.get(why, 0) + 1
                    elif rec["cand_id"] not in seen:
                        seen.add(rec["cand_id"])
                        rows.append(rec)
                C.append_jsonl(OUT, rows)
                last = page >= (data.get("page_count") or 0) or len(results) < 20
                done[key] = {"class": cls, "new": len(rows), "n": len(results), "last": last, "at": C.now_iso()}
                DONE.write_text(json.dumps(done, indent=0, ensure_ascii=False))
                log(f"{cls:18} {q!r:34} p{page:<2} +{len(rows):3} of {len(results):2} (total {data.get('result_count')})"
                    f" skipped {skipped} budget left {left}")
                if last:
                    break
    log(f"done: {len(seen)} candidates in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

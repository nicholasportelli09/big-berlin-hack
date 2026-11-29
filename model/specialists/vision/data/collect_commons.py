"""Collect candidate photos from Wikimedia Commons (MediaWiki Action API) for every class in taxonomy.SOURCES.

Category trees (CirrusSearch `deepcat:`) and full-text searches in the File namespace, bitmaps only, 50 files per
request with their imageinfo (thumbnail URL at a standard width, size, SHA-1, extmetadata: author, licence, date,
GPS, categories). Only PD / CC0 / CC BY / CC BY-SA files are kept. Robot policy: one request at a time, a pause
between requests (unauthenticated clients without a contact get about 10 requests a minute), Retry-After honoured,
5 s extra after any request that took over a second. Output: <VISION_DATA>/candidates/commons.jsonl (append-only;
reruns skip queries already done, see candidates/commons_done.json).
Run: python3 -I model/specialists/vision/data/collect_commons.py [--max-per-query 500] [--only crevasse,cornice]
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

API = "https://commons.wikimedia.org/w/api.php"
OUT = C.CANDIDATES / "commons.jsonl"
DONE = C.CANDIDATES / "commons_done.json"
FIELDS = ("ObjectName|ImageDescription|Artist|Credit|LicenseShortName|License|LicenseUrl|UsageTerms|Restrictions|"
          "DateTimeOriginal|DateTime|Categories|GPSLatitude|GPSLongitude|Copyrighted|AttributionRequired")
LIMIT = C.Limiter(12.0)  # ~5 a minute: with the downloads, ~10 a minute to Wikimedia in all
FLICKR_ID = re.compile(r"\((\d{8,12})\)\.\w+$")
FLICKR_URL = re.compile(r"flickr\.com/photos/[^/\s\"]+/(\d{6,12})")


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def thumb_for(ii: dict) -> str:
    """A standard-size thumbnail: 1280 px wide for landscape, 960 for portrait (long side >= 1024 either way)."""
    url = ii.get("thumburl") or ii["url"]
    w, h = ii.get("width") or 0, ii.get("height") or 0
    if "/1280px-" in url and h > w * 1.07 and w >= 960:
        url = url.replace("/1280px-", "/960px-")
    return url.split("?")[0]


def record(page: dict, cls: str, kind: str, query: str) -> tuple[dict | None, str | None]:
    """A candidate row from one API page, or (None, reason) when it can't be used."""
    if not page.get("imageinfo"):
        return None, "no_imageinfo"
    ii = page["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    mime = ii.get("mime", "")
    if mime not in ("image/jpeg", "image/png", "image/webp", "image/tiff"):
        return None, f"mime:{mime}"
    if max(ii.get("width") or 0, ii.get("height") or 0) < 640:
        return None, "too_small"
    code, short, ver, url = C.commons_licence(meta)
    if not code:
        return None, f"licence:{short or 'missing'}"
    restrictions = C.strip_html(meta.get("Restrictions", ""))
    if "personality" in restrictions.lower():
        return None, "personality_rights"
    creator = C.strip_html(meta.get("Artist", ""))
    credit = C.strip_html(meta.get("Credit", ""))
    if not creator and credit and credit.lower() not in ("own work", "own work."):
        creator = credit
    if not creator and code in ("by", "by-sa"):
        return None, "no_author"
    title = page["title"].removeprefix("File:")
    cats = [c for c in C.strip_html(meta.get("Categories", "")).split("|") if c]
    desc = C.strip_html(meta.get("ImageDescription", ""))[:600]
    m = FLICKR_ID.search(title) or FLICKR_URL.search(meta.get("Credit", {}).get("value", "") if isinstance(
        meta.get("Credit"), dict) else "")
    lat = meta.get("GPSLatitude", {}).get("value") if isinstance(meta.get("GPSLatitude"), dict) else None
    lon = meta.get("GPSLongitude", {}).get("value") if isinstance(meta.get("GPSLongitude"), dict) else None
    words = [w.lower() for w in re.findall(r"\w+", query) if w.lower() not in ("deepcat",)]
    text = (title + " " + desc).lower()
    prior_kind = kind
    if kind == "search" and words and all(w[:5] in text for w in words):
        prior_kind = "search_title"
    return {
        "cand_id": f"wc:{page['pageid']}",
        "api": "commons", "source": "wikimedia",
        "title": title,
        "description": desc,
        "page_url": ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{page['title'].replace(' ', '_')}",
        "source_url": ii["url"].split("?")[0],
        "download_url": thumb_for(ii),
        "width": ii.get("width"), "height": ii.get("height"), "mime": mime,
        "commons_sha1": ii.get("sha1"),
        "creator": creator, "creator_key": creator_key(creator, meta), "credit": credit[:200],
        "licence": short if code not in ("pdm", "cc0") else ("CC0 1.0" if code == "cc0" else short),
        "licence_code": code, "licence_version": ver, "licence_url": url,
        "restrictions": restrictions,
        "categories": cats[:40],
        "date_taken": C.strip_html(meta.get("DateTimeOriginal", ""))[:40],
        "lat": _float(lat), "lon": _float(lon),
        "flickr_id": m.group(1) if m else None,
        "query_class": cls, "query_kind": kind, "query": query, "prior": T.PRIOR[prior_kind],
        "retrieved_at": C.now_iso(),
    }, None


def creator_key(creator: str, meta: dict) -> str:
    """A stable key for the creator (the split groups by it): the linked Commons user when there is one."""
    raw = meta.get("Artist", {}).get("value", "") if isinstance(meta.get("Artist"), dict) else ""
    m = re.search(r"User:([^\"&|/]+)", raw)
    key = m.group(1) if m else creator
    return "wikimedia:" + re.sub(r"\s+", " ", key.replace("_", " ")).strip().lower()[:80]


def _float(v):
    try:
        return round(float(str(v).strip()), 5)
    except (TypeError, ValueError):
        return None


def run_query(cls: str, kind: str, query: str, max_results: int, seen: set[str]) -> tuple[int, dict]:
    search = (f'deepcat:"{query}" filetype:bitmap' if kind == "deepcat" else f"{query} filetype:bitmap")
    params = {"action": "query", "format": "json", "formatversion": "1", "generator": "search",
              "gsrsearch": search, "gsrnamespace": "6", "gsrlimit": "50", "prop": "imageinfo",
              "iiprop": "url|size|mime|sha1|extmetadata", "iiurlwidth": "1280", "iiextmetadatafilter": FIELDS,
              "iiextmetadatalanguage": "en", "maxlag": "5"}
    got, reasons, cont, fetched = 0, {}, {}, 0
    while fetched < max_results:
        t = time.time()
        try:
            data, _ = C.get_json(C.qs(API, {**params, **cont}), LIMIT, log=log)
        except C.HttpError as e:
            log(f"  {cls}/{kind} '{query}': {e}; stopping this query (not marked done, a rerun resumes it)")
            return got, {**reasons, "incomplete": 1}
        if time.time() - t > 1.0:
            LIMIT.pause(5)   # expensive request: wait 5 s before the next one (Action API etiquette)
        if "error" in data:
            log(f"  API error for '{query}': {data['error'].get('info', '')[:200]}")
            break
        for w in (data.get("warnings") or {}).values():
            log(f"  warning for '{query}': {str(w)[:200]}")
        pages = (data.get("query") or {}).get("pages", {})
        rows = []
        for p in pages.values():
            fetched += 1
            rec, why = record(p, cls, kind, query)
            if rec is None:
                reasons[why.split(":")[0]] = reasons.get(why.split(":")[0], 0) + 1
                continue
            if rec["cand_id"] in seen:
                continue
            seen.add(rec["cand_id"])
            rows.append(rec)
        C.append_jsonl(OUT, rows)
        got += len(rows)
        if "continue" not in data or not pages:
            break
        cont = data["continue"]
    return got, reasons


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-per-query", type=int, default=500)
    ap.add_argument("--max-deepcat", type=int, default=2000)
    ap.add_argument("--only", default="", help="comma-separated classes")
    ap.add_argument("--kinds", default="deepcat,search")
    a = ap.parse_args()
    C.CANDIDATES.mkdir(parents=True, exist_ok=True)
    done = json.loads(DONE.read_text()) if DONE.exists() else {}
    seen = {r["cand_id"] for r in C.read_jsonl(OUT)}
    only = set(filter(None, a.only.split(",")))
    jobs = []
    for kind in a.kinds.split(","):           # all deepcat trees first (most precise), then the searches
        for i in range(30):                    # interleave classes so every class gets candidates early
            for cls, src in T.SOURCES.items():
                if only and cls not in only:
                    continue
                qs_ = src.get(kind, [])
                if i < len(qs_):
                    jobs.append((cls, kind, qs_[i]))
    log(f"{len(jobs)} queries, {len(seen)} candidates already")
    for cls, kind, q in jobs:
        key = f"{kind}|{q}"
        if key in done:
            continue
        n, reasons = run_query(cls, kind, q, a.max_deepcat if kind == "deepcat" else a.max_per_query, seen)
        if reasons.get("incomplete"):
            log(f"{cls:18} {kind:8} {q!r:40} +{n:4}  INCOMPLETE")
            continue
        done[key] = {"class": cls, "new": n, "skipped": reasons, "at": C.now_iso()}
        DONE.write_text(json.dumps(done, indent=1, ensure_ascii=False))
        log(f"{cls:18} {kind:8} {q!r:40} +{n:4}  skipped {reasons}")
    log(f"done: {len(seen)} candidates in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

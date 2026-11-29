"""Download candidates, resize, hash, deduplicate and store them; run it next to (or after) the collectors.

For each candidate in <VISION_DATA>/candidates/*.jsonl that is not done yet (classes interleaved, scarce classes
and negatives weighted up): text filters (maps, drawings, satellite views, portraits ...), exact duplicates
(Commons title, Commons SHA-1, Flickr id, SHA-256 of the bytes) and perceptual duplicates (64-bit DCT pHash,
Hamming <= 6) against everything stored so far and against the photos the team already has (vision/hazard-photos,
~/summit-assets/hazard-photos). Kept photos are EXIF-rotated, stripped of metadata, resized to at most 1024 px on
the long side and saved as JPEG q88 in images/<id>.jpg; one row per photo goes to downloads.jsonl, one row per
skipped candidate to rejects.jsonl. Wikimedia media: 2 connections at most, 1 request a second; Flickr/Geograph:
3 connections. Stops at --cap-gb of images or when less than --min-free-gb is free on the disk.
Run: python3 -I model/specialists/vision/data/download.py [--follow] [--cap-gb 6] [--min-free-gb 5]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import taxonomy as T  # noqa: E402

Image.MAX_IMAGE_PIXELS = 120_000_000
WEIGHT = defaultdict(lambda: 1, {"none": 4, "avalanche_debris": 2, "rockfall": 2})
MEDIA = {"wikimedia": C.Limiter(12.0), "other": C.Limiter(0.3)}
THREADS = {"wikimedia": 1, "other": 4}
PHASH_DUP = 6
_DCT = None


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ---------------------------------------------------------------- hashes and image stats

def _dct_matrix(n: int = 32) -> np.ndarray:
    k = np.arange(n)[:, None]
    i = np.arange(n)[None, :]
    m = np.cos(np.pi * (2 * i + 1) * k / (2 * n)) * np.sqrt(2 / n)
    m[0] /= np.sqrt(2)
    return m


def phash(img: Image.Image) -> int:
    global _DCT
    if _DCT is None:
        _DCT = _dct_matrix()
    g = np.asarray(img.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64)
    d = _DCT @ g @ _DCT.T
    low = d[:8, :8].flatten()
    bits = low > np.median(low[1:])
    return int("".join("1" if b else "0" for b in bits), 2)


def dhash(img: Image.Image) -> int:
    g = np.asarray(img.convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=np.int16)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def stats(img: Image.Image) -> dict:
    """Cheap whole-image numbers that help the condition labels (night, fog / flat light, black-and-white)."""
    a = np.asarray(img.resize((96, 96)), dtype=np.int16)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    chroma = a.max(axis=2) - a.min(axis=2)
    return {"lum_mean": round(float(lum.mean()), 1), "lum_std": round(float(lum.std()), 1),
            "chroma_mean": round(float(chroma.mean()), 1), "chroma_p99": float(np.percentile(chroma, 99))}


# ---------------------------------------------------------------- state

class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.done: set[str] = set()
        self.titles: set[str] = set()
        self.sha1: set[str] = set()
        self.flickr: set[str] = set()
        self.sha256: set[str] = set()
        self.ph_ids: list[str] = []
        self.ph = np.zeros(0, dtype=np.uint64)
        self.bytes = 0
        self.kept = 0
        self.rejected = defaultdict(int)

    def add_hash(self, ident: str, ph: int) -> None:
        self.ph_ids.append(ident)
        self.ph = np.append(self.ph, np.uint64(ph))

    def near(self, ph: int) -> str | None:
        if not len(self.ph):
            return None
        d = np.bitwise_count(self.ph ^ np.uint64(ph))
        i = int(d.argmin())
        return self.ph_ids[i] if d[i] <= PHASH_DUP else None


def load_state(store: Store) -> None:
    for r in C.read_jsonl(C.DOWNLOADS):
        store.done.add(r["cand_id"])
        store.titles.add(norm_title(r.get("title", ""))) if r.get("api") == "commons" else None
        if r.get("commons_sha1"):
            store.sha1.add(r["commons_sha1"])
        if r.get("flickr_id"):
            store.flickr.add(r["flickr_id"])
        store.sha256.add(r["sha256"])
        store.sha256.add(r.get("sha256_source", ""))
        store.add_hash(r["id"], int(r["phash"], 16))
        store.bytes += r.get("bytes", 0)
        store.kept += 1
    for r in C.read_jsonl(C.REJECTS):
        store.done.add(r["cand_id"])
    # The photos the team already has: never collect them again (no train/test leakage with their sets).
    roots = [C.REPO / "vision", Path.home() / "summit-assets" / "hazard-photos"]
    n = 0
    for root in roots:
        for p in sorted(root.rglob("*.jpg")) if root.exists() else []:
            try:
                with Image.open(p) as im:
                    store.add_hash(f"existing:{p.relative_to(root.parent)}", phash(ImageOps.exif_transpose(im).convert("RGB")))
                store.sha256.add(hashlib.sha256(p.read_bytes()).hexdigest())
                n += 1
            except Exception as e:  # noqa: BLE001
                log(f"  cannot hash {p}: {e}")
        for man in list(root.rglob("manifest.csv")) + list(root.rglob("manifest.jsonl")) if root.exists() else []:
            for t in re.findall(r"[^,\"]+\.(?:jpe?g|png|tiff?)", man.read_text(errors="ignore"), re.I):
                store.titles.add(norm_title(t))
    log(f"state: {store.kept} stored, {len(store.done) - store.kept} rejected before, {n} existing team photos hashed")


def norm_title(t: str) -> str:
    return re.sub(r"[\s_]+", " ", t.removeprefix("File:")).strip().lower()


# ---------------------------------------------------------------- candidates

def text_of(c: dict) -> str:
    return " ".join([c.get("title", ""), c.get("description", ""), " ".join(c.get("tags", []))])


def prefilter(c: dict, store: Store) -> str | None:
    t = text_of(c)
    if T.NOT_PHOTO.search(t):
        return "not_photo_text"
    if any(T.BAD_CATEGORY.search(x) for x in c.get("categories", [])):
        return "bad_category"
    if T.PERSON.search(t):
        return "person_text"
    if c["api"] == "commons" and norm_title(c["title"]) in store.titles:
        return "duplicate_title"
    if c.get("commons_sha1") and c["commons_sha1"] in store.sha1:
        return "duplicate_sha1"
    if c.get("flickr_id") and c["flickr_id"] in store.flickr:
        return "duplicate_flickr_id"
    return None


NAMED = None   # finalize.named, imported lazily (finalize imports numpy only)


def pending(store: Store) -> list[dict]:
    """Candidates not done yet, in download order: per host group (Wikimedia is throttled, the others are not),
    a weighted round-robin over classes, and inside a class the photos whose text names the class first."""
    global NAMED
    if NAMED is None:
        import finalize
        NAMED = finalize.named
    seen, by_group = set(), {"wikimedia": defaultdict(list), "other": defaultdict(list)}
    for f in sorted(C.CANDIDATES.glob("*.jsonl")):
        for c in C.read_jsonl(f):
            if c["cand_id"] in store.done or c["cand_id"] in seen:
                continue
            seen.add(c["cand_id"])
            c["query_class"] = T.cls_name(c["query_class"])
            if c["query_class"] in T.CLASSES:   # 'other' was dropped (not in the model lane's list)
                by_group[group_of(c)][c["query_class"]].append(c)
    kind_rank = {"deepcat": 0, "search": 1, "openverse": 2}
    out = []
    for by_class in by_group.values():
        for v in by_class.values():
            v.sort(key=lambda c: (-(c["prior"] + (0.5 if NAMED(c) else 0.0)), kind_rank.get(c["query_kind"], 3)))
        queues = {k: v for k, v in by_class.items() if v}
        while queues:   # weighted round-robin over classes
            for k in list(queues):
                for _ in range(WEIGHT[k]):
                    if queues[k]:
                        out.append(queues[k].pop(0))
                if not queues[k]:
                    del queues[k]
    return out


# ---------------------------------------------------------------- one photo

def reject(store: Store, c: dict, reason: str, **extra) -> None:
    with store.lock:
        store.done.add(c["cand_id"])
        store.rejected[reason] += 1
    C.append_jsonl(C.REJECTS, {"cand_id": c["cand_id"], "reason": reason, "query_class": c["query_class"],
                               "title": c.get("title", "")[:120], "page_url": c.get("page_url"), **extra,
                               "at": C.now_iso()})


def process(c: dict, store: Store) -> None:
    why = prefilter(c, store)
    if why:
        return reject(store, c, why)
    group = "wikimedia" if "wikimedia.org" in (c.get("download_url") or "") else "other"
    try:
        data, headers = C.http_get(c["download_url"], MEDIA[group], timeout=90, tries=4, log=log)
    except C.HttpError as e:
        return reject(store, c, f"download_{e.code}")
    if len(data) < 5000:
        return reject(store, c, "tiny_file")
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format
            im = ImageOps.exif_transpose(im)
            im = im.convert("RGB")
    except Exception as e:  # noqa: BLE001
        return reject(store, c, "bad_image", error=str(e)[:120])
    if fmt not in ("JPEG", "PNG", "WEBP", "MPO", "TIFF"):
        return reject(store, c, f"format_{fmt}")
    w, h = im.size
    if max(w, h) < 500 or min(w, h) < 300:
        return reject(store, c, "too_small", size=[w, h])
    if max(w, h) / min(w, h) > 3.2:
        return reject(store, c, "panorama_strip", size=[w, h])
    if max(w, h) > 1024:
        im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    st = stats(im)
    if st["chroma_p99"] < 3:
        return reject(store, c, "grayscale")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88, optimize=True)
    out = buf.getvalue()
    sha, sha_src = hashlib.sha256(out).hexdigest(), hashlib.sha256(data).hexdigest()
    ph, dh = phash(im), dhash(im)
    ident = ("wc-" + c["cand_id"][3:]) if c["api"] == "commons" else ("ov-" + c["cand_id"][3:])
    with store.lock:
        if sha in store.sha256 or sha_src in store.sha256:
            dup = "sha256"
        else:
            dup = store.near(ph)
        if dup:
            store.done.add(c["cand_id"])
            store.rejected["duplicate_image"] += 1
        else:
            store.sha256.update((sha, sha_src))
            store.add_hash(ident, ph)
            store.done.add(c["cand_id"])
            if c["api"] == "commons":
                store.titles.add(norm_title(c["title"]))
            if c.get("commons_sha1"):
                store.sha1.add(c["commons_sha1"])
            if c.get("flickr_id"):
                store.flickr.add(c["flickr_id"])
            store.bytes += len(out)
            store.kept += 1
    if dup:
        C.append_jsonl(C.REJECTS, {"cand_id": c["cand_id"], "reason": "duplicate_image", "dup_of": dup,
                                   "query_class": c["query_class"], "title": c.get("title", "")[:120],
                                   "page_url": c.get("page_url"), "at": C.now_iso()})
        return
    (C.IMAGES / f"{ident}.jpg").write_bytes(out)
    C.append_jsonl(C.DOWNLOADS, {"id": ident, "file": f"images/{ident}.jpg", **c,
                                 "stored_width": im.size[0], "stored_height": im.size[1], "bytes": len(out),
                                 "sha256": sha, "sha256_source": sha_src, "phash": f"{ph:016x}", "dhash": f"{dh:016x}",
                                 **st, "downloaded_at": C.now_iso()})


# ---------------------------------------------------------------- main loop

def group_of(c: dict) -> str:
    return "wikimedia" if "wikimedia.org" in (c.get("download_url") or "") else "other"


class Feeder:
    """Per-host queues refreshed from the candidate files, so a throttled host never stalls the others."""

    def __init__(self, store: Store):
        self.store, self.lock = store, threading.Lock()
        self.queues: dict[str, list[dict]] = {"wikimedia": [], "other": []}
        self.inflight: set[str] = set()
        self.stop = False

    def refresh(self) -> int:
        todo = pending(self.store)
        with self.lock:
            q = {"wikimedia": [], "other": []}
            for c in todo:
                if c["cand_id"] not in self.inflight:
                    q[group_of(c)].append(c)
            q = {g: list(reversed(v)) for g, v in q.items()}   # pop() from the end = highest priority first
            self.queues = q
            return sum(len(v) for v in q.values())

    def next(self, group: str) -> dict | None:
        with self.lock:
            if self.stop or not self.queues[group]:
                return None
            c = self.queues[group].pop()
            self.inflight.add(c["cand_id"])
            return c

    def finish(self, c: dict) -> None:
        with self.lock:
            self.inflight.discard(c["cand_id"])


def worker(feeder: Feeder, group: str) -> None:
    while not feeder.stop:
        c = feeder.next(group)
        if c is None:
            time.sleep(20)
            continue
        try:
            process(c, feeder.store)
        except Exception as e:  # noqa: BLE001
            log(f"  worker error on {c['cand_id']}: {type(e).__name__}: {e}")
        finally:
            feeder.finish(c)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--follow", action="store_true", help="keep polling for new candidates")
    ap.add_argument("--cap-gb", type=float, default=6.0)
    ap.add_argument("--min-free-gb", type=float, default=8.0, help="pause below this much free disk (team rule)")
    ap.add_argument("--max-images", type=int, default=0)
    ap.add_argument("--refresh", type=int, default=120, help="seconds between candidate refreshes")
    a = ap.parse_args()
    C.IMAGES.mkdir(parents=True, exist_ok=True)
    store = Store()
    load_state(store)
    feeder = Feeder(store)
    left = feeder.refresh()
    threads = [threading.Thread(target=worker, args=(feeder, g), daemon=True)
               for g, n in THREADS.items() for _ in range(n)]
    for t in threads:
        t.start()
    idle, last_kept = 0, store.kept
    while True:
        time.sleep(a.refresh)
        free = C.disk_free_gb()
        if store.bytes / 1e9 >= a.cap_gb or free < a.min_free_gb or (a.max_images and store.kept >= a.max_images):
            feeder.stop = True
            msg = (f"PAUSED: {store.kept} photos, {store.bytes / 1e9:.2f} GB stored, {free:.1f} GB free on the disk "
                   f"(cap {a.cap_gb} GB, min free {a.min_free_gb} GB)")
            log(msg)
            (C.ROOT / "PAUSED").write_text(msg + "\n")
            time.sleep(15)
            return 0
        left = feeder.refresh()
        log(f"+{store.kept - last_kept} in {a.refresh}s; total {store.kept} photos, {store.bytes / 1e9:.2f} GB, "
            f"{free:.1f} GB free; queued wikimedia {len(feeder.queues['wikimedia'])} other {len(feeder.queues['other'])}; "
            f"rejected {dict(store.rejected)}")
        last_kept = store.kept
        if left == 0 and not feeder.inflight:
            idle += 1
            if not a.follow or idle > 45:
                log("nothing left to download")
                feeder.stop = True
                return 0
        else:
            idle = 0


if __name__ == "__main__":
    sys.exit(main())

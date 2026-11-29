"""Shared helpers for the mountain-hazard photo collection (paths, polite HTTP, licences, JSONL).

Everything heavy lives outside git in ~/summit-assets/vision-data/ (override with VISION_DATA). Only these scripts
and small summaries are committed. Standard library only (Pillow / numpy are used by download.py and label_vlm.py).
"""
from __future__ import annotations

import gzip
import html
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(os.environ.get("VISION_DATA", Path.home() / "summit-assets" / "vision-data")).expanduser()
IMAGES = ROOT / "images"
CANDIDATES = ROOT / "candidates"
LOGS = ROOT / "logs"
DOWNLOADS = ROOT / "downloads.jsonl"      # one row per stored image (raw record, append-only)
REJECTS = ROOT / "rejects.jsonl"          # candidates we skipped, with the reason
VLM = ROOT / "vlm.jsonl"                  # local describer answers per image (label_vlm.py)
MANIFEST = ROOT / "manifest.jsonl"        # the final, labelled, split manifest (finalize.py)
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

# Generic, descriptive, no personal names, emails or project links (team rule).
UA = "MountainHazardPhotoCollector/0.3 (open-licence training-set builder; low request rate) python-urllib/3"


class Limiter:
    """At most one request per `interval` seconds per key; a 429 pauses the whole key."""

    def __init__(self, interval: float):
        self.interval = interval
        self.lock = threading.Lock()
        self.next_at = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.time()
            at = max(now, self.next_at)
            self.next_at = at + self.interval
        if at > now:
            time.sleep(at - now)

    def pause(self, seconds: float) -> None:
        with self.lock:
            self.next_at = max(self.next_at, time.time() + seconds)


class HttpError(Exception):
    def __init__(self, code: int, msg: str = ""):
        super().__init__(f"HTTP {code} {msg}")
        self.code = code


def http_get(url: str, limiter: Limiter | None = None, *, api: bool = False, timeout: int = 60,
             tries: int = 8, log=print) -> tuple[bytes, dict]:
    """GET with the generic UA, gzip for API calls, Retry-After on 429/503 and exponential back-off."""
    delay = 5.0
    for attempt in range(tries):
        if limiter:
            limiter.wait()
        req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept-Encoding": "gzip"} if api else {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                headers = {k.lower(): v for k, v in r.headers.items()}
                enc = headers.get("content-encoding", "")
                if enc == "gzip":
                    data = gzip.decompress(data)
                elif enc == "deflate":
                    data = zlib.decompress(data)
                return data, headers
        except urllib.error.HTTPError as e:
            code = e.code
            retry_after = e.headers.get("Retry-After") if e.headers else None
            if code in (429, 503, 502, 504, 500):
                wait = float(retry_after) if retry_after and retry_after.isdigit() else delay
                wait = min(max(wait, 5.0), 900.0)
                if limiter:
                    limiter.pause(wait)
                rl = {k: v for k, v in (e.headers or {}).items() if "ratelimit" in k.lower()}
                log(f"  {code} on {url[:100]} -> waiting {wait:.0f}s (attempt {attempt + 1}/{tries}) {rl}")
                time.sleep(wait if not limiter else 0)
                delay = min(delay * 2, 600)
                continue
            raise HttpError(code, url[:200]) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            log(f"  network error {type(e).__name__} ({str(e)[:60]}) on {url[:90]} -> retry in {delay:.0f}s")
            time.sleep(delay)
            delay = min(delay * 2, 300)
    raise HttpError(0, f"gave up after {tries} tries: {url[:200]}")


def get_json(url: str, limiter: Limiter | None = None, **kw) -> tuple[dict, dict]:
    data, headers = http_get(url, limiter, api=True, **kw)
    return json.loads(data), headers


def qs(base: str, params: dict) -> str:
    return base + "?" + urllib.parse.urlencode(params)


# ---------------------------------------------------------------- licences

ALLOWED = ("cc0", "pdm", "by", "by-sa")
LICENCE_URLS = {
    "pdm": "https://creativecommons.org/publicdomain/mark/1.0/",
    "cc0": "https://creativecommons.org/publicdomain/zero/1.0/",
}


def commons_licence(meta: dict) -> tuple[str | None, str, str, str]:
    """(code, short name, version, url) from Commons extmetadata, code None when not allowed.

    Allowed: public domain (any PD template), CC0, CC BY and CC BY-SA in any version or port. Rejected: NC, ND,
    GFDL-only, Free Art, the generic 'Attribution' template, unclear or missing licences."""
    short = strip_html(meta.get("LicenseShortName", "")).strip()
    lic = strip_html(meta.get("License", "")).strip().lower()
    url = strip_html(meta.get("LicenseUrl", "")).strip()
    low = short.lower()
    if re.search(r"\bnc\b|non-?commercial|\bnd\b|noderiv", low + " " + lic):
        return None, short, "", url
    m = re.match(r"cc-by(-sa)?-(\d(?:\.\d)?)", lic) or re.match(r"cc[ -]by(-sa)?[ -](\d(?:\.\d)?)", low)
    if m:
        code = "by-sa" if m.group(1) else "by"
        if url.startswith("//"):
            url = "https:" + url
        return code, short or f"CC {code.upper()} {m.group(2)}", m.group(2), url or \
            f"https://creativecommons.org/licenses/{code}/{m.group(2)}/"
    if lic in ("cc0", "cc-zero") or low in ("cc0", "cc-zero") or low.startswith("cc0"):
        return "cc0", "CC0 1.0", "1.0", LICENCE_URLS["cc0"]
    if lic.startswith("pd") or low.startswith("public domain") or low.startswith("pd") or "public domain" in low:
        return "pdm", short or "Public domain", "", LICENCE_URLS["pdm"]
    return None, short, "", url


def openverse_licence(r: dict) -> tuple[str | None, str, str, str]:
    code = (r.get("license") or "").lower()
    ver = r.get("license_version") or ""
    url = r.get("license_url") or ""
    if code not in ALLOWED:
        return None, code, ver, url
    short = {"cc0": "CC0", "pdm": "Public Domain Mark", "by": "CC BY", "by-sa": "CC BY-SA"}[code]
    if code in LICENCE_URLS and not url:
        url = LICENCE_URLS[code]
    return code, f"{short} {ver}".strip(), ver, url


# ---------------------------------------------------------------- text and files

TAG = re.compile(r"<[^>]+>")


def strip_html(s) -> str:
    if isinstance(s, dict):
        s = s.get("value", "")
    s = TAG.sub(" ", str(s or ""))
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass   # a half-written last line after a crash
    return out


_append_lock = threading.Lock()


def append_jsonl(path: Path, rows) -> None:
    rows = [rows] if isinstance(rows, dict) else list(rows)
    if not rows:
        return
    with _append_lock, path.open("a") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        f.flush()


def write_jsonl_atomic(path: Path, rows) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(path)


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def disk_free_gb(path: Path = ROOT) -> float:
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize / 1e9


def dir_size_gb(path: Path) -> float:
    total = 0
    for e in os.scandir(path):
        if e.is_file():
            total += e.stat().st_size
    return total / 1e9

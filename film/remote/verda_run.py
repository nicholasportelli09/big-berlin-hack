#!/usr/bin/env python3
"""SUMMIT film: render shot packages on Verda (formerly DataCrunch) cloud GPUs. Python 3.9 stdlib only.

    python3 film/remote/verda_run.py keys                     # dedicated SSH key, registered once
    python3 film/remote/verda_run.py check [--probe]          # auth, balance, ledger, GPU prices + availability,
                                                              # instances, packages
    python3 film/remote/verda_run.py estimate --shots 10 14 --gpu 8RTX6000ADA.80V
    python3 film/remote/verda_run.py run --shots 10 14 --gpu 8RTX6000ADA.80V --count 1 --budget-usd 30
    python3 film/remote/verda_run.py cleanup                  # delete every summit-film-* instance + volume
    python3 film/remote/verda_run.py status                   # live summit-film instances + spend ledger

Money: every run is booked in the spend ledger ~/summit-assets/film/remote/spend.json (elapsed time x hourly
USD price per instance, from the deploy request to the confirmed delete, so boot/setup/upload count). The film
has a hard cap (cap_usd in the ledger, default 50): `run` refuses when already-spent + estimate would pass the
cap or --budget-usd, and stops + deletes at 90 % of what is left.
Safety: instances are always deleted (try/finally, atexit, SIGINT/SIGTERM/SIGHUP, spend + --max-hours watchdog
thread, a detached local reaper that deletes them if this runner dies, an on-instance `shutdown -h` guard).
Deletion takes every attached volume permanently and is confirmed by polling the API. Credentials stay on this
Mac (parsed from the credentials file, never printed, never sent to the instance); output is redacted.
See film/remote/README.md.
"""
import argparse
import atexit
import fcntl
import json
import math
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pngcheck import check_image  # noqa: E402

# ---------------------------------------------------------------- configuration
API_BASE = os.environ.get("VERDA_API_BASE", "https://api.verda.com/v1").rstrip("/")
ASSETS = os.path.expanduser(os.environ.get("SUMMIT_ASSETS", "~/summit-assets/film"))
PKG_ROOT = os.path.join(ASSETS, "remote")
RUNS = os.path.join(PKG_ROOT, "_runs")
LEDGER = os.path.join(PKG_ROOT, "spend.json")
CLOUD = os.path.join(ASSETS, "renders", "cloud")
CREDS_DEFAULT = os.environ.get("VERDA_CREDENTIALS", "~/.config/verda/credentials.env")
SSH_KEY = os.path.expanduser(os.environ.get("VERDA_SSH_KEY", "~/.ssh/summit_film_verda"))
SSH_KEY_NAME = "summit-film-verda"
CAP_USD_DEFAULT = 50.0
CURRENCY = "usd"
PREFIX = "summit-film-"
TAG_KEY = "summit-film"
REMOTE_BASE = os.environ.get("VERDA_TEST_REMOTE_BASE", "/root/summit")
SSH_USER = os.environ.get("VERDA_TEST_SSH_USER", "root")
SSH_PORT = int(os.environ.get("VERDA_TEST_SSH_PORT", "22"))
SSH_HOST_OVERRIDE = os.environ.get("VERDA_TEST_SSH_HOST")  # tests only
REMOTE_BLENDER = os.environ.get("VERDA_TEST_BLENDER", "/opt/blender/blender")
TEST_GPUS = os.environ.get("VERDA_TEST_GPUS")  # tests only: "0,1" instead of nvidia-smi
SKIP_SETUP = os.environ.get("VERDA_TEST_SKIP_SETUP") == "1"
UA = "summit-film-runner/1.0"
TOOLS = ["render_shot.py", "instance_driver.py", "pngcheck.py", "instance_setup.sh"]
UPLOAD_EXCLUDES = ["frames/", "*.blend1", "*.blend2", ".DS_Store", "__pycache__/", "_runs/"]
LOCATIONS_ORDER = ["FIN-01", "FIN-02", "FIN-03"]
GOOD_IMAGES = ["24.04.cuda13.4", "24.04.cuda13.2", "24.04.cuda13.0", "24.04.cuda12.9",
               "ubuntu-24.04-cuda-13.0-open", "ubuntu-24.04-cuda-12.8-open", "ubuntu-24.04-cuda-12.6",
               "ubuntu-22.04-cuda-12.4"]
GONE_STATES = {"discontinued", "notfound", "deleted"}
BAD_STATES = {"error", "no_capacity", "installation_failed", "discontinued", "notfound"}
RTX_FAMILIES = ["RTXPRO6000", "RTX6000ADA", "L40S", "A6000"]

# Blender Open Data, Cycles OptiX median score per GPU (Blender 4.5, opendata.blender.org, read 2026-11-28;
# higher = faster). B200/B300/GB300 have no published score and no RT cores: assumed like H200.
GPU_SCORES = {"RTXPRO6000": 15519, "RTX6000ADA": 10655, "L40S": 7848, "H200": 6174, "H100": 5930,
              "A6000": 5145, "A100": 3679, "V100": 2124, "B200": 6174, "B300": 6174, "GB300": 6174}
REF_GPU = "RTX6000ADA"
DEFAULT_SPF = 120.0  # seconds per final 1080p frame on one RTX 6000 Ada when nothing better is known
# boot/setup measured 2026-11-28 on 1x RTX 6000 Ada: deploy->ssh 44-47 s, setup 27 s (kept conservative here);
# up/down: the venue network measured ~12 Mbit/s each way to FIN-01.
EST = {"boot_min": 3.0, "setup_min": 2.0, "chunk_overhead_s": 30.0, "teardown_min": 1.0, "jpg_mb": 0.6, "png_mb": 2.5,
       "up_mbit": 12.0, "down_mbit": 12.0, "billing_block_min": 10.0}


# ---------------------------------------------------------------- output + redaction
SECRETS = set()
_LOGFILE = [None]
_print_lock = threading.Lock()


def redact(text):
    text = str(text)
    for s in sorted(SECRETS, key=len, reverse=True):
        if s:
            text = text.replace(s, "***")
    text = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+", r"\1***", text)
    return re.sub(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9._-]+", "***", text)


def log(msg="", stamp=True):
    line = redact(("%s  %s" % (time.strftime("%H:%M:%S"), msg)) if stamp and msg else msg)
    with _print_lock:
        print(line, flush=True)
        if _LOGFILE[0]:
            try:
                with open(_LOGFILE[0], "a") as f:
                    f.write(line + "\n")
            except OSError:
                pass


def _excepthook(kind, value, tb):
    import traceback
    sys.stderr.write(redact("".join(traceback.format_exception(kind, value, tb))))


sys.excepthook = _excepthook


class Refused(Exception):
    """A deliberate refusal (bad arguments, budget too small, validation): nothing was created."""


class Abort(BaseException):
    """Stop now and tear down (signal, watchdog). BaseException so `except Exception` can't swallow it."""


def usd(x):
    return "$%.2f" % x


# ---------------------------------------------------------------- credentials
ID_NAMES = ["VERDA_CLIENT_ID", "CLIENT_ID", "DATACRUNCH_CLIENT_ID", "VERDA_API_CLIENT_ID",
            "DATACRUNCH_API_CLIENT_ID"]
SECRET_NAMES = ["VERDA_CLIENT_SECRET", "CLIENT_SECRET", "DATACRUNCH_CLIENT_SECRET", "VERDA_API_CLIENT_SECRET",
                "DATACRUNCH_API_CLIENT_SECRET"]


def parse_creds_text(raw):
    """KEY=VALUE (env style, `export`, quotes, comments) or JSON (flat or one level nested) -> {KEY: value}."""
    pairs = {}
    try:
        obj = json.loads(raw)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, dict):
                for k2, v2 in v.items():
                    if isinstance(v2, (str, int, float)):
                        pairs.setdefault(str(k2).upper(), str(v2))
            elif isinstance(v, (str, int, float)):
                pairs[str(k).upper()] = str(v)
        return pairs
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[7:].strip()
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_.-]*)\s*[=:]\s*(.*)$", s)
        if not m:
            continue
        val = m.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].strip()
        pairs[m.group(1).upper()] = val
    return pairs


def load_creds(path):
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        raise Refused("credentials file not found: %s" % path)
    mode = os.stat(path).st_mode & 0o777
    if mode & 0o077:
        log("WARNING: %s is readable by other users (mode %o); chmod 600 it" % (path, mode))
    with open(path, encoding="utf-8", errors="replace") as f:
        pairs = parse_creds_text(f.read())
    for v in pairs.values():
        if len(v) >= 6:
            SECRETS.add(v)
    cid = next((pairs[k] for k in ID_NAMES if pairs.get(k)), None)
    sec = next((pairs[k] for k in SECRET_NAMES if pairs.get(k)), None)
    if not cid or not sec:
        raise Refused("no client id / secret in %s (key names present: %s; expected e.g. VERDA_CLIENT_ID and "
                      "VERDA_CLIENT_SECRET)" % (path, ", ".join(sorted(pairs)) or "none"))
    return cid, sec


# ---------------------------------------------------------------- API client
class ApiError(Exception):
    def __init__(self, method, path, status, code, message):
        self.status, self.code = status, code
        super().__init__(redact("%s %s -> HTTP %s %s %s" % (method, path, status, code or "", message or "")))


class Api:
    def __init__(self, creds=None, base=API_BASE, timeout=40):
        self.creds, self.base, self.timeout = creds, base, timeout
        self._tok, self._exp, self._lock = None, 0.0, threading.Lock()

    def token(self, force=False):
        with self._lock:
            if self._tok and not force and time.time() < self._exp - 120:
                return self._tok
            if not self.creds:
                raise Refused("this command needs Verda API credentials (--creds)")
            cid, sec = self.creds
            _, body = self.request("POST", "/oauth2/token", {"grant_type": "client_credentials", "client_id": cid,
                                                             "client_secret": sec}, auth=False)
            self._tok = body["access_token"]
            SECRETS.add(self._tok)
            if body.get("refresh_token"):
                SECRETS.add(body["refresh_token"])
            self._exp = time.time() + float(body.get("expires_in") or 3600)
            return self._tok

    def request(self, method, path, body=None, query=None, auth=True, retry=True):
        url = self.base + path
        if query:
            url += "?" + urllib.parse.urlencode(query, doseq=True)
        data = json.dumps(body).encode() if body is not None else None
        tries, refreshed = (6 if retry else 1), False
        attempt = 0
        while True:
            headers = {"Accept": "application/json", "User-Agent": UA}
            if data is not None:
                headers["Content-Type"] = "application/json"
            if auth:
                headers["Authorization"] = "Bearer " + self.token()
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return r.status, _json_or_text(r.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                parsed = _json_or_text(e.read().decode("utf-8", "replace"))
                code = parsed.get("code") if isinstance(parsed, dict) else None
                msg = parsed.get("message") if isinstance(parsed, dict) else str(parsed)[:300]
                if e.code == 401 and auth and not refreshed:
                    refreshed = True
                    self.token(force=True)
                    continue
                attempt += 1
                if retry and (e.code == 429 or (e.code >= 500 and e.code != 503)) and attempt < tries:
                    wait = _retry_after(e, attempt)
                    log("API %s %s: HTTP %s, retrying in %.0fs" % (method, path, e.code, wait))
                    time.sleep(wait)
                    continue
                raise ApiError(method, path, e.code, code, msg)
            except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
                attempt += 1
                if retry and attempt < tries:
                    wait = min(30, 2 ** attempt)
                    log("API %s %s: %s, retrying in %ds" % (method, path, getattr(e, "reason", e), wait))
                    time.sleep(wait)
                    continue
                raise ApiError(method, path, "network", None, str(getattr(e, "reason", e)))

    def get(self, path, **query):
        return self.request("GET", path, query=query or None)[1]


def _json_or_text(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def _retry_after(err, attempt):
    try:
        return min(60.0, float(err.headers.get("Retry-After")))
    except (TypeError, ValueError):
        return float(min(30, 2 ** attempt))


def gpu_family(itype):
    m = re.match(r"^\d+([A-Z0-9]+)", itype.upper())
    return m.group(1) if m else itype.upper()


def instance_types(api):
    """GPU instance types with USD prices (per location). /instance-types needs no auth."""
    _, body = api.request("GET", "/instance-types", query={"currency": CURRENCY}, auth=bool(api.creds))
    out = {}
    for t in body or []:
        n = (t.get("gpu") or {}).get("number_of_gpus") or 0
        if not n:
            continue
        prices = {p["location_code"]: float(p["price_per_hour"]) for p in t.get("location_prices") or []
                  if p.get("price_per_hour")}
        spot = {p["location_code"]: float(p["spot_price"]) for p in t.get("location_prices") or []
                if p.get("spot_price")}
        out[t["instance_type"]] = {
            "type": t["instance_type"], "gpus": int(n), "name": t.get("name") or t.get("model") or "",
            "vram": ((t.get("gpu_memory") or {}).get("size_in_gigabytes") or 0) // int(n) or None,  # per GPU
            "cpus": (t.get("cpu") or {}).get("number_of_cores"), "ram": (t.get("memory") or {}).get(
                "size_in_gigabytes"), "price": float(t.get("price_per_hour") or 0), "prices": prices,
            "spot_prices": spot, "currency": t.get("currency"), "family": gpu_family(t["instance_type"]),
        }
    return out


def price_at(t, loc):
    return t["prices"].get(loc, t["price"])


def availability(api, spot=False):
    """{location: set(instance types available now)} (needs auth); spot capacity is separate."""
    rows = api.get("/instance-availability", is_spot="true" if spot else "false") or []
    return {row["location_code"]: set(row.get("availabilities") or []) for row in rows}


def list_instances(api):
    return api.get("/instances") or []


def is_ours(inst, run_id=None):
    host = inst.get("hostname") or ""
    tags = {t.get("key"): t.get("value") for t in inst.get("tags") or []}
    if run_id:
        return host.startswith(PREFIX + run_id + "-") or tags.get(TAG_KEY) == run_id
    return host.startswith(PREFIX) or TAG_KEY in tags or (inst.get("description") or "").startswith("summit-film")


# ---------------------------------------------------------------- spend ledger
def _ledger_read():
    try:
        with open(LEDGER) as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("cap_usd", CAP_USD_DEFAULT)
    d.setdefault("currency", "USD")
    d.setdefault("runs", {})
    return d


def ledger_update(fn):
    """Locked read-modify-write of the ledger (the runner, the reaper and cleanup may write)."""
    os.makedirs(PKG_ROOT, exist_ok=True)
    with open(LEDGER + ".lock", "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = _ledger_read()
        fn(d)
        tmp = LEDGER + ".tmp"
        with open(tmp, "w") as f:
            json.dump(d, f, indent=1, sort_keys=True)
        os.replace(tmp, LEDGER)
        return d


def run_spend(run, now=None, committed=False, block_s=600):
    """USD of one ledger run: elapsed x price per instance (an unfinished run's open instances count until now)."""
    now = now or time.time()
    total = 0.0
    for it in (run.get("instances") or {}).values():
        end = it.get("end") or (now if not run.get("finished") else it.get("seen") or now)
        secs = max(0.0, end - it["start"])
        if committed and block_s > 0 and secs > 0:
            secs = math.ceil(secs / block_s) * block_s
        total += it["price"] * secs / 3600
    return total


def ledger_summary(now=None):
    """Spend against the cap counts every started 10-minute block in full: Verda takes prepaid blocks from the
    balance up front and refunds unused time later (seen 2026-11-28: three smoke runs, $0.17 by elapsed time,
    EUR 0.39 gone from the balance), so the hard cap must not rely on refunds."""
    d = _ledger_read()
    spent = sum(run_spend(r, now, committed=True) for r in d["runs"].values())
    open_runs = [k for k, r in d["runs"].items() if not r.get("finished")]
    return d, spent, open_runs


# ---------------------------------------------------------------- packages
def norm_shot(s):
    s = s.strip().rstrip("/")
    if re.fullmatch(r"\d{1,2}", s):
        return "shot-%02d" % int(s)
    if re.fullmatch(r"shot-?\d{1,2}", s):
        return "shot-%02d" % int(re.sub(r"\D", "", s))
    return s


def dir_bytes(path):
    total = 0
    for root, dirs, files in os.walk(path):
        if root == path:
            dirs[:] = [d for d in dirs if d not in ("frames", "_runs", "__pycache__") and not d.startswith(".")]
        else:
            dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        for fn in files:
            if fn == ".DS_Store" or fn.endswith((".blend1", ".blend2")):
                continue
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


def read_meta(pkg_dir):
    try:
        with open(os.path.join(pkg_dir, "shot.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def meta_frames(meta):
    if not meta:
        return None
    for k in ("frames", "frame_count", "n_frames"):
        v = meta.get(k)
        if isinstance(v, int):
            return (1, v)
        if isinstance(v, list) and len(v) == 2:
            return (int(v[0]), int(v[1]))
    if isinstance(meta.get("frame_range"), list):
        a, b = meta["frame_range"]
        return (int(a), int(b))
    return None


def meta_spf(meta):
    """(seconds per frame on REF_GPU, source) from shot.json, or (None, None)."""
    if not meta:
        return None, None
    for k in ("est_s_per_frame", "est_spf", "s_per_frame", "spf"):
        if isinstance(meta.get(k), (int, float)) and meta[k] > 0:
            fam = gpu_family("1" + str(meta.get("est_gpu") or REF_GPU).replace(" ", "").upper())
            score = GPU_SCORES.get(fam)
            spf = float(meta[k]) * (score / GPU_SCORES[REF_GPU] if score else 1.0)
            return spf, "shot.json %s s on %s" % (meta[k], meta.get("est_gpu") or REF_GPU)
    return None, None


def find_blend(pkg_dir, name):
    cand = os.path.join(pkg_dir, name + ".blend")
    if os.path.isfile(cand):
        return cand
    blends = [f for f in os.listdir(pkg_dir) if f.endswith(".blend")]
    return os.path.join(pkg_dir, blends[0]) if len(blends) == 1 else None


def package(name):
    """Describe one package; problems are listed, not raised."""
    d = os.path.join(PKG_ROOT, name)
    p = {"name": name, "dir": d, "problems": [], "warnings": []}
    if not os.path.isdir(d):
        p["problems"].append("no package folder %s" % d)
        return p
    p["blend"] = find_blend(d, name)
    if not p["blend"]:
        p["problems"].append("no %s.blend (or exactly one .blend) in %s" % (name, d))
    meta = read_meta(d)
    p["meta"] = meta
    if meta is None:
        p["problems"].append("no readable shot.json")
    rng = meta_frames(meta)
    if not rng:
        p["problems"].append("shot.json has no frame count ('frames')")
    else:
        p["first"], p["last"] = rng
        if rng[0] != 1:
            p["warnings"].append("frames start at %d (contract: 1)" % rng[0])
    p["bytes"] = dir_bytes(d)
    p["spf_ref"], p["spf_src"] = meta_spf(meta)
    vram = (meta or {}).get("est_vram_gb") or (meta or {}).get("vram_gb")
    p["vram"] = vram if isinstance(vram, (int, float)) else None
    if os.path.isdir(os.path.join(d, "seq")):
        p["seq_files"] = sum(len(f) for _, _, f in os.walk(os.path.join(d, "seq")))
    return p


def all_package_names():
    if not os.path.isdir(PKG_ROOT):
        return []
    return sorted(n for n in os.listdir(PKG_ROOT)
                  if os.path.isdir(os.path.join(PKG_ROOT, n)) and not n.startswith(("_", ".")))


def local_done(name, first, last, size=None, deep=False, ext="jpg"):
    """Frames of a shot already valid in renders/cloud/<shot>/####.<ext>."""
    w, h = size or (None, None)
    d = os.path.join(CLOUD, name)
    return {f for f in range(first, last + 1)
            if check_image(os.path.join(d, "%04d.%s" % (f, ext)), w, h, deep=deep)[0]}


def ranges(frames):
    out, start, prev = [], None, None
    for f in sorted(frames):
        if start is None:
            start = prev = f
        elif f == prev + 1:
            prev = f
        else:
            out.append((start, prev))
            start = prev = f
    if start is not None:
        out.append((start, prev))
    return out


def fmt_ranges(frames):
    return ",".join("%d" % a if a == b else "%d-%d" % (a, b) for a, b in ranges(frames)) or "-"


def fmt_dur(s):
    s = int(round(s))
    return "%dh%02dm" % (s // 3600, s % 3600 // 60) if s >= 3600 else "%dm%02ds" % (s // 60, s % 60)


# ---------------------------------------------------------------- planning + estimate
def plan_units(pkgs, n_inst, chunk, spf_for, resume=True, size=None, fmt_for=lambda name: "jpg"):
    """Split the missing frames of each package into units and spread them over instances (LPT)."""
    units = []
    for p in pkgs:
        fmt = fmt_for(p["name"])
        done = local_done(p["name"], p["first"], p["last"], size, ext=fmt) if resume else set()
        todo = [f for f in range(p["first"], p["last"] + 1) if f not in done]
        for a, b in ranges(todo):
            units.append({"shot": p["name"], "first": a, "last": b, "spf": spf_for(p), "fmt": fmt})
    for _ in range(12):  # split big units so no instance waits on one long shot
        bins, loads = _lpt(units, n_inst)
        total = sum(_w(u) for u in units)
        if n_inst == 1 or not units or max(loads) <= 1.2 * total / n_inst:
            break
        big = max(units, key=_w)
        if big["last"] - big["first"] + 1 < 2 * chunk:
            break
        mid = (big["first"] + big["last"]) // 2
        units.remove(big)
        units += [dict(big, last=mid), dict(big, first=mid + 1)]
    return _lpt(units, n_inst)[0]


def _w(u):
    return (u["last"] - u["first"] + 1) * u["spf"]


def _lpt(units, k):
    bins, loads = [[] for _ in range(k)], [0.0] * k
    for u in sorted(units, key=_w, reverse=True):
        i = loads.index(min(loads))
        bins[i].append(u)
        loads[i] += _w(u)
    for b in bins:
        b.sort(key=lambda u: (u["shot"], u["first"]))
    return bins, loads


def scale_units(assign, t):
    """Units carry s/frame on REF_GPU; convert to this GPU family."""
    score = GPU_SCORES.get(t["family"])
    if not score:
        log("WARNING: no benchmark score for %s; assuming RTX 6000 Ada speed" % t["family"])
        score = GPU_SCORES[REF_GPU]
    f = GPU_SCORES[REF_GPU] / score
    return [[dict(u, spf=u["spf"] * f) for u in units] for units in assign]


def estimate(assign, t, price, pkgs_by_name, est, chunk):
    """Wall time and cost (USD) per instance and in total, billed in prepaid blocks."""
    g = t["gpus"]
    up_bps, down_bps = est["up_mbit"] * 1e6 / 8, est["down_mbit"] * 1e6 / 8
    upload_total = 0.0
    insts = []
    for units in assign:
        if not units:
            continue
        shots = sorted({u["shot"] for u in units})
        upload_total += sum(pkgs_by_name[s]["bytes"] for s in shots)
        frames = sum(u["last"] - u["first"] + 1 for u in units)
        dl_mb = sum((u["last"] - u["first"] + 1) * est["%s_mb" % u.get("fmt", "jpg")] for u in units)
        gpu_s = sum(_w(u) for u in units)
        n_chunks = sum(math.ceil((u["last"] - u["first"] + 1) / chunk) for u in units)
        mean_spf = gpu_s / frames if frames else 0
        render = (gpu_s + n_chunks * est["chunk_overhead_s"]) / g + 0.5 * min(chunk, frames) * mean_spf
        insts.append({"shots": shots, "frames": frames, "render_s": render, "gpu_s": gpu_s, "dl_mb": dl_mb})
    upload_s = upload_total / up_bps  # one local uplink shared by every instance
    wall = cost = 0.0
    block = est["billing_block_min"] * 60
    rate = up_bps / max(1, len(insts))
    for i in insts:
        sizes = sorted(pkgs_by_name[s]["bytes"] for s in i["shots"])
        first_up = sizes[0] / rate if sizes else 0.0  # rendering starts after the smallest package ...
        rest_up = sum(sizes[1:]) / rate  # ... while the others upload
        render_part = max(i["render_s"], rest_up + i["render_s"] / max(1, len(sizes)))
        dl_total = i["dl_mb"] * 1e6 / down_bps
        per_frame_mb = i["dl_mb"] / max(1, i["frames"])
        dl_tail = min(dl_total, g * chunk * per_frame_mb * 1e6 / down_bps) + 30
        i["download_s"] = dl_tail + max(0.0, dl_total - render_part)
        i["first_upload_s"], i["upload_wait_s"] = first_up, render_part - i["render_s"]
        i["wall_s"] = (est["boot_min"] + est["setup_min"] + est["teardown_min"]) * 60 + first_up + \
            render_part + i["download_s"]
        i["cost"] = price * (math.ceil(i["wall_s"] / block) * block if block > 0 else i["wall_s"]) / 3600
        wall, cost = max(wall, i["wall_s"]), cost + i["cost"]
    return {"price": price, "gpus": g, "upload_bytes": upload_total, "upload_s": upload_s, "instances": insts,
            "wall_s": wall, "cost": cost, "frames": sum(i["frames"] for i in insts)}


def print_estimate(e, t, loc, est, spf_note, spot=False):
    log("plan: %d x %s (%d x %s, %s GB VRAM per GPU) in %s at %s/h per instance%s" % (
        len(e["instances"]), t["type"], t["gpus"], t["name"], t["vram"], loc, usd(e["price"]),
        " (SPOT)" if spot else ""))
    log("s/frame: %s" % spf_note)
    for n, i in enumerate(e["instances"], 1):
        log("  instance %d: %d frames (%s), render %s on %d GPUs" % (
            n, i["frames"], " ".join(i["shots"]), fmt_dur(i["render_s"]), t["gpus"]))
    if e["instances"]:
        log("  + boot %s + setup %s + first package upload %s (all %.2f GB at %.0f Mbit/s: %s, overlapped with "
            "rendering; GPUs wait %s more) + download tail ~%s + teardown %s" % (
                fmt_dur(est["boot_min"] * 60), fmt_dur(est["setup_min"] * 60),
                fmt_dur(max(i["first_upload_s"] for i in e["instances"])), e["upload_bytes"] / 1e9, est["up_mbit"],
                fmt_dur(e["upload_s"]), fmt_dur(max(i["upload_wait_s"] for i in e["instances"])),
                fmt_dur(max(i["download_s"] for i in e["instances"])), fmt_dur(est["teardown_min"] * 60)))
    log("estimate: %d frames, wall %s, cost %s (billed in %g-minute blocks)" % (
        e["frames"], fmt_dur(e["wall_s"]), usd(e["cost"]), est["billing_block_min"]))


# ---------------------------------------------------------------- SSH
class Remote:
    def __init__(self, ip, known_hosts, port=SSH_PORT, user=SSH_USER, key=SSH_KEY):
        self.ip = SSH_HOST_OVERRIDE or ip
        self.port, self.user, self.key, self.kh = port, user, key, known_hosts
        for p in (key, known_hosts):
            if " " in p:
                raise Refused("paths with spaces are not supported for ssh: %s" % p)
        os.makedirs(os.path.dirname(known_hosts), exist_ok=True)

    def opts(self):
        return ["-F", "/dev/null", "-i", self.key, "-p", str(self.port), "-o", "IdentitiesOnly=yes",
                "-o", "IdentityAgent=none", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new",
                "-o", "UserKnownHostsFile=" + self.kh, "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=15",
                "-o", "ServerAliveCountMax=4", "-o", "ForwardAgent=no", "-o", "ForwardX11=no",
                "-o", "LogLevel=ERROR"]

    @property
    def target(self):
        return "%s@%s" % (self.user, self.ip)

    def run(self, cmd, timeout=120, input_text=None, check=True):
        p = subprocess.run(["ssh"] + self.opts() + [self.target, cmd], input=input_text, capture_output=True,
                           text=True, timeout=timeout)
        if check and p.returncode != 0:
            raise RuntimeError("ssh `%s`: exit %d: %s" % (cmd[:80], p.returncode, (p.stderr or p.stdout)[-800:]))
        return p

    def reachable(self):
        try:
            with socket.create_connection((self.ip, self.port), timeout=5):
                pass
            return self.run("true", timeout=40, check=False).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _rsync(self, args, timeout):
        e = "ssh " + " ".join(shlex.quote(o) for o in self.opts())
        return subprocess.run(["rsync", "-a", "--timeout=120", "-e", e] + args, capture_output=True, text=True,
                              timeout=timeout)

    def push_tar(self, local_dir, remote_dir, timeout, excludes=()):
        ex = []
        for pat in excludes:
            ex += ["--exclude", pat.rstrip("/")]
        tar = subprocess.Popen(["tar", "-cf", "-", "--no-xattrs", "--no-mac-metadata"] + ex + ["-C", local_dir, "."],
                               stdout=subprocess.PIPE, env=dict(os.environ, COPYFILE_DISABLE="1"))
        try:
            p = subprocess.run(["ssh"] + self.opts() + [self.target, "mkdir -p %s && tar -xf - -C %s" % (
                shlex.quote(remote_dir), shlex.quote(remote_dir))], stdin=tar.stdout, capture_output=True,
                timeout=timeout)
        finally:
            tar.stdout.close()
            tar.wait()
        if p.returncode != 0 or tar.returncode != 0:
            raise RuntimeError("tar upload to %s failed: %s" % (remote_dir, p.stderr.decode()[-500:]))

    def push_dir(self, local_dir, remote_dir, timeout, rsync_ok=True):
        if rsync_ok:
            self.run("mkdir -p %s" % shlex.quote(remote_dir))
            ex = []
            for pat in UPLOAD_EXCLUDES:
                ex += ["--exclude", pat]
            p = self._rsync(["--partial"] + ex + [local_dir.rstrip("/") + "/", "%s:%s/" % (self.target, remote_dir)],
                            timeout)
            if p.returncode == 0:
                return "rsync"
            log("rsync upload failed (%s), falling back to tar" % p.stderr.strip()[-200:])
        self.push_tar(local_dir, remote_dir, timeout, UPLOAD_EXCLUDES)
        return "tar"

    def pull_dir(self, remote_dir, local_dir, timeout, rsync_ok=True, ext=None):
        """Download remote_dir into local_dir; with ext only the top-level *.ext files (frames)."""
        os.makedirs(local_dir, exist_ok=True)
        filt = ["--include", "*.%s" % ext, "--exclude", "*"] if ext else ["--exclude", ".tmp/"]
        if rsync_ok:
            p = self._rsync(filt + ["%s:%s/" % (self.target, remote_dir), local_dir.rstrip("/") + "/"], timeout)
            if p.returncode == 0:
                return "rsync"
            log("rsync download failed (%s), falling back to tar" % p.stderr.strip()[-200:])
        if ext:
            cmd = "cd %s 2>/dev/null && find . -maxdepth 1 -name '*.%s' -print0 | tar --null -T - -cf - || true" % (
                shlex.quote(remote_dir), ext)
        else:
            cmd = "cd %s 2>/dev/null && tar -cf - --exclude ./.tmp --exclude .tmp . || true" % shlex.quote(remote_dir)
        ssh = subprocess.Popen(["ssh"] + self.opts() + [self.target, cmd], stdout=subprocess.PIPE)
        try:
            t = subprocess.run(["tar", "-xf", "-", "-C", local_dir], stdin=ssh.stdout, capture_output=True,
                               timeout=timeout)
        finally:
            ssh.stdout.close()
            ssh.wait()
        return "tar" if t.returncode == 0 else "failed"


# ---------------------------------------------------------------- deletion
def instance_volumes(inst):
    vols = list(inst.get("volume_ids") or [])
    if inst.get("os_volume_id") and inst["os_volume_id"] not in vols:
        vols.append(inst["os_volume_id"])
    return vols


def request_delete(api, inst):
    body = {"action": "delete", "id": inst["id"], "delete_permanently": True}
    vols = instance_volumes(inst)
    if vols:
        body["volume_ids"] = vols
    status, res = api.request("PUT", "/instances", body)
    if isinstance(res, list):
        errors = [r for r in res if r.get("status") == "error"]
        if errors:
            raise ApiError("PUT", "/instances", status, "action-error", "; ".join(str(r.get("error")) for r in errors))
    return status


def get_instance(api, iid):
    try:
        return api.get("/instances/%s" % iid)
    except ApiError as e:
        if e.status == 404:
            return None
        raise


def delete_and_confirm(api, insts, timeout_s=900, say=log):
    """Delete instances (all volumes, permanently) and poll until each is gone. Returns ids still alive."""
    pending = {i["id"]: dict(i) for i in insts}
    last_req = {}
    t0 = time.time()
    while pending and time.time() - t0 < timeout_s:
        for iid in list(pending):
            try:
                cur = get_instance(api, iid)
            except ApiError as e:
                say("delete: cannot read %s (%s), retrying" % (iid, e))
                continue
            if cur is None or cur.get("status") in GONE_STATES:
                say("deleted: %s (%s)" % (pending[iid].get("hostname"), "gone" if cur is None else cur["status"]))
                pending.pop(iid)
                continue
            pending[iid].update({k: cur.get(k) for k in ("volume_ids", "os_volume_id", "hostname") if cur.get(k)})
            if time.time() - last_req.get(iid, 0) > 45:
                try:
                    request_delete(api, pending[iid])
                    say("delete requested: %s (status was %s)" % (pending[iid].get("hostname"), cur.get("status")))
                except ApiError as e:
                    say("delete request for %s failed (%s), will retry" % (pending[iid].get("hostname"), e))
                last_req[iid] = time.time()
        if pending:
            time.sleep(6)
    return list(pending)


def delete_leftover_volumes(api, name_prefix, say=log):
    """Permanently delete detached volumes named <prefix>* and purge them from the trash."""
    n = 0
    for v in api.get("/volumes") or []:
        if (v.get("name") or "").startswith(name_prefix) and v.get("status") not in ("deleted", "deleting"):
            if v.get("instance_id"):
                owner = get_instance(api, v["instance_id"])
                if owner and not is_ours(owner):
                    say("volume %s is attached to a non-summit instance: left alone" % v.get("name"))
                    continue
            try:
                api.request("PUT", "/volumes", {"action": "delete", "id": v["id"], "is_permanent": True})
                say("volume deleted permanently: %s (%s GB)" % (v.get("name"), v.get("size")))
                n += 1
            except ApiError as e:
                say("volume %s delete failed: %s" % (v.get("name"), e))
    try:
        trash = api.get("/volumes/trash") or []
    except ApiError:
        trash = []
    for v in trash:
        if (v.get("name") or "").startswith(name_prefix) and not v.get("is_permanently_deleted"):
            try:
                api.request("DELETE", "/volumes/%s" % v["id"], {"is_permanent": True})
                say("volume purged from trash: %s" % v.get("name"))
                n += 1
            except ApiError as e:
                say("trash purge of %s failed: %s" % (v.get("name"), e))
    return n


# ---------------------------------------------------------------- fleet: spend, ledger, teardown
def state_path(run_dir):
    return os.path.join(run_dir, "state.json")


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def load_state(run_dir):
    with open(state_path(run_dir)) as f:
        return json.load(f)


class Fleet:
    """Every instance a run created, its spend (state.json + ledger) and the one idempotent teardown."""

    def __init__(self, api, run_id, run_dir, limit_usd, max_hours, block_min, meta=None, fresh=True):
        self.api, self.run_id, self.run_dir = api, run_id, run_dir
        self.limit, self.max_hours, self.block = limit_usd, max_hours, block_min * 60
        self.t0 = time.time()
        self.items = {}
        self.times = {}
        self.lock = threading.RLock()
        self.delete_lock = threading.Lock()
        self.tearing_down = self.done = False
        self.left_alive = []
        self.abort_reason = None
        self.meta = meta or {}
        self.state = {"run_id": run_id, "pid": os.getpid(), "started": self.t0, "finished": False,
                      "deadline": self.t0 + max_hours * 3600 + 600, "limit_usd": limit_usd, "instances": {}}
        if fresh:
            self.persist()

    @classmethod
    def from_state(cls, api, run_dir, st):
        f = cls(api, st["run_id"], run_dir, st.get("limit_usd", 0), 0, 10, fresh=False)
        f.items = {h: dict(it) for h, it in (st.get("instances") or {}).items()}
        f.state = st
        return f

    def mark(self, key, when=None):
        with self.lock:
            self.times.setdefault(key, when or time.time())

    def add_pending(self, hostname, itype, loc, price):
        with self.lock:
            self.items[hostname] = {"id": None, "price": price, "start": time.time(), "end": None, "location": loc,
                                    "type": itype}
        self.persist()

    def set_id(self, hostname, iid):
        with self.lock:
            self.items[hostname]["id"] = iid
        self.persist()

    def drop_pending(self, hostname):
        with self.lock:
            it = self.items.get(hostname)
            if it and not it["id"]:
                it["end"] = time.time()
        self.persist()

    def persist(self):
        with self.lock:
            self.state["instances"] = self.items
            self.state["times"] = self.times
            snap = json.loads(json.dumps(self.state))
        save_json(state_path(self.run_dir), snap)
        now = time.time()

        def upd(d):
            r = d["runs"].setdefault(self.run_id, {"started": snap["started"]})
            r.update({k: v for k, v in self.meta.items()})
            r["instances"] = {h: dict(it, seen=now) for h, it in snap["instances"].items()}
            r["finished"] = bool(snap.get("finished"))
            r["updated"] = now
            r["spend_usd"] = round(run_spend(r, now), 4)
            r["committed_usd"] = round(run_spend(r, now, committed=True), 4)
            if snap.get("teardown_reason"):
                r["teardown_reason"] = snap["teardown_reason"]
            if snap.get("times"):
                r["times"] = snap["times"]
        try:
            ledger_update(upd)
        except OSError as e:
            log("WARNING: ledger write failed (%s)" % e)

    def spend(self, now=None, committed=False):
        with self.lock:
            run = {"instances": dict(self.items), "finished": False}
        return run_spend(run, now, committed, self.block)

    def hourly(self):
        with self.lock:
            return sum(it["price"] for it in self.items.values() if not it["end"])

    def teardown_hosts(self, hosts, reason, say=log):
        """Delete some instances of this run (a spot attempt) and book their end; the run goes on."""
        with self.delete_lock:
            say("deleting %s (%s)" % (", ".join(hosts), reason))
            found = {}
            try:
                for inst in list_instances(self.api):
                    if inst.get("hostname") in hosts and inst.get("status") not in GONE_STATES:
                        found[inst["id"]] = inst
            except ApiError as e:
                say("listing instances failed (%s); using known ids" % e)
            with self.lock:
                for host in hosts:
                    it = self.items.get(host)
                    if it and it["id"] and it["id"] not in found and not it["end"]:
                        found[it["id"]] = {"id": it["id"], "hostname": host}
            alive = delete_and_confirm(self.api, list(found.values()), say=say) if found else []
            now = time.time()
            with self.lock:
                for host in hosts:
                    it = self.items.get(host)
                    if it and not it["end"] and it["id"] not in alive:
                        it["end"] = now
            self.persist()
            if alive:
                raise RuntimeError("could not confirm deletion of %s" % ", ".join(alive))

    def teardown(self, reason, say=log):
        """Delete every instance of this run (known ids + anything carrying the run's hostname/tag)."""
        with self.delete_lock:
            if self.done:
                return self.left_alive
            self.tearing_down = True
            self.mark("teardown_start")
            say("TEARDOWN (%s): deleting every instance of run %s" % (reason, self.run_id))
            try:
                found = {}
                try:
                    for inst in list_instances(self.api):
                        if is_ours(inst, self.run_id) and inst.get("status") not in GONE_STATES:
                            found[inst["id"]] = inst
                except ApiError as e:
                    say("teardown: listing instances failed (%s); using known ids" % e)
                with self.lock:
                    for host, it in self.items.items():
                        if it["id"] and it["id"] not in found and not it["end"]:
                            found[it["id"]] = {"id": it["id"], "hostname": host}
                alive = delete_and_confirm(self.api, list(found.values()), say=say) if found else []
                now = time.time()
                with self.lock:
                    for it in self.items.values():
                        if not it["end"] and (it["id"] is None or it["id"] not in alive):
                            it["end"] = now
                self.mark("deleted", now)
                try:
                    delete_leftover_volumes(self.api, PREFIX + self.run_id + "-", say=say)
                except ApiError as e:
                    say("teardown: volume check failed (%s)" % e)
                self.left_alive = alive
                if alive:
                    say("!!! %d instance(s) NOT confirmed deleted: %s -- run `verda_run.py cleanup` NOW and check "
                        "https://console.verda.com" % (len(alive), ", ".join(alive)))
                else:
                    say("teardown confirmed by the API: no instance of run %s is left" % self.run_id)
                with self.lock:
                    self.state["finished"] = not alive
                    self.state["teardown_reason"] = reason
                self.persist()
                self.done = True
                return alive
            finally:
                self.tearing_down = False


def check_abort(fleet):
    if fleet.abort_reason:
        raise Abort(fleet.abort_reason)


TEARDOWN_RESERVE_S = 120  # final download (<= 90 s) + delete confirmation, paid at the full hourly price


def watchdog(fleet, stop_evt):
    """Books spend into the ledger; stops + deletes while 90 % of the run's limit minus the teardown reserve is
    still unspent, or at --max-hours, so the run ends below its limit."""
    last_book = 0.0
    while not stop_evt.wait(3):
        if fleet.done:
            return
        if time.time() - last_book > 15:
            fleet.persist()
            last_book = time.time()
        reason = None
        spent = fleet.spend(committed=True)
        threshold = 0.9 * fleet.limit - fleet.hourly() * TEARDOWN_RESERVE_S / 3600
        if spent >= threshold:
            reason = "spend watchdog: %s committed, stop point %s (90%% of this run's limit %s minus the teardown " \
                     "reserve)" % (usd(spent), usd(threshold), usd(fleet.limit))
        elif time.time() - fleet.t0 >= fleet.max_hours * 3600:
            reason = "max-hours watchdog: %.2f h reached" % fleet.max_hours
        if reason:
            log("!!! " + reason)
            fleet.abort_reason = reason
            try:
                signal.pthread_kill(threading.main_thread().ident, signal.SIGUSR1)
            except (OSError, ValueError, AttributeError):
                pass
            if not stop_evt.wait(150) and not fleet.done:
                fleet.teardown(reason + " (main thread unresponsive)")
            return


def start_reaper(run_dir, creds_path):
    logf = open(os.path.join(run_dir, "reaper.log"), "a")
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--creds", creds_path, "reap", "--run-dir",
                          run_dir], stdin=subprocess.DEVNULL, stdout=logf, stderr=logf, start_new_session=True,
                         close_fds=True)
    logf.close()
    _caffeinate(p.pid)
    return p


def _caffeinate(pid):
    if sys.platform == "darwin" and os.path.exists("/usr/bin/caffeinate"):
        try:
            subprocess.Popen(["/usr/bin/caffeinate", "-i", "-s", "-w", str(pid)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass


# ---------------------------------------------------------------- run command
def ssh_key_id(api):
    if not os.path.isfile(SSH_KEY + ".pub"):
        raise Refused("no SSH key %s: run `verda_run.py keys` first" % SSH_KEY)
    with open(SSH_KEY + ".pub") as f:
        blob = f.read().split()[1]
    for k in api.get("/ssh-keys") or []:
        parts = (k.get("key") or "").split()
        if len(parts) >= 2 and parts[1] == blob:
            return k["id"]
    raise Refused("SSH key %s is not registered with Verda: run `verda_run.py keys` first" % SSH_KEY)


def pick_image(api, itype, override=None):
    if override:
        return override
    imgs = api.get("/images", instance_type=itype) or []
    have = {i.get("image_type"): i for i in imgs}
    for want in GOOD_IMAGES:
        if want in have:
            return want
    for i in imgs:
        it = (i.get("image_type") or "").lower()
        if "cuda" in it and not any(x in it for x in ("docker", "kubernetes", "cluster", "jupyter", ".cc",
                                                      "gpuburn", "gpureset")):
            return i["image_type"]
    raise Refused("no CUDA image for %s (images: %s)" % (itype, ", ".join(sorted(have)) or "none"))


def resolve_pkgs(shots):
    names = [norm_shot(s) for s in shots] if shots else [n for n in all_package_names() if n != "smoke"]
    if not names:
        raise Refused("no shot packages found in %s" % PKG_ROOT)
    pkgs = [package(n) for n in names]
    bad = [p for p in pkgs if p["problems"]]
    for p in bad:
        log("package %s: %s" % (p["name"], "; ".join(p["problems"])))
    if bad:
        raise Refused("fix the packages above first (see film/PRODUCTION.md section 0)")
    return pkgs


def load_measured():
    try:
        with open(os.path.join(RUNS, "measured.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_measured(per_shot, family, size):
    m = load_measured()
    score = GPU_SCORES.get(family, GPU_SCORES[REF_GPU])
    for shot, vals in per_shot.items():
        if vals and size == [1920, 1080]:
            spf = sum(vals) / len(vals)
            m[shot] = {"spf_ref": round(spf * score / GPU_SCORES[REF_GPU], 2), "spf": round(spf, 2),
                       "gpu": family, "frames": len(vals), "at": time.strftime("%Y-%m-%d %H:%M")}
    os.makedirs(RUNS, exist_ok=True)
    save_json(os.path.join(RUNS, "measured.json"), m)


def spf_resolver(args):
    measured = load_measured()

    def spf_for(p):
        if args.spf:
            return args.spf
        if p["name"] in measured:
            return measured[p["name"]]["spf_ref"]
        return p.get("spf_ref") or DEFAULT_SPF

    def note(pkgs):
        if args.spf:
            return "%.0f s per frame on one %s for every shot (--spf)" % (args.spf, REF_GPU)
        parts = []
        for p in pkgs:
            src = "measured" if p["name"] in measured else ("shot.json" if p.get("spf_ref") else "default")
            parts.append("%s %.0fs (%s)" % (p["name"], spf_for(p), src))
        return "per frame on one %s: %s" % (REF_GPU, ", ".join(parts))

    return spf_for, note


def choose_type(types, avail, gpu, gpus, spot):
    if gpu != "auto":
        if gpu not in types:
            raise Refused("unknown instance type %s; GPU types: %s" % (gpu, ", ".join(sorted(types))))
        return types[gpu]
    best = None
    for t in types.values():
        if t["family"] not in RTX_FAMILIES or t["gpus"] != gpus or "CC" in t["type"]:
            continue
        where = [l for l, s in avail.items() if t["type"] in s]
        if not where:
            continue
        p = min((t["spot_prices"] if spot else t["prices"]).get(l, t["price"]) for l in where)
        value = GPU_SCORES[t["family"]] * t["gpus"] / p
        if not best or value > best[0]:
            best = (value, t)
    if not best:
        raise Refused("no RTX-class %d-GPU type is available right now (see `check`)" % gpus)
    log("auto GPU: %s (best Cycles score per $ among available RTX-class %d-GPU types)" % (best[1]["type"], gpus))
    return best[1]


def choose_locations(t, avail, pinned, spot):
    if pinned:
        return [pinned]
    locs = [l for l, s in avail.items() if t["type"] in s]
    prices = t["spot_prices"] if spot else t["prices"]
    return sorted(locs, key=lambda l: (prices.get(l, t["price"]), LOCATIONS_ORDER.index(l) if l in LOCATIONS_ORDER
                                       else 99))


def cmd_run(args):
    if args.budget_usd is None:
        raise Refused("refusing to run without --budget-usd (this run's maximum spend in USD)")
    if args.budget_usd <= 0:
        raise Refused("--budget-usd must be positive")
    if args.spot:
        log("spot: an evicted instance is replaced (up to --spot-retries %d times) and only the missing frames are "
            "rendered again; downloaded frames are kept" % args.spot_retries)
    est = dict(EST, **{k: getattr(args, k) for k in EST if getattr(args, k, None) is not None})
    creds_path = os.path.expanduser(args.creds)
    api = Api(load_creds(creds_path))
    led, spent, open_runs = ledger_summary()
    cap = float(led["cap_usd"])
    if open_runs:
        log("WARNING: ledger runs not marked finished: %s (their open instances count as spending until "
            "`cleanup` confirms them gone)" % ", ".join(open_runs))
    remaining = cap - spent
    limit = min(args.budget_usd, remaining)
    log("ledger: %s counted against the %s film cap over %d run(s) (full 10-min blocks); %s left; this run's "
        "limit %s (stop + delete at %s)" % (usd(spent), usd(cap), len(led["runs"]), usd(remaining), usd(limit),
                                            usd(0.9 * limit)))
    if limit <= 0:
        raise Refused("the film cap of %s is used up (%s spent)" % (usd(cap), usd(spent)))
    pkgs = resolve_pkgs(args.shots)
    by_name = {p["name"]: p for p in pkgs}
    types = instance_types(api)
    avail = availability(api, spot=args.spot)
    t = choose_type(types, avail, args.gpu, args.gpus, args.spot)
    size = [1920 * args.res_pct // 100, 1080 * args.res_pct // 100]
    spf_for, spf_note = spf_resolver(args)
    png_shots = {norm_shot(x) for x in (args.png or [])}
    unknown = png_shots - set(by_name)
    if unknown:
        raise Refused("--png names shots that are not in this run: %s" % ", ".join(sorted(unknown)))

    def fmt_for(name):
        return "png" if name in png_shots else "jpg"

    assign = scale_units(plan_units(pkgs, args.count, args.chunk, spf_for, size=size, fmt_for=fmt_for), t)
    if not any(assign):
        log("every frame of %s is already in %s: nothing to render" % (", ".join(by_name), CLOUD))
        return 0
    locs = choose_locations(t, avail, args.location, args.spot)
    if not locs:
        raise Refused("%s is not available in any location right now (see `check`)" % t["type"])
    price = (t["spot_prices"] if args.spot else t["prices"]).get(locs[0], t["price"])
    e = estimate(assign, t, price, by_name, est, args.chunk)
    print_estimate(e, t, locs[0], est, spf_note(pkgs), args.spot)
    reserve = price * len(e["instances"]) * TEARDOWN_RESERVE_S / 3600
    if e["cost"] + reserve > 0.9 * limit:
        raise Refused("estimate %s (+ %s teardown reserve) is above 90%% of this run's limit %s, where the "
                      "watchdog stops: raise --budget-usd (cap left %s), use fewer shots or samples" % (
                          usd(e["cost"]), usd(reserve), usd(limit), usd(remaining)))
    max_hours = args.max_hours or round(e["wall_s"] / 3600 * 1.6 + 0.5, 2)
    if e["wall_s"] > max_hours * 3600:
        raise Refused("estimated wall time %s exceeds --max-hours %.2f" % (fmt_dur(e["wall_s"]), max_hours))
    vram = max((p["vram"] or 0) for p in pkgs)
    if t["vram"] and vram and vram > 0.9 * t["vram"]:
        raise Refused("a shot needs ~%s GB VRAM but %s has %s GB per GPU" % (vram, t["type"], t["vram"]))
    key_id = ssh_key_id(api)
    image = pick_image(api, t["type"], args.image)
    log("image %s, ssh key %s, max %.2f h; download: %s" % (
        image, SSH_KEY_NAME, max_hours, ", ".join("%s .%s" % (n, fmt_for(n)) for n in sorted(by_name))))
    if args.dry_run:
        log("dry run: nothing created")
        return 0
    if not args.yes:
        if not sys.stdin.isatty():
            raise Refused("not a terminal: pass --yes to confirm the spend")
        ans = input("Type the budget (%g) to start %d paid instance(s): " % (args.budget_usd, len(e["instances"])))
        if ans.strip() != ("%g" % args.budget_usd):
            raise Refused("not confirmed")

    run_id = time.strftime("%Y%m%d-%H%M%S")
    run_dir = os.path.join(RUNS, run_id)
    os.makedirs(run_dir, exist_ok=True)
    _LOGFILE[0] = os.path.join(run_dir, "run.log")
    meta = {"shots": sorted(by_name), "gpu": t["type"], "count": len(e["instances"]), "budget_usd": args.budget_usd,
            "limit_usd": limit, "estimate_usd": round(e["cost"], 2), "spot": bool(args.spot), "note": args.note or ""}
    fleet = Fleet(api, run_id, run_dir, limit, max_hours, est["billing_block_min"], meta=meta)
    atexit.register(lambda: fleet.done or fleet.teardown("atexit"))

    def on_signal(signum, _frame):
        if fleet.tearing_down or fleet.done:
            log("(signal %d ignored: teardown in progress, instances are being deleted)" % signum)
            return
        raise Abort(fleet.abort_reason or "signal %s" % signal.Signals(signum).name)

    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGUSR1):
        signal.signal(s, on_signal)
    _caffeinate(os.getpid())
    reaper = start_reaper(run_dir, creds_path)
    stop_evt = threading.Event()
    threading.Thread(target=watchdog, args=(fleet, stop_evt), daemon=True).start()
    log("run %s started (log %s); Ctrl-C stops it and deletes the instances" % (run_id, _LOGFILE[0]))
    result = {"run_id": run_id, "ok": False, "nodes": [], "evictions": 0, "fmt_for": fmt_for}
    code = 1
    try:
        attempt = 0
        while True:
            try:
                code = run_fleet(args, api, fleet, t, locs, image, key_id, assign, by_name, size, run_dir, max_hours,
                                 result, attempt)
                break
            except Exception as ex:  # a spot eviction is recoverable: re-plan the missing frames on a new instance
                if not args.spot or attempt >= args.spot_retries or not evicted(api, result["nodes"]):
                    raise
                attempt += 1
                result["evictions"] = attempt
                log("spot eviction (%s): keeping the downloaded frames, re-planning the rest (attempt %d of %d)" % (
                    redact(ex)[:200], attempt + 1, args.spot_retries + 1))
                for node in result["nodes"]:
                    try:
                        if node.get("sync"):
                            node["sync"](final=True)
                    except (RuntimeError, subprocess.TimeoutExpired, OSError):
                        pass
                fleet.teardown_hosts([nd["host"] for nd in result["nodes"]], "spot eviction")
                assign = scale_units(plan_units(pkgs, args.count, args.chunk, spf_for, size=size, fmt_for=fmt_for),
                                     t)
                if not any(assign):
                    log("every frame is already here")
                    result["ok"], code = True, 0
                    break
                e2 = estimate(assign, t, price, by_name, est, args.chunk)
                if fleet.spend(committed=True) + e2["cost"] + reserve > 0.9 * limit:
                    raise Abort("after the eviction the rest (%s) no longer fits this run's limit %s" % (
                        usd(e2["cost"]), usd(limit)))
                locs = choose_locations(t, availability(api, spot=True), args.location, True)
                if not locs:
                    raise RuntimeError("no spot capacity left for %s; re-run later (frames so far are kept)" %
                                       t["type"])
    except Abort as a:
        log("stopping: %s" % a)
        result["stopped"] = str(a)
    except Exception as ex:  # anything unexpected: report, then the finally block deletes everything
        log("ERROR: %s" % redact(ex))
        result["error"] = redact(ex)
    finally:
        try:
            for node in result["nodes"]:
                if node.get("sync") and not fleet.done:
                    node["sync"](final=True)
        except BaseException as ex:  # never let a download problem skip the delete
            log("final download skipped: %s" % redact(ex))
        try:  # keep the instance's Blender + driver logs (small) before the instance disappears
            for node in result["nodes"]:
                if node.get("remote") and not fleet.done:
                    node["remote"].pull_dir(REMOTE_BASE + "/state", os.path.join(run_dir, "instance-%d" % node["n"]),
                                            timeout=60, rsync_ok=node.get("rsync_ok", True))
        except BaseException as ex:  # noqa: B902
            log("instance logs not saved: %s" % redact(ex))
        alive = fleet.teardown(result.get("stopped") or result.get("error") or "run finished")
        stop_evt.set()
        summary(fleet, result, by_name, size, run_dir, t)
        if reaper.poll() is None and not alive:
            reaper.terminate()
        if alive:
            code = 3
    return code


def evicted(api, nodes):
    """True if any instance of the current attempt is gone or discontinued (spot eviction)."""
    for node in nodes:
        if node.get("id"):
            try:
                inst = get_instance(api, node["id"])
            except ApiError:
                continue
            if inst is None or inst.get("status") in GONE_STATES:
                return True
    return False


def run_fleet(args, api, fleet, t, locs, image, key_id, assign, by_name, size, run_dir, max_hours, result,
              attempt=0):
    guard_min = int(max_hours * 60 + 20)
    nodes = []
    for n, units in enumerate(assign, 1):
        if units:
            host = "%s%s-%s%d" % (PREFIX, fleet.run_id, ("r%d-" % attempt) if attempt else "", n)
            nodes.append({"n": n, "host": host, "units": units, "times": {}})
    result["nodes"] = nodes
    loc_i = 0
    for node in nodes:
        while True:
            check_abort(fleet)
            loc = locs[loc_i]
            price = (t["spot_prices"] if args.spot else t["prices"]).get(loc, t["price"])
            body = {"instance_type": t["type"], "image": image, "ssh_key_ids": [key_id], "hostname": node["host"],
                    "description": "summit-film render run %s (deleted by verda_run.py)" % fleet.run_id,
                    "location_code": loc, "os_volume": {"name": node["host"] + "-os", "size": args.disk_gb},
                    "is_spot": bool(args.spot),
                    "startup_script": "#!/bin/bash\nshutdown -h +%d 'summit-film guard'\n" % guard_min,
                    "tags": [{"key": TAG_KEY, "value": fleet.run_id}]}
            if args.spot:
                body["os_volume"]["on_spot_discontinue"] = "delete_permanently"
            else:
                body["contract"] = "PAY_AS_YOU_GO"
            fleet.add_pending(node["host"], t["type"], loc, price)
            node["times"]["deploy"] = time.time()
            log("deploying %s (%s in %s, %s/h)" % (node["host"], t["type"], loc, usd(price)))
            try:
                _, iid = api.request("POST", "/instances", body, retry=False)
                iid = iid if isinstance(iid, str) else (iid or {}).get("id")
                if not iid:
                    raise ApiError("POST", "/instances", 202, "no-id", "deploy returned no instance id")
                fleet.set_id(node["host"], iid)
                node["id"], node["loc"], node["price"] = iid, loc, price
                break
            except ApiError as ex:
                if ex.status == 503 and not args.location and loc_i + 1 < len(locs):
                    fleet.drop_pending(node["host"])
                    log("no capacity in %s, trying %s" % (loc, locs[loc_i + 1]))
                    loc_i += 1
                    continue
                if ex.status == "network" or (isinstance(ex.status, int) and ex.status >= 500 and ex.status != 503):
                    found = [i for i in list_instances(api) if i.get("hostname") == node["host"]]
                    if found:
                        fleet.set_id(node["host"], found[0]["id"])
                        node["id"], node["loc"], node["price"] = found[0]["id"], loc, price
                        log("deploy reply lost but %s exists: adopted" % node["host"])
                        break
                fleet.drop_pending(node["host"])
                raise
    for node in nodes:
        inst = wait_running(api, fleet, node, args.boot_timeout_min * 60)
        node["remote"] = Remote(inst["ip"], os.path.join(run_dir, "known_hosts"))
        while not node["remote"].reachable():
            check_abort(fleet)
            if time.time() - node["times"]["running"] > 600:
                raise RuntimeError("%s: ssh not reachable 10 min after `running`" % node["host"])
            time.sleep(6)
        node["times"]["ssh"] = time.time()
        log("%s: ssh ok after %s (%s)" % (node["host"], fmt_dur(node["times"]["ssh"] - node["times"]["deploy"]),
                                          inst["ip"]))
    errors = []

    def prepare(node):
        try:
            setup_node(node, by_name, size, args, guard_min, run_dir, t)
        except BaseException as ex:  # noqa: B902 - reported to the main thread
            errors.append("%s: %s" % (node["host"], redact(ex)))
        finally:
            node["started_evt"].set()

    for node in nodes:
        node["started_evt"] = threading.Event()
        node["thread"] = threading.Thread(target=prepare, args=(node,), daemon=True)
        node["thread"].start()
    for node in nodes:  # each node starts rendering after its first package; the rest upload meanwhile
        while not node["started_evt"].wait(2):
            check_abort(fleet)
            if errors:
                break
    if errors:
        raise RuntimeError("instance setup failed: " + " | ".join(errors))
    result["upload_errors"] = errors
    return monitor(args, fleet, t, nodes, size, result)


def wait_running(api, fleet, node, timeout_s):
    last = None
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        check_abort(fleet)
        inst = get_instance(api, node["id"])
        st = inst.get("status") if inst else "notfound"
        if st != last:
            log("%s: %s (%s after deploy)" % (node["host"], st, fmt_dur(time.time() - node["times"]["deploy"])))
            last = st
        if inst is None and time.time() - t0 < 120:
            time.sleep(5)
            continue
        if st in BAD_STATES:
            raise RuntimeError("%s entered status %s" % (node["host"], st))
        if st == "running" and inst.get("ip"):
            node["times"]["running"] = time.time()
            return inst
        time.sleep(5)
    raise RuntimeError("%s not running after %s" % (node["host"], fmt_dur(timeout_s)))


def setup_node(node, by_name, size, args, guard_min, run_dir, t):
    """Tools + instance setup, jobs file, then packages smallest first: the driver starts after the first one
    (node["started_evt"]) and only takes chunks whose package has finished uploading (ready_file)."""
    r, host = node["remote"], node["host"]
    stage = os.path.join(run_dir, "tools")
    os.makedirs(stage, exist_ok=True)
    for fn in TOOLS:
        with open(os.path.join(HERE, fn), "rb") as src, open(os.path.join(stage, fn), "wb") as dst:
            dst.write(src.read())
    r.push_tar(stage, REMOTE_BASE + "/tools", timeout=300)
    rsync_ok = True
    if SKIP_SETUP:
        log("%s: setup skipped (test mode)" % host)
    else:
        log("%s: setup: NVIDIA check, Blender 5.2.1 download (sha256 pinned), shutdown guard %d min" % (
            host, guard_min))
        p = r.run("bash %s/tools/instance_setup.sh %s %d" % (REMOTE_BASE, REMOTE_BASE, guard_min), timeout=1500,
                  check=False)
        node["setup_lines"] = [l for l in p.stdout.splitlines() if l.startswith("SETUP")]
        for line in node["setup_lines"]:
            log("%s: %s" % (host, line))
        if "SETUP_OK" not in p.stdout:
            raise RuntimeError("setup failed: %s" % (p.stdout + p.stderr)[-1200:])
        rsync_ok = "SETUP rsync ok" in p.stdout
    node["times"]["setup_done"] = time.time()
    node["rsync_ok"] = rsync_ok
    shots = sorted({u["shot"] for u in node["units"]}, key=lambda s: by_name[s]["bytes"])
    ready = {s: "%s/pkgs/%s/.upload_done" % (REMOTE_BASE, s) for s in shots}
    units = []
    for u in node["units"]:
        pk = by_name[u["shot"]]
        units.append({"shot": u["shot"], "first": u["first"], "last": u["last"],
                      "blend": "%s/pkgs/%s/%s" % (REMOTE_BASE, u["shot"], os.path.basename(pk["blend"])),
                      "out": "%s/out/%s" % (REMOTE_BASE, u["shot"]), "samples": args.samples, "size": size,
                      "ready_file": ready[u["shot"]], "jpeg": args.jpeg_quality if u["fmt"] == "jpg" else 0,
                      "extra_args": ["--res-pct", str(args.res_pct)] if args.res_pct != 100 else []})
    units.sort(key=lambda u: (shots.index(u["shot"]), u["first"]))
    jobs = {"base": REMOTE_BASE, "blender": REMOTE_BLENDER, "render_script": REMOTE_BASE + "/tools/render_shot.py",
            "chunk_frames": args.chunk, "max_retries": 1,
            "gpus": [int(g) for g in TEST_GPUS.split(",")] if TEST_GPUS else None, "units": units}
    r.run("rm -f %s/pkgs/*/.upload_done; cat > %s/jobs.json" % (REMOTE_BASE, REMOTE_BASE),
          input_text=json.dumps(jobs, indent=1))
    up_bytes = 0
    for i, s in enumerate(shots):
        pk = by_name[s]
        t0 = time.time()
        how = r.push_dir(pk["dir"], "%s/pkgs/%s" % (REMOTE_BASE, s), timeout=max(900, pk["bytes"] / 1e5),
                         rsync_ok=rsync_ok)
        r.run("touch %s" % ready[s])
        dt = max(0.1, time.time() - t0)
        up_bytes += pk["bytes"]
        log("%s: uploaded %s (%.1f MB in %s, %.1f Mbit/s, %s)" % (host, s, pk["bytes"] / 1e6, fmt_dur(dt),
                                                                 pk["bytes"] * 8 / 1e6 / dt, how))
        if i == 0:
            r.run("python3 %s/tools/instance_driver.py start %s/jobs.json" % (REMOTE_BASE, REMOTE_BASE))
            node["times"]["render_start"] = time.time()
            log("%s: rendering %d frames on %d GPU(s)%s" % (
                host, sum(u["last"] - u["first"] + 1 for u in node["units"]), t["gpus"],
                " while the other %d package(s) upload" % (len(shots) - 1) if len(shots) > 1 else ""))
            node["started_evt"].set()
    node["times"]["upload_done"] = time.time()
    node["upload_bytes"] = up_bytes


def monitor(args, fleet, t, nodes, size, result):
    """Stream progress, download frames as they land, watch the projection, verify, finish."""
    expected, est_spf, fmts = {}, {}, {}
    for node in nodes:
        for u in node["units"]:
            expected.setdefault(u["shot"], set()).update(range(u["first"], u["last"] + 1))
            est_spf[u["shot"]] = u["spf"]
            fmts[u["shot"]] = u["fmt"]
    total = sum(len(v) for v in expected.values())
    measured, state = {}, {}
    since = {nd["host"]: 0 for nd in nodes}
    retried = set()
    t_start, last_summary = time.time(), 0.0

    def make_sync(node):
        def sync(final=False):
            t0 = time.time()
            for s, fmt in sorted({(u["shot"], u["fmt"]) for u in node["units"]}):
                node["remote"].pull_dir("%s/out/%s" % (REMOTE_BASE, s), os.path.join(CLOUD, s),
                                        timeout=90 if final else 600, rsync_ok=node.get("rsync_ok", True), ext=fmt)
            node["last_sync"] = time.time()
            node["dl_seconds"] = node.get("dl_seconds", 0) + time.time() - t0
            return time.time() - t0
        return sync

    for node in nodes:
        node["sync"] = make_sync(node)
        node["last_sync"] = 0.0
    while True:
        check_abort(fleet)
        if result.get("upload_errors"):
            raise RuntimeError("upload failed: " + " | ".join(result["upload_errors"]))
        finished = True
        for node in nodes:
            h = node["host"]
            try:
                p = node["remote"].run("python3 %s/tools/instance_driver.py report %s/jobs.json --since %d" % (
                    REMOTE_BASE, REMOTE_BASE, since[h]), timeout=60)
                rep = json.loads(p.stdout.strip().splitlines()[-1])
            except (RuntimeError, subprocess.TimeoutExpired, ValueError, IndexError) as ex:
                log("%s: report failed (%s)" % (h, str(ex)[:200]))
                inst = get_instance(fleet.api, node["id"])
                if inst is None or inst.get("status") in GONE_STATES:
                    raise RuntimeError("%s disappeared (status %s)%s" % (h, inst and inst.get("status"),
                                                                         " - spot eviction?" if args.spot else ""))
                finished = False
                continue
            since[h] = rep.get("next", since[h])
            state[h] = rep
            for rec in rep.get("progress", []):
                measured.setdefault(rec["shot"], []).append(float(rec["seconds"]))
                n_done = sum(len(v) for v in measured.values())
                node["times"].setdefault("first_frame", time.time())
                log("[%s gpu%s] %s %04d %6.1fs   %d/%d frames   spend %s" % (
                    "i%d" % node["n"], rec.get("gpu"), rec["shot"], rec["frame"], rec["seconds"], n_done, total,
                    usd(fleet.spend())))
            st = rep.get("state")
            if st in ("done", "failed", "stopped", "dead"):
                if st != "done" and h not in retried and not rep.get("fatal_shots"):
                    retried.add(h)
                    log("%s: driver %s (%s); one retry round for the missing frames" % (
                        h, st, json.dumps(rep.get("failed"))[:300]))
                    node["remote"].run("python3 %s/tools/instance_driver.py start %s/jobs.json" % (
                        REMOTE_BASE, REMOTE_BASE))
                    finished = False
                    continue
                node["times"].setdefault("render_done", time.time())
                for shot, why in (rep.get("fatal_shots") or {}).items():
                    log("%s: shot %s cannot render: %s (see %s on the instance)" % (h, shot, why.get("why"),
                                                                                     why.get("log")))
            else:
                finished = False
            if time.time() - node["last_sync"] > args.sync_every:
                try:
                    node["sync"]()
                except (RuntimeError, subprocess.TimeoutExpired, OSError) as ex:
                    log("%s: download failed (%s), will retry" % (h, str(ex)[:200]))
        if finished:
            break
        n_done = sum(len(v) for v in measured.values())
        if n_done >= max(3, t["gpus"]) and not args.no_projection_abort:
            proj = projection(fleet, nodes, state, measured, est_spf, t)
            if proj > 0.9 * fleet.limit:
                raise Abort("projected spend %s exceeds 90%% of this run's limit %s after %d frames (measured "
                            "s/frame: %s); stopping early, the frames so far are kept" % (
                                usd(proj), usd(fleet.limit), n_done, ", ".join(
                                    "%s %.0fs" % (s, sum(v) / len(v)) for s, v in sorted(measured.items()))))
        if time.time() - last_summary > 120:
            last_summary = time.time()
            per = {}
            for rep in state.values():
                for s, (n, tot) in (rep.get("per_shot") or {}).items():
                    a = per.setdefault(s, [0, 0])
                    a[0] += n
                    a[1] += tot
            log("status: %s | elapsed %s | spend %s (committed %s), run limit %s" % (
                "  ".join("%s %d/%d" % (s, n, tot) for s, (n, tot) in sorted(per.items())),
                fmt_dur(time.time() - t_start), usd(fleet.spend()), usd(fleet.spend(committed=True)),
                usd(fleet.limit)))
        time.sleep(args.poll)
    for node in nodes:
        t0 = time.time()
        node["sync"]()
        node["times"]["final_download_s"] = time.time() - t0
        node["times"]["download_done"] = time.time()
    result["measured"] = measured
    save_measured(measured, t["family"], size)
    missing = verify_frames(expected, size, fmts)
    if any(missing.values()):
        log("missing or invalid after download: %s; downloading once more" % ", ".join(
            "%s %s" % (s, fmt_ranges(m)) for s, m in missing.items() if m))
        for node in nodes:
            node["sync"]()
        missing = verify_frames(expected, size, fmts)
    result["ok"] = not any(missing.values())
    return 0 if result["ok"] else 1


def projection(fleet, nodes, state, measured, est_spf, t):
    num = sum(sum(v) for v in measured.values())
    den = sum(est_spf.get(s, DEFAULT_SPF) * len(v) for s, v in measured.items())
    ratio = num / den if den else 1.0
    remaining = 0.0
    for node in nodes:
        per = (state.get(node["host"]) or {}).get("per_shot") or {}
        gpu_s = 0.0
        for s, (n, tot) in per.items():
            spf = sum(measured[s]) / len(measured[s]) if measured.get(s) else est_spf.get(s, DEFAULT_SPF) * ratio
            gpu_s += max(0, tot - n) * spf
        remaining += node.get("price", 0) * (gpu_s / t["gpus"] + 300) / 3600
    return fleet.spend(committed=True) + remaining


def verify_frames(expected, size, fmts):
    """Check every expected frame locally (PNG: full decode; JPEG: structure, size, end marker);
    returns {shot: set(missing or invalid)}."""
    out = {}
    for shot, frames in expected.items():
        d = os.path.join(CLOUD, shot)
        ext = fmts.get(shot, "jpg")
        out[shot] = {f for f in frames if not check_image(os.path.join(d, "%04d.%s" % (f, ext)), size[0], size[1],
                                                          deep=True)[0]}
    return out


def summary(fleet, result, by_name, size, run_dir, t):
    log("")
    log("=" * 78, stamp=False)
    log("SUMMARY run %s" % fleet.run_id)
    rows = []
    fmt_for = result.get("fmt_for") or (lambda name: "jpg")
    for name, p in sorted(by_name.items()):
        ext = fmt_for(name)
        full = set(range(p["first"], p["last"] + 1))
        ok = local_done(name, p["first"], p["last"], size, deep=True, ext=ext)
        other = "png" if ext == "jpg" else "jpg"
        if local_done(name, p["first"], p["last"], size, ext=other):
            log("  NOTE %s also holds .%s frames from another run: the cut should read the .%s ones" % (
                name, other, ext))
        sizes = [os.path.getsize(os.path.join(CLOUD, name, "%04d.%s" % (f, ext))) for f in sorted(ok)]
        small = []
        if sizes:
            med = sorted(sizes)[len(sizes) // 2]
            small = [f for f, sz in zip(sorted(ok), sizes) if sz < 0.05 * med]
        rows.append({"shot": name, "format": ext, "valid": len(ok), "expected": len(full),
                     "missing": fmt_ranges(full - ok), "suspicious_small": fmt_ranges(small) if small else "",
                     "mb": round(sum(sizes) / 1e6, 1)})
        log("  %-10s %3d/%-3d valid .%s frames (%.0f MB)  missing: %s%s  -> %s" % (
            name, len(ok), len(full), ext, sum(sizes) / 1e6, fmt_ranges(full - ok),
            ("  SUSPICIOUS tiny frames: %s" % fmt_ranges(small)) if small else "", os.path.join(CLOUD, name)))
    timing = []
    for node in result.get("nodes", []):
        tm = node["times"]
        dl = fleet.times.get("deleted")

        def span(a, b):
            return (tm[b] - tm[a]) if a in tm and b in tm else None

        vals = [s for v in (result.get("measured") or {}).values() for s in v]
        row = {"host": node["host"], "boot_s": span("deploy", "running"), "ssh_s": span("running", "ssh"),
               "setup_s": span("ssh", "setup_done"), "upload_s": span("setup_done", "upload_done"),
               "first_upload_to_render_s": span("setup_done", "render_start"),
               "upload_mb": round(node.get("upload_bytes", 0) / 1e6, 1),
               "first_frame_s": span("render_start", "first_frame"), "render_s": span("render_start", "render_done"),
               "final_download_s": tm.get("final_download_s"), "download_total_s": node.get("dl_seconds"),
               "teardown_s": (dl - fleet.times["teardown_start"]) if dl and "teardown_start" in fleet.times else None,
               "billed_s": (dl - tm["deploy"]) if dl and "deploy" in tm else None,
               "mean_s_per_frame": round(sum(vals) / len(vals), 2) if vals else None,
               "setup_lines": [l for l in node.get("setup_lines", []) if "SETUP_TIME" in l or "blender" in l]}
        timing.append(row)
        log("  timing %s:" % node["host"])
        for k in ("boot_s", "ssh_s", "setup_s", "upload_s", "first_frame_s", "render_s", "final_download_s",
                  "download_total_s", "teardown_s", "billed_s"):
            if row[k] is not None:
                log("     %-18s %s" % (k.replace("_s", ""), fmt_dur(row[k])), stamp=False)
        if row["mean_s_per_frame"]:
            log("     %-18s %.1f s on %s" % ("render s/frame", row["mean_s_per_frame"], t["type"]), stamp=False)
        for l in row["setup_lines"]:
            log("     %s" % l, stamp=False)
    with fleet.lock:
        items = dict(fleet.items)
    for host, it in sorted(items.items()):
        secs = max(0.0, (it["end"] or time.time()) - it["start"])
        log("  %s %s %s: up %s at %s/h = %s%s" % (host, it["type"], it["location"], fmt_dur(secs), usd(it["price"]),
                                                usd(it["price"] * secs / 3600), "" if it["end"] else "  (ALIVE?)"))
    spent, committed = fleet.spend(), fleet.spend(committed=True)
    _, film_spent, _ = ledger_summary()
    led = _ledger_read()
    log("  this run: %s by elapsed time (%s if every 10-min block is charged in full; Verda refunds unused time)"
        % (usd(spent), usd(committed)))
    log("  film ledger: %s counted against the %s cap (every started 10-min block in full; %s)" % (
        usd(film_spent), usd(float(led["cap_usd"])), LEDGER))
    if result.get("stopped"):
        log("  stopped early: %s" % result["stopped"])
    if result.get("error"):
        log("  error: %s" % result["error"])
    if fleet.left_alive:
        log("  !!! instances possibly still alive: %s -> run `python3 film/remote/verda_run.py cleanup`" %
            ", ".join(fleet.left_alive))
    log("  frames: %s/<shot>/####.jpg (####.png for --png shots); the lead promotes them to renders/final/" % CLOUD)
    log("=" * 78, stamp=False)
    save_json(os.path.join(run_dir, "summary.json"), {
        "run_id": fleet.run_id, "shots": rows, "spend_usd": round(spent, 3), "committed_usd": round(committed, 3),
        "film_spent_usd": round(film_spent, 3), "limit_usd": fleet.limit, "stopped": result.get("stopped"),
        "error": result.get("error"), "left_alive": fleet.left_alive, "ok": result.get("ok", False),
        "timing": timing, "measured_s_per_frame": {s: round(sum(v) / len(v), 2)
                                                   for s, v in (result.get("measured") or {}).items() if v}})


# ---------------------------------------------------------------- other commands
def cmd_keys(args):
    api = Api(load_creds(args.creds))
    os.makedirs(os.path.dirname(SSH_KEY), exist_ok=True)
    if not os.path.isfile(SSH_KEY):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", SSH_KEY_NAME, "-f", SSH_KEY],
                       check=True)
        log("generated %s" % SSH_KEY)
    os.chmod(SSH_KEY, 0o600)
    with open(SSH_KEY + ".pub") as f:
        pub = f.read().strip()
    fp = subprocess.run(["ssh-keygen", "-l", "-E", "md5", "-f", SSH_KEY + ".pub"], capture_output=True,
                        text=True).stdout.split()
    blob = pub.split()[1]
    for k in api.get("/ssh-keys") or []:
        parts = (k.get("key") or "").split()
        if len(parts) >= 2 and parts[1] == blob:
            log("ssh key already registered: %s (id %s, %s)" % (k.get("name"), k["id"], fp[1] if len(fp) > 1 else ""))
            return 0
    _, kid = api.request("POST", "/ssh-keys", {"name": SSH_KEY_NAME, "key": pub})
    log("registered ssh key %s (id %s, %s)" % (SSH_KEY_NAME, kid, fp[1] if len(fp) > 1 else ""))
    return 0


def cmd_check(args):
    ok = True
    api = Api(load_creds(args.creds))
    api.token()
    log("auth ok (OAuth2 client credentials)")
    try:
        b = api.get("/balance")
        log("balance: %.2f %s" % (float(b.get("amount", 0)), (b.get("currency") or "").upper()))
    except ApiError as e:
        log("balance: not available (%s)" % e)
    led, spent, open_runs = ledger_summary()
    log("film ledger: %s spent of the %s cap, %d run(s)%s" % (usd(spent), usd(float(led["cap_usd"])), len(led["runs"]),
                                                             ("; NOT finished: " + ", ".join(open_runs))
                                                             if open_runs else ""))
    locs = api.get("/locations") or []
    log("locations: %s" % ", ".join("%s (%s)" % (l["code"], l.get("name")) for l in locs))
    types = instance_types(api)
    avail = availability(api)
    log("")
    log("GPU types, USD/h on demand (spot), Blender Open Data OptiX score per GPU, score per $/h, available now:",
        stamp=False)
    rows = []
    for tt in types.values():
        score = GPU_SCORES.get(tt["family"])
        where = sorted(l for l, s in avail.items() if tt["type"] in s)
        p = min([price_at(tt, l) for l in where] or [tt["price"]])
        rows.append((-(score * tt["gpus"] / p) if score and p else 0, tt, score, where, p))
    for _, tt, score, where, p in sorted(rows, key=lambda r: (r[0], r[1]["type"])):
        if args.all or (tt["family"] in ("RTX6000ADA", "A6000", "L40S", "RTXPRO6000", "H100", "A100")
                        and "CC" not in tt["type"]):
            spf = DEFAULT_SPF * GPU_SCORES[REF_GPU] / score if score else None
            sp = min([tt["spot_prices"].get(l, 0) for l in where] or [0])
            log("  %-18s %d x %-18s %3s GB  %8s/h (spot %7s)  score %6s  %6s/$h  %s  %s" % (
                tt["type"], tt["gpus"], tt["name"][:18], tt["vram"], usd(p), usd(sp) if sp else "-",
                score or "?", int(score * tt["gpus"] / p) if score and p else "?",
                ("~%.0fs/frame*" % spf) if spf else "", ",".join(where) or "NOT AVAILABLE"), stamp=False)
    log("  (* a frame that takes %.0f s on one RTX 6000 Ada)" % DEFAULT_SPF, stamp=False)
    log("")
    insts = list_instances(api)
    log("instances in the project: %d" % len(insts))
    for i in insts:
        ours = is_ours(i)
        log("  %s %-34s %-18s %-12s %s %s/h created %s%s" % (
            "**" if ours else "  ", i.get("hostname"), i.get("instance_type"), i.get("status"), i.get("location"),
            i.get("price_per_hour"), i.get("created_at"),
            "  <- summit-film: delete with `cleanup`" if ours else "  (not ours: never touched)"), stamp=False)
    for v in [v for v in api.get("/volumes") or [] if (v.get("name") or "").startswith(PREFIX)]:
        log("  ** volume %s %s GB status %s (bills until deleted: `cleanup`)" % (v.get("name"), v.get("size"),
                                                                                 v.get("status")), stamp=False)
    try:
        imgs = api.get("/images", instance_type="1RTX6000ADA.10V") or []
        log("CUDA images for 1RTX6000ADA.10V: %s" % ", ".join(sorted(i["image_type"] for i in imgs
                                                                     if "cuda" in i["image_type"].lower())))
        log("runner picks: %s" % pick_image(api, "1RTX6000ADA.10V"))
    except (ApiError, Refused) as e:
        log("images: %s" % e)
    if os.path.isfile(SSH_KEY + ".pub"):
        try:
            log("ssh key: %s registered (id %s)" % (SSH_KEY, ssh_key_id(api)))
        except Refused as e:
            log("ssh key: %s" % e)
            ok = False
    else:
        log("ssh key: none yet (run `keys`)")
        ok = False
    log("")
    return 0 if (check_packages(args) and ok) else 1


def check_packages(args):
    names = all_package_names()
    log("packages in %s: %s" % (PKG_ROOT, ", ".join(names) or "none yet"))
    ok = True
    for n in names:
        p = package(n)
        frames = ("%d-%d" % (p["first"], p["last"])) if "first" in p else "?"
        nframes = (p["last"] - p["first"] + 1) if "first" in p else 0
        done = max(len(local_done(n, p["first"], p["last"], ext=x)) for x in ("jpg", "png")) if "first" in p else 0
        log("  %-10s frames %-7s %7.1f MB  s/frame %-30s vram %-4s seq files %-4s cloud frames %d/%d %s" % (
            n, frames, p["bytes"] / 1e6, ("%.0f (%s)" % (p["spf_ref"], p["spf_src"])) if p["spf_ref"] else "default",
            p.get("vram") or "?", p.get("seq_files", 0), done, nframes,
            ("PROBLEM: " + "; ".join(p["problems"])) if p["problems"] else ""), stamp=False)
        for w in p["warnings"]:
            log("             warning: %s" % w, stamp=False)
        ok = ok and not p["problems"]
        if args.probe and p.get("blend"):
            ok = probe_local(p) and ok
    return ok


def probe_local(p):
    bl = os.path.join(HERE, "..", "scripts", "bl")
    cmd = [bl, "-b", p["blend"], "--python-exit-code", "2", "-P", os.path.join(HERE, "render_shot.py"), "--",
           "--probe"]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=900,
                         env=dict(os.environ, FILM_BL_NOTE="remote-render probe %s" % p["name"]))
    line = next((l for l in out.stdout.splitlines() if l.startswith("PROBE ")), None)
    if not line:
        log("             probe failed: %s" % (out.stdout + out.stderr)[-400:], stamp=False)
        return False
    info = json.loads(line[6:])
    good = True
    if (info["frame_start"], info["frame_end"]) != (p.get("first"), p.get("last")):
        log("             probe: blend frames %d-%d != shot.json %s-%s" % (
            info["frame_start"], info["frame_end"], p.get("first"), p.get("last")), stamp=False)
        good = False
    for w in info["warnings"]:
        log("             probe: %s" % w, stamp=False)
    for m in info["missing"] + info["libraries"]:
        log("             probe: MISSING/LINKED %s" % m, stamp=False)
        good = False
    log("             probe: %s %s spp, denoise %s, motion blur %s, %s" % (
        info["engine"], info["samples"], info["denoise"], info["motion_blur"], "/".join(map(str, info["view"]))),
        stamp=False)
    return good


def cmd_estimate(args):
    est = dict(EST, **{k: getattr(args, k) for k in EST if getattr(args, k, None) is not None})
    api = Api(load_creds(args.creds)) if os.path.isfile(os.path.expanduser(args.creds)) else Api()
    types = instance_types(api)
    avail = availability(api, spot=args.spot) if api.creds else {}
    t = choose_type(types, avail, args.gpu, args.gpus, args.spot)
    spf_for, spf_note = spf_resolver(args)
    if args.frames:
        spf = args.spf or DEFAULT_SPF
        n = max(1, min(args.packages, args.frames))
        per = [args.frames // n + (1 if i < args.frames % n else 0) for i in range(n)]
        pkgs = [{"name": "hypo-%02d" % (i + 1), "first": 1, "last": per[i], "bytes": args.gb * 1e9 / n, "spf_ref": spf,
                 "vram": None} for i in range(n)]
        note = "%.0f s per frame on one %s (hypothetical %d frames in %d packages, %.1f GB in total)" % (
            spf, REF_GPU, args.frames, n, args.gb)
        resume = False
    else:
        pkgs = resolve_pkgs(args.shots)
        note = spf_note(pkgs)
        resume = True
    by_name = {p["name"]: p for p in pkgs}

    def pr(tt):
        table = tt["spot_prices"] if args.spot else tt["prices"]
        loc = args.location or (min(table, key=table.get) if table else "FIN-01")
        return loc, table.get(loc, tt["price"])

    loc, price = pr(t)
    png_shots = {norm_shot(x) for x in (args.png or [])}

    def fmt_for(name):
        return "png" if name in png_shots else "jpg"

    assign = scale_units(plan_units(pkgs, args.count, args.chunk, spf_for, resume=resume, fmt_for=fmt_for), t)
    e = estimate(assign, t, price, by_name, est, args.chunk)
    print_estimate(e, t, loc, est, note, args.spot)
    led, spent, _ = ledger_summary()
    log("film ledger: %s spent of the %s cap" % (usd(spent), usd(float(led["cap_usd"]))))
    log("")
    log("same work on one instance of other sizes (%s prices):" % ("spot" if args.spot else "on-demand"))
    for tt in sorted(types.values(), key=lambda x: (x["family"], x["gpus"])):
        if tt["family"] in ("RTX6000ADA", "A6000", "RTXPRO6000", "L40S", "H100") and "CC" not in tt["type"]:
            l2, p2 = pr(tt)
            e2 = estimate(scale_units(plan_units(pkgs, 1, args.chunk, spf_for, resume=resume, fmt_for=fmt_for), tt),
                          tt, p2, by_name,
                          est, args.chunk)
            log("  %-18s %8s/h  wall %8s  cost %8s" % (tt["type"], usd(p2), fmt_dur(e2["wall_s"]), usd(e2["cost"])),
                stamp=False)
    return 0


def cmd_cleanup(args):
    api = Api(load_creds(args.creds))
    ours = [i for i in list_instances(api) if is_ours(i) and i.get("status") not in GONE_STATES]
    if not ours:
        log("no summit-film instance exists")
    for i in ours:
        log("summit-film instance: %s %s %s %s (%s/h)" % (i.get("hostname"), i.get("instance_type"), i.get("status"),
                                                        i.get("location"), i.get("price_per_hour")))
    if args.dry_run:
        log("dry run: nothing deleted")
        return 0
    alive = delete_and_confirm(api, ours) if ours else []
    n = delete_leftover_volumes(api, PREFIX)
    left = [i for i in list_instances(api) if is_ours(i) and i.get("status") not in GONE_STATES]
    vols = [v for v in api.get("/volumes") or [] if (v.get("name") or "").startswith(PREFIX)
            and v.get("status") not in ("deleted",)]
    if alive or left or vols:
        log("!!! still present: instances %s, volumes %s -- retry `cleanup` or delete them in the console" % (
            [i.get("hostname") for i in left] or alive, [v.get("name") for v in vols]))
        return 3
    log("confirmed via the API: no summit-film instance or volume is left (%d volume(s) removed)" % n)
    now = time.time()

    def close_runs(d):
        for r in d["runs"].values():
            if not r.get("finished"):
                for it in (r.get("instances") or {}).values():
                    if not it.get("end"):
                        it["end"] = now
                r["finished"] = True
                r["teardown_reason"] = r.get("teardown_reason") or "cleanup"
                r["spend_usd"] = round(run_spend(r, now), 4)
    ledger_update(close_runs)
    if os.path.isdir(RUNS):
        for d in sorted(os.listdir(RUNS)):
            sp = state_path(os.path.join(RUNS, d))
            if os.path.isfile(sp):
                try:
                    st = load_state(os.path.join(RUNS, d))
                    if not st.get("finished"):
                        st["finished"] = True
                        st["teardown_reason"] = "cleanup"
                        save_json(sp, st)
                except (OSError, ValueError):
                    pass
    _, spent, _ = ledger_summary()
    log("film ledger: %s spent" % usd(spent))
    return 0


def cmd_status(args):
    api = Api(load_creds(args.creds))
    ours = [i for i in list_instances(api) if is_ours(i) and i.get("status") not in GONE_STATES]
    if not ours:
        log("no summit-film instance is running")
    for i in ours:
        log("%s %s %s %s %s/h created %s" % (i.get("hostname"), i.get("instance_type"), i.get("status"),
                                            i.get("location"), i.get("price_per_hour"), i.get("created_at")))
    led, spent, open_runs = ledger_summary()
    log("film ledger %s: %s counted against the %s cap (full 10-min blocks; elapsed time: %s)" % (
        LEDGER, usd(spent), usd(float(led["cap_usd"])), usd(sum(run_spend(r) for r in led["runs"].values()))))
    for rid, r in sorted(led["runs"].items()):
        log("  %s %-24s %-17s %s%s elapsed %s blocks %s  %s" % (
            rid, ",".join(r.get("shots", []))[:24], r.get("gpu", ""), "spot " if r.get("spot") else "",
            "" if r.get("finished") else "(NOT finished)", usd(run_spend(r)), usd(run_spend(r, committed=True)),
            r.get("teardown_reason", "")), stamp=False)
    try:
        b = api.get("/balance")
        log("Verda balance: %.2f %s" % (float(b.get("amount", 0)), (b.get("currency") or "").upper()))
    except ApiError:
        pass
    return 0


def cmd_reap(args):
    """Detached watchdog: deletes this run's instances if the runner dies or the deadline passes."""
    api = Api(load_creds(args.creds))
    while True:
        try:
            st = load_state(args.run_dir)
        except (OSError, ValueError):
            time.sleep(10)
            continue
        if st.get("finished"):
            log("reaper: run finished, exiting")
            return 0
        try:
            os.kill(int(st["pid"]), 0)
            runner_alive = True
        except (OSError, ValueError, KeyError):
            runner_alive = False
        if not runner_alive or time.time() > float(st.get("deadline", 0)):
            reason = "runner process gone" if not runner_alive else "deadline passed"
            log("reaper: %s, deleting run %s" % (reason, st.get("run_id")))
            fleet = Fleet.from_state(api, args.run_dir, st)
            return 0 if not fleet.teardown("reaper: " + reason) else 3
        time.sleep(10)


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="verda_run.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--creds", default=CREDS_DEFAULT, help="credentials file (KEY=VALUE or JSON)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("keys", help="create + register the dedicated SSH key")
    c = sub.add_parser("check", help="auth, balance, ledger, GPU prices/availability, instances, packages")
    c.add_argument("--probe", action="store_true", help="also open each package in local Blender (no render)")
    c.add_argument("--all", action="store_true", help="list every GPU type")

    def plan_args(p):
        p.add_argument("--shots", nargs="*", help="10 14 ... or smoke (default: every package except smoke)")
        p.add_argument("--gpu", default="auto", help="Verda instance type, e.g. 8RTX6000ADA.80V, or auto")
        p.add_argument("--gpus", type=int, default=8, help="with --gpu auto: GPUs per instance (default 8)")
        p.add_argument("--count", type=int, default=1, help="number of instances")
        p.add_argument("--spot", action="store_true", help="spot instances (half price, can be evicted)")
        p.add_argument("--location", help="FIN-01 / FIN-02 / FIN-03 (default: cheapest available)")
        p.add_argument("--spf", type=float, help="assumed seconds per frame on one RTX 6000 Ada (all shots)")
        p.add_argument("--chunk", type=int, default=4, help="frames per Blender process")
        p.add_argument("--png", nargs="*", metavar="SHOT", help="download these shots as PNG (default: JPEG q95 4:4:4)")
        for k, v in EST.items():
            p.add_argument("--" + k.replace("_", "-"), dest=k, type=float, default=None,
                           help=argparse.SUPPRESS if k == "billing_block_min" else "default %g" % v)

    e = sub.add_parser("estimate", help="wall time + cost of a run")
    plan_args(e)
    e.add_argument("--frames", type=int, help="hypothetical: N frames instead of packages")
    e.add_argument("--gb", type=float, default=2.0, help="hypothetical: package GB to upload in total")
    e.add_argument("--packages", type=int, default=10, help="hypothetical: number of shot packages")
    r = sub.add_parser("run", help="provision, render, download, verify, delete")
    plan_args(r)
    r.add_argument("--budget-usd", type=float, help="REQUIRED: this run's maximum spend in USD")
    r.add_argument("--max-hours", type=float, help="hard wall-clock limit (default 1.6 x estimate + 0.5 h)")
    r.add_argument("--samples", type=int, help="override Cycles samples")
    r.add_argument("--res-pct", type=int, default=100, help="resolution percentage (100 for finals)")
    r.add_argument("--jpeg-quality", type=int, default=95, help="JPEG quality of downloaded frames (4:4:4)")
    r.add_argument("--image", help="OS image type (default: newest Ubuntu 24.04 + CUDA)")
    r.add_argument("--disk-gb", type=int, default=100)
    r.add_argument("--boot-timeout-min", type=float, default=20)
    r.add_argument("--poll", type=float, default=10, help="seconds between progress polls")
    r.add_argument("--sync-every", type=float, default=45, help="seconds between frame downloads")
    r.add_argument("--no-projection-abort", action="store_true",
                   help="keep going even if measured speed projects past the limit (the watchdog still applies)")
    r.add_argument("--spot-retries", type=int, default=2, help="with --spot: new instances after evictions")
    r.add_argument("--note", help="free text stored in the ledger")
    r.add_argument("--dry-run", action="store_true", help="plan, estimate, pick location/image; create nothing")
    r.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    cl = sub.add_parser("cleanup", help="delete every summit-film-* instance and volume, confirmed")
    cl.add_argument("--dry-run", action="store_true")
    sub.add_parser("status", help="running summit-film instances + spend ledger")
    rp = sub.add_parser("reap", help=argparse.SUPPRESS)
    rp.add_argument("--run-dir", required=True)
    args = ap.parse_args(argv)
    try:
        return {"keys": cmd_keys, "check": cmd_check, "estimate": cmd_estimate, "run": cmd_run,
                "cleanup": cmd_cleanup, "status": cmd_status, "reap": cmd_reap}[args.cmd](args)
    except Refused as e:
        log("REFUSED: %s" % e)
        return 2
    except ApiError as e:
        log("API error: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())

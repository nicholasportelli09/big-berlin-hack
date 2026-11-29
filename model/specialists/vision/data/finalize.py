"""Turn the stored photos + the local models' answers into labels, a creator-grouped split and the manifests.

Inputs (in <VISION_DATA>): downloads.jsonl, vlm.jsonl (label_vlm.py; rows with id 'cal:*' are the team's
eye-checked photos, the calibration set). Per photo:
  1. Filters: a real photograph, mountain terrain, no person as the main subject (0.8B yes/no).
  2. Class (exactly one, the model lane's names): the class it was collected as, kept only when the local models
     confirm it. Confidence = Bayes on odds: the source prior (Commons category > Commons search > Openverse)
     x a likelihood ratio from the models' P(yes), calibrated per class on the eye-checked photos
     x a keyword ratio (the class named in title / description / tags / categories). 'none' photos must pass a
     no-hazard check: the 2B's P(yes) for every hazard stays below what eye-checked no-hazard photos show.
     Photos below --min-conf or failing a check are 'unclear' and left out of manifest.csv / manifest.jsonl.
  3. Conditions with a confidence: season (EXIF month, hemisphere-aware > text > model), weather and visibility
     (text, image brightness, model), viewpoint (model).
  4. Split: about 15 % test, whole source groups only. A group = one creator (names normalised across
     Commons / Flickr / Geograph), merged with any other group holding a near-duplicate photo (pHash <= 10).
Outputs: <VISION_DATA>/manifest.csv (the model lane's columns + source), manifest_train.csv, manifest_test.csv,
manifest.jsonl (kept photos, every field), all_photos.jsonl (every stored photo with its status), and in git:
model/specialists/vision/data/summary.json + SUMMARY.md (counts only).
Run: python3 -I model/specialists/vision/data/finalize.py [--min-conf 0.8] [--keep-positives 0.9] [--test-frac 0.15]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import taxonomy as T  # noqa: E402

HAZARDS = [c for c in T.CLASSES if c != "none"]
CALIBRATED = ["crevasse", "serac_icefall", "cornice", "avalanche_debris", "rockfall"]
KW = {
    "crevasse": r"crevass|gletscherspalt|\bspalte|bergschrund|rimaye|crepacci|grieta|schrund|snow ?bridge|schneebrücke",
    "serac_icefall": r"s[ée]rac|icefall|ice ?fall|eisbruch|gletscherbruch|hanging glacier|hängegletscher|ice cliff|"
                     r"seracc|eisturm",
    "cornice": r"cornice|corniche|wächte|wechte|cornisa|cornich",
    "avalanche_debris": r"avalanch|lawine|valanga|lavina|lawinen|schneebrett|slab|alud",
    "rockfall": r"rock ?fall|rockslide|steinschlag|felssturz|bergsturz|[ée]boulement|fallen rock|felsabbruch|frana|"
                r"rock ?slide|landslide",
    "glacier_stream": r"moulin|supraglacial|gletscherbach|melt ?water|glacial (stream|river)|bédière|gletschermühle|"
                      r"glacier (stream|river)|gletschertor",
    "whiteout_fog": r"\bfog|\bmist|nebel|whiteout|brouillard|nebbia|\bcloud|blizzard|schneesturm|snowstorm",
    "loose_moraine": r"moraine|moräne|scree|geröll|talus|[ée]boulis|ghiaion|schutthalde|rubble",
    "wet_snow_glide": r"glide|gleitschnee|fischmaul|schneegleit",
    "slip_hard_snow_ice": r"ice slope|icy|blue ice|blankeis|ice face|eisflanke|firnflanke|n[ée]v[ée]|hard snow|"
                          r"eiswand|north face|nordwand",
}


MOUNTAIN_TEXT = (r"mountain|\bmount\b|\bmt\b|\balp|glacier|summit|\bpeak|ridge|\bski|\bhut\b|\bberg|gipfel|"
                 r"gletscher|montagne|sommet|\bmonte\b|\bfell\b|munro|climb|\bhike|hiking|trek|col de|pass\b")


# Rules from the eye check of 29 Nov (86 photos): old prints, views from the air, place names, penitentes.
HISTORIC = re.compile(r"black[- ]and[- ]white|sepia|monochrome|\b1[89]\d\d photographs|historic|vintage|old photograph|"
                      r"photochrom|glass plate|lantern slide|daguerr|albumen|tairraz|vittorio sella|\bsella, vittorio", re.I)
AERIAL = re.compile(r"\baerial|from the air|from a plane|airplane|aeroplane|plane window|flight over|flying over|"
                    r"luftbild|luftaufnahme|vue a[ée]rienne|veduta aerea|from above|drone|satellite", re.I)
EXCLUDE = {   # class -> text that means the photo is something else
    "loose_moraine": re.compile(r"moraine lake|lake moraine", re.I),
    "serac_icefall": re.compile(r"penitent|büßerschnee|büsserschnee|nieve penitente", re.I),
}
EXCLUDE_CREATORS = {"superadrianme"}   # watermarks every photo
EXCLUDE_QUERIES = {   # (class, query) -> why: eye check of kept photos from that query
    ("none", "zermatt"): "the 'zermatt' query is mostly town streets and hotels (eye check: 15 of 25 right)",
}
STRONG_TEXT_ONLY = {"crevasse"}        # models cannot tell a crevasse from a glacier view: the title must name it


def strong_text(r: dict) -> str:
    """Title, description and tags (not the categories of a whole category tree)."""
    return " ".join([r.get("title", ""), r.get("description", ""), " ".join(r.get("tags", []))])


_TINT: dict = {}


def tint(r: dict) -> dict:
    """Old sepia / toned prints: low saturation with almost every coloured pixel in the orange-brown hues."""
    if r["id"] in _TINT:
        return _TINT[r["id"]]
    from PIL import Image
    with Image.open(C.ROOT / r["file"]) as im:
        hsv = np.asarray(im.convert("RGB").resize((64, 64)).convert("HSV"), dtype=np.float32) / 255.0
    h, sat = hsv[..., 0].ravel(), hsv[..., 1].ravel()
    coloured = sat > 0.06
    share_warm = float(((h > 0.03) & (h < 0.17))[coloured].mean()) if coloured.any() else 0.0
    out = {"sat": round(float(sat.mean()), 3), "warm": round(share_warm, 3),
           "sepia": bool(sat.mean() < 0.3 and coloured.mean() > 0.3 and share_warm > 0.9)}
    _TINT[r["id"]] = out
    return out


def text_verdict(r: dict) -> str | None:
    """'dropped:<why>' or 'unclear:<why>' when the text alone settles it (no need to ask the models), else None."""
    cls = T.cls_name(r["query_class"])
    if (r.get("creator") or "").lower() in EXCLUDE_CREATORS:
        return "dropped:creator watermarks photos"
    if (cls, r.get("query")) in EXCLUDE_QUERIES:
        return "dropped:" + EXCLUDE_QUERIES[(cls, r.get("query"))]
    m = re.match(r"(\d{4})", r.get("date_taken") or "")
    if (m and 1800 < int(m.group(1)) < 1960) or HISTORIC.search(text_of(r)):
        return "dropped:historic print"
    if AERIAL.search(strong_text(r)):
        return "dropped:view from the air"
    if cls in EXCLUDE and EXCLUDE[cls].search(strong_text(r)):
        return f"dropped:text says it is not {cls}"
    if cls in STRONG_TEXT_ONLY and not re.search(KW[cls], strong_text(r), re.I):
        return f"unclear:{cls} not named in title, description or tags"
    return None


def named(r: dict) -> bool:
    """Title, description or tags name the class the photo was collected as (none: no hazard named)."""
    cls = T.cls_name(r["query_class"])
    if cls == "none":
        return not any(re.search(KW[k], strong_text(r), re.I) for k in CALIBRATED)
    return bool(re.search(KW[cls], strong_text(r), re.I))


def eye_checks() -> dict[str, dict]:
    path = C.ROOT / "eye_check.csv"
    if not path.exists():
        return {}
    with path.open() as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def text_of(r: dict) -> str:
    return " ".join([r.get("title", ""), r.get("description", ""), " ".join(r.get("tags", [])),
                     " ".join(r.get("categories", []))])


# ---------------------------------------------------------------- calibration

class Calibration:
    """Per-class score distributions on the team's eye-checked photos (positives = that class, negatives = the rest)."""

    def __init__(self, cal_rows: list[dict]):
        self.n = len(cal_rows)
        self.pos, self.neg = defaultdict(list), defaultdict(list)
        self.none_pos, self.none_neg = [], []
        self.q = {}
        for r in cal_rows:
            a = r["answers"]
            for k in HAZARDS:
                if k in a["2B"] and k in a["0.8B"]:
                    s = (a["2B"][k] + a["0.8B"][k]) / 2
                    (self.pos if r["class_asked"] == k else self.neg)[k].append(s)
        pooled = sorted(s for k in CALIBRATED for s in self.pos[k])
        for k in HAZARDS:
            if k not in CALIBRATED:
                self.pos[k] = pooled   # no eye-checked photos of this class: borrow the pooled positives
        for k in HAZARDS:
            self.pos[k], self.neg[k] = sorted(self.pos[k]), sorted(self.neg[k])
        # no-hazard check: per (model, hazard) 90th percentile of P(yes) on eye-checked no-hazard photos
        none_rows = [r for r in cal_rows if r["class_asked"] == "none"]
        for m in ("2B", "0.8B"):
            for k in HAZARDS:
                vals = [r["answers"][m].get(k, 0.5) for r in none_rows]
                self.q[(m, k)] = max(float(np.percentile(vals, 90)), 0.05) if vals else 0.5
        for r in cal_rows:
            sc = self.none_score(r["answers"])
            (self.none_pos if r["class_asked"] == "none" else self.none_neg).append(sc)
        self.none_pos.sort()
        self.none_neg.sort()
        self.none_t = float(np.percentile(self.none_pos, 100 * self.none_keep)) if self.none_pos else 1.0

    @staticmethod
    def none_value(answers: dict, k: str) -> tuple[str, float]:
        """The answer the no-hazard check uses for hazard k: the 2B for the five main hazards, the 0.8B for the rest
        (photos labelled before 29 Nov 08:20 have the 2B for all ten)."""
        m = "2B" if k in CALIBRATED else "0.8B"
        if k not in answers.get(m, {}):
            m = "0.8B" if m == "2B" else "2B"
        return m, answers.get(m, {}).get(k, 0.5)

    def none_score(self, answers: dict) -> float:
        out = 0.0
        for k in HAZARDS:
            m, v = self.none_value(answers, k)
            out = max(out, v / self.q[(m, k)])
        return out

    def none_top(self, answers: dict) -> str:
        return max(HAZARDS, key=lambda k: self.none_value(answers, k)[1] / self.q[(self.none_value(answers, k)[0], k)])

    @staticmethod
    def surv(xs: list[float], s: float) -> float:
        """(1 + #x >= s) / (2 + n): smoothed share of the distribution at or above s."""
        return (1 + len(xs) - bisect_left(xs, s)) / (2 + len(xs))

    @staticmethod
    def cdf(xs: list[float], s: float) -> float:
        return (1 + bisect_left(xs, s + 1e-12)) / (2 + len(xs))

    def lr_class(self, k: str, s: float) -> float:
        return self.surv(self.pos[k], s) / self.surv(self.neg[k], s)

    def lr_none(self, score: float) -> float:
        return self.cdf(self.none_pos, score) / self.cdf(self.none_neg, score)

    keep_pct = 20     # set from --keep-positives
    none_keep = 0.9   # set from --none-keep (eye check 29 Nov: 8 of 12 photos the 80 % check left out were fine)

    def threshold(self, k: str) -> float:
        """Lowest score that keeps (100 - keep_pct) % of the eye-checked positives."""
        xs = self.pos[k]
        return float(np.percentile(xs, self.keep_pct)) if xs else 0.5

    def report(self) -> dict:
        out = {"photos": self.n, "classes": {}}
        for k in HAZARDS:
            t = self.threshold(k)
            out["classes"][k] = {"eye_checked": k in CALIBRATED, "threshold": round(t, 3),
                                 "keeps_positives": round(self.surv(self.pos[k], t), 2) if k in CALIBRATED else None,
                                 "passes_negatives": round(self.surv(self.neg[k], t), 2)}
        out["none_check"] = {"threshold": round(self.none_t, 3),
                             "keeps_no_hazard": round(self.cdf(self.none_pos, self.none_t), 2),
                             "passes_hazard_photos": round(self.cdf(self.none_neg, self.none_t), 2)}
        return out


def odds(p: float) -> float:
    p = min(max(p, 0.01), 0.99)
    return p / (1 - p)


def prob(o: float) -> float:
    return o / (1 + o)


# ---------------------------------------------------------------- labels

def label(r: dict, v: dict | None, cal: Calibration, min_conf: float, eye: dict | None = None) -> dict:
    cls = T.cls_name(r["query_class"])
    out = {"class": cls, "status": "keep", "why": ""}
    if eye:   # an eye-check verdict overrides everything else
        verdict = eye["verdict"]
        if verdict == "agree":
            return {**out, "eye_checked": "agree", "conf": 1.0, "why": "eye check: agree"}
        if verdict.startswith("relabel:"):
            return {**out, "class": verdict.split(":", 1)[1], "eye_checked": "relabel", "conf": 1.0,
                    "why": f"eye check: {eye.get('note', '')}"}
        return {**out, "status": "dropped", "eye_checked": verdict, "why": f"eye check {verdict}: {eye.get('note', '')}"}
    why = text_verdict(r)
    if why:
        return {**out, "status": "unclear" if why.startswith("unclear:") else "dropped", "why": why.split(":", 1)[1]}
    if v is None:
        return {**out, "status": "unlabelled", "why": "no model answers yet"}
    a8, a2 = v["answers"]["0.8B"], v["answers"]["2B"]
    if a8.get("photo", 1) < 0.5:
        return {**out, "status": "dropped", "why": f"not a photograph (p={a8.get('photo')})"}
    if a8.get("mountain", 1) < 0.5 and not (cls == "whiteout_fog" and re.search(MOUNTAIN_TEXT, text_of(r), re.I)):
        # (a whiteout hides the terrain: there the text has to say it is a mountain photo)
        return {**out, "status": "dropped", "why": f"no mountain terrain (p={a8.get('mountain')})"}
    if a8.get("person", 0) >= 0.5:
        return {**out, "status": "dropped", "why": f"a person is the main subject (p={a8.get('person')})"}
    text = text_of(r)
    kw = {k: bool(re.search(rx, text, re.I)) for k, rx in KW.items()}
    prior = r.get("prior", 0.4)
    if cls == "none":
        score = cal.none_score(v["answers"])
        hazard_words = [k for k in CALIBRATED if kw[k]]
        o = odds(max(prior, 0.6)) * cal.lr_none(score) * (0.3 if hazard_words else 1.0)
        conf = prob(o)
        out.update(conf=round(conf, 3), model_score=round(score, 3), keyword=hazard_words)
        if score > cal.none_t:
            top = cal.none_top(v["answers"])
            return {**out, "status": "unclear", "why": f"no-hazard check failed (looks like {top})"}
    else:
        s = (a2.get(cls, 0.5) + a8.get(cls, 0.5)) / 2
        o = odds(prior) * cal.lr_class(cls, s) * (2.0 if kw[cls] else 0.6)
        conf = prob(o)
        out.update(conf=round(conf, 3), model_score=round(s, 3), keyword=kw[cls])
        if s < cal.threshold(cls):
            return {**out, "status": "unclear", "why": f"models do not confirm {cls} ({s:.2f} < {cal.threshold(cls):.2f})"}
    if conf < min_conf:
        return {**out, "status": "unclear", "why": f"confidence {conf:.2f} < {min_conf}"}
    vp = a8.get("viewpoint") or {}
    if vp.get("aerial", 0) >= 0.6:
        return {**out, "status": "dropped", "why": f"view from the air (model p={vp['aerial']})"}
    if tint(r)["sepia"]:
        return {**out, "status": "dropped", "why": "historic print (sepia tint)"}
    return out


def argmax(d: dict) -> tuple[str | None, float]:
    if not d:
        return None, 0.0
    k = max(d, key=d.get)
    return k, d[k]


def conditions(r: dict, v: dict | None, cls: str) -> dict:
    text = " ".join([r.get("title", ""), r.get("description", ""), " ".join(r.get("tags", [])),
                     " ".join(c for c in r.get("categories", []) if not re.search(r"taken on|photographs taken", c))])
    a8 = v["answers"]["0.8B"] if v else {}
    a2 = v["answers"]["2B"] if v else {}
    out = {}
    # season
    m = re.match(r"(\d{4})[-:](\d{2})", r.get("date_taken") or "")
    words = T.words(text, T.SEASON_WORDS)
    if m and 1 <= int(m.group(2)) <= 12 and 1950 < int(m.group(1)) < 2030:
        out["season"] = {"value": T.season_from_month(int(m.group(2)), r.get("lat")), "conf": 0.85,
                         "from": "date taken"}
    elif len(words) == 1:
        out["season"] = {"value": words[0], "conf": 0.65, "from": "text"}
    else:
        k, p = argmax(a8.get("season", {}))
        out["season"] = {"value": k, "conf": round(0.25 + 0.4 * p, 2), "from": "model"} if k else \
            {"value": None, "conf": 0.0, "from": None}
    # weather
    words = T.words(text, T.WEATHER_WORDS)
    k, p = argmax(a2.get("weather") or a8.get("weather", {}))
    if cls == "whiteout_fog" and not set(words) & {"snowfall", "storm", "wind_blown_snow"}:
        words = ["fog"]
    if len(words) >= 1:
        val = words[0]
        out["weather"] = {"value": val, "conf": 0.8 if k == val else 0.65, "from": "text"}
    elif k:
        out["weather"] = {"value": k, "conf": round(0.25 + 0.5 * p, 2), "from": "model"}
    else:
        out["weather"] = {"value": None, "conf": 0.0, "from": None}
    # visibility
    words = T.words(text, T.VISIBILITY_WORDS)
    k, p = argmax(a2.get("visibility") or a8.get("visibility", {}))
    merge = {"dusk": "dusk_night", "night": "dusk_night"}
    if r.get("lum_mean", 128) < 40:
        out["visibility"] = {"value": "dusk_night", "conf": 0.8, "from": "image brightness"}
    elif cls == "whiteout_fog":
        out["visibility"] = {"value": "whiteout" if "whiteout" in words or k == "whiteout" else "fog", "conf": 0.7,
                             "from": "class"}
    elif words:
        val = merge.get(words[0], words[0])
        out["visibility"] = {"value": val, "conf": 0.7, "from": "text"}
    elif k:
        out["visibility"] = {"value": merge.get(k, k), "conf": round(0.25 + 0.5 * p, 2), "from": "model"}
    else:
        out["visibility"] = {"value": None, "conf": 0.0, "from": None}
    k, p = argmax(a8.get("viewpoint", {}))
    out["viewpoint"] = {"value": k, "conf": round(0.25 + 0.5 * p, 2), "from": "model"} if k else \
        {"value": None, "conf": 0.0, "from": None}
    return out


# ---------------------------------------------------------------- split

def creator_norm(r: dict) -> str:
    c = (r.get("creator") or "").lower()
    c = re.sub(r"\bfrom\b.*$", "", c)            # 'McKay Savage from London, UK'
    c = re.sub(r"\(.*?\)|\bat [a-z ]+wikipedia\b|\buser:|\btalk\b", " ", c)
    c = re.sub(r"[^a-z0-9]+", "", c)
    return c or ("anon-" + r["id"])


def groups(rows: list[dict]) -> dict[str, str]:
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    keys = {r["id"]: "src:" + creator_norm(r) for r in rows}
    for k in keys.values():
        find(k)
    ph = np.array([int(r["phash"], 16) for r in rows], dtype=np.uint64)
    for i, r in enumerate(rows):   # reposts of one photo by different accounts end up in one group
        d = np.bitwise_count(ph[i + 1:] ^ ph[i])
        for j in np.nonzero(d <= 10)[0]:
            union(keys[r["id"]], keys[rows[i + 1 + int(j)]["id"]])
    return {i: find(k) for i, k in keys.items()}


def team_sides() -> dict[str, str]:
    """Creator -> side in the team's eye-checked set (vision/hazard-photos: train / val), so that a merged
    export keeps every creator on one side."""
    out = {}
    for r in C.read_jsonl(C.REPO / "vision" / "hazard-photos" / "manifest.jsonl"):
        k = creator_norm({"creator": r.get("author", ""), "id": r.get("id", "")})
        side = "test" if r.get("split") == "val" else "train"
        out[k] = "train" if out.get(k, side) != side else side   # on both sides there: train
    return out


def split(rows: list[dict], frac: float) -> dict[str, str]:
    gid = groups(rows)
    members = defaultdict(list)
    for r in rows:
        members[gid[r["id"]]].append(r)
    total = Counter(r["label"]["class"] for r in rows)
    test, out = Counter(), {}
    team = team_sides()
    order = sorted(members, key=lambda g: hashlib.sha256(g.encode()).hexdigest())
    forced = {g: team[creator_norm(r)] for g in order for r in members[g] if creator_norm(r) in team}
    for g in order:   # creators the team already put on a side go to that side first
        if forced.get(g) == "test":
            test.update(Counter(r["label"]["class"] for r in members[g]))
    cap = max(6, int(0.02 * len(rows)))
    for g in order:
        rs = members[g]
        n = Counter(r["label"]["class"] for r in rs)
        fits = len(rs) <= cap and all(test[c] + k <= frac * total[c] + 1 for c, k in n.items())
        side = forced[g] if g in forced else ("test" if fits else "train")
        if g in forced:
            fits = False   # already counted above
        if fits:
            test.update(n)
        for r in rs:
            out[r["id"]] = side
    return out, gid


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-conf", type=float, default=0.8)
    ap.add_argument("--keep-positives", type=float, default=0.9,
                    help="model-score floor per class: keep this share of the eye-checked photos of that class")
    ap.add_argument("--none-keep", type=float, default=0.9,
                    help="no-hazard check: keep this share of the eye-checked no-hazard photos")
    ap.add_argument("--test-frac", type=float, default=0.15)
    a = ap.parse_args()
    photos = C.read_jsonl(C.DOWNLOADS)
    vlm = {}
    for v in C.read_jsonl(C.VLM):   # verify rows + later condition rows: merge the answers per photo
        if v["id"] in vlm:
            for m, ans in v["answers"].items():
                vlm[v["id"]]["answers"].setdefault(m, {}).update(ans)
        else:
            vlm[v["id"]] = v
    cal_rows = [v for k, v in vlm.items() if k.startswith("cal:")]
    Calibration.keep_pct = round(100 * (1 - a.keep_positives))
    Calibration.none_keep = a.none_keep
    cal = Calibration(cal_rows)
    rows = []
    eye = eye_checks()
    for r in photos:
        v = vlm.get(r["id"])
        lab = label(r, v, cal, a.min_conf, eye.get(r["id"]))
        r = {**r, "label": lab, "conditions": conditions(r, v, lab["class"])}
        rows.append(r)
    kept = [r for r in rows if r["label"]["status"] == "keep"]
    sides, gid = split(kept, a.test_frac) if kept else ({}, {})
    for r in kept:
        r["split"], r["source_group"] = sides[r["id"]], gid[r["id"]]
    # manifests
    cols = ["file", "class", "title", "author", "licence", "licence_url", "source_page_url", "notes", "source"]

    def csv_row(r):
        cd = r["conditions"]
        note = (f"{r['query_kind']} '{r['query']}' ({r['source']}); conf {r['label']['conf']:.2f}; "
                f"season {cd['season']['value']}, weather {cd['weather']['value']}, visibility "
                f"{cd['visibility']['value']}, view {cd['viewpoint']['value']}; resized to max 1024 px, JPEG")
        return {"file": r["file"], "class": r["label"]["class"], "title": r["title"], "author": r["creator"],
                "licence": r["licence"], "licence_url": r["licence_url"], "source_page_url": r["page_url"],
                "notes": note, "source": r["source_group"]}

    for name, subset in (("manifest.csv", kept), ("manifest_train.csv", [r for r in kept if r["split"] == "train"]),
                         ("manifest_test.csv", [r for r in kept if r["split"] == "test"])):
        tmp = C.ROOT / (name + ".tmp")
        with tmp.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in subset:
                w.writerow(csv_row(r))
        tmp.replace(C.ROOT / name)
    slim = lambda r: {k: v for k, v in r.items() if k not in ("fields_matched",)}  # noqa: E731
    C.write_jsonl_atomic(C.MANIFEST, [slim(r) for r in kept])
    C.write_jsonl_atomic(C.ROOT / "all_photos.jsonl",
                         [{"id": r["id"], "file": r["file"], "query_class": r["query_class"], **r["label"]} for r in rows])
    summary = summarize(rows, kept, cal)
    (C.HERE / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    (C.HERE / "SUMMARY.md").write_text(markdown(summary))
    print(json.dumps({k: summary[k] for k in ("photos_stored", "kept", "by_status", "split")}, ensure_ascii=False))
    return 0


def summarize(rows, kept, cal) -> dict:
    def cnt(key):
        return dict(Counter(key(r) for r in kept).most_common())

    def cond(name):
        return cnt(lambda r: r["conditions"][name]["value"] or "unknown")

    per_class_split = defaultdict(Counter)
    for r in kept:
        per_class_split[r["label"]["class"]][r["split"]] += 1
    test_groups = {r["source_group"] for r in kept if r["split"] == "test"}
    train_groups = {r["source_group"] for r in kept if r["split"] == "train"}
    return {
        "at": C.now_iso(),
        "manifest": str(C.ROOT / "manifest.csv").replace(str(Path.home()), "~"),   # no home path in git
        "photos_stored": len(rows),
        "kept": len(kept),
        "by_status": dict(Counter(r["label"]["status"] for r in rows)),
        "class": {c: dict(per_class_split[c]) for c in T.CLASSES},
        "season": cond("season"), "weather": cond("weather"), "visibility": cond("visibility"),
        "viewpoint": cond("viewpoint"),
        "class_x_season": {c: dict(Counter(r["conditions"]["season"]["value"] or "unknown" for r in kept
                                           if r["label"]["class"] == c)) for c in T.CLASSES},
        "class_x_visibility": {c: dict(Counter(r["conditions"]["visibility"]["value"] or "unknown" for r in kept
                                               if r["label"]["class"] == c)) for c in T.CLASSES},
        "licence": cnt(lambda r: r["licence_code"]),
        "source": cnt(lambda r: r["source"]),
        "found_by": cnt(lambda r: r["query_kind"]),
        "split": {"train": sum(r["split"] == "train" for r in kept), "test": sum(r["split"] == "test" for r in kept),
                  "source_groups_train": len(train_groups), "source_groups_test": len(test_groups),
                  "groups_in_both": len(train_groups & test_groups)},
        "confidence": {"median": float(np.median([r["label"]["conf"] for r in kept])) if kept else None,
                       ">=0.8": sum(r["label"]["conf"] >= 0.8 for r in kept)},
        "unclear_or_dropped_reasons": dict(Counter(re.sub(r"\(.*", "", r["label"]["why"]).strip()
                                                   for r in rows if r["label"]["status"] != "keep").most_common(12)),
        "rejected_before_storing": dict(Counter(x["reason"] for x in C.read_jsonl(C.REJECTS)).most_common()),
        "calibration": cal.report(),
        "eye_check": eye_report(),
        "unlabelled_pool": pool(rows),
    }


def pool(rows) -> dict:
    """Stored photos still waiting for the models, per class: how many, and how many name their class in text."""
    out = defaultdict(Counter)
    for r in rows:
        if r["label"]["status"] == "unlabelled":
            c = r["label"]["class"]
            out[c]["photos"] += 1
            out[c]["named"] += named(r)
    return {c: dict(out[c]) for c in T.CLASSES if c in out}


def eye_report() -> dict:
    """Label precision per claimed class on the eye-checked sample of KEPT photos: agree / (agree + disagree +
    relabel); 'strict' also counts unsure (old prints, unclear views) as wrong. Samples of photos the rules left
    out ('unclear') are reported apart: the share that was right after all."""
    per, left_out = defaultdict(Counter), defaultdict(Counter)
    for e in eye_checks().values():
        (left_out if e.get("sample") == "unclear" else per)[e["claimed"]][e["verdict"].split(":")[0]] += 1
    out = {}
    for c, n in per.items():
        judged = n["agree"] + n["disagree"] + n["relabel"]
        out[c] = {"checked": sum(n.values()), **dict(n),
                  "precision": round(n["agree"] / judged, 2) if judged else None,
                  "strict": round(n["agree"] / sum(n.values()), 2)}
    for c, n in left_out.items():
        out[f"{c} (left out by the rules)"] = {"checked": sum(n.values()), **dict(n),
                                               "right_after_all": round(n["agree"] / sum(n.values()), 2)}
    return out


def markdown(s: dict) -> str:
    L = [f"# Mountain-hazard photo set: summary ({s['at']})", "",
         f"Manifest: `{s['manifest']}` (images in `images/`, outside git). {s['kept']} photos kept of "
         f"{s['photos_stored']} stored; status {s['by_status']}.", "",
         "| class | train | test |", "|---|---|---|"]
    for c, d in s["class"].items():
        L.append(f"| {c} | {d.get('train', 0)} | {d.get('test', 0)} |")
    L += ["", f"Split: {s['split']}", ""]
    for k in ("season", "weather", "visibility", "viewpoint", "licence", "source", "found_by"):
        L.append(f"- **{k}**: " + ", ".join(f"{a} {b}" for a, b in s[k].items()))
    L += ["", f"Confidence: {s['confidence']}", "", "Calibration on the team's eye-checked photos:", "",
          "```", json.dumps(s["calibration"], indent=1), "```", "",
          "Eye check (sample of kept photos; precision = agree / judged, strict also counts unsure as wrong):", "",
          "```", json.dumps(s["eye_check"], indent=1), "```", "",
          f"Waiting for labelling (stored, not yet asked): {s['unlabelled_pool']}", "",
          f"Not kept (after storing): {s['unclear_or_dropped_reasons']}", "",
          f"Skipped before storing: {s['rejected_before_storing']}", ""]
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())

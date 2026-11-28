"""Collect openly licensed hazard photos from Wikimedia Commons.

Step 1 (search):   python3 data/vision/collect_commons.py search   -> data/vision/candidates.jsonl
Step 2 (download): python3 data/vision/collect_commons.py download -> data/vision/raw/<class>/<id>.jpg
Then every photo is checked by eye (contact sheets), and build_split.py writes the final set.

Only Public domain, CC0, CC BY and CC BY-SA files are kept. The User-Agent names the public repo as contact,
as Wikimedia's policy asks (agreed by the team on 28 Nov).
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image

UA = "SummitHazardDataset/0.3 (https://github.com/nicholasportelli09/big-berlin-hack)"
API = "https://commons.wikimedia.org/w/api.php"
HERE = Path(__file__).resolve().parent
CAND = HERE / "candidates.jsonl"
RAW = HERE / "raw"

# class -> (categories, search terms). Search runs in the File namespace, bitmaps only.
CLASSES = {
    "crevasse": (
        ["Crevasses", "Crevasses in Switzerland", "Crevasses in Austria", "Crevasses in France", "Crevasses in Italy"],
        ["crevasse glacier", "Gletscherspalte", "Gletscherspalten", "crevasse glacier alpes", "crevasses mountaineers"],
    ),
    "cornice": (
        ["Snow cornices", "Cornices (snow)"],
        ["snow cornice ridge", "Wechte", "Schneewechte", "corniche neige", "cornice ridge snow mountain"],
    ),
    "serac_icefall": (
        ["Seracs", "Icefalls", "Icefalls (glacier)"],
        ["serac", "seracs glacier", "icefall glacier", "Eisbruch Gletscher", "Séracs", "hanging glacier seracs"],
    ),
    "avalanche_debris": (
        ["Avalanche debris", "Avalanche cones", "Avalanches in Switzerland", "Avalanches in Austria"],
        ["avalanche debris", "Lawinenkegel", "Lawinenabgang", "Lawine Ablagerung", "avalanche deposit snow",
         "dépôt d'avalanche", "Nassschneelawine", "slab avalanche crown"],
    ),
    "rockfall_debris": (
        ["Rockfalls", "Rockfalls in Switzerland", "Rockfalls in Austria", "Talus (geology)"],
        ["Felssturz", "Steinschlag", "rockfall debris", "rock fall mountain", "éboulement montagne", "Bergsturz"],
    ),
    "no_hazard": (
        ["Ski touring", "Ski touring in Switzerland", "Snow-covered mountains", "Mountain trails in Switzerland"],
        ["ski touring snow slope", "Skitour", "snow slope mountain", "Bergwanderweg", "alpine meadow trail",
         "snowfield mountain", "rock ridge climbing alps", "ski tracks snow", "Firn Hang", "glacier flat snow"],
    ),
}

BAD_TITLE = re.compile(
    r"map|karte|carte|diagram|schema|satellite|aerial|luftbild|landsat|sentinel|drawing|painting|gemälde|"
    r"illustration|logo|icon|svg|stamp|postcard|postkarte|poster|sign|schild|museum|panel|plaque|model|"
    r"antarctic|greenland|svalbard|alaska|nepal|everest|himalaya|patagonia|chart|graph|plot|microscop",
    re.I,
)
OK_LICENCE = re.compile(r"^(public domain|pd|cc0|cc[- ]by(-sa)?[- ]\d)", re.I)


def get(params, tries=5):
    params = {**params, "format": "json", "formatversion": "2"}
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 10 * (i + 1))
            print(f"  HTTP {e.code}, waiting {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("API kept failing")


def titles_from_category(cat, limit=200):
    out, cont = [], {}
    while len(out) < limit:
        d = get({"action": "query", "list": "categorymembers", "cmtitle": "Category:" + cat,
                 "cmtype": "file", "cmlimit": "200", **cont})
        out += [m["title"] for m in d.get("query", {}).get("categorymembers", [])]
        if "continue" not in d:
            break
        cont = d["continue"]
        time.sleep(0.5)
    return out


def titles_from_search(term, limit=100):
    d = get({"action": "query", "list": "search", "srnamespace": "6", "srlimit": str(limit),
             "srsearch": f"{term} filetype:bitmap"})
    return [s["title"] for s in d.get("query", {}).get("search", [])]


def imageinfo(titles):
    d = get({"action": "query", "prop": "imageinfo", "titles": "|".join(titles),
             "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1280",
             "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Credit|ImageDescription|DateTimeOriginal"})
    return d.get("query", {}).get("pages", [])


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def search():
    seen, rows = set(), []
    for cls, (cats, terms) in CLASSES.items():
        titles = []
        print(f"{cls}: searching", file=sys.stderr)
        for c in cats:
            titles += titles_from_category(c)
            time.sleep(0.5)
        for t in terms:
            titles += titles_from_search(t)
            time.sleep(0.5)
        titles = [t for t in dict.fromkeys(titles) if t not in seen and not BAD_TITLE.search(t)
                  and t.lower().endswith((".jpg", ".jpeg", ".png"))]
        kept = 0
        for i in range(0, len(titles), 50):
            for p in imageinfo(titles[i:i + 50]):
                ii = (p.get("imageinfo") or [{}])[0]
                md = ii.get("extmetadata", {})
                lic = md.get("LicenseShortName", {}).get("value", "")
                author = strip_html(md.get("Artist", {}).get("value", ""))
                if not OK_LICENCE.match(lic) or re.search(r"\bNC\b|\bND\b|GFDL", lic):
                    continue
                if not author or ii.get("width", 0) < 800 or ii.get("mime") not in ("image/jpeg", "image/png"):
                    continue
                seen.add(p["title"])
                kept += 1
                rows.append({
                    "class": cls, "title": p["title"].removeprefix("File:"), "author": author[:200],
                    "licence": lic, "licence_url": md.get("LicenseUrl", {}).get("value", ""),
                    "source_page_url": ii.get("descriptionurl", ""), "thumb_url": ii.get("thumburl", ""),
                    "description": strip_html(md.get("ImageDescription", {}).get("value", ""))[:300],
                })
            time.sleep(0.5)
        print(f"{cls}: {len(titles)} titles, {kept} with an open licence", file=sys.stderr)
        with CAND.open("w") as f:  # written after every class, so a stopped run keeps its rows
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


def download():
    rows = [json.loads(l) for l in CAND.open()]
    for n, r in enumerate(rows):
        r["id"] = f"{r['class']}_{n:04d}"
        out = RAW / r["class"] / f"{r['id']}.jpg"
        if out.exists() or not r["thumb_url"]:
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        for i in range(4):
            try:
                req = urllib.request.Request(r["thumb_url"], headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    im = Image.open(BytesIO(resp.read())).convert("RGB")
                if im.width > 1024:
                    im = im.resize((1024, round(im.height * 1024 / im.width)), Image.LANCZOS)
                im.save(out, "JPEG", quality=85)
                break
            except urllib.error.HTTPError as e:
                wait = int(e.headers.get("Retry-After") or 15 * (i + 1))
                print(f"  {r['id']} HTTP {e.code}, waiting {wait}s", file=sys.stderr)
                time.sleep(wait)
            except Exception as e:  # broken file: skip it
                print(f"  {r['id']} skipped: {e}", file=sys.stderr)
                break
        time.sleep(1.0)
        if n % 25 == 0:
            print(f"{n}/{len(rows)}", file=sys.stderr)
    with CAND.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    {"search": search, "download": download}[sys.argv[1]]()

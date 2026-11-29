"""Raw inputs for detailed houses (data/build_houses.py). Stdlib only. swisstopo is blocked from cloud workspaces,
so run it on a Mac:  python3 data/fetch_houses_raw.py [out_dir]      (default: data/raw/houses)
  then, after a first build_houses.py run:  python3 data/fetch_houses_raw.py [out_dir] --extra
Writes roofs/<k>.jpg + <k>.json  SWISSIMAGE (WMS) at 0.125 m over each outline in terrain/public/data/buildings.json
                                 (+4 m margin), and its LV95 box
       gdb/*.gdb                 swissBUILDINGS3D 3.0 map-sheet tiles over the map (the newest edition of each sheet;
                                 the nationwide 14 GB files in the same collection are skipped)
Licence: swisstopo open data, credit "© swisstopo (swissBUILDINGS3D 3.0, SWISSIMAGE)". About 75 MB, a few minutes.
"""
import io, json, sys, time, urllib.parse, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from safe_fetch import check_url, open_url

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(next((a for a in sys.argv[1:] if not a.startswith("--")), "")) if any(not a.startswith("--") for a in sys.argv[1:]) else ROOT / "data" / "raw" / "houses"
PX = 0.125
WMS = "https://wms.geo.admin.ch/"
STAC = "https://data.geo.admin.ch/api/stac/v1"
BBOX_WGS = "7.61,45.92,7.86,46.06"


def fetch(url, attempts=6, timeout=180):
    check_url(url)
    for i in range(attempts):
        try:
            with open_url(url, timeout=timeout) as r:
                return r.read()
        except Exception as err:
            if i == attempts - 1:
                raise
            print(f"retry {i + 1}: {err}", flush=True)
            time.sleep(3 * (i + 1))


def area(r):
    return abs(sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1))) / 2


def roof_job(k, b):
    dest = OUT / "roofs" / f"{k}.jpg"
    if dest.exists() and dest.stat().st_size > 0:
        return 0
    E = [p[0] for p in b["ring"]]
    N = [p[1] for p in b["ring"]]
    return photo(dest, E, N)


def photo(dest, E, N):
    e0, e1, n0, n1 = min(E) - 4, max(E) + 4, min(N) - 4, max(N) + 4
    s = max((e1 - e0), (n1 - n0)) / PX
    px = PX if s <= 1600 else max(e1 - e0, n1 - n0) / 1600
    w, h = round((e1 - e0) / px), round((n1 - n0) / px)
    q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": "ch.swisstopo.swissimage",
         "STYLES": "", "CRS": "EPSG:2056", "BBOX": f"{e0},{n0},{e1},{n1}", "WIDTH": w, "HEIGHT": h,
         "FORMAT": "image/jpeg"}
    data = fetch(WMS + "?" + urllib.parse.urlencode(q))
    if data[:3] != b"\xff\xd8\xff":
        print("not a jpeg", dest.name, data[:200], flush=True)
        return 0
    dest.write_bytes(data)
    dest.with_suffix(".json").write_text(json.dumps({"bbox": [e0, n0, e1, n1], "w": w, "h": h}))
    return len(data)


def stac_items(coll):
    url = f"{STAC}/collections/{coll}/items?bbox={BBOX_WGS}&limit=100"
    items = []
    while url:
        page = json.loads(fetch(url))
        items += page.get("features", [])
        url = next((l["href"] for l in page.get("links", []) if l.get("rel") == "next"), None)
    return items


def b3d():
    """swissBUILDINGS3D 3.0: one .gdb.zip per 1:25,000 map sheet quarter; keep the newest edition of each sheet."""
    d = OUT / "gdb"
    d.mkdir(parents=True, exist_ok=True)
    best = {}
    for it in stac_items("ch.swisstopo.swissbuildings3d_3_0"):
        x0, y0, x1, y1 = it["bbox"]
        if x1 - x0 > 1:  # the nationwide files
            continue
        _, _, _, year, sheet = it["id"].split("_")
        href = next((a["href"] for a in it["assets"].values() if a["href"].endswith(".gdb.zip")), None)
        if href and int(year) >= best.get(sheet, (0, ""))[0]:
            best[sheet] = (int(year), href)
    print(len(best), "map sheets", flush=True)
    for sheet, (year, href) in sorted(best.items()):
        if any(d.glob(f"*{sheet}.gdb")):
            continue
        zipfile.ZipFile(io.BytesIO(fetch(href, timeout=900))).extractall(d)
        print("ok", sheet, year, flush=True)


def main():
    (OUT / "roofs").mkdir(parents=True, exist_ok=True)
    if "--extra" in sys.argv:
        # Roofs swisstopo has and OpenStreetMap lacks: boxes listed by build_houses.py in missing_roofs.json.
        boxes = json.loads((OUT / "missing_roofs.json").read_text())
        with ThreadPoolExecutor(6) as pool:
            n = sum(pool.map(lambda kb: photo(OUT / "roofs" / f"x{kb[0]}.jpg", kb[1][0::2], kb[1][1::2]), enumerate(boxes)))
        print("extra roofs done", len(boxes), n // 2**20, "MB", flush=True)
        return
    bs = json.loads((ROOT / "terrain" / "public" / "data" / "buildings.json").read_text())["buildings"]
    jobs = [(k, b) for k, b in enumerate(bs) if area(b["ring"]) >= 20]
    print(len(jobs), "roof photos", flush=True)
    t = time.time()
    with ThreadPoolExecutor(6) as pool:
        n = sum(pool.map(lambda j: roof_job(*j), jobs))
    print("roofs done", n // 2**20, "MB", round(time.time() - t), "s", flush=True)
    b3d()
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()

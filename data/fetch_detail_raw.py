"""Download the raw inputs for the sharp demo patch (Matterhorn / Hörnli hut / Schwarzsee). Stdlib only.

Run:  python3 data/fetch_detail_raw.py [out_dir]      (default: data/raw/detail)
Writes  alti3d/*.tif   swissALTI3D 2 m GeoTIFFs, one per 1 km tile
        img/E_N_i_j.jpg SWISSIMAGE via WMS at 0.25 m, each 1 km tile as 2 x 2 pieces of 2000 px
data/build_detail.py turns these into terrain/public/data/detail/. Licence: swisstopo open data, "© swisstopo".
"""
import json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

E0, N0, E1, N1 = 2_616_000, 1_090_000, 2_622_000, 1_095_000  # LV95, 6 x 5 km
PX = 0.25  # m per pixel of the photo download
PIECE = 2  # each 1 km tile in PIECE x PIECE WMS requests
STAC = "https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissalti3d/items"
WMS = "https://wms.geo.admin.ch/"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / "raw" / "detail")


def fetch(url, attempts=6):
    for i in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return r.read()
        except Exception as err:  # swisstopo returns 502/504 under load
            if i == attempts - 1:
                raise
            print(f"retry {i + 1}: {err}")
            time.sleep(3 * (i + 1))


def alti_hrefs():
    # bbox in WGS84, a little wider than the LV95 box; filter by tile key afterwards.
    url = f"{STAC}?bbox=7.63,45.93,7.74,46.03&limit=100"
    best = {}
    while url:
        page = json.loads(fetch(url))
        for f in page["features"]:
            _, year, key = f["id"].split("_")
            e, n = (int(v) for v in key.split("-"))
            if not (E0 // 1000 <= e < E1 // 1000 and N0 // 1000 <= n < N1 // 1000):
                continue
            href = next((a["href"] for k, a in f["assets"].items() if "_2_2056" in k and k.endswith(".tif")), None)
            if href and int(year) >= best.get(key, (0, ""))[0]:
                best[key] = (int(year), href)
        url = next((l["href"] for l in page.get("links", []) if l.get("rel") == "next"), None)
    return [h for _, h in best.values()]


def save(dest, url):
    if dest.exists() and dest.stat().st_size > 0:
        return
    data = fetch(url)
    if not data[:3] in (b"\xff\xd8\xff", b"II*", b"MM\x00"):
        raise RuntimeError(f"not an image from {url[:120]}: {data[:200]!r}")
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.rename(dest)
    print("ok", dest.name, len(data) // 1024, "KB")


def wms_url(e0, n0, e1, n1, w, h):
    q = {"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": "ch.swisstopo.swissimage",
         "STYLES": "", "CRS": "EPSG:2056", "BBOX": f"{e0},{n0},{e1},{n1}", "WIDTH": w, "HEIGHT": h,
         "FORMAT": "image/jpeg"}
    return WMS + "?" + urllib.parse.urlencode(q)


def main():
    (OUT / "alti3d").mkdir(parents=True, exist_ok=True)
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    jobs = []
    for href in alti_hrefs():
        jobs.append((OUT / "alti3d" / Path(urllib.parse.urlparse(href).path).name, href))
    side = 1000 / PIECE
    px = round(side / PX)
    for e in range(E0, E1, 1000):
        for n in range(N0, N1, 1000):
            for i in range(PIECE):  # i: column (east), j: row from the north
                for j in range(PIECE):
                    a, b = e + i * side, n + 1000 - (j + 1) * side
                    jobs.append((OUT / "img" / f"{e // 1000}_{n // 1000}_{i}_{j}.jpg", wms_url(a, b, a + side, b + side, px, px)))
    print(len(jobs), "files ->", OUT)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda j: save(*j), jobs))
    print("done:", sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) // 2**20, "MB in", OUT)


if __name__ == "__main__":
    main()

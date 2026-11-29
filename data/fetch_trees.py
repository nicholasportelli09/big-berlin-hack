"""Canopy heights for every 1 km tile of the map: swissSURFACE3D (surface) minus swissALTI3D (ground), 0.5 m.

Run (on a machine that can reach data.geo.admin.ch; swisstopo blocks most clouds):
    uv run --python 3.12 --with rasterio --with numpy python data/fetch_trees.py [raw_dir]
Writes raw_dir (default data/raw/trees):
    scan.json        every map tile: [share of 2 m cells below the tree line with something over 3 m on the ground,
                     lowest ground m]
    chm/E_N.npz      tiles with trees: canopy height (float16, m, 2000 x 2000, row 0 = north), the ground at 2 m
                     (float32, 500 x 500) and the aerial photo at 0.8 m (SWISSIMAGE 10 cm, its 1:8 overview)
Nothing is downloaded whole: the COGs are read over HTTP ranges (the scan reads the 2 m overviews only).
build_trees.py turns these into terrain/public/data/trees/. Licence: swisstopo open data, "© swisstopo".
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling

from safe_fetch import check_url, open_url

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "trees"
META = json.loads((ROOT / "terrain" / "public" / "data" / "terrain.json").read_text())
STAC = "https://data.geo.admin.ch/api/stac/v1/collections/{}/items"
MIN_SHARE = 0.002  # tiles with less than 0.2 % of tall cells are bare (rock, ice, a lone hut)
TREELINE = 2600  # m; the highest stone pines above Zermatt stand at about 2500 m. Tiles all above it are skipped

ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
           GDAL_HTTP_MAX_RETRY="6", GDAL_HTTP_RETRY_DELAY="3", VSI_CACHE="TRUE")


def get_json(url):
    check_url(url)
    for i in range(6):
        try:
            with open_url(url, timeout=120) as r:
                return json.loads(r.read())
        except Exception as err:
            if i == 5:
                raise
            print("retry", err)
            time.sleep(3 * (i + 1))


def latest(collection, pick, near=None):
    """{(e_km, n_km): (year, href)} for the newest item of each tile in the map's box, asset chosen by pick(key).
    With near = {(e, n): (year, href)}: the item whose year is closest to that tile's year there instead (ground
    and surface from the same flights; a 2024 ground under a 2021 surface turns three years of glacier melt into
    "trees")."""
    lon0, lat0, lon1, lat1 = META["bbox_wgs84"]
    url = STAC.format(collection) + f"?bbox={lon0 - .01},{lat0 - .01},{lon1 + .01},{lat1 + .01}&limit=100"
    best = {}
    e0, n0, e1, n1 = (v // 1000 for v in META["bbox_lv95"])
    while url:
        page = get_json(url)
        for f in page["features"]:
            _, year, key = f["id"].split("_")
            e, n = (int(v) for v in key.split("-"))
            if not (e0 <= e < e1 and n0 <= n < n1):
                continue
            href = next((a["href"] for k, a in f["assets"].items() if pick(k)), None)
            if not href:
                continue
            y, old = int(year), best.get((e, n))
            if near is not None and (e, n) in near:
                ref = near[(e, n)][0]
                better = old is None or (abs(y - ref), -y) < (abs(old[0] - ref), -old[0])
            else:
                better = old is None or y >= old[0]
            if better:
                best[(e, n)] = (y, href)
        url = next((l["href"] for l in page.get("links", []) if l.get("rel") == "next"), None)
    return best


def read(href, size, bands=1, resampling=Resampling.average):
    with rasterio.Env(**ENV):
        for i in range(5):
            try:
                with rasterio.open("/vsicurl/" + check_url(href)) as ds:
                    a = ds.read(list(range(1, bands + 1)) if bands > 1 else 1, out_shape=(bands, size, size) if bands > 1 else (size, size), resampling=resampling)
                    nod = ds.nodata
                break
            except Exception as err:
                if i == 4:
                    raise
                print("retry", href[-50:], err)
                time.sleep(5 * (i + 1))
    if bands == 1:
        a = a.astype(np.float32)
        if nod is not None:
            a[a == nod] = np.nan
    return a


def main():
    (OUT / "chm").mkdir(parents=True, exist_ok=True)
    dsm = latest("ch.swisstopo.swisssurface3d-raster", lambda k: k.endswith("_0.5_2056_5728.tif"))
    dtm = latest("ch.swisstopo.swissalti3d", lambda k: k.endswith("_0.5_2056_5728.tif"), near=dsm)
    img = latest("ch.swisstopo.swissimage-dop10", lambda k: k.endswith("_0.1_2056.tif"), near=dsm)
    years = {f"{k[0]}_{k[1]}": [dsm[k][0], dtm[k][0]] for k in dsm if k in dtm}
    (OUT / "years.json").write_text(json.dumps(years, sort_keys=True))
    dsm, dtm, img = ({k: v[1] for k, v in d.items()} for d in (dsm, dtm, img))
    keys = sorted(set(dsm) & set(dtm))
    print(len(dsm), "surface,", len(dtm), "ground,", len(img), "photo tiles;", len(keys), "with both")

    scan_path = OUT / "scan.json"
    scan = json.loads(scan_path.read_text()) if scan_path.exists() else {}

    def coarse(k):
        tid = f"{k[0]}_{k[1]}"
        if tid in scan:
            return
        s = read(dsm[k], 500)  # the 1:4 overview, 2 m
        g = read(dtm[k], 500)
        chm = s - g
        below = g < TREELINE
        scan[tid] = [round(float(np.nanmean((chm > 3.0) & below)), 5), round(float(np.nanmin(g)), 1)]
        print("scan", tid, scan[tid])
        if len(scan) % 20 == 0:
            scan_path.write_text(json.dumps(scan, sort_keys=True))

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(coarse, keys))
    scan_path.write_text(json.dumps(scan, indent=0, sort_keys=True))

    todo = [k for k in keys if scan[f"{k[0]}_{k[1]}"][0] >= MIN_SHARE]
    print(len(todo), "tiles with trees (or houses) to read at 0.5 m")

    def fine(k):
        tid = f"{k[0]}_{k[1]}"
        dest = OUT / "chm" / f"{tid}.npz"
        if dest.exists():
            return
        s = read(dsm[k], 2000, resampling=Resampling.nearest)
        g = read(dtm[k], 2000, resampling=Resampling.nearest)
        chm = np.nan_to_num(s - g, nan=0.0).clip(-5, 80).astype(np.float16)
        photo = read(img[k], 1250, bands=3) if k in img else np.zeros((3, 1250, 1250), np.uint8)
        tmp = dest.with_suffix(".part.npz")
        ground = np.nan_to_num(g[::4, ::4], nan=9999).astype(np.float32)  # 2 m, for the tree line
        np.savez_compressed(tmp, chm=chm, photo=photo.astype(np.uint8), ground=ground)
        tmp.rename(dest)
        print("ok", tid, f"{float((chm > 3).mean()):.3f}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fine, todo))
    print("done:", sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) // 2**20, "MB in", OUT)


if __name__ == "__main__":
    main()

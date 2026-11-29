"""SWISSIMAGE at its full 10 cm for the places the demo stands on the ground: Schwarzsee (the start, and the
default position) and the Hörnli hut. Each of those 1 km detail tiles gets 4 x 4 photo pieces of 250 m at
2500 px (0.1 m), used instead of its four 0.24 m quarters when the camera is on that tile. (The KTX2 encoder takes
at most ~12.5 Mpx an image, so a 500 m quarter at 10 cm, 25 Mpx, has to be cut in four.)

Run (needs data.geo.admin.ch, so on the Mac):
    uv run --python 3.12 --with rasterio --with numpy --with pillow python data/fetch_photo10.py
    (cd data/ktx2 && node encode.mjs 4)
Writes data/raw/detail_png/xhi/<tile>_<i>_<j>.png, i = 0..3 west to east, j = 0..3 north to south; encode.mjs
turns them into terrain/public/data/detail/photo_xhi/. Read straight from the 10 cm COGs over HTTP ranges.
Licence: swisstopo open data, "© swisstopo".
"""
import json, sys, urllib.error
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import from_bounds
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detail_tiles import TEN_CM  # noqa: E402
from safe_fetch import check_url, open_url  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "detail_png" / "xhi"
STAC = "https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissimage-dop10/items/"
PX = 2500  # px a 250 m piece
SIDE = 250
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
           GDAL_HTTP_MAX_RETRY="6", GDAL_HTTP_RETRY_DELAY="3")


def href(tid):
    """Newest 10 cm COG of a 1 km tile."""
    e, n = tid.split("_")
    url = f"https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissimage-dop10/items?bbox="
    # The STAC search wants WGS84; ask by item id for the years swisstopo has flown instead.
    best = None
    for year in range(2026, 2014, -1):
        try:
            with open_url(f"{STAC}swissimage-dop10_{year}_{e}-{n}", timeout=60) as r:
                item = json.loads(r.read())
            best = next(a["href"] for k, a in item["assets"].items() if k.endswith("_0.1_2056.tif"))
            break
        except urllib.error.HTTPError:
            continue
    if not best:
        raise RuntimeError("no 10 cm photo for " + tid)
    return best


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for tid in TEN_CM:
        e0, n0 = (int(v) * 1000 for v in tid.split("_"))
        src = href(tid)
        print(tid, src.rsplit("/", 1)[-1])
        with rasterio.Env(**ENV), rasterio.open("/vsicurl/" + check_url(src)) as ds:
            for i in range(4):
                for j in range(4):
                    dest = OUT / f"{tid}_{i}_{j}.png"
                    if dest.exists():
                        continue
                    a, b = e0 + i * SIDE, n0 + 1000 - (j + 1) * SIDE
                    for k in range(5):
                        try:
                            win = from_bounds(a, b, a + SIDE, b + SIDE, ds.transform)
                            rgb = ds.read([1, 2, 3], window=win, out_shape=(3, PX, PX))
                            break
                        except Exception as err:
                            if k == 4:
                                raise
                            print("retry", err)
                            time.sleep(5 * (k + 1))
                    Image.fromarray(np.moveaxis(rgb, 0, -1)).save(dest, compress_level=1)
                    print("ok", dest.name, rgb.mean(axis=(1, 2)).round(1))
    print("done; now: (cd data/ktx2 && node encode.mjs 4)")


if __name__ == "__main__":
    main()

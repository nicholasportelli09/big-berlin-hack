"""Horizon ring: a coarse 100 x 100 km terrain around the demo map, so first-person views have real far peaks
(Weisshorn, Dom, Monte Rosa, the Italian side) instead of the map's edge.

Source: Copernicus GLO-30 DEM (ESA, free licence, credit "Copernicus DEM © DLR/Airbus, ESA"), reprojected to LV95.
Colour is painted from height and slope (glacier, rock, meadow, forest, valley), no photos: at 8-50 km behind fog
that reads fine, and it covers Italy where SWISSIMAGE stops.
Run:  uv run --python 3.12 --with rasterio --with numpy --with pillow data/build_horizon.py
Then: (cd data/ktx2 && node encode.mjs) also encodes horizon colour (it picks up data/raw/detail_png/horizon/).
Writes terrain/public/data/horizon/{horizon_u16.bin, horizon.json}; colour PNG goes to the KTX2 step.
"""
import json, urllib.request
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "copernicus"
OUT = ROOT / "terrain" / "public" / "data" / "horizon"
PNG_OUT = ROOT / "data" / "raw" / "detail_png" / "horizon"
COP = "https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif"
CX, CY, HALF = 2_623_000, 1_093_000, 50_000  # centre of the demo map, half side in m
CELL = 100
COLOR_PX = 2048


def tile(lat, lon):
    n = f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM"
    p = RAW / f"{n}.tif"
    if not p.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        print("download", n)
        p.write_bytes(urllib.request.urlopen(COP.format(n=n), timeout=300).read())
    return p


def dem():
    n = 2 * HALF // CELL
    z = np.full((n, n), np.nan, np.float32)
    dst = from_origin(CX - HALF, CY + HALF, CELL, CELL)
    for lat in (45, 46):
        for lon in (7, 8):
            part = np.full_like(z, np.nan)
            with rasterio.open(tile(lat, lon)) as src:
                reproject(rasterio.band(src, 1), part, dst_transform=dst, dst_crs="EPSG:2056",
                          dst_nodata=np.nan, resampling=Resampling.average)
            z = np.where(np.isnan(z), part, z)
    if np.isnan(z).any():
        raise ValueError("gap in the ring")
    return z


def paint(z, px):
    """Summer albedo from height and slope, like the SWISSIMAGE photo (taken in summer)."""
    big = np.array(Image.fromarray(z).resize((px, px), Image.BICUBIC), np.float32)
    cell = 2 * HALF / px
    gy, gx = np.gradient(big, cell)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    rng = np.random.default_rng(7)
    noise = np.array(Image.fromarray(rng.random((px // 16, px // 16)).astype(np.float32)).resize((px, px), Image.BICUBIC))
    noise2 = np.array(Image.fromarray(rng.random((px // 4, px // 4)).astype(np.float32)).resize((px, px), Image.BICUBIC))
    h = big + (noise - 0.5) * 300 + (noise2 - 0.5) * 80
    col = np.zeros((px, px, 3), np.float32)
    stops = [  # (height m, rgb 0-1): valley, forest, meadow, scree, rock
        (500, (0.47, 0.52, 0.36)), (1200, (0.22, 0.29, 0.20)), (1900, (0.25, 0.31, 0.21)),
        (2300, (0.47, 0.50, 0.37)), (2700, (0.55, 0.54, 0.49)), (3200, (0.50, 0.50, 0.50)),
    ]
    hs = np.array([s[0] for s in stops], np.float32)
    for k in range(3):
        col[..., k] = np.interp(h, hs, [s[1][k] for s in stops])
    # Steep ground is bare rock at any height.
    rock = np.clip((slope - 35) / 15, 0, 1)[..., None]
    col = col * (1 - rock) + np.array([0.43, 0.42, 0.40]) * rock
    # Glaciers and firn: high and not too steep.
    snow = np.clip((h - 2900) / 300, 0, 1) * np.clip((42 - slope) / 10, 0, 1)
    col = col * (1 - snow[..., None]) + np.array([0.90, 0.92, 0.95]) * snow[..., None]
    col *= 0.92 + 0.16 * noise2[..., None]
    return Image.fromarray(np.clip(col * 255, 0, 255).astype(np.uint8), "RGB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    PNG_OUT.mkdir(parents=True, exist_ok=True)
    z = dem()
    lo, top = float(np.floor(z.min())), float(np.ceil(z.max()))
    np.round((z - lo) / (top - lo) * 65535).astype("<u2").tofile(OUT / "horizon_u16.bin")
    paint(z, COLOR_PX).save(PNG_OUT / "horizon.png")
    meta = {
        "bbox_lv95": [CX - HALF, CY - HALF, CX + HALF, CY + HALF], "width": z.shape[1], "height": z.shape[0],
        "cell_m": CELL, "min_m": lo, "max_m": top, "color": "horizon.ktx2",
        "attribution": "Copernicus DEM GLO-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA",
    }
    (OUT / "horizon.json").write_text(json.dumps(meta, indent=1))
    print(f"{z.shape[1]}x{z.shape[0]} @ {CELL} m, {lo}-{top} m")


if __name__ == "__main__":
    main()

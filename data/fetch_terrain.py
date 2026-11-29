"""Download swissALTI3D (2 m) for the demo bbox, build the bundled terrain files.

Run:  uv run --python 3.12 --with rasterio --with numpy --with pillow --with pyproj data/fetch_terrain.py
Writes terrain/public/data/{heightmap.png, slope.png, texture.jpg, terrain.json, places.json}.
Raw tiles are cached in data/raw/ (gitignored). Licence: swisstopo open data, attribution "© swisstopo".
"""

from __future__ import annotations

import io
import json
import sys
import time
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer

from safe_fetch import check_url, open_url

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "alti3d"
OUT = ROOT / "terrain" / "public" / "data"

# LV95 (EPSG:2056) demo box, metres. Zermatt / Matterhorn / Monte Rosa hut.
E0, N0, E1, N1 = 2_614_000, 1_086_000, 2_632_000, 1_100_000
CELL_M = 10  # output resolution
TEXTURE_PX = 4000  # long side of the orthophoto
STAC = "https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissalti3d/items"
WMS = "https://wms.geo.admin.ch/"

to_wgs = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)
to_lv95 = Transformer.from_crs("EPSG:4326", "EPSG:2056", always_xy=True)


def fetch(url: str, attempts: int = 5) -> bytes:
    """GET with retries; swisstopo returns 504s under load."""
    check_url(url)
    for i in range(attempts):
        try:
            with open_url(url, timeout=120) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError) as err:
            if i == attempts - 1:
                raise
            print(f"retry {i + 1} after {err}: {url[:90]}")
            time.sleep(2 * (i + 1))
    raise AssertionError("unreachable")


def get_json(url: str) -> dict:
    return json.loads(fetch(url))


def list_tiles() -> dict[str, str]:
    """Return {tile_key 'E-N': href of newest 2 m GeoTIFF} for the bbox."""
    lon0, lat0 = to_wgs.transform(E0, N0)
    lon1, lat1 = to_wgs.transform(E1, N1)
    url = f"{STAC}?bbox={lon0},{lat0},{lon1},{lat1}&limit=100"
    best: dict[str, tuple[int, str]] = {}
    while url:
        page = get_json(url)
        for feat in page["features"]:
            _, year, key = feat["id"].split("_")  # swissalti3d_2019_2620-1092
            e_km, n_km = (int(v) for v in key.split("-"))
            if not (E0 // 1000 <= e_km < E1 // 1000 and N0 // 1000 <= n_km < N1 // 1000):
                continue
            href = next((a["href"] for n, a in feat["assets"].items() if "_2_2056" in n and n.endswith(".tif")), None)
            if href and int(year) >= best.get(key, (0, ""))[0]:
                best[key] = (int(year), href)
        url = next((l["href"] for l in page.get("links", []) if l.get("rel") == "next"), None)
    return {k: v[1] for k, v in best.items()}


def download(href: str) -> Path:
    dest = RAW / Path(urllib.parse.urlparse(href).path).name
    if not dest.exists():
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(fetch(href))
        tmp.rename(dest)
    return dest


def mosaic(paths: list[Path]) -> np.ndarray:
    """Average-pool each 2 m tile to CELL_M and place it in the output grid (row 0 = north)."""
    w, h = (E1 - E0) // CELL_M, (N1 - N0) // CELL_M
    grid = np.full((h, w), np.nan, dtype=np.float32)
    f = CELL_M // 2
    for p in paths:
        with rasterio.open(p) as ds:
            a = ds.read(1).astype(np.float32)
            if ds.nodata is not None:
                a[a == ds.nodata] = np.nan
            left, top = ds.bounds.left, ds.bounds.top
        a = a[: a.shape[0] // f * f, : a.shape[1] // f * f]
        a = np.nanmean(a.reshape(a.shape[0] // f, f, a.shape[1] // f, f), axis=(1, 3))
        c, r = int((left - E0) // CELL_M), int((N1 - top) // CELL_M)
        grid[r : r + a.shape[0], c : c + a.shape[1]] = a[: h - r, : w - c]
    return grid


COP = "https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif"


def fill_from_copernicus(z: np.ndarray) -> np.ndarray:
    """Fill cells outside Switzerland (swissALTI3D nodata) from Copernicus GLO-30, reprojected to our grid."""
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject

    name = "Copernicus_DSM_COG_10_N45_00_E007_00_DEM"
    path = RAW.parent / f"{name}.tif"
    if not path.exists():
        path.write_bytes(fetch(COP.format(n=name)))
    cop = np.full(z.shape, np.nan, dtype=np.float32)
    with rasterio.open(path) as src:
        reproject(
            source=rasterio.band(src, 1), destination=cop, dst_transform=from_origin(E0, N1, CELL_M, CELL_M),
            dst_crs="EPSG:2056", dst_nodata=np.nan, resampling=Resampling.bilinear,
        )
    out = z.copy()
    m = np.isnan(out) & ~np.isnan(cop)
    out[m] = cop[m]
    return out


def fill_nodata(z: np.ndarray) -> tuple[np.ndarray, float]:
    """Fill gaps (outside Switzerland) by repeated neighbour averaging. Returns grid and filled share."""
    missing = np.isnan(z)
    share = float(missing.mean())
    if not missing.any():
        return z, share
    z = z.copy()
    for _ in range(400):
        m = np.isnan(z)
        if not m.any():
            break
        p = np.pad(z, 1, mode="edge")
        stack = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
        with np.errstate(all="ignore"):
            avg = np.nanmean(stack, axis=0)
        z[m] = avg[m]
    z[np.isnan(z)] = np.nanmin(z)
    return z, share


def slope_overlay(z: np.ndarray) -> Image.Image:
    gy, gx = np.gradient(z, CELL_M)
    deg = np.degrees(np.arctan(np.hypot(gx, gy)))
    rgba = np.zeros((*z.shape, 4), dtype=np.uint8)
    for lo, hi, col in [(30, 35, (255, 230, 0)), (35, 40, (255, 140, 0)), (40, 45, (230, 30, 30)), (45, 90, (170, 0, 170))]:
        m = (deg >= lo) & (deg < hi)
        rgba[m] = (*col, 170)
    return Image.fromarray(rgba, "RGBA")


def fetch_texture(chunks: int = 4, layer: str = "ch.swisstopo.swissimage", name: str = "texture.jpg") -> None:
    """A WMS layer over the bbox in chunks x chunks requests (one big GetMap times out), stitched to one image.
    JPEG for imagery; PNG with transparency for overlays (trails, ski routes)."""
    png = name.endswith(".png")
    w = TEXTURE_PX
    h = round(TEXTURE_PX * (N1 - N0) / (E1 - E0))
    out = Image.new("RGBA" if png else "RGB", (w, h))
    cw, ch = w // chunks, h // chunks
    for j in range(chunks):
        for i in range(chunks):
            px0, py0 = i * cw, j * ch
            px1 = w if i == chunks - 1 else px0 + cw
            py1 = h if j == chunks - 1 else py0 + ch
            e0, e1 = E0 + px0 / w * (E1 - E0), E0 + px1 / w * (E1 - E0)
            n1, n0 = N1 - py0 / h * (N1 - N0), N1 - py1 / h * (N1 - N0)
            q = {
                "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap", "LAYERS": layer,
                "STYLES": "", "CRS": "EPSG:2056", "BBOX": f"{e0},{n0},{e1},{n1}",
                "WIDTH": px1 - px0, "HEIGHT": py1 - py0,
                "FORMAT": "image/png" if png else "image/jpeg", "TRANSPARENT": "TRUE" if png else "FALSE",
            }
            part = Image.open(io.BytesIO(fetch(WMS + "?" + urllib.parse.urlencode(q)))).convert("RGBA" if png else "RGB")
            out.paste(part, (px0, py0))
    out.save(OUT / name, optimize=True) if png else out.save(OUT / name, quality=85, optimize=True)


def sample(z: np.ndarray, lon: float, lat: float) -> float | None:
    e, n = to_lv95.transform(lon, lat)
    c, r = int((e - E0) // CELL_M), int((N1 - n) // CELL_M)
    if 0 <= r < z.shape[0] and 0 <= c < z.shape[1]:
        return round(float(z[r, c]))
    return None


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = list_tiles()
    print(f"{len(tiles)} tiles in bbox; downloading (cached in {RAW})")
    with ThreadPoolExecutor(6) as pool:
        paths = list(pool.map(download, tiles.values()))
    raw = mosaic(paths)
    missing_share = float(np.isnan(raw).mean())
    z, _ = fill_nodata(fill_from_copernicus(raw))
    filled = missing_share
    print(f"grid {z.shape[1]}x{z.shape[0]} @ {CELL_M} m, filled {filled:.1%} nodata, {z.min():.0f}-{z.max():.0f} m")

    lo, hi = float(z.min()), float(z.max())
    u16 = np.round((z - lo) / (hi - lo) * 65535).astype(np.uint16)
    Image.fromarray(u16).save(OUT / "heightmap.png")
    # Browsers decode 16-bit PNG to 8 bit in a canvas (~12 m steps here); the web view reads this raw file.
    u16.astype("<u2").tofile(OUT / "heightmap_u16.bin")
    slope_overlay(z).save(OUT / "slope.png", optimize=True)
    fetch_texture()
    fetch_texture(layer="ch.swisstopo.swisstlm3d-wanderwege", name="trails.png")
    fetch_texture(layer="ch.swisstopo-karto.skitouren", name="skitouring.png")
    fetch_texture(layer="ch.swisstopo.pixelkarte-farbe", name="topo.jpg")

    lon0, lat0 = to_wgs.transform(E0, N0)
    lon1, lat1 = to_wgs.transform(E1, N1)
    meta = {
        "bbox_lv95": [E0, N0, E1, N1], "bbox_wgs84": [lon0, lat0, lon1, lat1],
        "width": int(z.shape[1]), "height": int(z.shape[0]), "min_m": lo, "max_m": hi, "cell_m": CELL_M,
        "nodata_filled_share": filled, "attribution": "© swisstopo (swissALTI3D, SWISSIMAGE)",
    }
    (OUT / "terrain.json").write_text(json.dumps(meta, indent=2))

    places = json.loads((ROOT / "data" / "places_seed.json").read_text())
    for p in places:
        p["elevation_m"] = sample(z, p["lon"], p["lat"])
        p.pop("source", None)
    (OUT / "places.json").write_text(json.dumps(places, indent=2, ensure_ascii=False))
    print("wrote", ", ".join(sorted(f.name for f in OUT.iterdir())))


if __name__ == "__main__":
    sys.exit(main())

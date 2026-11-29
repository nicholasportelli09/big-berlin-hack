"""Bake the sharp demo patch (Matterhorn / Hörnli hut / Schwarzsee) into 1 km tiles for close-up views.

Inputs: data/fetch_detail_raw.py output (default data/raw/detail): swissALTI3D 2 m + SWISSIMAGE 0.25 m pieces.
Run:  uv run --python 3.12 --with rasterio --with numpy --with pillow data/build_detail.py [raw_dir]
      then  (cd data/ktx2 && npm ci && node encode.mjs)   to turn the photo tiles into KTX2.
Writes terrain/public/data/detail/ (format: see README.md there). The existing 10 m files are not touched.
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detail_tiles import HI_TILES, TEN_CM, TILES, bbox  # noqa: E402

import numpy as np
import rasterio
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "detail"
BASE = ROOT / "terrain" / "public" / "data"
OUT = BASE / "detail"
PNG_TMP = ROOT / "data" / "raw" / "detail_png"  # full-size photo tiles, input to the KTX2 step

# Work grid: the bounding box of all tiles; cells outside the tiles come from the 10 m map (only for AO and edges).
E0 = min(bbox(t)[0] for t in TILES)
N0 = min(bbox(t)[1] for t in TILES)
E1 = max(bbox(t)[2] for t in TILES)
N1 = max(bbox(t)[3] for t in TILES)
TILE_M, CELL = 1000, 2
N = TILE_M // CELL + 1  # 501 samples per tile side, edges shared with the neighbour
PHOTO = 2048  # px per tile side for every tile (0.49 m)
PHOTO_HI = 2048  # px per quarter tile (500 m) along the Hörnli trail (0.24 m); the KTX2 encoder caps at ~12 Mpx


def base_grid():
    """The bundled 10 m grid (already gap-filled from Copernicus outside Switzerland) as float metres."""
    meta = json.loads((BASE / "terrain.json").read_text())
    u = np.fromfile(BASE / "heightmap_u16.bin", dtype="<u2").reshape(meta["height"], meta["width"])
    return meta, meta["min_m"] + u.astype(np.float32) / 65535 * (meta["max_m"] - meta["min_m"])


def sample_base(meta, z10, e, n):
    """Bilinear sample of the 10 m grid at LV95 points (cell centres at +5 m)."""
    be0, _, _, bn1 = meta["bbox_lv95"]
    c = (e - be0) / meta["cell_m"] - 0.5
    r = (bn1 - n) / meta["cell_m"] - 0.5
    c0 = np.clip(np.floor(c).astype(int), 0, z10.shape[1] - 2)
    r0 = np.clip(np.floor(r).astype(int), 0, z10.shape[0] - 2)
    fc, fr = np.clip(c - c0, 0, 1), np.clip(r - r0, 0, 1)
    a, b = z10[r0, c0], z10[r0, c0 + 1]
    d, f = z10[r0 + 1, c0], z10[r0 + 1, c0 + 1]
    return (a * (1 - fc) + b * fc) * (1 - fr) + (d * (1 - fc) + f * fc) * fr


def mosaic():
    """2 m grid over the patch, sample (r, c) at E0 + c*2, N1 - r*2 (posts, not cell centres). Row 0 = north."""
    w, h = (E1 - E0) // CELL + 1, (N1 - N0) // CELL + 1
    z = np.full((h, w), np.nan, np.float32)
    for p in sorted((RAW / "alti3d").glob("*.tif")):
        with rasterio.open(p) as ds:
            a = ds.read(1).astype(np.float32)
            a[a == ds.nodata] = np.nan
            left, top = ds.bounds.left, ds.bounds.top
        # swissALTI3D 2 m pixels are 2 m cells; treat each cell value as the post at its north-west corner + 1 m.
        r, c = int((N1 - top) // CELL), int((left - E0) // CELL)
        z[r : r + a.shape[0], c : c + a.shape[1]] = a
    # Last row / column (south and east edge posts): repeat the neighbour.
    z[-1] = np.where(np.isnan(z[-1]), z[-2], z[-1])
    z[:, -1] = np.where(np.isnan(z[:, -1]), z[:, -2], z[:, -1])
    meta, z10 = base_grid()
    gap = np.isnan(z)
    inside = np.zeros_like(gap)
    for t in TILES:
        e, n, e2, n2 = bbox(t)
        inside[(N1 - n2) // CELL : (N1 - n) // CELL + 1, (e - E0) // CELL : (e2 - E0) // CELL + 1] = True
    share = float((gap & inside).sum() / inside.sum())
    if gap.any():
        rr, cc = np.nonzero(gap)
        z[gap] = sample_base(meta, z10, E0 + cc * CELL + 1.0, N1 - rr * CELL - 1.0)
    return z, share


def ambient_occlusion(z):
    """Share of open sky over each post, from the horizon in 16 directions out to 160 m. Normals are cheap to
    compute on the phone from the height tile, so only this (the expensive part) is baked."""
    dists = [2, 4, 8, 14, 24, 40, 64, 100, 160]  # m
    occl = np.zeros_like(z)
    pad = int(max(dists) / CELL) + 1
    zp = np.pad(z, pad, mode="edge")
    h, w = z.shape
    dirs = 16
    for k in range(dirs):
        ang = 2 * np.pi * k / dirs
        best = np.zeros_like(z)  # tan of the highest horizon in this direction (0 = flat)
        for d in dists:
            dc, dr = int(round(np.cos(ang) * d / CELL)), int(round(np.sin(ang) * d / CELL))
            dist = np.hypot(dc, dr) * CELL
            if dist == 0:
                continue
            s = zp[pad + dr : pad + dr + h, pad + dc : pad + dc + w]
            np.maximum(best, (s - z) / dist, out=best)
        occl += np.sin(np.arctan(best))
    ao = 1 - occl / dirs  # 1 = open sky, lower in gullies, at the foot of walls
    return np.clip(ao, 0, 1)


def photo_tile(e_km, n_km):
    pieces = sorted((RAW / "img").glob(f"{e_km}_{n_km}_*.jpg"))
    k = int(round(len(pieces) ** 0.5))
    first = Image.open(pieces[0])
    s = first.size[0]
    im = Image.new("RGB", (s * k, s * k))
    for p in pieces:
        i, j = (int(v) for v in p.stem.split("_")[2:])
        im.paste(Image.open(p).convert("RGB"), (i * s, j * s))
    return im


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "height").mkdir(exist_ok=True)
    (OUT / "ao").mkdir(exist_ok=True)
    PNG_TMP.mkdir(parents=True, exist_ok=True)
    z, gap = mosaic()
    lo, top = float(np.floor(z.min())), float(np.ceil(z.max()))
    print(f"2 m grid {z.shape[1]}x{z.shape[0]}, {lo}-{top} m, {gap:.1%} filled from the 10 m grid")
    ao = ambient_occlusion(z)
    tiles = []
    for tid in TILES:
        e, n, _, _ = bbox(tid)
        c, r = (e - E0) // CELL, (N1 - n - TILE_M) // CELL
        sl = (slice(r, r + N), slice(c, c + N))
        u16 = np.round((z[sl] - lo) / (top - lo) * 65535).astype("<u2")
        u16.tofile(OUT / "height" / f"{tid}.bin")
        Image.fromarray(np.round(ao[sl] * 255).astype(np.uint8), "L").save(OUT / "ao" / f"{tid}.png", optimize=True)
        hi = tid in HI_TILES
        dest = PNG_TMP / f"{tid}.png"
        if not dest.exists() or (hi and not (PNG_TMP / "hi" / f"{tid}_1_1.png").exists()):
            full = photo_tile(e // 1000, n // 1000)
            full.resize((PHOTO, PHOTO), Image.LANCZOS).save(dest)
            if hi:  # quarters: i east, j from the north, like the download pieces
                (PNG_TMP / "hi").mkdir(exist_ok=True)
                q = full.size[0] // 2
                for i in range(2):
                    for j in range(2):
                        part = full.crop((i * q, j * q, (i + 1) * q, (j + 1) * q))
                        part.resize((PHOTO_HI, PHOTO_HI), Image.LANCZOS).save(PNG_TMP / "hi" / f"{tid}_{i}_{j}.png")
        tiles.append({"id": tid, "bbox_lv95": [e, n, e + TILE_M, n + TILE_M], "hi": hi, "xhi": tid in TEN_CM})
        print("tile", tid, "hi" if hi else "")
    index = {
        "bbox_lv95": [E0, N0, E1, N1], "tiles_sparse": True, "tile_m": TILE_M, "grid": N, "cell_m": CELL, "min_m": lo, "max_m": top,
        "height": "height/{id}.bin", "ao": "ao/{id}.png", "photo": "photo/{id}.ktx2", "photo_px": PHOTO,
        "photo_hi": "photo_hi/{id}_{i}_{j}.ktx2", "photo_hi_px": PHOTO_HI,
        "photo_xhi": "photo_xhi/{id}_{i}_{j}.ktx2", "photo_xhi_px": 2500,  # data/fetch_photo10.py
        "border_filled_share": round(gap, 4), "tiles": tiles,
        "attribution": "© swisstopo (swissALTI3D 2 m, SWISSIMAGE 10 cm)",
    }
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()

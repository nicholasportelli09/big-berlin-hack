"""Find every tree in the canopy heights (fetch_trees.py) and bake them into terrain/public/data/trees/.

Run:  uv run --python 3.12 --with numpy --with scipy --with pillow python data/build_trees.py [raw_dir] [--qa]
Each tree is a local top of the canopy (swissSURFACE3D minus swissALTI3D, 0.5 m) at least 3 m tall, found with a
window that grows with the tree's height (tall conifers have wider crowns, so a small top beside them is a branch,
not a second tree). The crown radius is measured on the canopy itself: rays in 8 directions from the top until the
canopy drops below half the tree's height or rises again towards a neighbour. The colour is the aerial photo's,
averaged over the middle of the crown, so a larch is lighter than a stone pine because the photo says so. House
outlines (buildings.json), bright, grey or snowy spots (rock steps, cliffs, roofs the outlines miss) and anything above
the tree line are left out.
--qa also writes data/raw/trees/qa/*.png: the photo with every found tree drawn on it.
"""
import json, struct, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if not a.startswith("--")]
RAW = Path(args[0]) if args else ROOT / "data" / "raw" / "trees"
QA = "--qa" in sys.argv
OUT = ROOT / "terrain" / "public" / "data" / "trees"
PX = 0.5  # canopy grid, m
N = 2000
MIN_H = 3.0
TREELINE = 2550  # m: the highest stone pines above Zermatt stand at about 2500 m
LARCH_LUM = 78  # photo brightness above which a green crown is a larch
RAYS = [(np.cos(a), np.sin(a)) for a in np.arange(8) * np.pi / 4]


def house_mask(e0, n0):
    """Pixels under (or within 1.5 m of) a mapped building in the 1 km tile with south-west corner e0, n0."""
    img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(img)
    for b in BUILDINGS:
        ring = b["ring"]
        if max(p[0] for p in ring) < e0 - 10 or min(p[0] for p in ring) > e0 + 1010:
            continue
        if max(p[1] for p in ring) < n0 - 10 or min(p[1] for p in ring) > n0 + 1010:
            continue
        d.polygon([((e - e0) / PX, (n0 + 1000 - n) / PX) for e, n in ring], fill=255)
    m = np.asarray(img) > 0
    return ndi.binary_dilation(m, iterations=3)


def window_px(h):
    """Radius (px) of the top search window for a tree h m tall: about 0.3 crown widths, 1 to 3.5 m."""
    return np.clip(np.round((0.5 + 0.075 * h) / PX), 2, 7).astype(int)


def find_trees(chm, photo, mask, ground):
    c = ndi.gaussian_filter(chm.astype(np.float32), 0.8)
    c[mask] = 0
    tall = c >= MIN_H
    # Local maxima with a height-dependent window: a pixel is a top if it is the highest within window_px(h).
    want = window_px(c)
    top = np.zeros_like(tall)
    for r in range(2, 8):
        yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
        fp = xx * xx + yy * yy <= r * r
        mx = ndi.maximum_filter(c, footprint=fp, mode="nearest")
        top |= (want == r) & (c >= mx) & tall
    # Plateaus (equal neighbours) give clusters of tops: keep one per cluster.
    lab, n = ndi.label(top)
    if n == 0:
        return np.zeros((0, 7), np.float32)
    rows, cols = np.array(ndi.center_of_mass(top, lab, range(1, n + 1))).T
    rows, cols = np.round(rows).astype(int), np.round(cols).astype(int)
    h = c[rows, cols]
    # Crown radius along 8 rays (max 9 m).
    steps = np.arange(1, 19)
    rad = np.zeros((len(h), 8), np.float32)
    for k, (dx, dy) in enumerate(RAYS):
        rr = np.clip(np.round(rows[:, None] + dy * steps[None]).astype(int), 0, N - 1)
        cc = np.clip(np.round(cols[:, None] + dx * steps[None]).astype(int), 0, N - 1)
        v = c[rr, cc]
        low = v < 0.5 * h[:, None]
        run_min = np.minimum.accumulate(v, axis=1)
        rise = v > run_min + 0.6
        stop = low | rise
        first = np.where(stop.any(1), stop.argmax(1), len(steps))
        rad[:, k] = (first + 0.5) * PX * np.hypot(dx, dy)
    radius = np.clip(np.median(rad, 1), 0.6, 9.0)
    # Photo colour over the middle of the crown (photo is 1250 px over the tile, 0.8 m).
    pr = np.clip((rows * PX / 0.8).astype(int), 0, 1249)
    pc = np.clip((cols * PX / 0.8).astype(int), 0, 1249)
    rgb = np.zeros((len(h), 3), np.float32)
    cnt = 0
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            rgb += photo[:, np.clip(pr + oy, 0, 1249), np.clip(pc + ox, 0, 1249)].T
            cnt += 1
    rgb /= cnt
    r_, g_, b_ = rgb.T
    lum = 0.299 * r_ + 0.587 * g_ + 0.114 * b_
    chroma = rgb.max(1) - rgb.min(1)
    # Trees in the photo are dark and not grey-blue: drops rock steps, cliff edges, snow, water and roofs.
    leafy = (lum < 135) & ((g_ >= b_ - 4) | (chroma > 18)) & (h < 45)
    # Above the tree line the canopy model only finds rock steps and cliff edges.
    elev = ground[np.clip(rows // 4, 0, 499), np.clip(cols // 4, 0, 499)]
    keep = leafy & (h >= MIN_H) & (elev < TREELINE)
    return np.stack([cols * PX, rows * PX, h, radius, r_, g_, b_, elev], 1)[keep]


def kind(t):
    """0 spruce, 1 stone pine, 2 larch: a guess from what the data shows. Larch needles are a lighter, yellower
    green than any evergreen's in a summer photo; stone pines have broad, round crowns and grow high up (they and
    larch make the forest at the tree line); spruce is the dark, slim tree of the lower slopes."""
    h, r, R, G, B, elev = t[:, 2], t[:, 3], t[:, 4], t[:, 5], t[:, 6], t[:, 7]
    lum = 0.299 * R + 0.587 * G + 0.114 * B
    larch = (lum > LARCH_LUM) & (G - B > 10)
    pine = ~larch & ((elev > 2050) | ((elev > 1850) & (r / h > 0.24)))
    return np.where(larch, 2, np.where(pine, 1, 0)).astype(np.uint8)


def main():
    global BUILDINGS
    bj = ROOT / "terrain" / "public" / "data" / "buildings.json"
    BUILDINGS = json.loads(bj.read_text())["buildings"] if bj.exists() else []
    OUT.mkdir(parents=True, exist_ok=True)
    if QA:
        (RAW / "qa").mkdir(exist_ok=True)
    chunks, blobs, total = [], [], 0
    for p in sorted((RAW / "chm").glob("*.npz")):
        tid = p.stem
        e0, n0 = (int(v) * 1000 for v in tid.split("_"))
        z = np.load(p)
        trees = find_trees(z["chm"], z["photo"], house_mask(e0, n0), z["ground"])
        if len(trees) == 0:
            continue
        # 10 bytes a tree: east and north from the tile's north-west corner (u16, 1000 m / 65535), height (0.2 m),
        # crown radius (0.05 m), colour (sRGB) and kind (0 spruce, 1 stone pine, 2 larch).
        q = np.zeros(len(trees), dtype=[("x", "<u2"), ("y", "<u2"), ("h", "u1"), ("r", "u1"), ("c", "u1", 3), ("k", "u1")])
        q["x"] = np.round(trees[:, 0] / 1000 * 65535)
        q["y"] = np.round(trees[:, 1] / 1000 * 65535)
        q["h"] = np.clip(np.round(trees[:, 2] / 0.2), 0, 255)
        q["r"] = np.clip(np.round(trees[:, 3] / 0.05), 0, 255)
        q["c"] = np.clip(np.round(trees[:, 4:7]), 0, 255)
        q["k"] = kind(trees)
        chunks.append({"id": tid, "bbox_lv95": [e0, n0, e0 + 1000, n0 + 1000], "offset": total, "count": len(q)})
        blobs.append(q.tobytes())
        total += len(q)
        print(tid, len(q), "trees, tallest", round(float(trees[:, 2].max()), 1), "m")
        if QA:
            img = Image.fromarray(np.moveaxis(z["photo"], 0, -1)).resize((2000, 2000))
            d = ImageDraw.Draw(img)
            for x, y, h, r, *_ in trees:  # noqa: B007
                d.ellipse([x / PX - r / PX, y / PX - r / PX, x / PX + r / PX, y / PX + r / PX], outline=(255, 40, 40))
                d.point((x / PX, y / PX), fill=(255, 255, 0))
            img.save(RAW / "qa" / f"{tid}.png")
    (OUT / "trees.bin").write_bytes(b"".join(blobs))
    (OUT / "index.json").write_text(json.dumps({
        "format": "10 bytes a tree, little-endian: u16 x, u16 y (from the chunk's north-west corner, x east, y south, "
                  "1000 m / 65535), u8 height (0.2 m), u8 crown radius (0.05 m), u8 r, g, b (photo colour, sRGB), "
                  "u8 kind (0 spruce, 1 stone pine, 2 larch)",
        "stride": 10, "count": total, "chunks": chunks,
        "source": "swissSURFACE3D raster minus swissALTI3D, 0.5 m; colours SWISSIMAGE 10 cm",
        "attribution": "© swisstopo (swissSURFACE3D, swissALTI3D, SWISSIMAGE)"}, indent=1))
    print(total, "trees in", len(chunks), "tiles,", (OUT / "trees.bin").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()

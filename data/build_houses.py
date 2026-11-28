"""Detailed 3D houses for the map: swisstopo's real building shapes, roofs textured with the aerial photo.

Inputs (download on a Mac, swisstopo is not reachable from the cloud workspace):
  <raw>/gdb/*.gdb        swissBUILDINGS3D 3.0 tiles (STAC ch.swisstopo.swissbuildings3d_3_0, the 2020 .gdb.zip per
                         map sheet, unzipped). Real roof shapes (ridges, hips, dormers, overhangs) and wall heights.
  <raw>/roofs/<k>.jpg    SWISSIMAGE 0.125 m over each OSM outline (data/fetch_houses_raw.py), <k>.json = its bbox.
Needs GDAL's ogr2ogr (the .gdb holds TIN geometries) plus numpy and Pillow.
Run:  python3 data/build_houses.py <raw>
Writes terrain/public/data/houses/
  houses.bin   one merged, indexed mesh: Float32 position (scene metres), Int8 normal (+pad), Float32 data[4],
               Uint32 indices. data = walls (u along the facade m, height above the floor m, tone, facade length m)
               or roofs (atlas u, atlas v, tone, -1).
  houses.json  counts, byte offsets, the scene centre it was baked for, attribution
  roofs.png    the roof photo atlas (data/ktx2/encode.mjs turns it into roofs.ktx2 for the app)
Licence: swisstopo open data, credit "© swisstopo (swissBUILDINGS3D 3.0, SWISSIMAGE)".
"""
import csv, glob, hashlib, json, math, re, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "houses"
DATA = ROOT / "terrain" / "public" / "data"
OUT = DATA / "houses"
ATLAS = (4096, 3072)  # the KTX2 encoder takes at most 12.6 Mpx per image
MIN_AREA = 20  # m² of roof seen from above
csv.field_size_limit(10**9)


def read_layer(gdb, layer):
    """Rows of (uuid, kind, name, [triangles as (3,3) arrays]) from one swissBUILDINGS3D layer."""
    out = RAW / "csv" / f"{gdb.stem}_{layer}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        subprocess.run(["ogr2ogr", "-f", "CSV", "-lco", "GEOMETRY=AS_WKT", "-select", "UUID,OBJEKTART,NAME_KOMPLETT",
                        str(out), str(gdb), layer], check=True, stderr=subprocess.DEVNULL)
    rows = []
    for r in csv.DictReader(open(out)):
        polys = []
        for ring in re.findall(r"\(\(([^()]*)\)", r["WKT"] if "WKT" in r else r["SHAPE"]):
            pts = np.array([[float(v) for v in p.split()] for p in ring.split(",")])
            if len(pts) > 1 and np.allclose(pts[0], pts[-1]):
                pts = pts[:-1]
            if len(pts) >= 3:
                polys.append(pts)
        rows.append((r["UUID"], r["OBJEKTART"], r["NAME_KOMPLETT"], polys))
    return rows


def fan(poly):
    """A planar polygon (n, 3) as triangles; swissBUILDINGS3D faces are triangles or convex quads."""
    return [np.array([poly[0], poly[i], poly[i + 1]]) for i in range(1, len(poly) - 1)]


class Ground:
    """The app's own ground: 2 m detail tiles where they exist, else the 10 m map (bilinear, like geo.heightAt)."""

    def __init__(self):
        m = json.loads((DATA / "terrain.json").read_text())
        self.m = m
        self.z10 = m["min_m"] + np.fromfile(DATA / "heightmap_u16.bin", "<u2").reshape(m["height"], m["width"]) / 65535 * (m["max_m"] - m["min_m"])
        self.ix = json.loads((DATA / "detail" / "index.json").read_text())
        self.tiles = {t["id"]: None for t in self.ix["tiles"]}

    def at(self, e, n):
        tid = f"{int(e // 1000)}_{int(n // 1000)}"
        if tid in self.tiles:
            ix = self.ix
            if self.tiles[tid] is None:
                u = np.fromfile(DATA / "detail" / "height" / f"{tid}.bin", "<u2").reshape(ix["grid"], ix["grid"])
                self.tiles[tid] = ix["min_m"] + u / 65535 * (ix["max_m"] - ix["min_m"])
            e0, n1 = int(e // 1000) * 1000, int(n // 1000) * 1000 + 1000
            return float(self.tiles[tid][int(round((n1 - n) / 2)), int(round((e - e0) / 2))])
        e0, _, _, n1 = self.m["bbox_lv95"]
        cell = self.m["cell_m"]
        c = (e - e0) / cell - 0.5
        r = (n1 - n) / cell - 0.5
        c0 = min(max(int(math.floor(c)), 0), self.z10.shape[1] - 2)
        r0 = min(max(int(math.floor(r)), 0), self.z10.shape[0] - 2)
        fc, fr = min(max(c - c0, 0), 1), min(max(r - r0, 0), 1)
        z = self.z10
        top = z[r0, c0] * (1 - fc) + z[r0, c0 + 1] * fc
        bot = z[r0 + 1, c0] * (1 - fc) + z[r0 + 1, c0 + 1] * fc
        return float(top * (1 - fr) + bot * fr)


class Photos:
    """The roof photo crops, and which one covers a box best."""

    def __init__(self):
        self.crops = []
        for j in sorted(glob.glob(str(RAW / "roofs" / "*.json"))):
            m = json.loads(Path(j).read_text())
            self.crops.append((Path(j).with_suffix(".jpg"), m["bbox"], m["w"], m["h"]))
        self.box = np.array([c[1] for c in self.crops])
        self.cache = {}

    def best(self, e0, n0, e1, n1):
        b = self.box
        ov = np.clip(np.minimum(b[:, 2], e1) - np.maximum(b[:, 0], e0), 0, None) * np.clip(np.minimum(b[:, 3], n1) - np.maximum(b[:, 1], n0), 0, None)
        k = int(np.argmax(ov - 1e-6 * (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])))  # most overlap, then the smallest crop
        return k if ov[k] > 0.6 * (e1 - e0) * (n1 - n0) else None

    def image(self, k):
        if k not in self.cache:
            if len(self.cache) > 64:
                self.cache.clear()
            self.cache[k] = Image.open(self.crops[k][0]).convert("RGB")
        return self.cache[k]

    def cut(self, k, e0, n0, e1, n1, w, h):
        path, (ce0, cn0, ce1, cn1), cw, ch = self.crops[k]
        im = self.image(k)
        sx, sy = cw / (ce1 - ce0), ch / (cn1 - cn0)
        box = ((e0 - ce0) * sx, (cn1 - n1) * sy, (e1 - ce0) * sx, (cn1 - n0) * sy)
        return im.transform((w, h), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC, fillcolor=(118, 114, 108))


def outline(hs):
    """Points every 0.25 m along the roof's outline seen from above (the edge between roof and ground)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    shape = unary_union([Polygon(t[:, :2]).buffer(0.05) for p in hs["Roof"] for t in fan(p)]).buffer(-0.05)
    rings = [g.exterior for g in getattr(shape, "geoms", [shape]) if not g.is_empty]
    pts = []
    for r in rings:
        for d in np.arange(0, r.length, 0.25):
            q = r.interpolate(d)
            pts.append((q.x, q.y))
    return np.array(pts)


def lean(photos, hs, reach=5.0, step=0.25):
    """The aerial photo is not a true orthophoto: a roof is drawn a few metres off its walls, away from the camera,
    the more the taller the house. Find the shift (m east, m north) that puts the photo's strongest edges on the
    roof outline. 0, 0 when nothing stands out."""
    pts = outline(hs)
    if len(pts) < 8:
        return 0.0, 0.0
    e0, n0, e1, n1 = hs["box"]
    m = reach + 1
    w, h = round((e1 - e0 + 2 * m) / step), round((n1 - n0 + 2 * m) / step)
    im = np.asarray(photos.cut(hs["photo"], e0 - m, n0 - m, e1 + m, n1 + m, w, h).convert("L"), np.float32)
    gy, gx = np.gradient(im)
    mag = np.hypot(gx, gy)
    best, at = -1.0, (0.0, 0.0)
    col0 = (pts[:, 0] - (e0 - m)) / step
    row0 = ((n1 + m) - pts[:, 1]) / step
    flat = None
    for dy in np.arange(-reach, reach + 1e-6, step):
        for dx in np.arange(-reach, reach + 1e-6, step):
            c = np.clip(np.round(col0 + dx / step).astype(int), 0, w - 1)
            r = np.clip(np.round(row0 - dy / step).astype(int), 0, h - 1)
            score = mag[r, c].mean() * (1 - 0.02 * math.hypot(dx, dy))  # a small pull towards no shift
            if dx == 0 and dy == 0:
                flat = score
            if score > best:
                best, at = score, (float(dx), float(dy))
    return at if best > 1.15 * flat else (0.0, 0.0)


def pack(sizes, W, H):
    """Shelf packing, tallest first. Returns positions or None if it does not fit."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    pos = [None] * len(sizes)
    x = y = shelf = 0
    for i in order:
        w, h = sizes[i]
        if x + w > W:
            x, y, shelf = 0, y + shelf, 0
        if y + h > H or w > W:
            return None
        pos[i] = (x, y)
        x += w
        shelf = max(shelf, h)
    return pos


def main():
    terrain = json.loads((DATA / "terrain.json").read_text())
    E0, N0, E1, N1 = terrain["bbox_lv95"]
    ec, nc = (E0 + E1) / 2, (N0 + N1) / 2
    # Newest edition per map sheet (2020 over 2015/2016), one record per building UUID.
    sheets = {}
    for g in sorted(glob.glob(str(RAW / "gdb" / "*.gdb"))):
        sheets[Path(g).stem.split("_")[-1]] = Path(g)
    houses = {}
    for sheet, gdb in sorted(sheets.items()):
        for layer in ("Roof", "Wall", "Floor"):
            for uuid, kind, name, polys in read_layer(gdb, layer):
                if not polys:
                    continue
                hs = houses.setdefault(uuid, {"kind": kind, "name": name, "Roof": [], "Wall": [], "Floor": [], "sheet": sheet})
                if hs["sheet"] == sheet:
                    hs[layer] += polys
    print(len(houses), "buildings in", len(sheets), "sheets")
    ground = Ground()
    photos = Photos()
    keep = []
    for uuid, hs in houses.items():
        if not hs["Roof"]:
            continue
        roof = np.concatenate(hs["Roof"])
        e0, n0 = roof[:, 0].min(), roof[:, 1].min()
        e1, n1 = roof[:, 0].max(), roof[:, 1].max()
        if e0 < E0 or e1 > E1 or n0 < N0 or n1 > N1:
            continue
        seen = sum(abs((t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])) / 2 for p in hs["Roof"] for t in fan(p))
        if seen < MIN_AREA:
            continue
        walls = np.concatenate(hs["Wall"]) if hs["Wall"] else roof
        floor = float(min(walls[:, 2].min(), roof[:, 2].min()))
        hs.update(box=(e0 - 0.5, n0 - 0.5, e1 + 0.5, n1 + 0.5), floor=floor, top=float(roof[:, 2].max()), seen=seen, uuid=uuid)
        keep.append(hs)
    print(len(keep), "kept (inside the map, roof of", MIN_AREA, "m² or more)")

    # Roof atlas: each roof's box from the sharpest photo crop that covers it, at one scale that fills the atlas.
    for hs in keep:
        hs["photo"] = photos.best(*hs["box"])
    with_photo = [hs for hs in keep if hs["photo"] is not None]
    lo, hi = 0.08, 0.6
    for _ in range(18):
        s = (lo + hi) / 2
        sizes = [(math.ceil((h["box"][2] - h["box"][0]) / s) + 2, math.ceil((h["box"][3] - h["box"][1]) / s) + 2) for h in with_photo]
        if pack(sizes, *ATLAS):
            hi = s
        else:
            lo = s
    s = max(hi, 0.125)
    sizes = [(math.ceil((h["box"][2] - h["box"][0]) / s) + 2, math.ceil((h["box"][3] - h["box"][1]) / s) + 2) for h in with_photo]
    where = pack(sizes, *ATLAS)
    print(f"atlas {ATLAS[0]} x {ATLAS[1]} at {s:.3f} m a pixel, {len(with_photo)} roofs with a photo, {len(keep) - len(with_photo)} without")
    atlas = Image.new("RGB", ATLAS, (120, 115, 108))
    for hs, (w, h), (x, y) in zip(with_photo, sizes, where):
        e0, n0, e1, n1 = hs["box"]
        # One pixel of border repeats the edge so mipmaps do not bleed the neighbour in.
        pe, pn = s, s
        dx, dy = hs["shift"] = lean(photos, hs)
        im = photos.cut(hs["photo"], e0 - pe + dx, n0 - pn + dy, e1 + pe + dx, n1 + pn + dy, w, h)
        atlas.paste(im, (x, y))
        hs["uv"] = ((x + 1) / ATLAS[0], (y + 1) / ATLAS[1], (x + w - 1) / ATLAS[0], (y + h - 1) / ATLAS[1])

    shifted = [h["shift"] for h in with_photo if h["shift"] != (0.0, 0.0)]
    print(len(shifted), "roof photos shifted to fit, median", np.median([math.hypot(*v) for v in shifted]) if shifted else 0, "m")
    # Roofs no photo crop covers (buildings OpenStreetMap does not have): their boxes, for fetch_houses_raw.py --extra
    (RAW / "missing_roofs.json").write_text(json.dumps([[round(v, 1) for v in h["box"]] for h in keep if h["photo"] is None]))

    # Mesh.
    P, Nn, D, I = [], [], [], []

    def vert(p, n, d):
        P.append((p[0] - ec, p[2], nc - p[1]))
        Nn.append(n)
        D.append(d)
        return len(P) - 1

    tris_roof = tris_wall = 0
    records = []
    for hs in keep:
        h = int(hashlib.md5(hs["uuid"].encode()).hexdigest()[:8], 16) / 2**32
        tone = h
        tall = hs["top"] - hs["floor"]
        if hs["kind"] in ("Kapelle", "Sakrales Gebaeude"):
            tone = 0.62 + 0.3 * h  # white plaster
        elif hs["floor"] > 2400:
            tone = 0.97  # mountain huts: stone walls
        elif tall > 16 or hs["seen"] > 450:
            tone = (0.62 + 0.3 * h) if h > 0.35 else 0.6 * h  # big hotels: mostly plaster
        e0, n0, e1, n1 = hs["box"]
        # Ground under the building in the app: walls reach a little below its lowest point, so nothing floats.
        g = min(ground.at(e, n) for e in (e0, (e0 + e1) / 2, e1) for n in (n0, (n0 + n1) / 2, n1))
        bottom = min(hs["floor"], g) - 2.5
        v0 = len(P)
        uv = hs.get("uv")
        for poly in hs["Roof"]:
            for t in fan(poly):
                n = np.cross(t[1] - t[0], t[2] - t[0])
                L = np.linalg.norm(n)
                if L < 1e-6:
                    continue
                n = n / L
                if n[2] < 0:
                    n, t = -n, t[::-1]
                nn = (int(round(n[0] * 127)), int(round(n[2] * 127)), int(round(-n[1] * 127)), 0)
                ids = []
                for p in t:
                    if uv:
                        u = uv[0] + (p[0] - e0) / (e1 - e0) * (uv[2] - uv[0])
                        v = uv[1] + (n1 - p[1]) / (n1 - n0) * (uv[3] - uv[1])
                    else:
                        u = v = -1
                    ids.append(vert(p, nn, (u, v, tone, -1)))
                I.extend(ids)
                tris_roof += 1
        # Walls: facade planes get a coordinate along the wall so windows line up across its triangles.
        planes = {}
        plan = [t[:, :2] for p in hs["Floor"] for t in fan(p)]

        def inside(x, y):
            for a, b, c in plan:
                d1 = (x - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (y - b[1])
                d2 = (x - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (y - c[1])
                d3 = (x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])
                if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
                    return True
            return False
        for poly in hs["Wall"]:
            for t in fan(poly):
                n = np.cross(t[1] - t[0], t[2] - t[0])
                L = np.linalg.norm(n)
                if L < 1e-6:
                    continue
                n = n / L
                hn = math.hypot(n[0], n[1])
                if hn < 0.3:
                    continue  # nearly flat pieces: not a facade
                nx, ny = n[0] / hn, n[1] / hn
                # Face outwards: a step out of the wall must leave the floor plan (the roof would not do, it overhangs).
                mx, my = t[:, 0].mean(), t[:, 1].mean()
                if inside(mx + 0.3 * nx, my + 0.3 * ny) and not inside(mx - 0.3 * nx, my - 0.3 * ny):
                    nx, ny, n = -nx, -ny, -n
                key = (round(math.degrees(math.atan2(ny, nx)) / 4), round((t[0, 0] * nx + t[0, 1] * ny) / 0.5))
                planes.setdefault(key, []).append((t, (nx, ny, n[2])))
        for tris in planes.values():
            nx, ny, _ = tris[0][1]
            tx, ty = -ny, nx  # along the facade
            us = [p[0] * tx + p[1] * ty for t, _ in tris for p in t]
            u0, u1 = min(us), max(us)
            lowest = min(p[2] for t, _ in tris for p in t)
            for t, (ax, ay, az) in tris:
                nn = (int(round(ax * 127)), 0, int(round(-ay * 127)), 0)
                ids = []
                for p in t:
                    z = p[2]
                    if z - lowest < 0.05 and z < ground.at(p[0], p[1]) + 2.5:
                        z = bottom  # the foot of the wall goes on down under the app's ground (not a dormer's)
                    ids.append(vert((p[0], p[1], z), nn, (p[0] * tx + p[1] * ty - u0, z - hs["floor"], tone, u1 - u0)))
                I.extend(ids)
                tris_wall += 1
        records.append(hs)
    P = np.array(P, np.float32)
    Nn = np.array(Nn, np.int8)
    D = np.array(D, np.float32)
    I = np.array(I, np.uint32)
    # Weld identical vertices (same position, normal and data) to shrink the file.
    key = np.concatenate([P.view(np.uint32), Nn.view(np.uint8).reshape(-1, 4).astype(np.uint32), D.view(np.uint32)], axis=1)
    uniq, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    P, Nn, D, I = P[first], Nn[first], D[first], inv.reshape(-1)[I].astype(np.uint32)
    OUT.mkdir(parents=True, exist_ok=True)
    blob = P.tobytes() + Nn.tobytes() + D.tobytes() + I.tobytes()
    (OUT / "houses.bin").write_bytes(blob)
    meta = {
        "attribution": "© swisstopo (swissBUILDINGS3D 3.0, SWISSIMAGE)",
        "houses": len(records), "vertices": len(P), "indices": len(I),
        "triangles": {"roof": tris_roof, "wall": tris_wall},
        "layout": {"position": [0, "float32", 3], "normal": [P.nbytes, "int8", 4], "data": [P.nbytes + Nn.nbytes, "float32", 4],
                   "index": [P.nbytes + Nn.nbytes + D.nbytes, "uint32", 1]},
        "scene_centre_lv95": [ec, nc], "atlas": "roofs.ktx2", "atlas_px": ATLAS, "atlas_m_per_px": round(s, 3),
        "names": {hs["name"]: [round((hs["box"][0] + hs["box"][2]) / 2), round((hs["box"][1] + hs["box"][3]) / 2)] for hs in records if hs["name"]},
    }
    (OUT / "houses.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    png = RAW / "atlas" / "roofs.png"
    png.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(png)
    atlas.save(RAW / "atlas" / "roofs_preview.jpg", quality=85)
    print(json.dumps({k: meta[k] for k in ("houses", "vertices", "indices", "triangles", "atlas_m_per_px")}), len(blob) // 1024, "KB", "atlas ->", png)


if __name__ == "__main__":
    main()

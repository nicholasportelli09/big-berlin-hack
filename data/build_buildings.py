"""3D buildings for the map: OSM footprints with a height, standing on the terrain.

Input: raw/buildings.osm.json from data/fetch_detail_raw.py (Overpass, ODbL: "© OpenStreetMap contributors").
Run:  uv run --python 3.12 --with numpy --with pyproj data/build_buildings.py [raw_dir]
Writes terrain/public/data/buildings.json:
  { attribution, count, buildings: [{ ring: [[e, n], ...] (LV95 m, closed, counter-clockwise), base_m, height_m, kind }] }
base_m is the lowest ground under the footprint (2 m grid inside the detail tiles, else the 10 m map), so walls reach
the ground on slopes. Extrude each ring from base_m to base_m + height_m and merge all into one mesh (one draw call).
"""
import json, sys
from pathlib import Path

import numpy as np
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "detail"
DATA = ROOT / "terrain" / "public" / "data"
to_lv95 = Transformer.from_crs("EPSG:4326", "EPSG:2056", always_xy=True)
KIND_HEIGHT = {"hut": 8, "alpine_hut": 8, "hotel": 14, "church": 14, "chapel": 7, "cabin": 5, "shed": 3.5,
               "garage": 3, "roof": 4, "house": 9, "apartments": 13, "residential": 10, "train_station": 9}


class Ground:
    def __init__(self):
        m = json.loads((DATA / "terrain.json").read_text())
        self.m = m
        self.z10 = m["min_m"] + np.fromfile(DATA / "heightmap_u16.bin", "<u2").reshape(m["height"], m["width"]) / 65535 * (m["max_m"] - m["min_m"])
        self.ix = json.loads((DATA / "detail" / "index.json").read_text())
        self.tiles = {t["id"]: None for t in self.ix["tiles"]}

    def at(self, e, n):
        tid = f"{int(e // 1000)}_{int(n // 1000)}"
        if tid in self.tiles:
            if self.tiles[tid] is None:
                ix = self.ix
                u = np.fromfile(DATA / "detail" / "height" / f"{tid}.bin", "<u2").reshape(ix["grid"], ix["grid"])
                self.tiles[tid] = ix["min_m"] + u / 65535 * (ix["max_m"] - ix["min_m"])
            e0, n1 = int(e // 1000) * 1000, int(n // 1000) * 1000 + 1000
            return float(self.tiles[tid][int(round((n1 - n) / 2)), int(round((e - e0) / 2))])
        e0, _, _, n1 = self.m["bbox_lv95"]
        c, r = int((e - e0) // self.m["cell_m"]), int((n1 - n) // self.m["cell_m"])
        if 0 <= r < self.z10.shape[0] and 0 <= c < self.z10.shape[1]:
            return float(self.z10[r, c])
        return None


def height(tags):
    for k in ("height", "building:height"):
        try:
            return max(2.5, min(80.0, float(str(tags[k]).replace("m", "").strip())))
        except (KeyError, ValueError):
            pass
    try:
        return float(tags["building:levels"]) * 3 + 1.5
    except (KeyError, ValueError):
        pass
    kind = tags.get("tourism") if tags.get("tourism") == "alpine_hut" else tags.get("building")
    return float(KIND_HEIGHT.get(kind, 7))


def main():
    osm = json.loads((RAW / "buildings.osm.json").read_text())
    g = Ground()
    e0, n0, e1, n1 = g.m["bbox_lv95"]
    out = []
    for w in osm["elements"]:
        if w.get("type") != "way" or "geometry" not in w:
            continue
        pts = [to_lv95.transform(p["lon"], p["lat"]) for p in w["geometry"]]
        if len(pts) < 4 or not all(e0 <= e < e1 and n0 <= n < n1 for e, n in pts):
            continue
        ring = np.array(pts)
        area2 = np.sum(ring[:-1, 0] * ring[1:, 1] - ring[1:, 0] * ring[:-1, 1])
        if abs(area2) / 2 < 6:  # under 6 m², not worth a draw
            continue
        if area2 < 0:
            ring = ring[::-1]
        ground = [g.at(e, n) for e, n in ring]
        if any(v is None for v in ground):
            continue
        tags = w.get("tags", {})
        out.append({"ring": np.round(ring, 1).tolist(), "base_m": round(min(ground) - 0.5, 1),
                    "height_m": round(height(tags) + (max(ground) - min(ground)), 1),
                    "kind": tags.get("tourism") or tags.get("building", "yes"), "name": tags.get("name")})
    for b in out:
        if b["name"] is None:
            del b["name"]
    doc = {"attribution": "© OpenStreetMap contributors (ODbL)", "count": len(out), "buildings": out}
    (DATA / "buildings.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
    print(len(out), "buildings,", (DATA / "buildings.json").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()

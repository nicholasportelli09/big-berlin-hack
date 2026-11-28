"""Animatic v2: pin the real SUMMIT app screens onto the phone in storyboard stills 06, 07 and 08.

Per output frame: the still gets the cut's storyboard move (shotlist.move_at), the app screen is warped onto the
phone's display with a homography from 4 measured corners, masked to the display's rounded corners, kept under the
hooves (hand-traced occlusion polygons) and given a faint glass sheen. Shot 08's concept phone is wider than a real
handset, so the still is narrowed first (the right part of the phone slides left) instead of stretching the UI.

Output: ~/summit-assets/film/renders/comp/shot-XX/0001.png ... at 1920x1080 with the move baked in; cut.py plays
those as is (rendered shots in renders/final still win).

Run with Blender's bundled Python (numpy + OpenImageIO), no Blender process needed:
  BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
  $BP -I film/scripts/comp/ui_comp.py [--shots 06 07 08] [--check] [--only 0 30 60]
  --check: overlay stills (display quad + occluders) in ~/summit-assets/film/previews/comp/
  --ui DIR / --rec DIR: plates folder and recording-frames folder (frames NNNN.png + times.csv)
"""
import argparse
import bisect
import csv
import os
import sys

import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "film", "scripts", "lib"))
import shotlist as SL  # noqa: E402

ASSETS = os.path.expanduser("~/summit-assets/film")
FRAMES_V5 = os.path.join(REPO, "docs", "launch-animation", "frames-v5")
OUT = os.path.join(ASSETS, "renders", "comp")
PREV = os.path.join(ASSETS, "previews", "comp")

UI_W, UI_H = 1206, 2622      # plate size (iPhone 16 Pro class, portrait)
UI_RADIUS = 150.0             # display corner radius in plate px
WORK_W = 640                  # plates are pre-scaled to this width before warping
WORK_H = round(WORK_W * UI_H / UI_W)
SS = 3                        # supersamples per axis inside the screen area
STILL_W, STILL_H = 1440, 810

ap = argparse.ArgumentParser()
ap.add_argument("--shots", nargs="*", default=["06", "07", "08"])
ap.add_argument("--check", action="store_true")
ap.add_argument("--only", nargs="*", type=int, default=None, help="render only these local frames (0-based)")
ap.add_argument("--ui", default=os.path.join(ASSETS, "ui-plates-glass"))
ap.add_argument("--rec", default=os.path.join(ASSETS, "cache", "ui-glass", "hero"))
ap.add_argument("--out", default=OUT)
args = ap.parse_args()


# ---------------------------------------------------------------- image io

def load(path, size=None):
    buf = oiio.ImageBuf(path)
    if size is not None:
        spec = buf.spec()
        if (spec.width, spec.height) != size:
            buf = oiio.ImageBufAlgo.resize(buf, filtername="lanczos3",
                                           roi=oiio.ROI(0, size[0], 0, size[1], 0, 1, 0, buf.nchannels))
    a = buf.get_pixels(oiio.FLOAT)
    if a.shape[2] == 1:
        a = np.repeat(a, 3, axis=2)
    return np.ascontiguousarray(a[:, :, :3], dtype=np.float32)


def save(path, rgb):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w = rgb.shape[:2]
    buf = oiio.ImageBuf(oiio.ImageSpec(w, h, 3, oiio.UINT8))
    buf.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, 3), np.clip(rgb, 0, 1).astype(np.float32))
    if not buf.write(path):
        raise RuntimeError(buf.geterror())


# ---------------------------------------------------------------- screen sources

class Screens:
    """App screens: single plates by name, and recording frames by time (seconds)."""

    def __init__(self, ui_dir, rec_dir):
        self.ui_dir, self.rec_dir = ui_dir, rec_dir
        self.cache = {}
        times_csv = os.path.join(os.path.dirname(rec_dir.rstrip("/")), "hero_times.csv")
        if not os.path.exists(times_csv):
            times_csv = os.path.join(rec_dir, "times.csv")
        self.times = []
        if os.path.exists(times_csv):
            with open(times_csv) as f:
                self.times = [float(r[0]) for r in csv.reader(f) if r and r[0].strip()]

    def _get(self, path):
        if path not in self.cache:
            if len(self.cache) > 160:
                self.cache.pop(next(iter(self.cache)))
            self.cache[path] = load(path, (WORK_W, WORK_H))
        return self.cache[path]

    def plate(self, name):
        return self._get(os.path.join(self.ui_dir, name))

    def at(self, t):
        """Recording frame shown at time t (the last frame whose timestamp is <= t)."""
        i = max(0, bisect.bisect_right(self.times, t + 1e-6) - 1)
        return self._get(os.path.join(self.rec_dir, f"{i + 1:04d}.png"))


# ---------------------------------------------------------------- geometry

def homography(src, dst):
    a = []
    for (x, y), (X, Y) in zip(src, dst):
        a.append([x, y, 1, 0, 0, 0, -X * x, -X * y, -X])
        a.append([0, 0, 0, x, y, 1, -Y * x, -Y * y, -Y])
    _, _, vt = np.linalg.svd(np.asarray(a, float))
    h = vt[-1].reshape(3, 3)
    return h / h[2, 2]


def inside_polygon(x, y, poly):
    """Even-odd point-in-polygon for arrays of points."""
    res = np.zeros(x.shape, bool)
    n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]
        x2, y2 = poly[(k + 1) % n]
        cond = (y1 > y) != (y2 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xint = (x2 - x1) * (y - y1) / (y2 - y1) + x1
        res ^= cond & (x < xint)
    return res


def bilinear(img, x, y):
    """Sample img (h, w, 3) at continuous pixel-centre coordinates x, y (arrays), edge-clamped."""
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    a = img[y0, x0]
    b = img[y0, x0 + 1]
    c = img[y0 + 1, x0]
    d = img[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ---------------------------------------------------------------- still prep

def narrow_phone(still, x_cut, x_end, shift, fade=30):
    """Slide the band [x_cut, x_end) of the still left by `shift` px (cross-faded at both ends)."""
    out = still.copy()
    w = still.shape[1]
    for x in range(max(0, x_cut - fade), min(w, x_end)):
        if x < x_cut:
            t = (x - (x_cut - fade)) / fade
        elif x > x_end - fade:
            t = (x_end - x) / fade
        else:
            t = 1.0
        t = t * t * (3 - 2 * t)
        src = min(w - 1, x + shift)
        out[:, x] = still[:, x] * (1 - t) + still[:, src] * t
    return out


# ---------------------------------------------------------------- per-shot setup (still coordinates, 1440x810)

# The team's Liquid Glass app (ui-plates-glass, one-take recording hero.mp4 with long holds trimmed here).
# Plate px (1206 x 2622): the home's round camera button, the result card's top, its "Show on map" button.
CAMERA_BTN = ("circle", 949, 2376, 82)
SHOW_ON_MAP = ("rect", 626, 2262, 1112, 2430)
CARD_TOP = 1650


def card_slide(scr, t):
    """The result card rising over the checking screen (t 0..1, ease-out)."""
    base, card = scr.plate("03-checking.png"), scr.plate("04-result.png")
    e = 1 - (1 - min(max(t, 0.0), 1.0)) ** 3
    top = round(CARD_TOP * WORK_H / UI_H)
    d = int(round((WORK_H - top) * (1 - e)))
    out = base.copy()
    if d < WORK_H - top:
        out[top + d:] = card[top:WORK_H - d]
    return out


def tl_06(scr, i):
    # SUMMIT home (glass); Rust's right pad presses the round camera button at the bottom right,
    # then the camera sheet starts to rise as we cut (recording 14.94 s on).
    if i < 26:
        return scr.plate("01-home.png"), {}
    if i < 30:
        return scr.plate("01-home.png"), {"press": (CAMERA_BTN, 0.8)}
    return scr.at(14.94 + (i - 30) / 24.0), {}


def tl_07(scr, i):
    # Live viewfinder on the stone; shutter pressed at 12 (screen blinks), the captured frame holds with the
    # pressed shutter, then "Checking on this phone…" for the last frames and we cut on the check.
    if i < 12:
        return scr.plate("02-viewfinder.png"), {}
    if i < 28:
        return scr.at(34.57), {"flash": {12: 0.62, 13: 0.86}.get(i, 1.0)}
    return scr.plate("03-checking.png"), {}


def tl_08(scr, i):
    # "Checking on this phone…" (readable here: the hoof is on the left), the AVOID result card rises,
    # Rust taps "Show on map", the camera sheet drops onto the map with the traced lines around the
    # possible crevasse, and the detour holds.
    if i < 10:
        return scr.plate("03-checking.png"), {}
    if i < 16:
        return card_slide(scr, (i - 9) / 6.0), {}
    if i < 34:
        return scr.plate("04-result.png"), {}
    if i < 38:
        return scr.plate("04-result.png"), {"press": (SHOW_ON_MAP, 0.86)}
    if i < 53:
        return scr.at(58.53 + (i - 38) * (0.63 / 15.0)), {}
    return scr.plate("05-detour.png"), {}


SHOTS = {
    "06": dict(
        quad=[(683.8, 41.5), (1006.8, 41.5), (1015.2, 713.0), (683.8, 713.0)],
        occluders=[[(1016, 570), (1000, 582), (985, 588), (968, 597), (955, 607), (947, 620), (944, 635),
                    (946, 650), (953, 663), (963, 677), (975, 690), (988, 702), (998, 713), (1005, 726),
                    (1080, 726), (1080, 560)]],
        timeline=tl_06),
    "07": dict(
        quad=[(672.5, 87.0), (952.0, 87.0), (972.4, 692.5), (673.0, 692.5)],
        occluders=[[(805, 730), (806, 690), (808, 660), (810, 632), (813, 612), (820, 602), (830, 596),
                    (845, 591), (860, 589), (875, 589), (890, 590), (910, 595), (930, 602), (950, 612),
                    (975, 625), (995, 640), (995, 730)]],
        timeline=tl_07),
    "08": dict(
        narrow=dict(x_cut=720, x_end=1075, shift=58),
        quad=[(608.0, 23.5), (939.2, 23.5), (955.5, 762.5), (608.0, 762.5)],
        occluders=[[(585, 278), (598, 281), (606, 286), (613, 293), (617, 305), (619, 325), (619, 360),
                    (618, 395), (615, 427), (611, 447), (606, 458), (585, 464)]],
        timeline=tl_08),
}


# ---------------------------------------------------------------- frame render

def render_frame(sid, cfg, still2x, ui, fx, i, check=False):
    s, ox, oy = SL.move_at(sid, i)
    k = (SL.W / STILL_W) * s                      # still px -> output px
    # Base frame: output pixel centres -> still coords -> 2x still pixel centres (separable: no rotation).
    X = np.arange(SL.W, dtype=np.float32) + 0.5
    Y = np.arange(SL.H, dtype=np.float32) + 0.5
    u = STILL_W / 2 + (X - SL.W / 2 - ox) / k
    v = STILL_H / 2 + (Y - SL.H / 2 + oy) / k
    uu, vv = np.meshgrid(2 * u - 0.5, 2 * v - 0.5)
    frame = bilinear(still2x, uu, vv)

    quad = cfg["quad"]
    Hm = homography([(0, 0), (1, 0), (1, 1), (0, 1)], quad)
    Hi = np.linalg.inv(Hm)
    qx = [SL.W / 2 + (px - STILL_W / 2) * k + ox for px, _ in quad]
    qy = [SL.H / 2 + (py - STILL_H / 2) * k - oy for _, py in quad]
    x0, x1 = max(0, int(min(qx)) - 4), min(SL.W, int(max(qx)) + 5)
    y0, y1 = max(0, int(min(qy)) - 4), min(SL.H, int(max(qy)) + 5)
    if x1 <= x0 or y1 <= y0:
        return frame
    gx = np.arange(x0, x1, dtype=np.float32)
    gy = np.arange(y0, y1, dtype=np.float32)
    off = (np.arange(SS, dtype=np.float32) + 0.5) / SS
    sx = (gx[None, :, None, None] + off[None, None, None, :])          # (1, w, 1, SS)
    sy = (gy[:, None, None, None] + off[None, None, :, None])          # (h, 1, SS, 1)
    sx, sy = np.broadcast_arrays(sx, sy)                               # (h, w, SS, SS)
    su = STILL_W / 2 + (sx - SL.W / 2 - ox) / k
    sv = STILL_H / 2 + (sy - SL.H / 2 + oy) / k
    den = Hi[2, 0] * su + Hi[2, 1] * sv + Hi[2, 2]
    p = (Hi[0, 0] * su + Hi[0, 1] * sv + Hi[0, 2]) / den               # 0..1 across the display
    q = (Hi[1, 0] * su + Hi[1, 1] * sv + Hi[1, 2]) / den
    px, py = p * UI_W, q * UI_H
    pad = 6.0
    in_quad = (px > -pad) & (px < UI_W + pad) & (py > -pad) & (py < UI_H + pad)
    dx = np.maximum(np.abs(px - UI_W / 2) - (UI_W / 2 - UI_RADIUS), 0)
    dy = np.maximum(np.abs(py - UI_H / 2) - (UI_H / 2 - UI_RADIUS), 0)
    edge = UI_RADIUS - np.sqrt(dx * dx + dy * dy)                      # distance inside the rounded rect
    in_rr = (edge > 0) & (px >= 0) & (px <= UI_W) & (py >= 0) & (py <= UI_H)
    occ = np.zeros(in_quad.shape, bool)
    for poly in cfg["occluders"]:
        occ |= inside_polygon(su, sv, poly)

    col = bilinear(ui, p * WORK_W - 0.5, q * WORK_H - 0.5)            # (h, w, SS, SS, 3)
    col = 0.035 + 0.93 * col                                           # outdoor screen: lifted blacks
    col = col * fx.get("flash", 1.0)
    if "press" in fx:
        shape, dim = fx["press"]
        if shape[0] == "circle":
            _, cx, cy, r = shape
            inb = (px - cx) ** 2 + (py - cy) ** 2 <= r * r
        else:
            _, bx0, by0, bx1, by1 = shape
            inb = (px >= bx0) & (px <= bx1) & (py >= by0) & (py <= by1)
        col = np.where(inb[..., None], col * dim, col)
    # display edge: a hint of the black mask line, and a faint sheen of sky on the glass
    shade = np.clip(edge / 10.0, 0, 1)[..., None]
    col = col * (0.72 + 0.28 * shade)
    sheen = 0.045 * np.clip(1.0 - (0.55 * p + q) / 0.62, 0, 1) ** 2
    col = col + sheen[..., None] * np.array([0.92, 0.96, 1.0], np.float32)
    bezel = np.array([0.018, 0.02, 0.024], np.float32)
    c = np.where(in_rr[..., None], col, bezel)
    a = (in_quad & ~occ).astype(np.float32)[..., None]
    C = (c * a).mean(axis=(2, 3))
    A = a.mean(axis=(2, 3))
    region = frame[y0:y1, x0:x1]
    frame[y0:y1, x0:x1] = region * (1 - A) + C

    if check:   # outline the quad and the occluders
        for poly, colr in [(quad, (1, 0, 0))] + [(o, (0, 1, 0)) for o in cfg["occluders"]]:
            pts = [(SL.W / 2 + (a_ - STILL_W / 2) * k + ox, SL.H / 2 + (b_ - STILL_H / 2) * k - oy) for a_, b_ in poly]
            for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
                n = int(max(abs(xb - xa), abs(yb - ya))) + 1
                xs = np.clip(np.linspace(xa, xb, n).astype(int), 0, SL.W - 1)
                ys = np.clip(np.linspace(ya, yb, n).astype(int), 0, SL.H - 1)
                frame[ys, xs] = colr
    return frame


def main():
    scr = Screens(args.ui, args.rec)
    for sid in args.shots:
        cfg = SHOTS[sid]
        n = SL.SHOT[sid][1]
        still = load(os.path.join(FRAMES_V5, f"shot-{sid}.jpg"))
        if "narrow" in cfg:
            still = narrow_phone(still, **cfg["narrow"])
        buf = oiio.ImageBuf(oiio.ImageSpec(STILL_W, STILL_H, 3, oiio.FLOAT))
        buf.set_pixels(oiio.ROI(0, STILL_W, 0, STILL_H, 0, 1, 0, 3), still)
        big = oiio.ImageBufAlgo.resize(buf, filtername="lanczos3", roi=oiio.ROI(0, 2 * STILL_W, 0, 2 * STILL_H, 0, 1, 0, 3))
        still2x = big.get_pixels(oiio.FLOAT)[:, :, :3].astype(np.float32)
        frames = args.only if args.only is not None else range(n)
        for i in frames:
            ui, fx = cfg["timeline"](scr, i)
            img = render_frame(sid, cfg, still2x, ui, fx, i, check=args.check)
            if args.check:
                save(os.path.join(PREV, f"check-{sid}-{i:03d}.png"), img)
            else:
                save(os.path.join(args.out, f"shot-{sid}", f"{i + 1:04d}.png"), img)
        print(f"shot {sid}: {len(list(frames))} frames", "(check)" if args.check else f"-> {args.out}/shot-{sid}")


if __name__ == "__main__":
    main()

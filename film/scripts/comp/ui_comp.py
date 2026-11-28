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
ap.add_argument("--shots", nargs="*", default=["03", "04", "06", "07", "08"])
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


# ---------------------------------------------------------------- 2D edits inside a still (Cloud Assistant, 03-04)
# The fictional, unbranded Cloud Assistant screens already in stills 03/04 are animated in place: the question is
# typed and sent, a spinner turns, the error lands, "Try again" is pressed, the spinner turns again, same error.

_rng = np.random.default_rng(7)


def fill_rect(img, x0, y0, x1, y1, pad=3):
    """Paint a rect with the surrounding background (Coons-style blend of the border rows/columns + faint grain)."""
    L = img[y0:y1, x0 - pad - 3:x0 - pad].mean(axis=1)
    R = img[y0:y1, x1 + pad:x1 + pad + 3].mean(axis=1)
    T = img[y0 - pad - 3:y0 - pad, x0:x1].mean(axis=0)
    B = img[y1 + pad:y1 + pad + 3, x0:x1].mean(axis=0)
    tx = np.linspace(0, 1, x1 - x0, dtype=np.float32)[None, :, None]
    ty = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None, None]
    h = L[:, None] * (1 - tx) + R[:, None] * tx
    v = T[None] * (1 - ty) + B[None] * ty
    img[y0:y1, x0:x1] = 0.5 * (h + v) + _rng.normal(0, 0.0035, (y1 - y0, x1 - x0, 1)).astype(np.float32)


def rounded_alpha(x0, y0, x1, y1, r, ss=3):
    """Anti-aliased coverage of a rounded rect on its integer bounding box."""
    ys, xs = np.mgrid[int(y0):int(np.ceil(y1)), int(x0):int(np.ceil(x1))]
    acc = np.zeros(xs.shape, np.float32)
    off = (np.arange(ss) + 0.5) / ss
    cx, cy, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    for oy in off:
        for ox in off:
            dx = np.maximum(np.abs(xs + ox - cx) - (hw - r), 0)
            dy = np.maximum(np.abs(ys + oy - cy) - (hh - r), 0)
            acc += (dx * dx + dy * dy) <= r * r
    return int(x0), int(y0), acc / ss ** 2


def blend(img, x0, y0, a, color, keep=None):
    h, w = a.shape
    a = a[..., None]
    if keep is not None:
        a = a * (1 - keep[y0:y0 + h, x0:x0 + w, None])
    img[y0:y0 + h, x0:x0 + w] = img[y0:y0 + h, x0:x0 + w] * (1 - a) + np.asarray(color, np.float32) * a


def draw_spinner(img, cx, cy, r, w, rot, color, alpha=1.0, n=8, duty=0.55, ss=3):
    """A thin dashed ring; the leading dash is brightest so the turn reads."""
    x0, x1 = int(cx - r - w - 2), int(cx + r + w + 3)
    y0, y1 = int(cy - r - w - 2), int(cy + r + w + 3)
    ys, xs = np.mgrid[y0:y1, x0:x1]
    acc = np.zeros(xs.shape, np.float32)
    off = (np.arange(ss) + 0.5) / ss
    per = 360.0 / n
    for oy in off:
        for ox in off:
            dx, dy = xs + ox - cx, ys + oy - cy
            rr = np.sqrt(dx * dx + dy * dy)
            ang = (np.degrees(np.arctan2(dy, dx)) - rot) % 360.0
            k = np.floor(ang / per)
            on = (np.abs(rr - r) <= w / 2) & ((ang % per) < per * duty)
            acc += on * (0.28 + 0.72 * (k / (n - 1)))
    blend(img, x0, y0, acc / ss ** 2 * alpha, color)


def paste(img, src, rect, dx=0, dy=0, alpha=1.0):
    """Alpha-paste src[rect] onto img at rect shifted by (dx, dy)."""
    x0, y0, x1, y1 = rect
    patch = src[y0:y1, x0:x1]
    tx, ty = x0 + dx, y0 + dy
    img[ty:ty + (y1 - y0), tx:tx + (x1 - x0)] = (img[ty:ty + (y1 - y0), tx:tx + (x1 - x0)] * (1 - alpha)
                                                  + patch * alpha)


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# Shot 03 geometry (still px): question bubble, spinner, a typing field drawn at the bottom of the chat,
# the hoof that covers the field's left part (never painted over).
B03 = (842, 179, 1102, 250)
TXT03 = (860, 196, 1086, 234)
SPIN03 = (931, 300, 17.0, 2.6)
FIELD03 = (764, 692, 1097, 740, 22)
HOOF03 = [(740, 656), (800, 659), (837, 668), (855, 678), (870, 690), (878, 707), (877, 730), (869, 760), (740, 760)]
_c03 = {}


def fx_03(still, i):
    if not _c03:
        clean = still.copy()
        fill_rect(clean, *B03[:4])
        fill_rect(clean, 908, 278, 955, 323)
        ys, xs = np.mgrid[0:STILL_H, 0:STILL_W]
        _c03["keep"] = inside_polygon(xs + 0.5, ys + 0.5, HOOF03).astype(np.float32)
        L = still[TXT03[1]:TXT03[3], TXT03[0]:TXT03[2]] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        _c03["text"] = np.clip((L - 0.47) / (0.80 - 0.47), 0, 1)
        _c03["clean"] = clean
    img = _c03["clean"].copy()
    keep = _c03["keep"]
    bg = img[600, 930].copy()
    fx0, fy0, fx1, fy1, fr = FIELD03
    if i < 14:   # typing field with the question, its last letters appearing as the hoof finishes typing
        x0, y0, a = rounded_alpha(fx0, fy0, fx1, fy1, fr)
        blend(img, x0, y0, a, bg * 1.35 + 0.012, keep)
        inner = rounded_alpha(fx0 + 1.5, fy0 + 1.5, fx1 - 1.5, fy1 - 1.5, fr - 1.5)[2]
        ring = np.clip(a - np.pad(inner, ((0, a.shape[0] - inner.shape[0]), (0, a.shape[1] - inner.shape[1]))), 0, 1)
        blend(img, x0, y0, ring * 0.55, (0.55, 0.52, 0.6), keep)
        txt = _c03["text"]
        tw = txt.shape[1]
        reveal = int(tw * (0.66 + 0.34 * min(1.0, (i + 1) / 13.0)))
        reveal = max(1, reveal - reveal % 11)
        sub = txt[:, :reveal]
        tx, ty = fx0 + 18, fy0 + (fy1 - fy0 - sub.shape[0]) // 2
        blend(img, tx, ty, sub, (0.93, 0.91, 0.95), keep)
        if i % 12 < 7:   # caret
            blend(img, tx + reveal + 2, ty + 4, np.ones((sub.shape[0] - 8, 2), np.float32) * 0.9, (0.72, 0.62, 0.95), keep)
    else:        # sent: the bubble rises into place, then the spinner turns
        a = smooth((i - 14) / 3.0)
        paste(img, still, B03, dy=int(round(10 * (1 - a))), alpha=a)
        if i >= 18:
            cx, cy, r, w = SPIN03
            draw_spinner(img, cx, cy, r, w, rot=(i - 18) * 17.0, color=(0.86, 0.84, 0.88), alpha=smooth((i - 17) / 2.0))
    return img


# Shot 04: the error panel, its "Try again" button; the retry spinner sits where the panel was.
PANEL04 = (729, 331, 1065, 504)
BTN04 = (796, 416, 1002, 470, 26)
_c04 = {}


def fx_04(still, i):
    if not _c04:
        clean = still.copy()
        fill_rect(clean, *PANEL04)
        _c04["clean"] = clean
    img = _c04["clean"].copy()
    shown = i < 19 or i >= 29
    if shown:
        a = smooth(i / 3.0) if i < 19 else smooth((i - 29) / 3.0)
        dy = int(round(6 * (1 - a)))
        src = still
        if 17 <= i < 19:     # "Try again" pressed
            src = still.copy()
            bx0, by0, bx1, by1, br = BTN04
            x0, y0, pa = rounded_alpha(bx0, by0, bx1, by1, br)
            region = src[y0:y0 + pa.shape[0], x0:x0 + pa.shape[1]]
            src[y0:y0 + pa.shape[0], x0:x0 + pa.shape[1]] = region * (1 - pa[..., None] * 0.22)
        paste(img, src, PANEL04, dy=dy, alpha=a)
    else:
        draw_spinner(img, 897, 412, 17.0, 2.6, rot=(i - 19) * 17.0, color=(0.84, 0.85, 0.88),
                     alpha=smooth((i - 18) / 2.0))
    return img


# App switch at the start of 06: the Cloud Assistant (lifted from still 04's screen) slides away right while
# SUMMIT slides in from the left, along the home indicator.
QUAD04 = [(717.0, 29.0), (1072.5, 29.0), (1072.5, 701.0), (717.0, 701.0)]
_cloud = {}


def cloud_screen():
    if "img" not in _cloud:
        still = load(os.path.join(FRAMES_V5, "shot-04.jpg"))
        Hm = homography([(0, 0), (1, 0), (1, 1), (0, 1)], QUAD04)
        q, p = np.mgrid[0:WORK_H, 0:WORK_W].astype(np.float64)
        p, q = (p + 0.5) / WORK_W, (q + 0.5) / WORK_H
        den = Hm[2, 0] * p + Hm[2, 1] * q + Hm[2, 2]
        u = (Hm[0, 0] * p + Hm[0, 1] * q + Hm[0, 2]) / den
        v = (Hm[1, 0] * p + Hm[1, 1] * q + Hm[1, 2]) / den
        _cloud["img"] = bilinear(still, u - 0.5, v - 0.5).astype(np.float32)
    return _cloud["img"]


def app_switch(scr, t):
    e = smooth(t)
    home, cloud = scr.plate("01-home.png"), cloud_screen()
    gap = int(0.05 * WORK_W)
    sh = int(round(e * (WORK_W + gap)))
    out = np.zeros_like(home)
    if sh < WORK_W:
        out[:, sh:] = cloud[:, :WORK_W - sh]
    hx = sh - (WORK_W + gap)
    if hx + WORK_W > 0:
        out[:, max(0, hx):hx + WORK_W] = home[:, max(0, -hx):]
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
    # The Cloud Assistant slides away and SUMMIT (glass home) slides in; Rust's right pad presses the round
    # camera button at the bottom right, then the camera sheet starts to rise as we cut (recording 14.94 s on).
    if i < 9:
        return app_switch(scr, i / 8.0), {}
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
    "03": dict(quad=None, occluders=[], still_fx=fx_03),
    "04": dict(quad=None, occluders=[], still_fx=fx_04),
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
    if quad is None:
        return frame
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
            ui, fx = cfg["timeline"](scr, i) if cfg.get("timeline") else (None, {})
            s2x = still2x
            if cfg.get("still_fx"):
                edited = cfg["still_fx"](still, i)
                b = oiio.ImageBuf(oiio.ImageSpec(STILL_W, STILL_H, 3, oiio.FLOAT))
                b.set_pixels(oiio.ROI(0, STILL_W, 0, STILL_H, 0, 1, 0, 3), np.ascontiguousarray(edited))
                s2x = oiio.ImageBufAlgo.resize(b, filtername="lanczos3",
                                               roi=oiio.ROI(0, 2 * STILL_W, 0, 2 * STILL_H, 0, 1, 0, 3)
                                               ).get_pixels(oiio.FLOAT)[:, :, :3].astype(np.float32)
            img = render_frame(sid, cfg, s2x, ui, fx, i, check=args.check)
            if args.check:
                save(os.path.join(PREV, f"check-{sid}-{i:03d}.png"), img)
            else:
                save(os.path.join(args.out, f"shot-{sid}", f"{i + 1:04d}.png"), img)
        print(f"shot {sid}: {len(list(frames))} frames", "(check)" if args.check else f"-> {args.out}/shot-{sid}")


if __name__ == "__main__":
    main()

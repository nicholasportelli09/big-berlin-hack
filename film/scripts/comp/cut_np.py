"""SUMMIT film: assemble the 720-frame cut without Blender (numpy + OpenImageIO -> ffmpeg).

Same rules as film/scripts/cut.py (the VSE version), so either can build the film:
  each shot plays the best source on disk, in this order
  1. a rendered shot      ~/summit-assets/film/renders/final/shot-XX/####.png  (1920x1080, plays as is)
  2. a screen composite   ~/summit-assets/film/renders/comp/shot-XX/####.png   (still + real app UI, move baked)
  3. the storyboard still docs/launch-animation/frames-v5/shot-XX.jpg with its move (shotlist.move_at)
Shot 01 fades up from black over 6 frames; the end-card text fades in over 12 frames at the start of shot 14.
A short shot source holds its last frame. Missing frames are reported.

Run with Blender's Python (no Blender process, so it never waits for a Blender slot):
  BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
  $BP -I film/scripts/comp/cut_np.py --out ~/summit-assets/film/animatic/summit-cut.mp4 [--audio mix.wav]
         [--stills-only] [--no-comp] [--frames A B] [--png DIR] [--crf 16]
"""
import argparse
import glob
import os
import subprocess
import sys
import time

import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "film", "scripts", "lib"))
import shotlist as SL  # noqa: E402

ASSETS = os.path.expanduser("~/summit-assets/film")
FRAMES_V5 = os.path.join(REPO, "docs", "launch-animation", "frames-v5")
RENDERS = os.path.join(ASSETS, "renders", "final")
COMPS = os.path.join(ASSETS, "renders", "comp")
BLOCKING = os.path.join(ASSETS, "renders", "blocking")
ENDCARD = os.path.join(ASSETS, "animatic", "endcard_text.png")
STILL_W, STILL_H = 1440, 810

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(ASSETS, "animatic", "summit-cut.mp4"))
ap.add_argument("--audio", default=None)
ap.add_argument("--stills-only", action="store_true")
ap.add_argument("--no-comp", action="store_true")
ap.add_argument("--blocking", action="store_true", help="prefer 3D blocking playblasts (renders/blocking) over composites and stills")
ap.add_argument("--frames", nargs=2, type=int, default=None, help="1-based inclusive range")
ap.add_argument("--png", default=None, help="also write PNG frames into this folder")
ap.add_argument("--crf", type=int, default=16)
ap.add_argument("--grade", action="store_true", help="gauntlet r2: warm golden-hour split-tone on 10-14, mist on the far cloud sea in 13-14")
args = ap.parse_args()


def load_rgb(path, rgba=False):
    buf = oiio.ImageBuf(path)
    a = buf.get_pixels(oiio.FLOAT)
    if a.shape[2] == 1:
        a = np.repeat(a, 3, axis=2)
    if rgba:
        if a.shape[2] == 3:
            a = np.concatenate([a, np.ones_like(a[:, :, :1])], axis=2)
        return a[:, :, :4].astype(np.float32)
    return np.ascontiguousarray(a[:, :, :3], dtype=np.float32)


def source(sid):
    if not args.stills_only:
        seq = sorted(glob.glob(os.path.join(RENDERS, f"shot-{sid}", "*.png"))
                     + glob.glob(os.path.join(RENDERS, f"shot-{sid}", "*.jpg")))
        if seq:
            return "render", seq
        if args.blocking:
            seq = sorted(glob.glob(os.path.join(BLOCKING, f"shot-{sid}", "*.png"))
                         + glob.glob(os.path.join(BLOCKING, f"shot-{sid}", "*.jpg")))
            if seq:
                return "block", seq
        if not args.no_comp:
            seq = sorted(glob.glob(os.path.join(COMPS, f"shot-{sid}", "*.png")))
            if seq:
                return "comp", seq
    return "still", os.path.join(FRAMES_V5, f"shot-{sid}.jpg")


_still_cache = {}


def still2x(path):
    if path not in _still_cache:
        buf = oiio.ImageBuf(path)
        big = oiio.ImageBufAlgo.resize(buf, filtername="lanczos3",
                                       roi=oiio.ROI(0, 2 * STILL_W, 0, 2 * STILL_H, 0, 1, 0, 3))
        _still_cache.clear()
        _still_cache[path] = big.get_pixels(oiio.FLOAT)[:, :, :3].astype(np.float32)
    return _still_cache[path]


def moved_still(sid, img2x, i):
    """The still under its storyboard move at local frame i (matches cut.py's VSE transform)."""
    s, ox, oy = SL.move_at(sid, i)
    k = (SL.W / STILL_W) * s
    X = np.arange(SL.W, dtype=np.float32) + 0.5
    Y = np.arange(SL.H, dtype=np.float32) + 0.5
    u = STILL_W / 2 + (X - SL.W / 2 - ox) / k
    v = STILL_H / 2 + (Y - SL.H / 2 + oy) / k
    x = np.clip(2 * u - 0.5, 0, img2x.shape[1] - 1.001)
    y = np.clip(2 * v - 0.5, 0, img2x.shape[0] - 1.001)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    fx = (x - x0)[None, :, None]
    fy = (y - y0)[:, None, None]
    rows0, rows1 = img2x[y0], img2x[y0 + 1]
    top = rows0[:, x0] * (1 - fx) + rows0[:, x0 + 1] * fx
    bot = rows1[:, x0] * (1 - fx) + rows1[:, x0 + 1] * fx
    return top * (1 - fy) + bot * fy


def fit(img):
    """Scale a non-1080p source to 1920x1080 (fit), letterboxing if the aspect differs."""
    h, w = img.shape[:2]
    if (w, h) == (SL.W, SL.H):
        return img
    buf = oiio.ImageBuf(oiio.ImageSpec(w, h, 3, oiio.FLOAT))
    buf.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, 3), img)
    sc = min(SL.W / w, SL.H / h)
    nw, nh = round(w * sc), round(h * sc)
    r = oiio.ImageBufAlgo.resize(buf, filtername="lanczos3", roi=oiio.ROI(0, nw, 0, nh, 0, 1, 0, 3))
    out = np.zeros((SL.H, SL.W, 3), np.float32)
    y0, x0 = (SL.H - nh) // 2, (SL.W - nw) // 2
    out[y0:y0 + nh, x0:x0 + nw] = r.get_pixels(oiio.FLOAT)[:, :, :3]
    return out


# ---------------------------------------------------------------- gauntlet r2 grade (comp only, opt-in --grade)

def _smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def warm_grade(img, k=1.0):
    """Golden-hour split-tone: warmer highlights, a touch cooler shadows (sRGB values 0..1)."""
    L = img @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    hi = _smooth(0.30, 0.95, L)[..., None]
    lo = (1 - _smooth(0.05, 0.45, L))[..., None]
    out = img * (1 + k * hi * np.array([0.075, 0.018, -0.075], np.float32))
    out = out + k * lo * np.array([-0.006, 0.0, 0.012], np.float32)
    return np.clip(out, 0, 1)


_MIST = {}


def mist_layer(h, w):
    if "tex" not in _MIST:
        rng = np.random.default_rng(29)
        tex = np.zeros((h, 2 * w), np.float32)
        for scale, amp in ((96, 0.55), (40, 0.3), (16, 0.15)):
            g = rng.random((h // scale + 3, (2 * w) // scale + 3)).astype(np.float32)
            ys = np.linspace(0, g.shape[0] - 2.001, h)
            xs = np.linspace(0, g.shape[1] - 2.001, 2 * w)
            y0, x0 = ys.astype(int), xs.astype(int)
            fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
            fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
            a, b = g[y0][:, x0], g[y0][:, x0 + 1]
            c, d = g[y0 + 1][:, x0], g[y0 + 1][:, x0 + 1]
            tex += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        _MIST["tex"] = tex
    return _MIST["tex"]


# per shot: (band centre at shot start, at shot end) as frame fraction, strength ramp (local frame range)
MIST_BANDS = {"13": (0.47, 0.47, (40, 84)), "14": (0.47, 0.46, (0, 0))}


def add_mist(img, sid, i, n):
    if sid not in MIST_BANDS:
        return img
    c0, c1, (r0, r1) = MIST_BANDS[sid]
    h, w = img.shape[:2]
    yc = (c0 + (c1 - c0) * i / max(1, n - 1)) * h
    ramp = 1.0 if r1 <= r0 else float(_smooth(r0, r1, i))
    y = np.arange(h, dtype=np.float32)[:, None]
    band = np.exp(-0.5 * ((y - yc) / (0.065 * h)) ** 2)
    tex = mist_layer(h, w)
    sh = int(i * 2.2) % w
    m = tex[:, sh:sh + w]
    m = np.clip((m - 0.35) * 1.6, 0, 1)
    a = (0.22 * ramp * band * m)[..., None]
    return img * (1 - a) + np.array([0.97, 0.95, 0.92], np.float32) * a


def main():
    f_first, f_last = args.frames if args.frames else (1, 720)
    endcard = load_rgb(ENDCARD, rgba=True) if os.path.exists(ENDCARD) else None
    shadow = None
    if endcard is not None:   # soft drop shadow from the text alpha (3 box-blur passes), offset 2/3 px
        a = endcard[:, :, 3].copy()
        r = 7
        for _ in range(3):
            c = np.cumsum(np.pad(a, ((0, 0), (r + 1, r))), axis=1)
            a = (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)
            c = np.cumsum(np.pad(a, ((r + 1, r), (0, 0))), axis=0)
            a = (c[2 * r + 1:, :] - c[:-2 * r - 1, :]) / (2 * r + 1)
        shadow = np.roll(np.roll(np.clip(a * 1.6, 0, 1), 3, axis=0), 2, axis=1)[:, :, None] * 0.42
    start14 = SL.start_frame("14")
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SL.W}x{SL.H}", "-r", str(SL.FPS), "-i", "-"]
    if args.audio:
        a_off = (f_first - 1) / SL.FPS
        cmd += ["-ss", f"{a_off:.6f}", "-i", args.audio]
    cmd += ["-map", "0:v"]
    if args.audio:
        cmd += ["-map", "1:a", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
            "-g", "24", "-movflags", "+faststart", args.out]
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    report, t0 = {}, time.time()
    f = 1
    for sid, n, _ in SL.SHOTS:
        kind, src = source(sid)
        report[sid] = (kind, len(src) if isinstance(src, list) else 1)
        for i in range(n):
            if f_first <= f <= f_last:
                if kind == "still":
                    img = moved_still(sid, still2x(src), i)
                else:
                    img = fit(load_rgb(src[min(i, len(src) - 1)]))
                if args.grade and sid in ("09", "10", "11", "12", "13", "14"):
                    img = add_mist(img, sid, i, n)
                    # r2: no grade jump on the 09->10 cut: 35 % on 09, ramping to full over 10's first 18 frames
                    k = 0.35 if sid == "09" else (0.35 + 0.65 * float(_smooth(0, 17, i)) if sid == "10" else 1.0)
                    img = warm_grade(img, k)
                if sid == "01" and i < 6:
                    img = img * (i / 6.0)
                if endcard is not None and f >= start14:
                    a = min(1.0, (f - start14) / 12.0)
                    a = a * a * (3 - 2 * a)
                    al = endcard[:, :, 3:4] * a
                    img = img * (1 - shadow * a)
                    img = img * (1 - al) + endcard[:, :, :3] * al
                out8 = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
                enc.stdin.write(out8.tobytes())
                if args.png:
                    os.makedirs(args.png, exist_ok=True)
                    b = oiio.ImageBuf(oiio.ImageSpec(SL.W, SL.H, 3, oiio.UINT8))
                    b.set_pixels(oiio.ROI(0, SL.W, 0, SL.H, 0, 1, 0, 3), out8)
                    b.write(os.path.join(args.png, f"{f:04d}.png"))
            f += 1
    enc.stdin.close()
    rc = enc.wait()
    for sid, (kind, cnt) in report.items():
        n = SL.SHOT[sid][1]
        warn = "" if kind == "still" or cnt >= n else f"  WARNING only {cnt}/{n} frames (last holds)"
        print(f"SHOT {sid} {kind:6s} {cnt}{warn}")
    print(f"WROTE {args.out} ({time.time() - t0:.0f}s, ffmpeg rc={rc})")
    sys.exit(rc)


if __name__ == "__main__":
    main()

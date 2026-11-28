"""SUMMIT film: full-resolution phone-screen sequences (1206 x 2622 PNG) for the 3D phone in shots 03, 04 and 06.

03 and 04 are the generic Cloud Assistant frames drawn by cloud_ui.swift (copied through). 06 is built here:
  0-8   app switch along the home indicator: the Cloud Assistant (error state) slides away right, the glass
        SUMMIT home slides in from the left
  9-25  SUMMIT home (01-home.png)
  26-29 the round camera button pressed (dims)
  30-35 the camera sheet rises (the app's own recording, 14.94 s on)
Same timeline as the animatic composites (film/HANDOFF.md section 3), so 3D shots and the animatic cut agree.

Run (Blender's Python, no Blender process):
  BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
  swift film/scripts/comp/cloud_ui.swift ~/summit-assets/film/ui-cloud
  $BP -I film/scripts/comp/screen_seq.py            # -> ~/summit-assets/film/ui-cloud/06/0001..0036.png
"""
import bisect
import csv
import os

import numpy as np
import OpenImageIO as oiio

ASSETS = os.path.expanduser("~/summit-assets/film")
GLASS = os.path.join(ASSETS, "ui-plates-glass")
CLOUD = os.path.join(ASSETS, "ui-cloud")
REC = os.path.join(ASSETS, "cache", "ui-glass", "hero_full")
TIMES = os.path.join(ASSETS, "cache", "ui-glass", "hero_times.csv")
W, H = 1206, 2622
CAMERA_BTN = (949, 2376, 82)


def load(p):
    a = oiio.ImageBuf(p).get_pixels(oiio.FLOAT)
    return np.ascontiguousarray(a[:, :, :3], dtype=np.float32)


def save(p, a):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    b = oiio.ImageBuf(oiio.ImageSpec(W, H, 3, oiio.UINT8))
    b.set_pixels(oiio.ROI(0, W, 0, H, 0, 1, 0, 3), np.clip(a, 0, 1).astype(np.float32))
    b.write(p)


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def main():
    home = load(os.path.join(GLASS, "01-home.png"))
    cloud = load(os.path.join(CLOUD, "cloud_error.png"))
    with open(TIMES) as f:
        times = [float(r[0]) for r in csv.reader(f) if r and r[0].strip()]
    yy, xx = np.mgrid[0:H, 0:W]
    btn = ((xx - CAMERA_BTN[0]) ** 2 + (yy - CAMERA_BTN[1]) ** 2) <= CAMERA_BTN[2] ** 2
    gap = int(0.05 * W)
    for i in range(36):
        if i < 9:
            e = smooth(i / 8.0)
            sh = int(round(e * (W + gap)))
            out = np.zeros_like(home)
            if sh < W:
                out[:, sh:] = cloud[:, :W - sh]
            hx = sh - (W + gap)
            if hx + W > 0:
                out[:, max(0, hx):hx + W] = home[:, max(0, -hx):]
        elif i < 26:
            out = home
        elif i < 30:
            out = home.copy()
            out[btn] *= 0.8
        else:
            t = 14.94 + (i - 30) / 24.0
            k = max(0, bisect.bisect_right(times, t + 1e-6) - 1)
            out = load(os.path.join(REC, f"{k + 1:04d}.png"))
        save(os.path.join(CLOUD, "06", f"{i + 1:04d}.png"), out)
    with open(os.path.join(CLOUD, "timeline.txt"), "w") as f:
        f.write(__doc__)
    print("wrote", os.path.join(CLOUD, "06"))


if __name__ == "__main__":
    main()

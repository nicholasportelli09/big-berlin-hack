"""SUMMIT film: build a gauntlet review pack from a rendered cut (MP4, 1920x1080, 720 frames).

For each of the 14 shots: an 8-frame contact sheet (shot-XX_sheet.jpg, frames evenly spread, first and last
included) and full-res key frames (shot-XX_fNNN.jpg: first, middle, last). For the whole cut: a 1-frame-per-
second strip (cut_strip.jpg) and a motion report (motion.md): per shot, the mean absolute difference between
consecutive frames, its spikes (possible flicker or pops, > 4x the shot median and > 0.02) and runs of
identical frames (frozen holds), plus the cut points.

Run (Blender's Python, no Blender process):
  BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
  $BP -I film/scripts/comp/review_pack.py CUT.mp4 OUTDIR
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import shotlist as SL  # noqa: E402

cut, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
W, H = 480, 270


def frames_small():
    """Decode the whole cut at 480x270 RGB (720 frames, ~280 MB as uint8)."""
    p = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", cut, "-vf", f"scale={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    a = np.frombuffer(p.stdout, np.uint8)
    return a.reshape(-1, H, W, 3)


def grab(frame_idx, path, width=1920):
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", cut, "-vf",
                    f"select=eq(n\\,{frame_idx}),scale={width}:-1", "-frames:v", "1", "-q:v", "3", "-y", path],
                   check=True)


def tile(imgs, cols):
    rows = (len(imgs) + cols - 1) // cols
    sheet = np.zeros((rows * H, cols * W, 3), np.uint8)
    for k, im in enumerate(imgs):
        r, c = divmod(k, cols)
        sheet[r * H:(r + 1) * H, c * W:(c + 1) * W] = im
    return sheet


def save_jpg(arr, path):
    h, w = arr.shape[:2]
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                    "-s", f"{w}x{h}", "-i", "-", "-q:v", "3", "-y", path], input=arr.tobytes(), check=True)


fr = frames_small()
n_total = len(fr)
lines = [f"# Motion report for {os.path.basename(cut)} ({n_total} frames)\n",
         "Mean absolute difference between consecutive frames (0..1). Spikes = possible flicker/pops; "
         "frozen = identical consecutive frames.\n"]
f0 = 0
for sid, n, _ in SL.SHOTS:
    seg = fr[f0:f0 + n].astype(np.float32) / 255.0
    picks = sorted(set(np.linspace(0, n - 1, 8).round().astype(int).tolist()))
    save_jpg(tile([fr[f0 + i] for i in picks], 4), os.path.join(out, f"shot-{sid}_sheet.jpg"))
    for tag, i in (("first", 0), ("mid", n // 2), ("last", n - 1)):
        grab(f0 + i, os.path.join(out, f"shot-{sid}_{tag}_f{i + 1:03d}.jpg"))
    if len(seg) > 1:
        d = np.abs(np.diff(seg, axis=0)).mean(axis=(1, 2, 3))
        med = float(np.median(d))
        spikes = [(i + 2, round(float(v), 4)) for i, v in enumerate(d) if v > max(4 * med, 0.02)]
        frozen = int((d < 1e-4).sum())
        lines.append(f"- shot {sid} (cut frames {f0 + 1}-{f0 + n}): median diff {med:.4f}, max {float(d.max()):.4f}"
                     f"{', spikes at local frames ' + str(spikes) if spikes else ''}"
                     f"{f', {frozen} frozen frame pairs' if frozen else ''}")
    if f0 > 0:
        cutd = float(np.abs(fr[f0].astype(np.float32) - fr[f0 - 1].astype(np.float32)).mean() / 255.0)
        lines.append(f"  - cut into shot {sid}: difference {cutd:.3f}")
    f0 += n
strip = [fr[i] for i in range(0, n_total, 24)]
save_jpg(tile(strip, 6), os.path.join(out, "cut_strip.jpg"))
with open(os.path.join(out, "motion.md"), "w") as f:
    f.write("\n".join(lines) + "\n")
print("review pack ->", out)

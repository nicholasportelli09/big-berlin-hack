#!/usr/bin/env python3
"""Stand-in for `blender -b X.blend --python-exit-code 2 -P render_shot.py -- --frames A B --out DIR ...` in tests.

Writes valid PNGs of the requested size and prints RENDER_FRAME lines like render_shot.py. Settings come from
fake_blender.json next to this file: {"spf": seconds per frame, "fail_once": "shot-01:3"}.
"""
import json
import os
import sys
import time

argv = sys.argv[1:]
script = argv[argv.index("-P") + 1]
sys.path.insert(0, os.path.dirname(script))
from pngcheck import check_jpeg, check_png, write_fake_jpeg, write_png  # noqa: E402

cfg = {}
cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_blender.json")
if os.path.exists(cfg_path):
    cfg = json.load(open(cfg_path))
rest = argv[argv.index("--") + 1:]
first, last = int(rest[rest.index("--frames") + 1]), int(rest[rest.index("--frames") + 2])
out = rest[rest.index("--out") + 1]
pct = int(rest[rest.index("--res-pct") + 1]) if "--res-pct" in rest else 100
jpeg = int(rest[rest.index("--jpeg") + 1]) if "--jpeg" in rest else 0
w, h = 1920 * pct // 100, 1080 * pct // 100
shot = os.path.basename(out.rstrip("/"))
blend = argv[argv.index("-b") + 1]
if not os.path.isfile(blend):  # like render_shot.py refusing a package with missing files
    print("MISSING blend %s" % blend, flush=True)
    sys.exit(4)
os.makedirs(os.path.join(out, ".tmp"), exist_ok=True)
print("RENDER_START " + json.dumps({"frames": [first, last], "cuda_visible": os.environ.get("CUDA_VISIBLE_DEVICES")}),
      flush=True)
for f in range(first, last + 1):
    final = os.path.join(out, "%04d.png" % f)
    jpg = os.path.join(out, "%04d.jpg" % f)
    if "--skip-existing" in rest and check_png(final, w, h)[0] and (not jpeg or check_jpeg(jpg, w, h)[0]):
        continue
    marker = os.path.join(out, ".tmp", "failed-%d" % f)
    if cfg.get("fail_once") == "%s:%d" % (shot, f) and not os.path.exists(marker):
        open(marker, "w").close()
        print("render_shot: frame %d failed: simulated CUDA error" % f, flush=True)
        sys.exit(1)
    t0 = time.time()
    time.sleep(float(cfg.get("spf", 0.2)))
    tmp = os.path.join(out, ".tmp", "%04d.png" % f)
    write_png(tmp, w, h, rgb=(30 + f % 200, 90, 160), stripe=f)
    if jpeg:
        write_fake_jpeg(os.path.join(out, ".tmp", "%04d.jpg" % f), w, h)
        os.replace(os.path.join(out, ".tmp", "%04d.jpg" % f), jpg)
    os.replace(tmp, final)
    print("RENDER_FRAME " + json.dumps({"frame": f, "seconds": round(time.time() - t0, 2),
                                        "bytes": os.path.getsize(final), "backend": "FAKE"}), flush=True)
print("RENDER_DONE {}", flush=True)

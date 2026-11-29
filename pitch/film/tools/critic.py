"""Blind packets: python3 -I tools/critic.py out/x.mp4 round seed -> critic/rN/{A,B}-{sheet,bounds}.jpg and key.txt (kept from the critic)."""
import os, random, subprocess, sys
v, rnd, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]); bar = sys.argv[4]
out = f"critic/r{rnd}"; os.makedirs(out, exist_ok=True)
def sh(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
def packet(p, n, cuts):
    d = dur(p); sh("-i", p, "-vf", f"fps=30/{d},scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:-1:-1,tile=5x6", "-frames:v", "1", "-q:v", "3", f"{out}/{n}-sheet.jpg")
    t = f"{out}/_{n}"; os.makedirs(t, exist_ok=True)
    for i, c in enumerate(cuts):
        for j, o in enumerate((-0.2, -0.034, 0.034, 0.2)): sh("-ss", f"{max(0, c + o):.3f}", "-i", p, "-frames:v", "1", "-vf", "scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:-1:-1", f"{t}/{i:02d}{j}.jpg")
    sh("-pattern_type", "glob", "-i", f"{t}/*.jpg", "-vf", f"tile=4x{len(cuts)}", "-frames:v", "1", "-q:v", "3", f"{out}/{n}-bounds.jpg"); subprocess.run(["rm", "-r", t])
B = 60 / 128; ours = [B * x for x in (8, 12, 16, 19, 22, 25, 27.5, 30, 33, 35, 40, 46, 48, 56)]
d = dur(bar); theirs = [d * (i + 1) / 15 for i in range(14)]
flip = random.Random(seed).random() < 0.5
packet(v, "A" if flip else "B", ours); packet(bar, "B" if flip else "A", theirs)
open(f"critic/key-r{rnd}.txt", "w").write(f"ours={'A' if flip else 'B'} bar={bar}\n")

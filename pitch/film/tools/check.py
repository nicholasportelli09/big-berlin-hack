"""Cheap checks on a render: python3 -I tools/check.py out/x.mp4 . Frames, size, duplicates, black or flash frames, sound."""
import os, re, subprocess, sys
N = os.environ.get("FRAMES") or subprocess.run(["node", "-e", "import('./timeline.mjs').then(T=>console.log(T.FRAMES))"], capture_output=True, text=True).stdout.strip()
p = sys.argv[1]; bad = []
def ff(*a): return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, *a, "-f", "null", "-"], capture_output=True, text=True).stderr
pr = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip()
print("stream", pr)
if not pr.endswith("," + N): bad.append("not " + N + " frames")
st = ff("-vf", "scale=320:180,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-an")
y = [float(v) for v in re.findall(r"YAVG=([0-9.]+)", st)]
mx = ff("-vf", "scale=320:180,signalstats,metadata=print:key=lavfi.signalstats.YMAX", "-an")
ym = [float(v) for v in re.findall(r"YMAX=([0-9.]+)", mx)]
print(f"luma min {min(y):.1f} max {max(y):.1f}")
print("black frames (brightest pixel < 60):", [i for i, v in enumerate(ym) if v < 60][:20])
if any(v < 60 for v in ym): bad.append("black frames")
# The brand's stage is white, so a bright shot is fine; a white FLASH is a bright run shorter than 6 frames.
runs, start = [], None
for i, v in enumerate(y + [0]):
    if v > 205 and start is None: start = i
    if v <= 205 and start is not None: runs.append((start, i - start)); start = None
flash = [r for r in runs if r[1] < 6]
print("white flashes (bright runs under 6 frames):", flash)
if flash: bad.append("white flash")
print("one-frame luma jumps > 12:", [(i, round(y[i] - y[i - 1], 1)) for i in range(1, len(y)) if abs(y[i] - y[i - 1]) > 12])
fr = ff("-vf", "scale=640:-2,freezedetect=n=0.0003:d=0.1", "-an")
print("freezes:", re.findall(r"freeze_start: ([0-9.]+)|freeze_duration: ([0-9.]+)", fr)[:20])
d = ff("-vf", "mpdecimate=hi=64:lo=32:frac=0.05", "-an"); n = re.findall(r"frame=\s*(\d+)", d)
print("frames that differ from the one before:", n[-1] if n else "?")
a = ff("-af", "ebur128=peak=true", "-vn"); t = a[a.rfind("Summary"):]
i = float(re.search(r"I:\s+(-?[0-9.]+)", t).group(1)); pk = float(re.search(r"Peak:\s+(-?[0-9.]+)", t).group(1))
print(f"{i} LUFS, true peak {pk} dBTP")
if abs(i + 14) > 0.5 or pk > -1.45: bad.append("sound out of spec")
print("RESULT", bad or "ok"); sys.exit(bool(bad))

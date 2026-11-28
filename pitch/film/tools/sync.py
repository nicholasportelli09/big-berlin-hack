"""Objective picture/sound sync check on the rendered film (nobody can listen, so measure it).

  python3 -I src/launch/tools/sync.py [out/econology-launch.mp4]     # run from film/ after mix.py and the render

1. Picture: ffmpeg scene detection on the mp4 finds the cuts; each cut-type cue is matched to the nearest detected cut.
2. Sound: the mp4's audio minus the music stem written by mix.py leaves the effects as they are in the mp4. For each
   cue the sound event is found there: onset (first rise past half the local maximum) for clicks, hits and taps, the
   loudest point for whooshes, the dead stop for risers, the first rise past a quarter of its level for a drag texture.
   The music is subtracted with its gain refitted every 10 ms, so the master limiter leaves no ghosts.
3. Report: offset of every sound from its picture event, median and worst, and any detected cut with no sound.
Exits 1 if the worst offset is over 2 frames or a detected cut has no sound.
"""
import array, json, math, os, re, statistics, subprocess, sys

SR = 48000
FPS = 60
VIDEO = sys.argv[1] if len(sys.argv) > 1 else "out/econology-launch.mp4"
TIMELINE = os.environ.get("MIX_TIMELINE", "./src/launch/timeline.ts")
MUSIC_STEM = os.environ.get("MIX_STEMS", "out/launch") + "-music-stem.wav"
FX_STEM = os.environ.get("MIX_STEMS", "out/launch") + "-sfx-stem.wav"
# Drags (18 dB under the music) and the keyboard patter (11 dB under, in the track's bass-out break) are too faint to
# separate from the mp4, so they are read from the stem at the mp4's lag.
STEM_TYPES = {"drag", "keys"}
CUT_SCORE = 0.22
TOLERANCE = 2.0
CUT_TYPES = {"flash", "cut", "impact", "whip", "zoom", "burst", "swish"}
PEAK_TYPES = {"whip", "zoom", "swish"}
HOP = int(0.001 * SR)


def cues():
    js = "import('" + TIMELINE + "').then(m=>console.log(JSON.stringify({kept:m.cues(),all:m.allCues()})))"
    return json.loads(subprocess.run(["node", "--no-warnings", "-e", js], capture_output=True, text=True, check=True).stdout)


def scene_cuts(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vf", "scale=320:-2,select='gte(scene,0)',metadata=print", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    scores = [float(s) for s in re.findall(r"scene_score=([0-9.]+)", err)]
    cuts = []
    for i, s in enumerate(scores):
        if s >= CUT_SCORE and s >= max(scores[max(0, i - 3):i + 4]):
            cuts.append(i)  # frame i differs from frame i-1: the first frame of the new picture
    return cuts


def mono(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = array.array("h"); x.frombytes(raw)
    return [v / 32768 for v in x]


def best_lag(a, b, at_s=12.0, span_s=2.0, max_lag=480):
    """Sample lag that best aligns b to a (cross-correlation on a 2 s window)."""
    i0, n = int(at_s * SR), int(span_s * SR)
    best, lag_at = -1e18, 0
    for step, lags in ((4, range(-max_lag, max_lag + 1, 4)), (1, None)):
        if lags is None:
            lags = range(lag_at - 4, lag_at + 5)
        for lag in lags:
            s = sum(a[i] * b[i + lag] for i in range(i0, i0 + n, 2 if step == 1 else 8))
            if s > best:
                best, lag_at = s, lag
    return lag_at


def subtract(film, music, lag, n, win=480):
    """film - g*music, with g fitted every 10 ms, so the master limiter's gain changes do not leave ghosts."""
    out = []
    for a in range(0, n, win):
        idx = [i for i in range(a, min(n, a + win)) if 0 <= i + lag < len(music)]
        mm = sum(music[i + lag] ** 2 for i in idx) or 1e-12
        g = max(0.0, min(1.2, sum(film[i] * music[i + lag] for i in idx) / mm))
        out.extend(film[i] - g * music[i + lag] if 0 <= i + lag < len(music) else film[i] for i in range(a, min(n, a + win)))
    return out


def envelope(x):
    """1 ms RMS envelope."""
    return [math.sqrt(sum(v * v for v in x[i:i + HOP]) / HOP) for i in range(0, len(x) - HOP, HOP)]


def event_frame(env, cue):
    """Where the sound event is, in film frames, searched near where it should be."""
    kind = cue["type"]
    expect = (cue.get("to", cue["f"]) if kind in ("riser", "inhale") else cue["f"]) + 1
    lo = max(0, int((expect - 8) / FPS * 1000))
    hi = min(len(env) - 1, int((expect + 8) / FPS * 1000))
    seg = env[lo:hi]
    if not seg:
        return None
    if kind in PEAK_TYPES:
        sm = [sum(seg[max(0, i - 15):i + 16]) for i in range(len(seg))]  # 31 ms smoothing: the envelope, not the grain
        return (lo + max(range(len(sm)), key=sm.__getitem__)) / 1000 * FPS
    if kind in ("riser", "inhale"):
        seg = env[lo:int(expect / FPS * 1000)]  # stop looking at the hit that follows
        top = max(seg)
        last = max(i for i, v in enumerate(seg) if v >= 0.5 * top)
        return (lo + last) / 1000 * FPS
    if kind == "drag":
        lo2 = max(0, int(cue["f"] / FPS * 1000))
        seg = env[lo2:lo2 + 200]
        top = max(seg)
        return (lo2 + next(i for i, v in enumerate(seg) if v >= 0.25 * top)) / 1000 * FPS
    # transients: start from the quietest point before the local maximum, then the first rise past half of it
    peak_i = max(range(len(seg)), key=seg.__getitem__)
    floor_i = min(range(0, peak_i + 1), key=seg.__getitem__)
    half = seg[floor_i] + 0.5 * (seg[peak_i] - seg[floor_i])
    rise = next(i for i in range(floor_i, peak_i + 1) if seg[i] >= half)
    return (lo + rise) / 1000 * FPS


def level_db(fx, music, c):
    def r(x, a, b):
        a, b = max(0, a), min(len(x), b)
        return math.sqrt(sum(v * v for v in x[a:b]) / max(1, b - a)) or 1e-9
    if c["type"] in ("riser", "inhale"):
        t = int(c["to"] / FPS * SR) - int(0.03 * SR)
        own = r(fx, t - int(0.02 * SR), t + int(0.03 * SR))
    else:
        t = int((c["f"] + 1) / FPS * SR)
        own = max(r(fx, t + k, t + k + int(0.05 * SR)) for k in range(-int(0.02 * SR), int(0.06 * SR), int(0.005 * SR)))
    return 20 * math.log10(own / r(music, t - int(0.3 * SR), t + int(0.3 * SR)))


def main():
    sheet = cues()
    kept, every = sheet["kept"], sheet["all"]
    cuts = scene_cuts(VIDEO)
    film = mono(VIDEO)
    music = mono(MUSIC_STEM)
    lag = best_lag(film, music)
    n = min(len(film), len(music) - max(0, lag))
    fx = subtract(film, music, lag, n)
    env = envelope(fx)
    stem = mono(FX_STEM)
    stem_env = envelope([stem[i + lag] if 0 <= i + lag < len(stem) else 0.0 for i in range(n)])

    rows, offsets, used_cuts = [], [], set()
    for c in kept:
        picture, source = c["f"], "timeline"
        if c["type"] in CUT_TYPES:
            near = [k for k in cuts if abs(k - c["f"]) <= 4]
            if near:
                picture, source = min(near, key=lambda k: abs(k - c["f"])), "scene cut"
                used_cuts.add(picture)
        if c["type"] in ("riser", "inhale"):
            picture = c["to"]
        heard = event_frame(stem_env if c["type"] in STEM_TYPES else env, c)
        if c["type"] in STEM_TYPES:
            source = "stem@lag"
        off = None if heard is None else heard - picture
        if off is not None:
            offsets.append(off)
        rows.append((c, picture, source, heard, off))

    print(f"music stem lag {lag} samples ({lag / SR * 1000:.1f} ms); {len(cuts)} scene cuts detected; {len(kept)} cues")
    print(f"{'type':8} {'picture':>7} {'from':9} {'sound':>7} {'offset':>7}  label")
    for c, picture, source, heard, off in rows:
        flag = "" if off is not None and abs(off) <= TOLERANCE else "  <-- over 2 frames"
        print(f"{c['type']:8} {picture:7d} {source:9} {heard if heard is None else round(heard, 1):>7} {('-' if off is None else f'{off:+.1f}'):>7}  {c['label']}{flag}")
    unmatched = [k for k in cuts if k not in used_cuts and not any(abs(k - c["f"]) <= 4 for c in kept)]
    near = {k: min(kept, key=lambda c: abs(c["f"] - k)) for k in unmatched}
    silent_cuts = [k for k in unmatched if abs(near[k]["f"] - k) > 12]
    covered = [f"{k} (sounded by '{near[k]['label']}' {k - near[k]['f']:+d} frames away)" for k in unmatched if k not in silent_cuts]
    dropped = [c for c in every if c not in kept]
    abs_off = [abs(o) for o in offsets]
    print(f"\noffset (sound event - picture event), frames: median {statistics.median(offsets):+.2f}, median |offset| {statistics.median(abs_off):.2f}, worst |offset| {max(abs_off):.2f}")
    print(f"detected cuts with no sound: {silent_cuts or 'none'}")
    print(f"detected cuts covered by a sound within 12 frames: {covered or 'none'}")
    print(f"events dropped by the density rule: {[c['label'] for c in dropped] or 'none'}")
    windows = [sum(1 for o in kept if o['type'] != 'drag' and c['f'] <= o['f'] < c['f'] + FPS) for c in kept]
    print(f"most sounds starting in any one second: {max(windows)}")
    print("\nlevel against the music as heard (stems: cue's loudest 50 ms vs 0.6 s of music), median per type:")
    music_m = mono(MUSIC_STEM)
    for kind in sorted({c["type"] for c in kept}):
        vals = [level_db(stem, music_m, c) for c in kept if c["type"] == kind]
        print(f"  {kind:8} n={len(vals):2d}  {statistics.median(vals):+5.1f} dB  ({min(vals):+.1f} to {max(vals):+.1f})")
    if max(abs_off) > TOLERANCE or silent_cuts:
        sys.exit(1)


if __name__ == "__main__":
    main()

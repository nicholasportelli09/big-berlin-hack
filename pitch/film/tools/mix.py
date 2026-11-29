"""Sound for the launch film: licensed music plus a sound for every visible event. Python stdlib and ffmpeg only.

  python3 -I src/launch/tools/mix.py            # run from film/; writes public/launch/mix.wav and two stems in out/
  Other films set MIX_TIMELINE, MIX_MUSIC, MIX_OUT and MIX_STEMS (stem prefix), e.g. src/sphere/tools/render.sh.

The cue sheet comes from timeline.ts (cues()), which is built from the same numbers that drive the picture.
Vocabulary is tactile, not tonal: percussive hits, swishes, air, recorded CC0 clicks (Kenney UI Audio), a faint
friction under slider drags, a soft low thock for a correct answer. No chimes, dings, bells, pings, reward
arpeggios or counter ticks. Each sound's peak lands one frame after its picture event; whooshes peak on the cut.
Levels are set against the music around each cue: hits 3 to 6 dB over the bed, everything else under it.
Hero hits: a riser that stops dead, about 150 ms of near-silence, a sub drop, and the music opening from a low-pass.
Delivery: -14 LUFS integrated, true peak at or below -1.5 dBTP.
"""
import json, math, os, random, re, subprocess, sys, tempfile, wave
from array import array

SR = 48000
TIMELINE = os.environ.get("MIX_TIMELINE", "./src/launch/timeline.ts")
MUSIC = os.environ.get("MIX_MUSIC", "public/launch/music-kraft-twerk.mp3")
SFX_DIR = "public/sfx"
PRESS_TAKES = ["click4.ogg", "switch35.ogg", "click3.ogg"]
OUT = os.environ.get("MIX_OUT", "public/launch/mix.wav")
STEM_FX = os.environ.get("MIX_STEMS", "out/launch") + "-sfx-stem.wav"
STEM_MUSIC = os.environ.get("MIX_STEMS", "out/launch") + "-music-stem.wav"
TARGET_LUFS = -14.0
CEILING_DB = -1.5
FADE_IN_S = 0.6
FADE_OUT_S = 1.6
FADE_OUT_DB = 30.0      # the music winds down this far over the last FADE_OUT_S, evenly in dB
DUCK_DB = -3.0          # music under the big hits
GAP_DB = -30.0          # "near-silence" before a hero hit
LP_CLOSED_HZ = 420.0    # where the music's low-pass sits as the hit lands
LP_OPEN_S = 0.7
WHOOSH_LATE = 0.3       # frames: a whip reads at its most blurred frame, just after the seam centre

# Level of each cue against the music as heard around it (after ducks, gaps and low-pass): dB, the cue's loudest
# 50 ms (risers: their last 50 ms) against 0.6 s of the processed music. sync.py measures it the same way.
LEVEL_DB = {
    "flash": 4.5, "impact": 5.0, "burst": 4.0, "cut": -2.0, "whip": -3.0, "zoom": -4.0, "inhale": -3.0,
    "press": -6.0, "swish": -6.0, "correct": -7.0, "reward": -6.0, "drag": -16.0, "riser": -2.0,
    "tap": -9.0, "patter": -9.0, "keys": -11.0, "land": -8.0, "beat": 2.0,
}
FX_DB = float(os.environ.get("MIX_FX_DB", "0"))  # all effects up or down against the music
LEVEL_DB = {k: v + FX_DB for k, v in LEVEL_DB.items()}
KEY_TAKES = ["click3.ogg", "click4.ogg", "switch35.ogg"]


def plan():
    js = ("import('" + TIMELINE + "').then(m=>console.log(JSON.stringify({fps:m.FPS,frames:m.FILM_FRAMES,"
          "start:m.MUSIC_START_S,gap:m.GAP,cues:m.cues(),all:m.allCues()})))")
    out = subprocess.run(["node", "--no-warnings", "-e", js], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


# ---------- synthesis (mono lists) ----------

def svf_noise(dur, f_of_t, q, env, seed):
    """Band-passed noise through a state-variable filter whose centre follows f_of_t(t in 0..1)."""
    rnd = random.Random(seed)
    n, out, lp, bp = int(dur * SR), [], 0.0, 0.0
    for i in range(n):
        t = i / n
        a = 2 * math.sin(math.pi * min(f_of_t(t), SR / 6) / SR)
        hp = rnd.uniform(-1, 1) - lp - q * bp
        bp += a * hp
        lp += a * bp
        out.append(bp * env(t))
    return out


def thump(dur, f0, f1, decay, tau=0.03):
    out, ph = [], 0.0
    for i in range(int(dur * SR)):
        t = i / SR
        ph += 2 * math.pi * (f1 + (f0 - f1) * math.exp(-t / tau)) / SR
        out.append(math.sin(ph) * math.exp(-t * decay) * min(1.0, t / 0.002))
    return out


def mixin(a, b, gain=1.0, at=0):
    n = max(len(a), at + len(b))
    out = a + [0.0] * (n - len(a))
    for i, v in enumerate(b):
        out[at + i] += v * gain
    return out


def norm(x):
    p = max(1e-9, max(abs(v) for v in x))
    return [v / p for v in x]


def flash(take):
    """A short percussive hit: filtered noise transient over a low-mid body. Three takes."""
    band = (1300, 2100, 3300)[take % 3]
    body = (150, 175, 130)[take % 3]
    snap = svf_noise(0.07, lambda t: band, 0.9, lambda t: math.exp(-t * 9), 40 + take)
    return norm(mixin(norm(thump(0.12, body, 62, 34)), norm(snap), 0.55))


def cut_hit(seed):
    snap = svf_noise(0.09, lambda t: 900, 1.1, lambda t: math.exp(-t * 7), seed)
    return norm(mixin(norm(thump(0.1, 120, 55, 30)), norm(snap), 0.4))


def whip(seed, dur=0.26):
    """Fast swish: centre sweeps up then down, a narrow peak at 50 % (so it sits on the seam's most blurred frame)."""
    return norm(svf_noise(dur, lambda t: 500 * (8 ** math.sin(math.pi * t)), 0.45, lambda t: math.sin(math.pi * t) ** 8, seed))


def swish(seed):
    return norm(svf_noise(0.2, lambda t: 380 * (4.5 ** math.sin(math.pi * t)), 0.55, lambda t: math.sin(math.pi * t) ** 5, seed))


def zoom(seed):
    """Airy rising whoosh, peak at 80 % of its length, then a quick fall."""
    env = lambda t: (t / 0.8) ** 2.2 if t < 0.8 else math.exp(-(t - 0.8) * 22)
    return norm(svf_noise(0.62, lambda t: 300 * (20 ** min(1.0, t / 0.8)), 0.7, env, seed))


def inhale(dur, seed):
    """Air pulled into a point: rising whoosh that ends at its loudest."""
    x = svf_noise(dur, lambda t: 250 * (16 ** t), 0.75, lambda t: t ** 2.4, seed)
    for i in range(int(0.006 * SR)):
        x[len(x) - 1 - i] *= i / (0.006 * SR)
    return norm(x)


def burst(seed):
    air = svf_noise(0.42, lambda t: 5200 * (0.12 ** t), 0.6, lambda t: math.exp(-t * 6), seed)
    return norm(mixin(norm(air), norm(thump(0.4, 95, 44, 9, 0.05)), 0.7))


def riser(dur, seed):
    body = svf_noise(dur, lambda t: 150 * (33 ** t), 0.3, lambda t: t * t, seed)
    cut = int(0.006 * SR)
    for i in range(cut):  # stops dead
        body[len(body) - 1 - i] *= i / cut
    return norm(body)


def impact(seed):
    sub = thump(1.3, 96, 34, 2.4, 0.08)
    air = svf_noise(0.28, lambda t: 4200 * (0.1 ** t), 0.5, lambda t: math.exp(-t * 8), seed)
    return norm(mixin(norm(sub), norm(air), 0.35))


def tap(body_hz, seed, decay=55):
    knock = svf_noise(0.05, lambda t: 1100, 1.2, lambda t: math.exp(-t * 14), seed)
    return norm(mixin(norm(thump(0.07, body_hz, body_hz * 0.8, decay, 0.01)), norm(knock), 0.5))


def correct(seed):
    """Two soft low taps 70 ms apart: a thock, not a chime (bodies at 210 and 250 Hz, gone in about 40 ms)."""
    return norm(mixin(tap(210, seed), tap(250, seed + 1), 0.8, int(0.07 * SR)))


def reward(seed):
    puff = svf_noise(0.18, lambda t: 4500, 0.8, lambda t: math.exp(-t * 6), seed)
    return norm(mixin(tap(170, seed, 40), norm(puff), 0.35))


def friction(dur, seed):
    """Faint soft friction: narrow noise around 2 kHz with a slow uneven wobble."""
    rnd = random.Random(seed)
    wob = [rnd.uniform(0.6, 1.0) for _ in range(12)]
    def env(t):
        k = t * (len(wob) - 1)
        i = int(k)
        w = wob[i] + (wob[min(i + 1, len(wob) - 1)] - wob[i]) * (k - i)
        return w * min(1.0, t * dur / 0.015) * min(1.0, (1 - t) * dur / 0.06)
    return norm(svf_noise(dur, lambda t: 1800 + 500 * math.sin(t * 9), 1.4, env, seed))


def soft_tap(seed, body_hz=150):
    """One soft muted tap: a short low body with a quiet, dull knock on top. No pitch you could hum."""
    knock = svf_noise(0.04, lambda t: 700, 1.3, lambda t: math.exp(-t * 16), seed)
    return norm(mixin(norm(thump(0.06, body_hz, body_hz * 0.75, 70, 0.008)), norm(knock), 0.25))


def run_of(taps, steps, fps, gains):
    """Places one sample per step (film frames from the first). Returns the run and the index of the first tap's peak."""
    out = []
    for k, (x, step) in enumerate(zip(taps, steps)):
        out = mixin(out, x, gains[k], int(round(step / fps * SR)))
    return out, peak_index(taps[0])


def patter(steps, fps, seed):
    """Soft taps for things landing one after another; the first is the loudest so it marks the event."""
    rnd = random.Random(seed)
    taps = [soft_tap(seed + k, 140 + rnd.uniform(-15, 25)) for k in range(len(steps))]
    return run_of(taps, steps, fps, [1.0] + [rnd.uniform(0.55, 0.75) for _ in steps[1:]])


def keys(steps, fps, seed):
    """Light keyboard patter: recorded CC0 clicks, low-passed and quiet, varied takes and levels (not a counter tick)."""
    rnd = random.Random(seed)
    taps = [norm(decode(os.path.join(SFX_DIR, KEY_TAKES[rnd.randrange(len(KEY_TAKES))]), af="lowpass=f=2600,lowpass=f=2600")) for _ in steps]
    return run_of(taps, steps, fps, [1.0] + [rnd.uniform(0.45, 0.75) for _ in steps[1:]])


def heartbeat(seed):
    """Lub-dub: two low, round thumps 0.24 s apart (the picture's two rings), the second softer. Felt more than heard."""
    lub = norm(thump(0.32, 82, 46, 11, 0.025))
    dub = norm(thump(0.28, 74, 44, 13, 0.02))
    knock = svf_noise(0.03, lambda t: 420, 1.4, lambda t: math.exp(-t * 18), seed)
    return norm(mixin(mixin(lub, norm(knock), 0.12), dub, 0.62, int(0.24 * SR)))


def land_sound(seed):
    """A card landing: 120 ms of soft air rising into a light low thud. Returns the sample and the thud's onset."""
    air = svf_noise(0.12, lambda t: 900 + 1800 * t, 0.8, lambda t: t ** 2, seed)
    thud = norm(thump(0.12, 120, 70, 38, 0.012))
    at = len(air)
    return norm(mixin(norm(air), thud, 2.2, at)), at


def decode(path, start=0.0, dur=None, channels=1, af=None):
    args = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", path]
    if dur is not None:
        args += ["-t", f"{dur:.4f}"]
    if af:
        args += ["-af", af]
    raw = subprocess.run(args + ["-ac", str(channels), "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = array("h"); x.frombytes(raw)
    return [v / 32768 for v in x]


def press(take):
    return norm(decode(os.path.join(SFX_DIR, PRESS_TAKES[take % len(PRESS_TAKES)])))


# ---------- placement ----------

def peak_index(x):
    """Index of the loudest 5 ms of a sample: the point that lands on the picture event."""
    hop = int(0.005 * SR)
    best, at = -1.0, 0
    for i in range(0, max(1, len(x) - hop), hop):
        e = sum(v * v for v in x[i:i + hop])
        if e > best:
            best, at = e, i + hop // 2
    return at


def rms(x, a, b):
    a, b = max(0, a), min(len(x), b)
    if b <= a:
        return 1e-9
    return math.sqrt(sum(v * v for v in x[a:b]) / (b - a)) or 1e-9


def build_cue(c, fps):
    """Returns (mono sample, index that is placed on the event time, event time in s, pan function)."""
    kind, seed = c["type"], 1000 + c["f"]
    land = (c.get("at", c["f"]) + 1) / fps  # one frame after the picture (its exact, unrounded film frame when known)
    centre = lambda u: 0.0
    if kind == "flash":
        return flash(c.get("take", 0)), None, land, (lambda u, k=c.get("take", 0): 0.18 if k % 2 else -0.18)
    if kind == "cut":
        return cut_hit(seed), None, land, centre
    if kind in ("whip", "swish"):
        x = whip(seed) if kind == "whip" else swish(seed)
        d = c.get("dir")
        pan = (lambda u: 0.65 - 1.3 * u) if d == "left" else (lambda u: -0.65 + 1.3 * u) if d == "right" else centre
        return x, len(x) // 2, land + WHOOSH_LATE / fps, pan  # anchored on the envelope's peak, not a noisy sample
    if kind == "zoom":
        x = zoom(seed)
        return x, int(0.8 * len(x)), land + WHOOSH_LATE / fps, centre
    if kind == "inhale":
        x = inhale((c["to"] - c["f"]) / fps, seed)
        return x, len(x) - 1, (c["to"] - 1) / fps, centre
    if kind == "burst":
        x = burst(seed)
        return x, 0, c["f"] / fps + 0.5 / fps, centre
    if kind == "press":
        return press(c.get("take", 0)), None, land, centre
    if kind == "correct":
        return correct(seed), 0, land - 0.004, centre
    if kind == "reward":
        return reward(seed), 0, land - 0.004, centre
    if kind == "drag":
        x = friction((c["to"] - c["f"]) / fps, seed)
        return x, 0, c["f"] / fps, centre
    if kind == "riser":
        x = riser((c["to"] - c["f"]) / fps, seed)
        return x, len(x) - 1, c["to"] / fps, centre
    if kind == "impact":
        return impact(seed), 0, land - 0.002, centre
    if kind == "tap":
        return soft_tap(seed), None, land, centre
    if kind in ("patter", "keys"):
        x, anchor = (patter if kind == "patter" else keys)(c["steps"], fps, seed)
        return x, anchor, land, centre
    if kind == "beat":
        return heartbeat(seed), 0, land - 0.002, centre
    if kind == "land":
        x, anchor = land_sound(seed)
        return x, anchor, land, centre
    raise SystemExit(f"unknown cue type {kind}")


def write_wav(path, left, right, gain=1.0):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        frames = array("h")
        for a, b in zip(left, right):
            frames.append(int(max(-1.0, min(1.0, a * gain)) * 32767))
            frames.append(int(max(-1.0, min(1.0, b * gain)) * 32767))
        w.writeframes(frames.tobytes())


def measure(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = err[err.rfind("Summary:"):]
    loud = float(re.search(r"I:\s+(-?[0-9.]+) LUFS", tail).group(1))
    lra = float(re.search(r"LRA:\s+(-?[0-9.]+) LU", tail).group(1))
    peak = float(re.search(r"Peak:\s+(-?[0-9.]+) dBFS", tail).group(1))
    return loud, lra, peak


def main():
    p = plan()
    fps = p["fps"]
    seconds = p["frames"] / fps
    total = int(round(seconds * SR))
    banned = {"chime", "ding", "bell", "ping", "tick", "ticks", "logo"}
    if any(c["type"] in banned for c in p["cues"]):
        sys.exit("cue sheet asks for a banned sound")

    stereo = decode(MUSIC, p["start"], seconds + 0.1, channels=2)
    ml = array("d", stereo[0::2][:total]); mr = array("d", stereo[1::2][:total])
    ml.extend([0.0] * (total - len(ml))); mr.extend([0.0] * (total - len(mr)))
    mono_music = [(a + b) / 2 for a, b in zip(ml, mr)]

    # Music envelope: fades, gentle ducks under the hits, near-silence in the gaps, low-pass that opens after the hit.
    gain = array("d", [1.0]) * total
    lp_hz = array("d", [0.0]) * total  # 0 = open
    fi, fo = int(FADE_IN_S * SR), int(FADE_OUT_S * SR)
    for i in range(fi):
        gain[i] *= math.sin(0.5 * math.pi * i / fi)
    for i in range(fo):  # a wind-down even in dB, so the end resolves instead of dropping out in the last 0.3 s
        gain[total - fo + i] *= 10 ** (-FADE_OUT_DB * (i / fo) ** 1.4 / 20)
    gap_s = p["gap"] / fps
    for c in p["cues"]:
        if c["type"] != "impact":
            continue
        hit = int((c["f"] + 1) / fps * SR)
        is_hero = c["label"].startswith(("title", "hero"))
        if is_hero and gap_s > 0:
            g0, ramp = hit - int(gap_s * SR), int(0.012 * SR)
            for i in range(g0 - ramp, hit):
                if 0 <= i < total:
                    k = min(1.0, (i - (g0 - ramp)) / ramp)
                    gain[i] *= 10 ** (GAP_DB * k / 20)
        if is_hero:
            riser = next((r for r in p["cues"] if r["type"] == "riser" and abs(r["to"] - (c["f"] - p["gap"])) <= 2), None)
            close_from = int(riser["f"] / fps * SR) if riser else hit - int(0.8 * SR)
            for i in range(close_from, hit):  # the music closes down under the riser
                u = (i - close_from) / max(1, hit - close_from)
                lp_hz[i] = 16000 * (LP_CLOSED_HZ / 16000) ** u
            for i in range(hit, min(total, hit + int(LP_OPEN_S * SR))):  # and opens after the hit
                u = (i - hit) / (LP_OPEN_S * SR)
                lp_hz[i] = LP_CLOSED_HZ * (16000 / LP_CLOSED_HZ) ** (u ** 0.7)
        rel = int(0.35 * SR)
        for i in range(hit, min(total, hit + int(0.18 * SR) + rel)):
            k = 1.0 if i < hit + int(0.18 * SR) else 1 - (i - hit - int(0.18 * SR)) / rel
            gain[i] *= 10 ** (DUCK_DB * k / 20)
    for ch in (ml, mr):
        y1 = y2 = 0.0
        for i in range(total):
            x = ch[i] * gain[i]
            f = lp_hz[i]
            if f > 0:
                a = 1 - math.exp(-2 * math.pi * f / SR)
                y1 += a * (x - y1); y2 += a * (y1 - y2)
                ch[i] = y2
            else:
                y1 = y2 = x
                ch[i] = x

    # Effects, each levelled against the processed music around it.
    heard_music = [(a + b) / 2 for a, b in zip(ml, mr)]
    fl = array("d", [0.0]) * total; fr = array("d", [0.0]) * total
    report = []
    for c in p["cues"]:
        x, anchor, t_event, pan = build_cue(c, fps)
        if anchor is None:
            anchor = peak_index(x)
        start = int(round(t_event * SR)) - anchor
        pk = anchor if c["type"] in ("whip", "swish", "zoom") else peak_index(x)
        if c["type"] in ("riser", "inhale"):
            own, centre = rms(x, len(x) - int(0.05 * SR), len(x)), start + len(x) - int(0.03 * SR)
        else:
            win = int(0.05 * SR)
            own = max(rms(x, a, a + win) for a in range(max(0, anchor - int(0.02 * SR)), max(1, anchor + int(0.06 * SR)), int(0.005 * SR)))
            centre = start + anchor
        bed = rms(heard_music, centre - int(0.3 * SR), centre + int(0.3 * SR))
        g = bed * 10 ** (LEVEL_DB[c["type"]] / 20) / own
        n = len(x)
        for i, v in enumerate(x):
            j = start + i
            if 0 <= j < total:
                pp = max(-1.0, min(1.0, pan(i / n)))
                ang = (pp + 1) * math.pi / 4
                fl[j] += v * g * math.cos(ang) * math.sqrt(2)
                fr[j] += v * g * math.sin(ang) * math.sqrt(2)
        report.append((c, (start + pk) / SR * fps, LEVEL_DB[c["type"]]))

    tail = int(0.03 * SR)
    for ch in (ml, mr, fl, fr):
        for i in range(tail):
            ch[total - 1 - i] *= i / tail

    work = tempfile.mkdtemp(prefix="launch-mix-")
    raw = os.path.join(work, "raw.wav")
    mix_l = [a + b for a, b in zip(ml, fl)]
    mix_r = [a + b for a, b in zip(mr, fr)]
    peak = max(max(abs(v) for v in mix_l), max(abs(v) for v in mix_r))
    pre = 0.5 / peak
    write_wav(raw, mix_l, mix_r, pre)

    master_db = 0.0
    for _ in range(5):
        # limit at 4x the sample rate so inter-sample (true) peaks are caught too
        # 1.3 dB of headroom under the ceiling: the AAC encode in the render adds up to about 1 dB of true peak
        chain = (f"volume={master_db:.2f}dB,aresample=192000,alimiter=limit={10 ** ((CEILING_DB - 1.3) / 20):.4f}:attack=1:release=60:level=disabled,"
                 f"aresample={SR}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", chain, "-ar", str(SR), "-c:a", "pcm_s16le", OUT], check=True)
        loud, lra, tp = measure(OUT)
        if abs(loud - TARGET_LUFS) <= 0.15:
            break
        master_db += TARGET_LUFS - loud
    stem_gain = pre * 10 ** (master_db / 20)
    os.makedirs("out", exist_ok=True)
    write_wav(STEM_FX, fl, fr, stem_gain)
    write_wav(STEM_MUSIC, ml, mr, stem_gain)

    print(f"{OUT}: {seconds:.2f} s, music from {p['start']:.3f} s, {len(p['cues'])} cues")
    print(f"integrated {loud:.1f} LUFS, LRA {lra:.1f} LU, true peak {tp:.1f} dBTP")
    for c, peak_frame, level in report:
        print(f"  {c['type']:8} picture {c['f']:5d}  loudest 5 ms at {peak_frame:7.1f}  {level:+5.1f} dB vs bed  {c['label']}")
    if abs(loud - TARGET_LUFS) > 0.5 or tp > CEILING_DB + 0.05:
        sys.exit("mix is outside the delivery spec")


if __name__ == "__main__":
    main()

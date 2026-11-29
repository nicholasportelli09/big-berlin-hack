"""SUMMIT launch film: the whole soundtrack (music + SFX + wind + UI tones), rebuilt from the licensed sources.

One command (Blender's bundled Python: numpy, no scipy; ffmpeg on PATH):
  BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
  $BP -I film/scripts/sound/mix.py            # mix + stems + loudness check + PNG + review mux
  $BP -I film/scripts/sound/mix.py --quick    # mix + stems + loudness only
  $BP -I film/scripts/sound/mix.py --v1       # rebuild mix v1 instead (synth breaths, the edit's own ring-out)

Picture timings are fixed (30.000 s, 24 fps, 720 frames). Every cue below is placed by a sync point inside its
source (a measured transient or onset) so that point lands on the picture event. Sources are decoded and resampled
to 48 kHz by ffmpeg (swr, long Kaiser sinc) into ~/summit-assets/film/sound/cache/48k; pitch moves are varispeed
(the 96 kHz source relabelled before resampling, so it keeps its air). Every clip gets 3-10 ms fades.

Stems (music, sfx, wind, ui) are printed through the master's gain envelope, so they sum to the mix.
Levels: sustained cues are set by event loudness (LUFS over 100 ms), impulsive ones by true peak; the master
(gentle compressor, make-up to -16 LUFS, 4x oversampled true-peak limiter at -1.6 dBTP) then scales everything.
To move a cue, change its film time in build() (event names are in the cue report) and re-run (~8 s).
See CUES.md for the cue sheet and the reasoning behind each choice.
"""
import argparse
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dsp  # noqa: E402
from dsp import SR, db, undb, stereo, pad, fade, filt, biquad, butter, conv, mono  # noqa: E402

ASSETS = os.path.expanduser("~/summit-assets/film")
SRC = os.path.join(ASSETS, "sound", "epidemic")
OUT = os.path.join(ASSETS, "sound", "mix")
VERSION = 2          # 2 (default): recorded breaths + the edit with the track's real ending. --v1 rebuilds v1.
NAME = "summit-mix-v2"
VIDEO = os.path.join(ASSETS, "animatic", "summit-animatic-v2.mp4")
MUXED = os.path.join(ASSETS, "animatic", "summit-animatic-v2-sound-mixv2.mp4")
PNG = os.path.join(ASSETS, "previews", "sound", f"{NAME}.png")


def set_version(v):
    global VERSION, NAME, MUXED, PNG
    VERSION = v
    NAME = f"summit-mix-v{v}"
    MUXED = os.path.join(ASSETS, "animatic", "summit-animatic-v2-sound.mp4" if v == 1 else
                         f"summit-animatic-v2-sound-mixv{v}.mp4")
    PNG = os.path.join(ASSETS, "previews", "sound", f"{NAME}.png")

FPS, DUR = 24, 30.0
N = int(DUR * SR)                      # 1,440,000 samples
TARGET_LUFS = -16.0
CEILING_DBTP = -1.6                    # limiter ceiling (spec: <= -1.0 dBTP; -1.6 keeps an AAC encode under -1.0 too)
WIND_NOMINAL = -38.0                   # wind bed integrated LUFS at 0 dB automation (01-05 sit at +4.5)
MUSIC_GAIN = 6.0                       # dB on the 30 s edit before automation (body ~ -16.5 LUFS short-term)
MUSIC_PEAK = -4.0                      # dBTP look-ahead peak control on the music stem before the master

SHOTS = [("01", 0.0), ("02", 1.5), ("03", 2.5), ("04", 4.0), ("05", 6.0), ("06", 7.5), ("07", 9.0),
         ("08", 10.5), ("09", 14.5), ("10", 16.5), ("11", 19.0), ("12", 22.0), ("13", 24.0), ("14", 27.5)]

# Music: "The Abode of Snow" 30 s edit, laid from 0.000. Measured grid: 65.0 bpm, beats at 1.81 + k*0.9228 s,
# bar downbeats 9.19, 12.89, 16.58, 20.27, 23.96, 27.66. Key C# (open fifths C#-G#, D# and E as colours).
MUSIC = "music_abode_of_snow_30s.wav"
# v2: Epidemic edit with the track's REAL ending (original 135.4-145.4 s at 20-30 s of the edit). Laid from 0.000 it
# does not fit (it opens on the track's final climax chord and only decays until 13.5 s; its opening-chord hit lands
# at 15.72 inside the collapse), so v2 keeps MUSIC for 0-16.4 s and lays this edit 1.8 s late for the second half:
# its drone carries 11-13 and its lone last C#4 note (edit 25.3-26.5 s) blooms under the end card at 27.1-28.3 s.
MUSIC_END = "music_abode_of_snow_30s_real_ending.wav"
END_SHIFT = 1.8                        # film time = edit time + 1.8 s
END_GAIN = 15.0                        # dB on the real ending before automation (it is a quiet ending)
BREATH_SPEED = 2 ** (1.5 / 12)         # v2 recorded breaths, 1.5 semitones up: lighter, a touch more cartoon goat
H1_ATTACK = 1.786          # the edit's opening chord (C#4 + G#3/G#4 + C#5, D#5 colour): attack measured at 1.786 s
BEAT0, BEAT = 1.81, 0.9228

# Synth tones in the music's key (A = 440): motif D#5 -> C#5 (2 -> 1, the softest resolution), reprise an octave down.
D5S, C5S = 622.25, 554.37
D4S, C4S = 311.13, 277.18


# ------------------------------------------------------------------------------------------------ sources

_cache = {}


def S(name, speed=1.0):
    key = (name, speed)
    if key not in _cache:
        _cache[key] = dsp.load(os.path.join(SRC, name), speed=speed).astype(np.float64)
    return _cache[key]


def cut(name, t0, t1, speed=1.0, fin=0.004, fout=0.010):
    """Source slice [t0, t1] in *source* seconds (with varispeed the slice follows the slowed timeline)."""
    x = S(name, speed)
    a, b = int(round(t0 / speed * SR)), int(round(t1 / speed * SR))
    return fade(x[max(0, a):b], fin, fout)


def transient(name, t0, t1, frac=0.3, speed=1.0):
    """Source time of the first point in [t0, t1] where the 1 ms envelope reaches frac x its max."""
    x = mono(S(name, speed))
    a, b = int(t0 / speed * SR), int(t1 / speed * SR)
    m = np.convolve(np.abs(x[a:b]), np.ones(48) / 48, mode="same")
    i = int(np.nonzero(m >= frac * m.max())[0][0])
    return (a + i) / SR * speed


def lk(x, win=0.1):
    """Event loudness: max K-weighted loudness over `win` windows (LUFS-like; 0.1 s suits short sounds)."""
    z = (dsp.kweight(pad(stereo(x), after=0.05)) ** 2).sum(axis=1)
    w = int(win * SR)
    if len(z) <= w:
        return -0.691 + 10 * math.log10(z.mean() + 1e-20)
    cs = np.concatenate([[0.0], np.cumsum(z)])
    return float(-0.691 + 10 * np.log10(((cs[w:] - cs[:-w]) / w).max() + 1e-20))


def rms(x):
    return float(np.sqrt((np.asarray(x) ** 2).mean()) + 1e-20)


# ------------------------------------------------------------------------------------------------ the bus

class Mix:
    STEMS = ("music", "sfx", "wind", "ui")

    def __init__(self):
        self.st = {k: np.zeros((N, 2)) for k in self.STEMS}
        self.cues = []

    def add(self, stem, clip, t, sync=0.0, target=None, peak=None, gain=0.0, event="", src="", src_t=None):
        """Place `clip` so its sample at `sync` s lands at film time t. Level: `peak` (true peak, dBTP pre-master,
        for impulsive sounds) or `target` (event loudness, LUFS over 100 ms, for sustained ones) or `gain` (dB)."""
        clip = stereo(clip)
        if peak is not None:
            gain = peak - dsp.true_peak_db(clip)
        elif target is not None:
            gain = target - lk(clip)
        start = int(round((t - sync) * SR))
        a, b = max(0, start), min(N, start + len(clip))
        if b > a:
            self.st[stem][a:b] += clip[a - start:b - start] * undb(gain)
        self.cues.append(dict(t=t, stem=stem, event=event, src=src, src_t=src_t, gain=gain,
                              lk=lk(clip) + gain,
                              tp=dsp.true_peak_db(clip) + gain))
        return gain


def curve(points, n=N):
    """dB automation through (time, dB) points, linear in dB between points. A segment that starts or ends at
    <= -100 dB is a raised-cosine fade in amplitude instead (a natural fade from or to silence)."""
    out = np.full(n, float(undb(points[0][1])))
    for (t0, v0), (t1, v1) in zip(points[:-1], points[1:]):
        i0, i1 = int(round(t0 * SR)), min(n, int(round(t1 * SR)))
        if i1 <= i0:
            continue
        u = np.arange(i1 - i0) / max(1, int(round(t1 * SR)) - i0)
        if v0 <= -100 or v1 <= -100:
            a0, a1 = float(undb(v0)), float(undb(v1))
            out[i0:i1] = a0 + (a1 - a0) * (0.5 - 0.5 * np.cos(np.pi * u))
        else:
            out[i0:i1] = undb(v0 + (v1 - v0) * u)
    i_last = int(round(points[-1][0] * SR))
    if i_last < n:
        out[i_last:] = undb(points[-1][1])
    out[out <= undb(-119.9)] = 0.0                      # -120 dB means silence
    return out


def mixlen(*clips):
    """Sum clips of different lengths, all aligned at sample 0."""
    clips = [stereo(c) for c in clips]
    out = np.zeros((max(len(c) for c in clips), 2))
    for c in clips:
        out[:len(c)] += c
    return out


# ------------------------------------------------------------------------------------------------ synthesis

def _t(dur):
    return np.arange(int(round(dur * SR))) / SR


def attack_env(n, att):
    k = max(1, int(att * SR))
    e = np.ones(n)
    e[:k] = 0.5 - 0.5 * np.cos(np.pi * (np.arange(k) + 0.5) / k)
    return e


def synth_wait_tick():
    """Thin spinner tick: a tiny 3.4 kHz ping with a breath of click, ~25 ms."""
    t = _t(0.07)
    rng = np.random.default_rng(21)
    s = 0.8 * np.sin(2 * np.pi * 3400 * t) * np.exp(-t / 0.009)
    s += 0.25 * np.sin(2 * np.pi * 5150 * t + 0.6) * np.exp(-t / 0.005)
    s *= attack_env(len(t), 0.0008)
    click = dsp.hp(rng.standard_normal(len(t)) * np.exp(-t / 0.0012), 3000, 2) * 0.12
    return fade(stereo(s + click), 0.0005, 0.02)


def synth_error_tick():
    """Flat, dull, low 'denied' blip: an inharmonic (plate-like) knock at ~178 Hz, between semitones, ~90 ms."""
    t = _t(0.16)
    rng = np.random.default_rng(5)
    f = 178.0
    s = np.zeros_like(t)
    for r, a, d in zip([1.0, 1.593, 2.136, 2.653, 3.156], [1.0, 0.55, 0.32, 0.16, 0.08],
                       [0.050, 0.034, 0.024, 0.017, 0.012]):
        s += a * np.sin(2 * np.pi * f * r * t + 1.3 * r) * np.exp(-t / d)
    s *= attack_env(len(t), 0.0025)
    knock = dsp.lp(rng.standard_normal(len(t)) * np.exp(-t / 0.010), 1100, 2) * 0.35
    s = dsp.lp(s + knock, 2400, 2)
    return fade(stereo(s), 0.001, 0.03)


def synth_tone(f0, dur, attack=0.018, tau=1.1, partials=(1.0, 0.30, 0.10, 0.04), release=0.0, lp_hz=None):
    """Soft, warm tone: one voice (no detuned pair: that beats), harmonic partials decaying faster as they rise,
    raised-cosine attack, and a release fade at the end (never shorter than 0.25 s, so nothing is cut off)."""
    t = _t(dur)
    s = np.zeros_like(t)
    for k, a in enumerate(partials, start=1):
        s += a * np.sin(2 * np.pi * f0 * k * t + 0.4 * k) * np.exp(-t * k ** 0.8 / tau)
    s *= attack_env(len(t), attack)
    k = int(max(release, 0.25) * SR)
    s[-k:] *= 0.5 + 0.5 * np.cos(np.pi * (np.arange(k) + 0.5) / k)
    if lp_hz:
        s = dsp.lp(s, lp_hz, 2)
    return stereo(s)


def synth_breath(dur, kind="exhale", seed=0):
    """Breath from shaped noise: vocal-tract-like formant shaping that closes over time, turbulence flutter.
    kind: 'sigh' (open 'haah' closing to 'hh'), 'exhale' (softer, shorter), 'inhale' (brighter intake, stops held)."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n + SR // 4)
    noise = dsp.eq(noise, [("hs", 1200, 0.5, -9.0), ("hs", 4000, 0.6, -6.0)])     # breath is dark, not white
    if kind == "inhale":
        a = dsp.eq(noise, [("hp", 500, 0.7, 0), ("peak", 1800, 1.4, 7), ("peak", 3400, 2.0, 5), ("lp", 6500, 0.7, 0)])
        b = dsp.eq(noise, [("hp", 700, 0.7, 0), ("peak", 2300, 1.2, 6), ("peak", 4000, 2.0, 3), ("lp", 6000, 0.7, 0)])
    else:
        a = dsp.eq(noise, [("hp", 180, 0.7, 0), ("peak", 650, 1.2, 9), ("peak", 1150, 2.0, 6),
                           ("peak", 2500, 3.0, 3), ("lp", 4200, 0.7, 0)])
        b = dsp.eq(noise, [("hp", 260, 0.7, 0), ("peak", 1250, 1.3, 6), ("peak", 2700, 2.0, 2), ("lp", 3200, 0.7, 0)])
    a, b = a[:n] / rms(a), b[:n] / rms(b)
    w = np.clip(t / dur, 0, 1)
    w = w * w * (3 - 2 * w)
    sig = a * (1 - w) + b * w
    flutter = dsp.lp(rng.standard_normal(n + SR // 4), 16, 2)[:n]
    sig *= 1 + 0.35 * flutter / (np.abs(flutter).max() + 1e-9)
    if kind == "sigh":
        env = np.where(t < 0.08, 0.5 - 0.5 * np.cos(np.pi * t / 0.08), 1.0)
        env *= np.where(t < 0.14, 1.0, np.clip(1 - (t - 0.14) / (dur - 0.14), 0, 1) ** 1.5)
    elif kind == "exhale":
        env = np.where(t < 0.05, 0.5 - 0.5 * np.cos(np.pi * t / 0.05), 1.0)
        env *= np.where(t < 0.09, 1.0, np.clip(1 - (t - 0.09) / (dur - 0.09), 0, 1) ** 1.8)
    else:
        env = np.where(t < 0.035, 0.5 - 0.5 * np.cos(np.pi * t / 0.035), 1.0) * (0.75 + 0.25 * t / dur)
        env *= np.clip((dur - t) / 0.03, 0, 1)          # the breath stops (held)
    return stereo(sig * env)


def breath_cut(name, t0, t1, fin, fout):
    """A recorded breath (v2): trimmed tight, 1.5 st up by varispeed from the 96 kHz source, rumble and air cut,
    no reverb (small and dry)."""
    c = cut(name, t0, t1, speed=BREATH_SPEED, fin=fin, fout=fout)
    return dsp.eq(c, [("hp", 110, 0.7, 0), ("lp", 9000, 0.7, 0)])


def synth_fabric(dur=0.48, seed=3):
    """Ripstop stretch: a soft swish with sparse nylon crackle, two swells."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-((t - 0.10) / 0.06) ** 2) + 0.7 * np.exp(-((t - 0.30) / 0.08) ** 2)
    swish = dsp.eq(rng.standard_normal(n), [("hp", 900, 0.7, 0), ("peak", 2600, 1.0, 5), ("lp", 6500, 0.7, 0)])
    swish = swish / rms(swish) * env
    imp = (rng.random(n) < (160 / SR) * env / env.max()) * rng.standard_normal(n)
    crack = dsp.hp(conv(imp, np.exp(-np.arange(48) / 6.0))[:n, 0], 2200, 2)
    crack = crack / (rms(crack) + 1e-12) * 0.35 * env.max()
    return fade(stereo(swish + crack), 0.01, 0.04)


def synth_swipe(dur=0.34, seed=8):
    """Hoof pad sliding on glass: a soft band of friction noise brightening with speed, plus a faint low 'skin'."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    lo_b = dsp.eq(nz, [("hp", 1400, 0.7, 0), ("peak", 2300, 1.2, 6), ("lp", 4200, 0.7, 0)])
    hi_b = dsp.eq(nz, [("hp", 2200, 0.7, 0), ("peak", 3800, 1.2, 6), ("lp", 7500, 0.7, 0)])
    w = np.clip(t / dur, 0, 1)
    s = lo_b / rms(lo_b) * (1 - w) + hi_b / rms(hi_b) * w
    skin = dsp.lp(rng.standard_normal(n), 500, 2)
    s += 0.25 * skin / rms(skin)
    env = np.minimum(np.clip(t / 0.045, 0, 1), np.clip((dur - t) / 0.10, 0, 1)) ** 1.5
    env *= 0.8 + 0.2 * np.sin(np.pi * w)
    return stereo(s * env)


def synth_sub(f_start=60.0, f_end=36.0, dur=0.8, decay=0.22, attack=0.004):
    """Sub 'whump': a sine falling in pitch with a fast decay (weight under the collapse and impacts)."""
    t = _t(dur)
    f = f_end + (f_start - f_end) * np.exp(-t / 0.09)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / decay) * attack_env(len(t), attack)
    return fade(stereo(s), 0.0, 0.05)


# ------------------------------------------------------------------------------------------------ processing

def cavity_ir(scale=1.0, dur=0.25, seed=13):
    """A small hollow under the snow: dense early reflections (2-14 ms) and a fast, low-mid-heavy decay (~70 ms).
    scale < 1 makes the space bigger and darker (used for the collapse)."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t / (0.07 / scale))
    ir = dsp.eq(ir, [("hp", 140 * scale, 0.7, 0), ("peak", 380 * scale, 1.0, 7.0), ("peak", 900 * scale, 1.5, 3.0),
                     ("lp", 2600 * scale, 0.7, 0)])
    for d, g in [(0.0041, 0.9), (0.0073, -0.7), (0.0118, 0.55), (0.0160, -0.4)]:
        i = int(d / scale * SR)
        if i < n:
            ir[i] += g * np.abs(ir).max() * 2.5
    ir *= attack_env(n, 0.0008)
    return ir / math.sqrt((ir ** 2).sum())


def hollow(x, scale=1.0, wet=0.4):
    """Colour a sound as if it rang in a void under the snow (cavity convolution under the dry)."""
    w = conv(x, cavity_ir(scale))
    w *= rms(x) / rms(w[:len(x)])
    return mixlen(stereo(x) * (1 - wet), w * wet)


def make_creak(speed=1.0, dur=0.80):
    """The bridge's warning: the stress crackle of ice_creak_crack (23.2 s) over a groan made from the same file's
    singing ice (24.44 s, ~980 Hz) slowed to ~0.46x with a small rise and fall in pitch, in a hollow.
    speed < 1 plays the whole thing a register lower (varispeed)."""
    s0 = transient("ice_creak_crack.wav", 23.12, 23.40, frac=0.25)
    crackle = cut("ice_creak_crack.wav", s0 - 0.02, s0 - 0.02 + dur, speed=speed, fin=0.008, fout=0.18)
    seg = cut("ice_creak_crack.wav", 24.44, 25.40, fin=0.03, fout=0.05)
    n_out = int(dur / speed * SR)
    u = np.arange(n_out) / n_out
    sp = speed * (0.44 + 0.10 * np.sin(np.pi * np.clip(u * 1.3, 0, 1)) - 0.03 * u)
    g = dsp.varispeed(seg, sp)[:n_out]
    tt = np.arange(len(g)) / SR
    g *= (np.clip(tt / (0.07 / speed), 0, 1) ** 1.5 * np.exp(-np.maximum(tt - 0.18 / speed, 0) / (0.22 / speed)))[:, None]
    g *= rms(crackle) / rms(g) * undb(-4.0)
    body = mixlen(crackle, g)
    body = dsp.eq(body, [("hp", 60 * speed, 0.7, 0), ("ls", 220 * speed, 0.7, 3.0), ("hs", 5000 * speed, 0.7, -3.0)])
    return hollow(body, 0.95 * speed, 0.4), s0


def tame(x, reduce_db, rel=0.010):
    """Transparent peak control on one clip: a 1 ms look-ahead limiter set reduce_db under the clip's own true
    peak (cracks and crunches keep their loudness, lose the few-sample spikes the master would otherwise squash)."""
    x = stereo(x)
    g = limiter_gain(x, dsp.true_peak_db(x) - reduce_db, look=0.001, rel=rel)
    return x * g[:, None]


def reverb(x, ir, wet_db, dry=1.0):
    return mixlen(stereo(x) * dry, conv(x, ir) * undb(wet_db))


IR_MUSIC = None     # the score's space (tones, chords): RT60 2.3/1.9/1.0 s (low/mid/high)
IR_SLOT = None      # the crevasse slot (crack, crash): short, early reflections off ice walls
IR_DEEP = None      # far below in the crevasse (late impact): dark, 25 ms pre-delay


def irs():
    global IR_MUSIC, IR_SLOT, IR_DEEP
    if IR_MUSIC is None:
        IR_MUSIC = dsp.make_ir(dur=3.0, rt60=(2.3, 1.9, 1.0), pre=0.018, seed=31)
        IR_SLOT = dsp.make_ir(dur=1.8, rt60=(1.3, 0.9, 0.35), pre=0.006, seed=59,
                              er=[(0.011, 0.5, -0.3), (0.019, 0.4, 0.35), (0.031, 0.3, -0.1)])
        IR_DEEP = dsp.make_ir(dur=1.4, rt60=(1.0, 0.6, 0.25), pre=0.025, seed=63)


def valley_echo(dry, lp_hz, pan_pos, diffuse, seed):
    """A bleat coming back across the valley: thinner, darker, smeared by distance, wider, off-centre."""
    e = dsp.lp(dsp.hp(dry, 300, 2), lp_hz, 4)
    ir = dsp.make_ir(dur=2.6, rt60=(2.2, 1.8, 0.8), pre=0.012, seed=seed)
    w = conv(e, ir)
    w *= rms(e) / rms(w[:len(e)])
    out = mixlen(stereo(e) * (1 - diffuse), w * diffuse)
    return dsp.pan(dsp.width(out, 1.5), pan_pos)


# ------------------------------------------------------------------------------------------------ the cues

def build(mx):
    irs()
    tap = S("touch_tap.wav")[:int(0.14 * SR)]
    tap_sync = transient("touch_tap.wav", 0.0, 0.05)

    def tap_v(semi=0.0, hp_hz=150.0):
        c = dsp.varispeed(tap, 2 ** (semi / 12)) if semi else stereo(tap)
        return tame(fade(dsp.hp(c, hp_hz, 2), 0.003, 0.02), 4)

    # ---- WIND bed: two unrelated calm stretches (mid = 28-58.6 s, side = 100-130.6 s), rumble cut, flutter kept.
    wa = mono(cut("wind_alpine_calm.wav", 28.0, 58.6, fin=0.05, fout=0.05))
    wb = mono(cut("wind_alpine_calm.wav", 100.0, 130.6, fin=0.05, fout=0.05))
    shape = butter("hp", 85, 4) + [biquad("ls", 170, 0.7, -2.0), biquad("peak", 780, 0.8, 2.5),
                                   biquad("hs", 3000, 0.7, 2.0)]
    wa, wb = filt(wa, shape), filt(wb, shape)
    bed = np.stack([wa + 0.6 * wb, wa - 0.6 * wb], axis=1)[:N]
    lvl = dsp.integrated(bed)
    bed *= undb(WIND_NOMINAL - lvl)     # nominal bed level (0 dB on the curve below)
    wind_auto = curve([(0.0, -120), (0.22, 4.5), (7.4, 4.5), (8.9, 3.5), (10.4, 3.5), (10.9, -0.5), (14.4, -0.5),
                       (14.9, 2.0), (16.45, 2.0), (16.7, 1.0), (18.35, 1.0), (18.55, 3.5), (19.0, 3.5), (19.4, 0.0),
                       (23.8, 0.0), (24.3, 2.5), (28.9, 2.5), (30.0, -120)])
    mx.st["wind"] += bed * wind_auto[:, None]
    mx.cues.append(dict(t=0.0, stem="wind", event="wind bed (mid 28.0-58.6, side 100.0-130.6, HP 85 Hz)",
                        src="wind_alpine_calm.wav", src_t=28.0, gain=WIND_NOMINAL - lvl, lk=WIND_NOMINAL))

    # ---- 01 the missed step
    s = transient("footsteps_snow_crunch.wav", 8.25, 8.45)
    mx.add("sfx", tame(cut("footsteps_snow_crunch.wav", s - 0.03, s + 0.42, fin=0.006, fout=0.06), 4), 0.05,
           sync=0.03, target=-20.0, event="01 rear boot planted (crunch)", src="footsteps_snow_crunch.wav", src_t=s)
    creak, s = make_creak(1.0)
    mx.add("sfx", tame(creak, 3), 0.55, sync=0.02, target=-18.5,
           event="01 hollow creak (stress crackle + slowed singing-ice groan, cavity)", src="ice_creak_crack.wav", src_t=s)
    if VERSION >= 2:   # quick onset of an inhale, cut short: the breath is held through 02
        mx.add("sfx", breath_cut("breath_male02_inhale_exhale_varied.wav", 4.84, 5.04, 0.008, 0.04), 0.86,
               target=-30.0, event="01/02 startled intake, then held (recorded, +1.5 st)",
               src="breath_male02_inhale_exhale_varied.wav", src_t=4.84)
    else:
        mx.add("sfx", synth_breath(0.17, "inhale", seed=3), 0.86, target=-30.0,
               event="01/02 startled intake, then held", src="synth breath")

    # ---- 03 ask the cloud (typing, send, spinner)
    for t, semi, tg, ev in [(2.70, 1.0, -27.0, "03 typing tap"), (2.85, 0.5, -28.0, "03 typing tap"),
                            (3.08, 0.0, -25.0, "03 SEND tap")]:
        mx.add("ui", tap_v(semi, 220.0), t, sync=tap_sync, target=tg, event=ev, src="touch_tap.wav", src_t=tap_sync)
    wt = synth_wait_tick()
    for t in (3.35, 3.75):
        mx.add("ui", wt, t, target=-31.0, event="03 spinner wait tick", src="synth tick 3.4 kHz")

    # ---- 04 try again
    et = synth_error_tick()
    mx.add("ui", et, 4.05, target=-22.0, event="04 error tick (No internet connection)", src="synth knock 178 Hz")
    mx.add("ui", tap_v(-0.5, 140.0), 4.71, sync=tap_sync, target=-23.0, event="04 Try again tap",
           src="touch_tap.wav", src_t=tap_sync)
    mx.add("ui", wt, 4.85, target=-31.0, event="04 spinner wait tick", src="synth tick 3.4 kHz")
    mx.add("ui", et, 5.21, target=-22.0, event="04 same error tick again", src="synth knock 178 Hz")

    # ---- 05 one bar?
    mx.add("sfx", synth_fabric(0.48), 6.03, target=-31.0, event="05 jacket stretch (phone raised)", src="synth rustle")
    if VERSION >= 2:   # short, chesty, unvoiced exhale (no breathy tail)
        mx.add("sfx", breath_cut("breath_male02_sigh_exhale.wav", 0.0, 0.62, 0.005, 0.18), 6.86, target=-24.5,
               event="05 exasperated dry sigh (recorded, +1.5 st)", src="breath_male02_sigh_exhale.wav", src_t=0.0)
    else:
        mx.add("sfx", synth_breath(0.50, "sigh", seed=11), 6.86, target=-24.5, event="05 exasperated dry sigh",
               src="synth breath")

    # ---- 06 SUMMIT, offline
    mx.add("ui", synth_swipe(0.34), 7.52, target=-31.0, event="06 app-switch swipe (7.50-7.85)", src="synth friction")
    mx.add("ui", tap_v(0.0, 400.0), 7.52, sync=tap_sync, target=-35.0, event="06 swipe contact", src="touch_tap.wav",
           src_t=tap_sync)
    mx.add("ui", tap_v(-1.0, 160.0), 8.583, sync=tap_sync, target=-25.5, event="06 camera button press",
           src="touch_tap.wav", src_t=tap_sync)

    # ---- 07 photograph the dip: the cleanest single click of the burst file (0.984-1.138 s)
    s = transient("phone_shutter.wav", 0.97, 1.02, frac=0.25)
    mx.add("ui", tame(cut("phone_shutter.wav", s - 0.006, s + 0.17, fin=0.003, fout=0.02), 4), 9.49, sync=0.006,
           target=-17.0, event="07 shutter click", src="phone_shutter.wav", src_t=s)

    # ---- 08 the answer: D#5 -> C#5 (note 1 releases as note 2 arrives), in the music's space
    n1 = synth_tone(D5S, (12.17 - 10.92) + 0.30, attack=0.016, tau=1.1, release=0.30)
    n2 = synth_tone(C5S, 3.2, attack=0.016, tau=1.2, release=0.6)
    mx.add("ui", reverb(n1, IR_MUSIC, -11.0), 10.92, target=-20.0, event="08 answer tone 1 (D#5, AVOID card rises)",
           src="synth tone")
    mx.add("ui", tap_v(0.5, 200.0), 11.917, sync=tap_sync, target=-26.0, event="08 Show on map tap",
           src="touch_tap.wav", src_t=tap_sync)
    mx.add("ui", reverb(n2, IR_MUSIC, -11.0), 12.17, target=-19.5, event="08 answer tone 2 (C#5, map + traced lines)",
           src="synth tone")

    # ---- 09 the step back
    if VERSION >= 2:   # soft swell and fall: relief
        mx.add("sfx", breath_cut("breath_male02_inhale_exhale_varied.wav", 5.89, 6.47, 0.02, 0.12), 14.60,
               target=-25.5, event="09 short exhale (recorded, +1.5 st)", src="breath_male02_inhale_exhale_varied.wav",
               src_t=5.89)
    else:
        mx.add("sfx", synth_breath(0.38, "exhale", seed=19), 14.60, target=-25.5, event="09 short exhale",
               src="synth breath")
    s = transient("footsteps_snow_crunch.wav", 3.88, 4.20, frac=0.3)
    mx.add("sfx", tame(dsp.hp(cut("footsteps_snow_crunch.wav", s - 0.03, s + 0.42, fout=0.08), 110, 2), 3), 15.0,
           sync=0.03, target=-21.5, event="09 back-step crunch 1", src="footsteps_snow_crunch.wav", src_t=s)
    s = transient("footsteps_snow_crunch.wav", 13.23, 13.45, frac=0.3)
    mx.add("sfx", tame(dsp.hp(cut("footsteps_snow_crunch.wav", s - 0.03, s + 0.33, fout=0.08), 110, 2), 3), 15.5,
           sync=0.03, target=-22.5, event="09 back-step crunch 2", src="footsteps_snow_crunch.wav", src_t=s)

    # ---- 10 the bridge gives way
    sp = 2 ** (-6 / 12)                                  # the opening creak, a register (6 semitones) lower
    c2, s = make_creak(sp)
    mx.add("sfx", tame(c2, 5), 16.62, sync=0.02 / sp, target=-15.5, event="10 the same creak, -6 st (varispeed)",
           src="ice_creak_crack.wav", src_t=s)
    spc = 2 ** (-3 / 12)
    s = transient("ice_creak_crack.wav", 31.00, 31.20, frac=0.3)
    crk = cut("ice_creak_crack.wav", s - 0.01, s + 0.55, speed=spc, fin=0.004, fout=0.15)
    crk = dsp.eq(crk, [("hp", 35, 0.7, 0), ("ls", 180, 0.7, 5.0)])
    mx.add("sfx", tame(reverb(crk, IR_SLOT, -12.0), 16, rel=0.015), 16.85, sync=0.01 / spc, peak=-5.0,
           event="10 low crack (double crack, -3 st)", src="ice_creak_crack.wav", src_t=s)
    mx.add("sfx", synth_sub(72, 46, 0.8, 0.22), 16.86, target=-17.5, event="10 sub weight under the crack",
           src="synth sub")
    s = transient("snow_crash_small.wav", 0.43, 0.50, frac=0.3)
    crash = cut("snow_crash_small.wav", s - 0.07, s + 1.45, fin=0.01, fout=0.65)
    mx.add("sfx", tame(reverb(crash, IR_SLOT, -14.0), 16, rel=0.015), 17.05, sync=0.07, peak=-5.0,
           event="10 snow crash + debris", src="snow_crash_small.wav", src_t=s)
    s = transient("snow_rolling_blocks.wav", 0.42, 0.56, frac=0.3)
    blocks = cut("snow_rolling_blocks.wav", s - 0.04, s + 1.30, fin=0.01, fout=0.60)
    blocks = dsp.eq(blocks, [("ls", 120, 0.7, 3.0)])
    mx.add("sfx", tame(blocks, 12, rel=0.015), 17.16, sync=0.04, peak=-6.0, event="10 blocks falling + rolling snow",
           src="snow_rolling_blocks.wav", src_t=s)
    mx.add("sfx", synth_sub(62, 42, 0.9, 0.28), 17.07, target=-18.5, event="10 low end under the fall",
           src="synth sub")
    # late, distant impact from below: the crash file's first (otherwise unused) hit, low-passed, -4 st, deep reverb
    spl = 2 ** (-4 / 12)
    s = transient("snow_crash_small.wav", 0.04, 0.12, frac=0.3)
    imp = cut("snow_crash_small.wav", s - 0.01, s + 0.30, speed=spl, fin=0.003, fout=0.12)
    imp = dsp.lp(imp, 260, 4)
    imp = mixlen(reverb(imp, IR_DEEP, -6.0), synth_sub(56, 40, 0.6, 0.16) * 0.45)
    mx.add("sfx", tame(imp, 3, rel=0.02), 18.35, sync=0.01 / spl, target=-21.5,
           event="10 late impact from below (dull, LP 260 Hz)", src="snow_crash_small.wav", src_t=s)

    # ---- 11 the step that holds
    s = transient("footsteps_snow_crunch.wav", 14.46, 14.52, frac=0.3)
    mx.add("sfx", tame(cut("footsteps_snow_crunch.wav", s - 0.02, s + 0.55, fin=0.004, fout=0.10), 12), 19.62,
           sync=0.02, peak=-7.5, event="11 solid crampon crunch (bite + crunch)", src="footsteps_snow_crunch.wav",
           src_t=s)
    s2 = transient("footsteps_snow_crunch.wav", 24.76, 24.82, frac=0.3)
    knock = dsp.lp(cut("footsteps_snow_crunch.wav", s2 - 0.005, s2 + 0.20, fin=0.003, fout=0.06), 320, 2)
    mx.add("sfx", tame(knock, 3), 19.62, sync=0.005, peak=-11.0, event="11 weight under the crunch (knock, LP 320 Hz)",
           src="footsteps_snow_crunch.wav", src_t=s2)
    s = transient("footsteps_snow_crunch.wav", 10.32, 10.45, frac=0.3)
    mx.add("sfx", tame(dsp.hp(cut("footsteps_snow_crunch.wav", s - 0.03, s + 0.40, fout=0.08), 130, 2), 4), 20.55,
           sync=0.03, target=-19.5, event="11 second, lighter step", src="footsteps_snow_crunch.wav", src_t=s)

    # ---- 12 flag in
    s = transient("footsteps_snow_crunch.wav", 28.44, 28.60, frac=0.3)
    mx.add("sfx", tame(dsp.hp(cut("footsteps_snow_crunch.wav", s - 0.01, s + 0.20, fout=0.06), 250, 2), 4), 22.55,
           sync=0.01, target=-19.5, event="12 pole into packed snow (short crunch)", src="footsteps_snow_crunch.wav",
           src_t=s)
    s2 = transient("footsteps_snow_crunch.wav", 24.34, 24.40, frac=0.3)
    knock = dsp.lp(cut("footsteps_snow_crunch.wav", s2 - 0.005, s2 + 0.22, fin=0.003, fout=0.06), 420, 2)
    mx.add("sfx", tame(knock, 3), 22.55, sync=0.005, peak=-9.0, event="12 pole thump (knock, LP 420 Hz)",
           src="footsteps_snow_crunch.wav", src_t=s2)
    s = transient("flag_light_wind.wav", 17.00, 17.10, frac=0.3)
    snap = cut("flag_light_wind.wav", s - 0.12, s + 0.75, fin=0.08, fout=0.25)      # the snap and its flutter
    xf = cut("flag_light_wind.wav", 8.30, 14.60, fin=0.25, fout=0.30)               # then gusts from 8.4 s on
    flag = np.zeros((int(8.2 * SR), 2))
    flag[:len(snap)] += stereo(snap)
    o = len(snap) - int(0.25 * SR)
    flag[o:o + len(xf)] += stereo(xf)[:len(flag) - o]
    flag = dsp.hp(flag, 120, 2)
    t_flag = 22.75 - 0.12
    far = dsp.lp(flag, 2400, 2)
    tt = t_flag + np.arange(len(flag)) / SR
    wfar = np.clip((tt - 24.0) / 4.0, 0, 1) ** 0.8 * 0.85
    gfar = undb(-8.0 * np.clip((tt - 24.0) / 5.0, 0, 1))
    flag = (flag * (1 - wfar)[:, None] + far * wfar[:, None]) * gfar[:, None]
    flag = tame(dsp.pan(flag, 0.15), 4)
    mx.add("sfx", flag, 22.75, sync=0.12, target=-17.5, event="12-14 flag snaps open, keeps flapping (recedes)",
           src="flag_light_wind.wav", src_t=s)

    # ---- 13 a small sound in a big valley
    if VERSION >= 2:   # a different inhale take, its rise and start of the plateau, ending as the bleat starts
        inh = breath_cut("breath_male02_inhale_exhale_varied.wav", 2.40, 2.70, 0.03, 0.03)
        mx.add("sfx", inh, 24.60, sync=len(inh) / SR, target=-26.0, event="13 draws a breath (recorded, +1.5 st)",
               src="breath_male02_inhale_exhale_varied.wav", src_t=2.40)
    else:
        mx.add("sfx", synth_breath(0.24, "inhale", seed=29), 24.33, target=-26.0, event="13 draws a breath",
               src="synth breath")
    bs = transient("goat_bleat_01.wav", 4.26, 4.40, frac=0.2)
    bleat = cut("goat_bleat_01.wav", bs - 0.03, 4.985, fin=0.01, fout=0.06)
    bleat = tame(dsp.hp(bleat, 150, 2), 4, rel=0.080)
    g_b = mx.add("sfx", bleat, 24.62, sync=0.03, target=-12.0, event="13 bleat (dry, 0.69 s)",
                 src="goat_bleat_01.wav", src_t=bs)
    b_l = lk(bleat) + g_b
    for dt, rel, lp_hz, pp, dif, seed in [(0.60, -10.5, 2600, -0.35, 0.55, 71), (1.35, -16.5, 1800, 0.40, 0.7, 73)]:
        e = valley_echo(bleat, lp_hz, pp, dif, seed)
        mx.add("sfx", e, 24.62 + dt, sync=0.03, target=b_l + rel,
               event=f"13 valley echo +{dt:.2f} s ({rel:+.1f} dB, LP {lp_hz} Hz, pan {pp:+.2f})",
               src="goat_bleat_01.wav", src_t=bs)

    # ---- MUSIC: the 30 s edit laid from 0.000, automated; the opening chord returns in 12 and 14; motif reprise in 11.
    mus = S(MUSIC)[:N].copy()
    mus = dsp.hp(mus, 36, 2)                 # keep C#2 (69 Hz) warm, thin the C#1 (35 Hz) sub
    mus_gain = MUSIC_GAIN
    first_half = [(0.0, -120), (7.40, -120), (7.45, -60), (8.30, -32), (8.55, -19), (8.75, -6), (9.00, -1.5),
                  (9.15, -5.5), (9.90, -3.0), (10.40, -0.5), (12.70, 0.0), (12.88, -9.0), (13.60, -7.0), (14.50, -6.5),
                  (15.30, -32)]
    if VERSION >= 2:
        auto = curve(first_half + [(16.40, -120), (30.0, -120)])
    else:
        auto = curve(first_half + [(16.55, -36), (16.80, -44), (18.78, -44), (19.02, -15), (19.30, -1.0),
                                   (20.10, -0.5), (20.50, 1.0), (22.00, 2.0), (24.28, 3.0), (24.42, -5.0), (25.80, -5.0),
                                   (26.40, 8.5), (28.0, 9.0), (29.0, 9.0), (30.0, -120)])
    mx.st["music"] += mus * (undb(mus_gain) * auto)[:, None]
    mx.cues.append(dict(t=0.0, stem="music", event="music bed (30 s edit from 0.000, automated)", src=MUSIC,
                        src_t=0.0, gain=mus_gain, lk=None))
    if VERSION >= 2:   # the track's real ending, 1.8 s late: back by 19.0, carries 11-13, last note under the end card
        k = int(round(END_SHIFT * SR))
        end = np.zeros((N, 2))
        end[k:] = S(MUSIC_END)[:N - k]
        end = dsp.hp(end, 36, 2)
        auto_end = curve([(0.0, -120), (18.78, -120), (19.02, -16), (19.30, -2.5), (20.10, -2.0), (20.50, -0.5),
                          (22.00, 1.5), (24.28, 2.5), (24.42, -5.5), (25.80, -5.5), (26.40, 1.5), (27.20, 3.0),
                          (29.00, 3.0), (30.0, -120)])
        mx.st["music"] += end * (undb(END_GAIN) * auto_end)[:, None]
        mx.cues.append(dict(t=19.0, stem="music", event=f"real ending (edit +{END_SHIFT:.1f} s): back by 19.0, "
                            "last C#4 note ~27.1-28.3", src=MUSIC_END, src_t=19.0 - END_SHIFT, gain=END_GAIN, lk=None))
    h1 = cut(MUSIC, H1_ATTACK - 0.012, 4.95, fin=0.006, fout=0.5)
    open_chord = dsp.hp(h1, 140, 4)
    mx.add("music", reverb(open_chord, IR_MUSIC, -14.0), 23.04, sync=0.012, target=-16.5,
           event="12 one open chord (the edit's opening C# chord, beat 23.04)", src=MUSIC, src_t=H1_ATTACK)
    if VERSION < 2:
        soft = cut(MUSIC, H1_ATTACK - 0.012, 4.95, fin=0.035, fout=0.5)
        end_chord = dsp.lp(dsp.hp(soft, 120, 4), 4500, 2)
        mx.add("music", reverb(end_chord, IR_MUSIC, -9.0), 27.66, sync=0.012, target=-18.5,
               event="14 warm resolved chord (same chord, softer, darker; downbeat 27.66)", src=MUSIC,
               src_t=H1_ATTACK)
    r1 = synth_tone(D4S, (20.27 - 19.35) + 0.35, attack=0.035, tau=1.5, partials=(1.0, 0.45, 0.18, 0.08),
                    release=0.35, lp_hz=3000)
    r2 = synth_tone(C4S, 4.2, attack=0.035, tau=1.7, partials=(1.0, 0.45, 0.18, 0.08), release=0.8, lp_hz=3000)
    mx.add("music", reverb(r1, IR_MUSIC, -8.0), 19.35, target=-20.0, event="11 motif returns, warmer: D#4 (beat)",
           src="synth tone")
    mx.add("music", reverb(r2, IR_MUSIC, -8.0), 20.27, target=-19.0, event="11 motif resolves: C#4 (downbeat)",
           src="synth tone")
    mx.st["music"] = mx.st["music"] * limiter_gain(mx.st["music"], MUSIC_PEAK, look=0.0015, rel=0.060)[:, None]


# ------------------------------------------------------------------------------------------------ master

def compressor_gain(x, thr_db=-14.0, ratio=1.6, knee=6.0, att=0.020, rel=0.300, ctl_hz=1000):
    """Gentle glue: RMS (30 ms) detector at a 1 kHz control rate, soft knee; returns a per-sample gain."""
    m = (x ** 2).mean(axis=1)
    hop = SR // ctl_hz
    w = int(0.03 * SR)
    cs = np.concatenate([[0.0], np.cumsum(m)])
    idx = np.arange(0, len(m), hop)
    lo = np.maximum(0, idx - w // 2)
    hi = np.minimum(len(m), idx + w // 2)
    lev = 10 * np.log10((cs[hi] - cs[lo]) / np.maximum(hi - lo, 1) + 1e-20)
    over = lev - thr_db
    gr = np.where(over <= -knee / 2, 0.0,
                  np.where(over >= knee / 2, over * (1 - 1 / ratio),
                           (1 - 1 / ratio) * (over + knee / 2) ** 2 / (2 * knee)))
    a_c, r_c = math.exp(-1 / (att * ctl_hz)), math.exp(-1 / (rel * ctl_hz))
    sm = np.zeros_like(gr)
    g = 0.0
    for i, v in enumerate(gr):
        g = a_c * g + (1 - a_c) * v if v > g else r_c * g + (1 - r_c) * v
        sm[i] = g
    return undb(-np.interp(np.arange(len(m)), idx, sm))


def limiter_gain(x, ceiling_db, look=0.0015, rel=0.080):
    """True-peak limiter: 4x oversampled peak per sample, look-ahead min + smoothing, exponential release."""
    os_ = np.abs(dsp.oversample(x, 4)).reshape(-1, 4, 2).max(axis=(1, 2))
    req = np.minimum(1.0, undb(ceiling_db) / np.maximum(os_, 1e-12))
    L = max(1, int(look * SR))
    from numpy.lib.stride_tricks import sliding_window_view
    p = np.concatenate([np.ones(L), req, np.ones(L)])
    gmin = sliding_window_view(p, 2 * L + 1).min(axis=1)
    k = np.ones(L + 1) / (L + 1)
    gs = np.convolve(np.concatenate([np.ones(L // 2), gmin, np.ones(L // 2)]), k, mode="valid")[:len(req)]
    gs = np.minimum(gs, req)                                   # safety, a no-op in theory
    c = 1 - math.exp(-1 / (rel * SR))
    out = np.empty_like(gs)
    g = 1.0
    for i, v in enumerate(gs):
        g = g + (1 - g) * c
        if v < g:
            g = v
        out[i] = g
    return out


def master(stems):
    pre = sum(stems.values())
    gc = compressor_gain(pre)
    y = pre * gc[:, None]
    g0 = TARGET_LUFS - dsp.integrated(y)
    gl = np.ones(N)
    for _ in range(4):
        z = y * undb(g0)
        gl = limiter_gain(z, CEILING_DBTP)
        lv = dsp.integrated(z * gl[:, None])
        if abs(lv - TARGET_LUFS) < 0.05:
            break
        g0 += TARGET_LUFS - lv
    G = gc * undb(g0) * gl
    return G, dict(comp_max_gr_db=float(-db(gc.min())), makeup_db=float(g0), lim_max_gr_db=float(-db(gl.min())))


# ------------------------------------------------------------------------------------------------ reports

def ffmpeg_loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                        "loudnorm=I=-16:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    txt = r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1]
    import json
    j = json.loads(txt)
    r2 = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null",
                         "-"], capture_output=True, text=True)
    summ = r2.stderr[r2.stderr.rfind("Summary:"):]
    return j, summ


def section_table(mix, stems):
    print("\nper shot: momentary max / short-term mean (LUFS) of the mix; stem short-term means")
    print("shot   t0    t1   M.max   S.mean | music   sfx    wind    ui")
    tm, lm = dsp.loudness_series(mix, 0.4, 0.05)
    ts, ls = dsp.loudness_series(mix, 3.0, 0.1)
    stl = {k: dsp.loudness_series(v, 1.0, 0.05) for k, v in stems.items()}
    bounds = [s[1] for s in SHOTS] + [DUR]
    for (sid, t0), t1 in zip(SHOTS, bounds[1:]):
        mm = lm[(tm > t0 + 0.2) & (tm <= t1 + 0.2)]
        sm = ls[(ts > t0 + 1.5) & (ts <= t1 + 1.5)]
        row = f"{sid}   {t0:5.1f} {t1:5.1f}  {mm.max():6.1f}  {10 * np.log10(np.mean(10 ** (sm / 10))):6.1f} |"
        for k in Mix.STEMS:
            tt, ll = stl[k]
            v = ll[(tt > t0 + 0.5) & (tt <= t1 + 0.5)]
            row += f" {10 * np.log10(np.mean(10 ** (v / 10)) + 1e-12):6.1f}"
        print(row)


def cue_report(mx):
    print("\nCUE REPORT (film time, frame, stem, event, source @ offset s, gain dB, event loudness LUFS/100 ms and "
          "true peak dBTP, both pre-master)")
    for c in sorted(mx.cues, key=lambda c: c["t"]):
        st = f"{c['src_t']:.3f}" if c["src_t"] is not None else "-"
        lk_ = f"{c['lk']:6.1f}" if c.get("lk") is not None else "   bed"
        tp_ = f"{c['tp']:6.1f}" if c.get("tp") is not None else "      "
        frame = int(round(c["t"] * FPS))
        print(f"{c['t']:7.3f}s f{frame:03d}  {c['stem']:5s}  {c['event'][:62]:62s} {c['src'][:28]:28s} @{st:>7s}"
              f"  {c['gain']:+6.1f}  {lk_} {tp_}")


def png(mix, stems, mx, path):
    import viz
    pps = 80
    W = int(DUR * pps)
    wf = viz.waveform(mix, px_per_s=pps, height=170)
    sp, rows = viz.spectrogram(mix, px_per_s=pps, height=300, fmax=16000, floor=-100, top=-25)
    lanes = []
    colors = {"music": (0.95, 0.75, 0.3), "sfx": (0.95, 0.45, 0.35), "wind": (0.55, 0.8, 0.95), "ui": (0.6, 0.95, 0.6)}
    for k in Mix.STEMS:
        t, l = dsp.loudness_series(stems[k], 0.4, 1.0 / pps)
        col = np.interp(np.arange(W) / pps, t - 0.2, l)
        lane = viz.lane(col, W, height=46, lo=-50, hi=-5, color=colors[k])
        viz.text(lane, 4, 4, k, color=colors[k], scale=2)
        lanes.append(lane)
    t, l = dsp.loudness_series(mix, 0.4, 1.0 / pps)
    lane_m = viz.lane(np.interp(np.arange(W) / pps, t - 0.2, l), W, height=60, lo=-50, hi=-5, color=(1, 1, 1))
    viz.text(lane_m, 4, 4, "mix momentary LUFS (-50..-5)", scale=2)
    H = 60 + 170 + 60 + 4 * 46 + 300 + 40
    img = np.zeros((H, W, 3))
    viz.text(img, 6, 6, f"{NAME}  48 KHZ 24-BIT  30.000 S  (SHOT CUTS IN RED, CUES AS YELLOW TICKS)", scale=2)
    y = 60
    img[y:y + 170] = wf[:, :W]
    y += 170
    img[y:y + 60] = lane_m
    y += 60
    for ln in lanes:
        img[y:y + 46] = ln
        y += 46
    img[y:y + 300] = sp[:, :W]
    y += 300
    for k in range(0, 31):
        c = min(W - 1, k * pps)
        img[y:y + 8, c] = (1, 1, 1)
        viz.text(img, c + 3, y + 10, f"{k}", scale=2)
    for sid, t0 in SHOTS:
        c = int(t0 * pps)
        img[40:y, c] = (1, 0.25, 0.25)
        viz.text(img, c + 4, 42, sid, color=(1, 0.4, 0.4), scale=2)
    for cdef in mx.cues:
        if cdef.get("lk") is None:
            continue
        c = int(cdef["t"] * pps)
        if 0 <= c < W:
            img[y - 300:y - 290, c] = (1, 1, 0.6)
    viz.save_png(path, img)


# ------------------------------------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="skip the PNG and the review mux")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--v1", action="store_true", help="rebuild mix v1 (synth breaths, the 30 s edit's own ring-out)")
    args = ap.parse_args()
    set_version(1 if args.v1 else 2)

    mx = Mix()
    build(mx)
    for k in Mix.STEMS:                                    # sub-sonic/DC cleanup; nothing may run past the picture
        mx.st[k] = dsp.hp(mx.st[k], 20, 2)
        mx.st[k][-int(0.004 * SR):] *= np.linspace(1, 0, int(0.004 * SR))[:, None]
    G, info = master(mx.st)
    stems = {k: v * G[:, None] for k, v in mx.st.items()}
    mix = sum(stems.values())
    assert len(mix) == N == 1_440_000

    os.makedirs(args.out, exist_ok=True)
    wav = os.path.join(args.out, f"{NAME}.wav")
    dsp.write_wav24(wav, mix)
    for k, v in stems.items():
        pk = float(db(np.abs(v).max()))
        if pk > -0.1:
            print(f"WARNING: stem {k} peaks at {pk:.2f} dBFS (cancels against another stem in the mix); it clips at 24-bit")
        dsp.write_wav24(os.path.join(args.out, f"{NAME}-stem-{k}.wav"), v)

    cue_report(mx)
    print(f"\nmaster: compressor max GR {info['comp_max_gr_db']:.1f} dB, make-up {info['makeup_db']:+.2f} dB, "
          f"limiter max GR {info['lim_max_gr_db']:.1f} dB")
    print(f"numpy: integrated {dsp.integrated(mix):.2f} LUFS, true peak {dsp.true_peak_db(mix):.2f} dBTP, "
          f"sample peak {db(np.abs(mix).max()):.2f} dBFS")
    back, _ = dsp.read_wav(wav)
    resid = back.astype(np.float64) - sum(dsp.read_wav(os.path.join(args.out, f"{NAME}-stem-{k}.wav"))[0]
                                          .astype(np.float64) for k in Mix.STEMS)
    print(f"stems null test: residual peak {db(np.abs(resid).max()):.1f} dBFS; file {len(back)} samples")
    section_table(mix, stems)
    j, summ = ffmpeg_loudness(wav)
    print(f"\nffmpeg loudnorm: I {j['input_i']} LUFS, TP {j['input_tp']} dBTP, LRA {j['input_lra']} LU, "
          f"thresh {j['input_thresh']}")
    print("ffmpeg ebur128 " + " ".join(summ.split()))

    if not args.quick:
        png(mix, stems, mx, PNG)
        print("png:", PNG)
        if os.path.exists(VIDEO):
            r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-v", "error", "-i", VIDEO, "-i", wav, "-map", "0:v",
                                "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-shortest",
                                "-movflags", "+faststart", MUXED], capture_output=True, text=True)
            print("mux:", MUXED if r.returncode == 0 else r.stderr[-800:])
        else:
            print("mux skipped: no", VIDEO)
    print("wav:", wav)


if __name__ == "__main__":
    main()

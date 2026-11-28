"""Small numpy DSP kit for the SUMMIT sound mix (Blender's bundled Python has numpy but no scipy).

- I/O: ffmpeg decodes and resamples (swr, Kaiser windowed sinc) into a float32 cache; 24-bit WAV writer.
- Filters: RBJ biquads applied through the FFT with their exact (causal) complex response, so a cascade of IIR
  filters costs one FFT round trip. Pad the input with silence when the ringing tail matters.
- Convolution reverb with synthetic, frequency-dependent decaying noise IRs.
- Analysis: RMS envelope, spectral flux onsets, centroid, flatness, chroma, YIN f0.
- ITU-R BS.1770-4 loudness (momentary, short-term, gated integrated) and 4x oversampled true peak.
"""
import math
import os
import subprocess

import numpy as np

SR = 48000
FFMPEG = "ffmpeg"
CACHE = os.path.expanduser("~/summit-assets/film/sound/cache/48k")
# High-quality swr resampling (no soxr in this ffmpeg build): long Kaiser windowed sinc, 96 kHz -> 48 kHz.
SWR = ("aresample={sr}:resampler=swr:filter_size=256:phase_shift=12:cutoff=0.96:"
       "filter_type=kaiser:kaiser_beta=12:exact_rational=1")


# ------------------------------------------------------------------------------------------------ io

def probe_sr(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=sample_rate", "-of", "csv=p=0", path], capture_output=True, text=True,
                         check=True).stdout
    return int(out.strip().split()[0])


def decode(path, sr=SR, speed=1.0):
    """Whole file -> float32 (n, 2) at `sr`. speed != 1 is varispeed (tape-style: pitch and length change
    together; 0.5 = an octave down and twice as long), done by relabelling the native rate before resampling."""
    af = []
    if speed != 1.0:
        af.append(f"asetrate={int(round(probe_sr(path) * speed))}")
    af.append(SWR.format(sr=sr))
    cmd = [FFMPEG, "-hide_banner", "-v", "error", "-i", path, "-af", ",".join(af), "-ac", "2",
           "-f", "f32le", "-c:a", "pcm_f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def load(path, speed=1.0, sr=SR):
    """Cached decode (cache key: file name + speed; rebuilt when the source is newer)."""
    os.makedirs(CACHE, exist_ok=True)
    base = os.path.splitext(os.path.basename(path))[0]
    tag = "" if speed == 1.0 else f"@{speed:.6f}"
    cp = os.path.join(CACHE, f"{base}{tag}.npy")
    if os.path.exists(cp) and os.path.getmtime(cp) >= os.path.getmtime(path):
        return np.load(cp)
    x = decode(path, sr=sr, speed=speed)
    np.save(cp, x)
    return x


def write_wav24(path, x, sr=SR, seed=7):
    """float (n, ch) -> 24-bit PCM WAV with TPDF dither (+-1 LSB)."""
    import wave
    x = np.asarray(x, np.float64)
    if x.ndim == 1:
        x = x[:, None]
    rng = np.random.default_rng(seed)
    lsb = 2.0 ** -23
    d = (rng.random(x.shape) - rng.random(x.shape)) * lsb
    q = np.round((x + d) * 2 ** 23)
    q = np.clip(q, -2 ** 23, 2 ** 23 - 1).astype("<i4")
    b = q.reshape(-1).view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(3)
        w.setframerate(sr)
        w.writeframes(b)


def read_wav(path):
    """Any WAV -> float32 (n, ch) at its own rate (ffmpeg decode, no resampling)."""
    sr = probe_sr(path)
    raw = subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-i", path, "-f", "f32le", "-c:a",
                          "pcm_f32le", "-"], capture_output=True, check=True).stdout
    ch = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                             "stream=channels", "-of", "csv=p=0", path], capture_output=True, text=True,
                            check=True).stdout.strip())
    return np.frombuffer(raw, np.float32).reshape(-1, ch).copy(), sr


# ------------------------------------------------------------------------------------------------ basics

def db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-12))


def undb(d):
    return 10.0 ** (np.asarray(d, np.float64) / 20.0)


def mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


def fast_len(n):
    """Smallest 2^a 3^b 5^c >= n (fast pocketfft sizes)."""
    n = int(n)
    best = 1 << max(0, (n - 1).bit_length())
    f5 = 1
    while f5 < best:
        f35 = f5
        while f35 < best:
            f = f35
            while f < n:
                f *= 2
            best = min(best, f)
            f35 *= 3
        f5 *= 5
    return best


def pad(x, before=0.0, after=0.0, sr=SR):
    nb, na = int(round(before * sr)), int(round(after * sr))
    shape = list(x.shape)
    out = np.zeros([shape[0] + nb + na] + shape[1:], np.float64)
    out[nb:nb + shape[0]] = x
    return out


def fade(x, fin=0.005, fout=0.005, sr=SR, shape="cos"):
    """Fade in/out (seconds) with a raised-cosine (or 'lin', 'exp') curve, never shorter than 1 sample."""
    x = np.array(x, np.float64, copy=True)
    n = len(x)
    for length, rev in ((fin, False), (fout, True)):
        k = min(n, max(1, int(round(length * sr))))
        t = (np.arange(k) + 0.5) / k
        if shape == "lin":
            g = t
        elif shape == "exp":
            g = (np.exp(4 * t) - 1) / (np.exp(4) - 1)
        else:
            g = 0.5 - 0.5 * np.cos(np.pi * t)
        if rev:
            g = g[::-1]
            x[n - k:] *= g[:, None] if x.ndim > 1 else g
        else:
            x[:k] *= g[:, None] if x.ndim > 1 else g
    return x


def seg(x, t0, t1, sr=SR):
    return x[max(0, int(round(t0 * sr))):max(0, int(round(t1 * sr)))]


def stereo(x):
    x = np.asarray(x, np.float64)
    return np.stack([x, x], axis=1) if x.ndim == 1 else x


def pan(x, p):
    """Equal-power pan of a stereo clip's mid: p in -1 (left) .. +1 (right); keeps the side as is."""
    x = stereo(x)
    m = x.mean(axis=1)
    s = (x[:, 0] - x[:, 1]) / 2
    a = (p + 1) * math.pi / 4
    gl, gr = math.cos(a) * math.sqrt(2), math.sin(a) * math.sqrt(2)
    return np.stack([m * gl + s, m * gr - s], axis=1)


def width(x, w):
    """Stereo width: 0 = mono, 1 = as is, >1 wider."""
    x = stereo(x)
    m = x.mean(axis=1)
    s = (x[:, 0] - x[:, 1]) / 2 * w
    return np.stack([m + s, m - s], axis=1)


# ------------------------------------------------------------------------------------------------ filters

def biquad(kind, f0, q=0.7071, gain_db=0.0, sr=SR):
    """RBJ cookbook biquad -> (b, a)."""
    A = 10 ** (gain_db / 40.0)
    w0 = 2 * math.pi * f0 / sr
    cw, sw = math.cos(w0), math.sin(w0)
    al = sw / (2 * q)
    if kind == "lp":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "hp":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "bp":                       # 0 dB peak gain
        b = [al, 0.0, -al]
        a = [1 + al, -2 * cw, 1 - al]
    elif kind == "peak":
        b = [1 + al * A, -2 * cw, 1 - al * A]
        a = [1 + al / A, -2 * cw, 1 - al / A]
    elif kind in ("ls", "hs"):               # shelf slope S = 1 when q = 0.7071
        sa = 2 * math.sqrt(A) * al
        if kind == "ls":
            b = [A * ((A + 1) - (A - 1) * cw + sa), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sa)]
            a = [(A + 1) + (A - 1) * cw + sa, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sa]
        else:
            b = [A * ((A + 1) + (A - 1) * cw + sa), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sa)]
            a = [(A + 1) - (A - 1) * cw + sa, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sa]
    else:
        raise ValueError(kind)
    return np.array(b) / a[0], np.array(a) / a[0]


BUTTER_Q = {1: [], 2: [0.70711], 4: [0.54120, 1.30656], 6: [0.51764, 0.70711, 1.93185], 8: [0.50980, 0.60134, 0.89998, 2.56292]}


def butter(kind, fc, order=2, sr=SR):
    return [biquad(kind, fc, q, sr=sr) for q in BUTTER_Q[order]]


def response(stages, nfft, sr=SR):
    w = 2 * np.pi * np.fft.rfftfreq(nfft, 1.0 / sr) / sr
    z1 = np.exp(-1j * w)
    h = np.ones_like(z1)
    for b, a in stages:
        h *= (b[0] + b[1] * z1 + b[2] * z1 * z1) / (a[0] + a[1] * z1 + a[2] * z1 * z1)
    return h


def filt(x, stages, sr=SR, tail=0.25):
    """Causal IIR cascade through the FFT (exact response; `tail` s of zero padding absorbs the wrap)."""
    if not stages:
        return np.asarray(x, np.float64)
    x = np.asarray(x, np.float64)
    n = len(x)
    nfft = fast_len(n + int(tail * sr))
    X = np.fft.rfft(x, nfft, axis=0)
    h = response(stages, nfft, sr)
    X *= h[:, None] if x.ndim > 1 else h
    return np.fft.irfft(X, nfft, axis=0)[:n]


def lp(x, fc, order=2, sr=SR):
    return filt(x, butter("lp", fc, order, sr), sr)


def hp(x, fc, order=2, sr=SR):
    return filt(x, butter("hp", fc, order, sr), sr)


def eq(x, bands, sr=SR):
    """bands: list of (kind, f0, q, gain_db) with kind peak/ls/hs/lp/hp/bp."""
    return filt(x, [biquad(k, f, q, g, sr) for k, f, q, g in bands], sr)


def conv(x, ir):
    """Full linear convolution (n + m - 1) of a mono/stereo signal with a mono/stereo IR via the FFT."""
    x = np.asarray(x, np.float64)
    ir = np.asarray(ir, np.float64)
    n = len(x) + len(ir) - 1
    nfft = fast_len(n)
    X = np.fft.rfft(stereo(x), nfft, axis=0)
    H = np.fft.rfft(stereo(ir), nfft, axis=0)
    return np.fft.irfft(X * H, nfft, axis=0)[:n]


def make_ir(dur=2.0, rt60=(1.6, 1.2, 0.6), pre=0.012, er=(), seed=1, sr=SR, decorrelate=True):
    """Stereo noise IR with band-wise decay (low < 400 Hz, mid, high > 3 kHz: rt60 tuple), optional early
    reflections er = [(t, gain, pan)], soft 4 ms onset. Normalised to unit energy."""
    rng = np.random.default_rng(seed)
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros((n, 2))
    edges = [(None, 400.0), (400.0, 3000.0), (3000.0, None)]
    for ch in range(2):
        noise = rng.standard_normal(n) if (decorrelate or ch == 0) else out_noise
        out_noise = noise
        acc = np.zeros(n)
        for (lo, hi), rt in zip(edges, rt60):
            st = []
            if lo:
                st += butter("hp", lo, 4, sr)
            if hi:
                st += butter("lp", hi, 4, sr)
            band = filt(noise, st, sr, tail=0.05)
            acc += band * np.exp(-6.9078 * t / rt)
        out[:, ch] = acc
    env = np.clip((t - pre) / 0.004, 0, 1)
    out *= env[:, None]
    for et, g, p in er:
        i = int(et * sr)
        if i < n:
            a = (p + 1) * math.pi / 4
            out[i, 0] += g * math.cos(a) * 8
            out[i, 1] += g * math.sin(a) * 8
    out /= math.sqrt((out ** 2).sum() / 2)
    return out


def varispeed(x, speed, sr=SR, taps=32):
    """Resample a clip so it plays `speed` times faster (pitch up when > 1), windowed-sinc interpolation.
    `speed` may be a scalar or a per-output-sample array (a pitch glide). Used for small or gliding pitch moves
    on already-loaded clips."""
    x = stereo(x)
    if np.ndim(speed) == 0:
        n_out = int(len(x) / speed)
        pos = np.arange(n_out) * float(speed)
        smax = float(speed)
    else:
        pos = np.concatenate([[0.0], np.cumsum(np.asarray(speed, np.float64))[:-1]])
        pos = pos[pos < len(x) - 1]
        smax = float(np.max(speed))
    n_out = len(pos)
    i0 = np.floor(pos).astype(np.int64)
    frac = pos - i0
    cutoff = min(1.0, 1.0 / smax) * 0.97
    out = np.zeros((n_out, 2))
    xp = np.concatenate([np.zeros((taps, 2)), x, np.zeros((taps + 1, 2))])
    half = taps // 2
    for k in range(-half + 1, half + 1):
        d = k - frac
        w = cutoff * np.sinc(cutoff * d) * (0.5 + 0.5 * np.cos(np.pi * d / (half + 0.5)))
        out += xp[i0 + k + taps] * w[:, None]
    return out


# ------------------------------------------------------------------------------------------------ analysis

def frame_view(x, win, hop):
    from numpy.lib.stride_tricks import sliding_window_view
    if len(x) < win:
        x = np.concatenate([x, np.zeros(win - len(x))])
    return sliding_window_view(x, win)[::hop]


def rms_env(x, sr=SR, win=0.02, hop=0.005):
    """(times, dBFS RMS) of the mono mix."""
    m = mono(np.asarray(x, np.float64))
    w, h = int(win * sr), int(hop * sr)
    f = frame_view(m, w, h)
    r = np.sqrt((f ** 2).mean(axis=1))
    t = (np.arange(len(r)) * h + w / 2) / sr
    return t, db(r)


def stft_mag(x, sr=SR, win=2048, hop=240):
    m = mono(np.asarray(x, np.float64))
    f = frame_view(m, win, hop) * np.hanning(win)
    M = np.abs(np.fft.rfft(f, axis=1))
    t = (np.arange(len(M)) * hop + win / 2) / sr
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    return t, freqs, M


def onsets(x, sr=SR, win=1024, hop=240, fmin=60, fmax=16000, k=1.5, min_gap=0.06, rel_db=-40):
    """Spectral-flux onsets -> list of (time, strength). The time is shifted back to the flux rise."""
    t, fr, M = stft_mag(x, sr, win, hop)
    band = (fr >= fmin) & (fr <= fmax)
    L = np.log1p(1000 * M[:, band] / (M[:, band].max() + 1e-12))
    flux = np.maximum(0, np.diff(L, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    # adaptive threshold
    n = len(flux)
    w = max(3, int(0.25 * sr / hop))
    thr = np.array([np.median(flux[max(0, i - w):i + w + 1]) for i in range(n)])
    mad = np.median(np.abs(flux - np.median(flux))) + 1e-9
    _, lev = rms_env(x, sr, win / sr, hop / sr)
    lev = np.interp(t, (np.arange(len(lev)) * hop + win / 2) / sr, lev)
    top = lev.max()
    out = []
    last = -1e9
    for i in range(1, n - 1):
        if flux[i] >= flux[i - 1] and flux[i] > flux[i + 1] and flux[i] > thr[i] + k * mad * 6:
            tt = t[i] - win / 2 / sr
            if lev[min(n - 1, i + 2)] < top + rel_db:
                continue
            if tt - last >= min_gap:
                out.append((tt, float(flux[i])))
                last = tt
            elif out and flux[i] > out[-1][1]:
                out[-1] = (tt, float(flux[i]))
                last = tt
    return out


def peak_time(x, t0, t1, sr=SR):
    """Time of the absolute sample peak of the mono mix in [t0, t1]."""
    m = np.abs(mono(seg(x, t0, t1, sr)))
    return t0 + int(np.argmax(m)) / sr


def attack_time(x, t0, t1, sr=SR, frac=0.1):
    """First time in [t0, t1] where |x| (1 ms smoothed) reaches `frac` of its max in that span."""
    m = np.abs(mono(seg(x, t0, t1, sr)))
    k = max(1, int(0.001 * sr))
    s = np.convolve(m, np.ones(k) / k, mode="same")
    idx = np.nonzero(s >= frac * s.max())[0]
    return t0 + (idx[0] if len(idx) else 0) / sr


def centroid(x, sr=SR, win=2048, hop=480):
    t, fr, M = stft_mag(x, sr, win, hop)
    P = M ** 2
    c = (P * fr).sum(axis=1) / (P.sum(axis=1) + 1e-20)
    return t, c


def flatness(x, sr=SR, win=2048, hop=480, fmin=100, fmax=12000):
    t, fr, M = stft_mag(x, sr, win, hop)
    b = (fr >= fmin) & (fr <= fmax)
    P = M[:, b] ** 2 + 1e-20
    return t, np.exp(np.log(P).mean(axis=1)) / P.mean(axis=1)


def band_db(x, lo, hi, sr=SR):
    """Energy (dB) of a clip in [lo, hi] Hz."""
    m = mono(np.asarray(x, np.float64))
    X = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
    f = np.fft.rfftfreq(len(m), 1.0 / sr)
    return 10 * np.log10(X[(f >= lo) & (f < hi)].sum() + 1e-20)


PCS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def chroma(x, sr=SR, win=16384, hop=2400, fmin=55, fmax=2500):
    t, fr, M = stft_mag(x, sr, win, hop)
    b = (fr >= fmin) & (fr <= fmax)
    pc = (np.round(12 * np.log2(fr[b] / 440.0)).astype(int) + 9) % 12
    C = np.zeros((len(M), 12))
    E = M[:, b] ** 2
    for k in range(12):
        C[:, k] = E[:, pc == k].sum(axis=1)
    return t, C


KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def key_estimate(c):
    """c: 12-vector -> sorted [(corr, 'D major'), ...] (Krumhansl-Kessler)."""
    c = (c - c.mean()) / (c.std() + 1e-12)
    res = []
    for r in range(12):
        for prof, name in ((KK_MAJ, "major"), (KK_MIN, "minor")):
            p = np.roll(prof, r)
            p = (p - p.mean()) / p.std()
            res.append((float((c * p).mean()), f"{PCS[r]} {name}"))
    return sorted(res, reverse=True)


def yin_f0(x, sr=SR, win=2048, hop=240, fmin=120, fmax=1500, thresh=0.15):
    """YIN pitch per frame -> (times, f0 Hz or nan, aperiodicity)."""
    m = mono(np.asarray(x, np.float64))
    tmin, tmax = int(sr / fmax), int(sr / fmin)
    fr = frame_view(m, win + tmax, hop)
    ts, f0s, ap = [], [], []
    for i, f in enumerate(fr):
        a = f[:win]
        d = np.array([((a - f[tau:tau + win]) ** 2).sum() for tau in range(tmax + 1)])
        cmnd = np.ones_like(d)
        cs = np.cumsum(d[1:])
        cmnd[1:] = d[1:] * np.arange(1, tmax + 1) / (cs + 1e-20)
        tau = None
        for k in range(tmin, tmax):
            if cmnd[k] < thresh and cmnd[k] <= cmnd[k + 1]:
                tau = k
                break
        if tau is None:
            k = tmin + int(np.argmin(cmnd[tmin:tmax]))
            ts.append((i * hop + win / 2) / sr)
            f0s.append(np.nan)
            ap.append(float(cmnd[k]))
            continue
        # parabolic interpolation
        if 1 <= tau < tmax:
            y0, y1, y2 = cmnd[tau - 1], cmnd[tau], cmnd[tau + 1]
            den = y0 - 2 * y1 + y2
            tau = tau + (0.5 * (y0 - y2) / den if den != 0 else 0)
        ts.append((i * hop + win / 2) / sr)
        f0s.append(sr / tau)
        ap.append(float(cmnd[int(round(tau))]))
    return np.array(ts), np.array(f0s), np.array(ap)


# ------------------------------------------------------------------------------------------------ loudness

K_STAGES = [(np.array([1.53512485958697, -2.69169618940638, 1.19839281085285]),
             np.array([1.0, -1.69065929318241, 0.73248077421585])),
            (np.array([1.0, -2.0, 1.0]), np.array([1.0, -1.99004745483398, 0.99007225036621]))]


def kweight(x):
    return filt(stereo(x), K_STAGES, SR, tail=0.5)


def loudness_series(x, win=0.4, hop=0.1):
    """(times at window end, LUFS) for sliding windows (0.4 = momentary, 3.0 = short-term)."""
    z = kweight(x) ** 2
    cs = np.concatenate([np.zeros((1, 2)), np.cumsum(z, axis=0)])
    w, h = int(win * SR), int(hop * SR)
    ends = np.arange(w, len(z) + 1, h)
    ms = (cs[ends] - cs[ends - w]) / w
    p = ms.sum(axis=1)
    return ends / SR, -0.691 + 10 * np.log10(np.maximum(p, 1e-20))


def integrated(x):
    """BS.1770-4 gated integrated loudness (LUFS)."""
    z = kweight(x) ** 2
    cs = np.concatenate([np.zeros((1, 2)), np.cumsum(z, axis=0)])
    w, h = int(0.4 * SR), int(0.1 * SR)
    ends = np.arange(w, len(z) + 1, h)
    p = ((cs[ends] - cs[ends - w]) / w).sum(axis=1)
    lk = -0.691 + 10 * np.log10(np.maximum(p, 1e-20))
    g1 = lk > -70
    if not g1.any():
        return -np.inf
    rel = -0.691 + 10 * np.log10(p[g1].mean()) - 10
    g2 = g1 & (lk > rel)
    return -0.691 + 10 * np.log10(p[g2].mean())


def oversample(x, factor=4):
    """Band-limited (FFT) oversampling of a stereo signal."""
    x = stereo(x)
    n = len(x)
    nfft = fast_len(n + 4096)
    X = np.fft.rfft(np.concatenate([x, np.zeros((nfft - n, 2))]), axis=0)
    Y = np.zeros((nfft * factor // 2 + 1, 2), complex)
    Y[:len(X)] = X
    y = np.fft.irfft(Y, nfft * factor, axis=0) * factor
    return y[:n * factor]


def true_peak_db(x, factor=4):
    return float(db(np.abs(oversample(x, factor)).max()))

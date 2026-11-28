"""Waveform / spectrogram PNGs with numpy + OpenImageIO (this OIIO has no FreeType, so labels use a 5x7 font)."""
import math
import os

import numpy as np
import OpenImageIO as oiio

import dsp

_G = {
    "0": [14, 17, 19, 21, 25, 17, 14], "1": [4, 12, 4, 4, 4, 4, 14], "2": [14, 17, 1, 2, 4, 8, 31],
    "3": [31, 2, 4, 2, 1, 17, 14], "4": [2, 6, 10, 18, 31, 2, 2], "5": [31, 16, 30, 1, 1, 17, 14],
    "6": [6, 8, 16, 30, 17, 17, 14], "7": [31, 1, 2, 4, 8, 8, 8], "8": [14, 17, 17, 14, 17, 17, 14],
    "9": [14, 17, 17, 15, 1, 2, 12], "A": [14, 17, 17, 17, 31, 17, 17], "B": [30, 17, 17, 30, 17, 17, 30],
    "C": [14, 17, 16, 16, 16, 17, 14], "D": [28, 18, 17, 17, 17, 18, 28], "E": [31, 16, 16, 30, 16, 16, 31],
    "F": [31, 16, 16, 30, 16, 16, 16], "G": [14, 17, 16, 23, 17, 17, 15], "H": [17, 17, 17, 31, 17, 17, 17],
    "I": [14, 4, 4, 4, 4, 4, 14], "J": [7, 2, 2, 2, 2, 18, 12], "K": [17, 18, 20, 24, 20, 18, 17],
    "L": [16, 16, 16, 16, 16, 16, 31], "M": [17, 27, 21, 21, 17, 17, 17], "N": [17, 17, 25, 21, 19, 17, 17],
    "O": [14, 17, 17, 17, 17, 17, 14], "P": [30, 17, 17, 30, 16, 16, 16], "Q": [14, 17, 17, 17, 21, 18, 13],
    "R": [30, 17, 17, 30, 20, 18, 17], "S": [15, 16, 16, 14, 1, 1, 30], "T": [31, 4, 4, 4, 4, 4, 4],
    "U": [17, 17, 17, 17, 17, 17, 14], "V": [17, 17, 17, 17, 17, 10, 4], "W": [17, 17, 17, 21, 21, 21, 10],
    "X": [17, 17, 10, 4, 10, 17, 17], "Y": [17, 17, 17, 10, 4, 4, 4], "Z": [31, 1, 2, 4, 8, 16, 31],
    ".": [0, 0, 0, 0, 0, 12, 12], ":": [0, 12, 12, 0, 12, 12, 0], "-": [0, 0, 0, 31, 0, 0, 0],
    "/": [0, 1, 2, 4, 8, 16, 0], "+": [0, 4, 4, 31, 4, 4, 0], "(": [2, 4, 8, 8, 8, 4, 2],
    ")": [8, 4, 2, 2, 2, 4, 8], " ": [0] * 7, "_": [0, 0, 0, 0, 0, 0, 31], "%": [24, 25, 2, 4, 8, 19, 3],
}


def text(img, x, y, s, color=(1, 1, 1), scale=2):
    """Draw upper-case text with its top-left corner at (x, y)."""
    h, w = img.shape[:2]
    cx = x
    for ch in str(s).upper():
        rows = _G.get(ch, _G[" "])
        for r, bits in enumerate(rows):
            for c in range(5):
                if bits & (1 << (4 - c)):
                    y0, x0 = y + r * scale, cx + c * scale
                    if 0 <= y0 < h - scale and 0 <= x0 < w - scale:
                        img[y0:y0 + scale, x0:x0 + scale] = color
        cx += 6 * scale
    return cx


def save_png(path, img):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    h, w = img.shape[:2]
    buf = oiio.ImageBuf(oiio.ImageSpec(w, h, 3, oiio.UINT8))
    buf.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, 3), np.clip(img, 0, 1).astype(np.float32))
    if not buf.write(path):
        raise RuntimeError(buf.geterror())


_CMAP = np.array([[0.00, 0.00, 0.02], [0.16, 0.05, 0.33], [0.45, 0.10, 0.48], [0.78, 0.22, 0.38],
                  [0.97, 0.50, 0.20], [0.99, 0.80, 0.40], [1.00, 1.00, 0.85]])


def cmap(v):
    v = np.clip(v, 0, 1) * (len(_CMAP) - 1)
    i = np.minimum(np.floor(v).astype(int), len(_CMAP) - 2)
    f = (v - i)[..., None]
    return _CMAP[i] * (1 - f) + _CMAP[i + 1] * f


def spectrogram(x, sr=dsp.SR, px_per_s=80, height=420, fmin=30.0, fmax=20000.0, floor=-100.0, top=-20.0, win=4096):
    """-> (rgb image, freqs per row). Log-frequency rows, max-pooled from linear FFT bins."""
    m = dsp.mono(np.asarray(x, np.float64))
    hop = sr / px_per_s
    ncol = int(len(m) / hop)
    pad = np.concatenate([np.zeros(win // 2), m, np.zeros(win)])
    idx = (np.arange(ncol) * hop).astype(int)
    fr = np.fft.rfftfreq(win, 1.0 / sr)
    wnd = np.hanning(win)
    norm = wnd.sum() / 2
    rows = fmin * (fmax / fmin) ** (1 - (np.arange(height) + 0.5) / height)
    edges = fmin * (fmax / fmin) ** (1 - np.arange(height + 1) / height)
    lo = np.searchsorted(fr, edges[1:])
    hi = np.maximum(lo + 1, np.searchsorted(fr, edges[:-1]))
    img = np.zeros((height, ncol))
    for c0 in range(0, ncol, 512):
        cs = idx[c0:c0 + 512]
        fr_ = np.stack([pad[i:i + win] for i in cs]) * wnd
        M = dsp.db(np.abs(np.fft.rfft(fr_, axis=1)) / norm)
        # max-pool each row's bin range (vectorised with reduceat on a sorted range list)
        for r in range(height):
            img[r, c0:c0 + len(cs)] = M[:, lo[r]:hi[r]].max(axis=1) if hi[r] > lo[r] else M[:, lo[r]]
    return cmap((img - floor) / (top - floor)), rows


def waveform(x, sr=dsp.SR, px_per_s=80, height=160, color=(0.55, 0.8, 1.0), rms_color=(0.2, 0.45, 0.85), db_floor=None):
    """Min/max waveform panel of the mono mix (linear), RMS inside."""
    m = dsp.mono(np.asarray(x, np.float64))
    hop = sr / px_per_s
    ncol = int(len(m) / hop)
    img = np.zeros((height, ncol, 3))
    mid = height / 2
    for c in range(ncol):
        s = m[int(c * hop):int((c + 1) * hop)]
        if not len(s):
            continue
        lo_, hi_ = s.min(), s.max()
        r = math.sqrt((s ** 2).mean())
        y0, y1 = int(mid - hi_ * mid), int(mid - lo_ * mid)
        img[max(0, y0):min(height, y1 + 1), c] = color
        y0, y1 = int(mid - r * mid), int(mid + r * mid)
        img[max(0, y0):min(height, y1 + 1), c] = rms_color
    img[int(mid), :] = (0.3, 0.3, 0.3)
    return img


def lane(values_db, ncol, height=60, lo=-60.0, hi=0.0, color=(1, 0.6, 0.2)):
    """A level lane (one dB value per column) as a filled area."""
    img = np.zeros((height, ncol, 3))
    v = np.clip((np.asarray(values_db) - lo) / (hi - lo), 0, 1)
    for c in range(min(ncol, len(v))):
        y = int((1 - v[c]) * (height - 1))
        img[y:, c] = np.array(color) * 0.55
        img[y, c] = color
    return img

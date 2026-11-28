"""The film's shot list, shared by the cut (cut.py, inside Blender) and the screen composites (comp/ui_comp.py).

SHOTS: id, length in frames (storyboard v5 timings at 24 fps, sum 720) and the Ken Burns move used while a shot
is still a storyboard still: (scale0, scale1, ox0, ox1, oy0, oy1, ease). Scale is relative to the full-frame fit,
offsets are px at 1080p with +y up, ease is lin / in / out / inout. Moves are evaluated every frame, so the camera
is still moving at each cut.
"""
import math

FPS, W, H = 24, 1920, 1080

SHOTS = [
    ("01", 36, (1.04, 1.10,   0, -40,   0,  20, "in")),    # push toward the crampon and the dip
    ("02", 24, (1.06, 1.09,  20, -20,   0,   0, "lin")),   # drift right toward the crest
    ("03", 36, (1.07, 1.07,   0,   0,  20, -24, "lin")),   # tilt up with the phone
    ("04", 48, (1.04, 1.08,   0, -15,   0,   0, "lin")),   # slow push on the error
    ("05", 36, (1.05, 1.09,   0,   0,   0, -40, "lin")),   # tilt up after the raised phone
    ("06", 36, (1.08, 1.06,   0,   0, -30,   5, "out")),   # phone lowers into frame
    ("07", 36, (1.04, 1.09,   0, -30,   0,   5, "lin")),   # push toward the viewfinder
    ("08", 96, (1.03, 1.06,   0,   0,   0,   4, "lin")),   # locked insert, barely moving
    ("09", 48, (1.07, 1.07,  30, -30,   0,   0, "lin")),   # pan right with the backstep
    ("10", 60, (1.07, 1.09,   0,   0,   0,   0, "lin")),   # collapse, with a short shake
    ("11", 72, (1.12, 1.05,  30, -30,  50, -10, "lin")),   # start on the crampon, rise right
    ("12", 48, (1.04, 1.08,   0, -25,   0,  10, "lin")),   # push to hoof and pole
    ("13", 84, (1.12, 1.02,   0,   0,  25,  -6, "lin")),   # dolly back with a gentle rise
    ("14", 60, (1.05, 1.00,   0,   0,   8,   0, "out")),   # continue the pullback and settle
]
assert sum(s[1] for s in SHOTS) == 720
SHOT = {s[0]: s for s in SHOTS}


def start_frame(sid):
    """First frame (1-based) of a shot in the 720-frame cut."""
    f = 1
    for s in SHOTS:
        if s[0] == sid:
            return f
        f += s[1]
    raise KeyError(sid)


def ease(t, kind):
    if kind == "in":
        return t * t
    if kind == "out":
        return 1 - (1 - t) ** 2
    if kind == "inout":
        return t * t * (3 - 2 * t)
    return t


def shake(local_f, start=3, end=30, amp=7.0):
    """Decaying camera shake for the collapse (pseudo-random sum of sines)."""
    if local_f < start or local_f > end:
        return 0.0, 0.0
    k = (local_f - start) / (end - start)
    a = amp * math.exp(-3.2 * k) * min(1.0, (local_f - start) / 2.0)
    x = math.sin(local_f * 2.9) * 0.6 + math.sin(local_f * 5.3 + 1.1) * 0.4
    y = math.sin(local_f * 3.7 + 0.5) * 0.6 + math.sin(local_f * 6.1 + 2.0) * 0.4
    return a * x, a * y


def move_at(sid, i):
    """(scale, ox, oy) of a still's move at local frame i (0-based), shake included for shot 10."""
    _, n, (s0, s1, x0, x1, y0, y1, kind) = SHOT[sid]
    t = ease(i / (n - 1), kind)
    s = s0 + (s1 - s0) * t
    ox = x0 + (x1 - x0) * t
    oy = y0 + (y1 - y0) * t
    if sid == "10":
        dx, dy = shake(i)
        ox += dx
        oy += dy
    return s, ox, oy

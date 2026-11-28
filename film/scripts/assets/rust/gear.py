"""Harness, pack straps, zips and buckles that hug the suit, plus stand-in pack and stowed pennant roll
(replaced by gear-builder's Pack / Pennant collections when gear.blend exists)."""
import math
import numpy as np
from . import sdf as S
from .design import U, u
from .head import catmull


def _resample(pts, step):
    pts = np.asarray(pts, dtype=np.float64)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(s[-1] / step) + 1)
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, pts[:, i]) for i in range(3)], axis=1)


def strap_mesh(path, width, thick, surf_fn, closed=False, gap=0.0012, step=0.004, smooth_iters=2):
    """Ribbon of given width/thickness lying on the surface along `path` (points near the surface).
    Returns verts, quads, uv (per vertex: u along length in metres, v across 0..1)."""
    P = np.asarray(path, dtype=np.float64)
    if closed:
        P = np.vstack([P, P[:1]])
    P = _resample(catmull(P, max(24, len(P) * 8)) if len(P) > 2 else P, step)
    if closed:
        P = P[:-1]
    for _ in range(smooth_iters):
        P = S.project(surf_fn, P, iters=4)
        if closed:
            Q = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
        else:
            Q = P.copy(); Q[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        P = Q
    P = S.project(surf_fn, P, iters=5)
    n = S.grad(surf_fn, P)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    if closed:
        t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    b = np.cross(n, t)
    b /= np.linalg.norm(b, axis=1, keepdims=True)
    hw, ht = width * 0.5, thick * 0.5
    base = P + n * (gap + ht)
    # cross-section: 8 points, slightly rounded rectangle (inner side, outer side)
    prof = [(-1.0, -1.0), (-0.35, -1.0), (0.35, -1.0), (1.0, -1.0), (1.0, 1.0), (0.35, 1.0), (-0.35, 1.0), (-1.0, 1.0)]
    vs, uv = [], []
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    for i in range(len(P)):
        for (a, c) in prof:
            corner = 0.82 if abs(a) == 1.0 else 1.0
            vs.append(base[i] + b[i] * a * hw + n[i] * c * ht * corner)
            uv.append((L[i], (a + 1) * 0.5))
    m = len(prof)
    faces = []
    rows = len(P) if closed else len(P) - 1
    for i in range(rows):
        i2 = (i + 1) % len(P)
        for j in range(m):
            j2 = (j + 1) % m
            faces.append((i * m + j, i2 * m + j, i2 * m + j2, i * m + j2))
    if not closed:
        last = (len(P) - 1) * m
        faces.append(tuple(range(m - 1, -1, -1)))
        faces.append(tuple(last + j for j in range(m)))
    return np.array(vs), faces, np.array(uv)


def ring_path(center, rx, ry, n=32, tilt_x=0.0, tilt_y=0.0, z_wave=None):
    c = np.asarray(center, dtype=np.float64)
    R = S.rot_euler(tilt_x, tilt_y, 0)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        q = np.array([rx * math.cos(a), ry * math.sin(a), 0.0])
        if z_wave:
            q[2] += z_wave(a)
        pts.append(c + R @ q)
    return np.array(pts)


def harness_paths():
    """List of (name, path_points(m), width(m), thick(m), closed, material)."""
    W = []
    # waist belt (broad), slightly lower at the front
    belt = ring_path(u(0, -0.07, 2.075), 0.62 * U, 0.55 * U, 40, z_wave=lambda a: -0.025 * U * max(0, -math.sin(a)))
    W.append(("Harness_belt", belt, 0.135 * U, 0.030 * U, True, 'webbing'))
    for s in (1, -1):
        L = '.L' if s > 0 else '.R'
        loop = ring_path(u(s * 0.300, -0.050, 1.475), 0.40 * U, 0.38 * U, 32, tilt_y=s * 16)
        W.append(("Harness_legloop" + L, loop, 0.100 * U, 0.028 * U, True, 'webbing'))
        # belay V: belt front -> crotch, joins the leg loop inner front
        W.append(("Harness_vstrap" + L, [u(s * 0.33, -0.50, 2.02), u(s * 0.22, -0.52, 1.78),
                                          u(s * 0.10, -0.46, 1.52), u(s * 0.06, -0.40, 1.40)],
                  0.072 * U, 0.024 * U, False, 'webbing'))
        # rear elastic straps belt -> leg loop back
        W.append(("Harness_rear" + L, [u(s * 0.10, 0.40, 2.00), u(s * 0.20, 0.42, 1.78), u(s * 0.32, 0.36, 1.55)],
                  0.050 * U, 0.020 * U, False, 'webbing'))
        # pack shoulder straps: over the shoulder, down the chest, back under the arm to the pack base
        W.append(("Pack_strap" + L, [u(s * 0.20, 0.30, 3.00), u(s * 0.25, 0.00, 3.07), u(s * 0.29, -0.32, 2.86),
                                      u(s * 0.33, -0.40, 2.55), u(s * 0.36, -0.38, 2.30), u(s * 0.44, -0.18, 2.20),
                                      u(s * 0.43, 0.20, 2.18), u(s * 0.38, 0.38, 2.20)],
                  0.092 * U, 0.030 * U, False, 'webbing'))
    # sternum strap
    W.append(("Pack_sternum", [u(-0.31, -0.37, 2.80), u(0, -0.41, 2.815), u(0.31, -0.37, 2.80)],
              0.048 * U, 0.018 * U, False, 'webbing'))
    return W


def zip_paths():
    main = [u(0, -0.36, 3.02), u(0, -0.43, 2.80), u(0, -0.45, 2.50), u(0, -0.48, 2.15), u(0, -0.47, 1.80),
            u(0, -0.40, 1.50), u(0, -0.30, 1.40)]
    pocket = [u(0.245, -0.39, 2.84), u(0.250, -0.415, 2.68), u(0.252, -0.42, 2.52)]
    return [("Zip_main", main, 0.036 * U, 0.010 * U, False, 'zip'),
            ("Zip_pocket", pocket, 0.026 * U, 0.008 * U, False, 'zip')]


def buckle_part(center, normal, up, size=(0.17, 0.115), bar=0.022, thick=0.022):
    """Rectangular metal buckle frame with a centre bar, lying on a plane with given normal."""
    c = np.asarray(center, dtype=np.float64)
    R = S.rot_from_axes(z=normal, y=up)
    hx, hy = size[0] * 0.5 * U, size[1] * 0.5 * U

    def fn(p):
        q = (p - c) @ R
        outer = S.round_box([0, 0, 0], [hx, hy, thick * 0.5 * U], 0.006 * U)(q)
        inner = S.round_box([0, 0, 0], [hx - bar * U, hy - bar * U, thick * U], 0.004 * U)(q)
        d = np.maximum(outer, -inner)
        cb = S.round_box([0, 0, 0], [bar * 0.45 * U, hy, thick * 0.45 * U], 0.004 * U)(q)
        return np.minimum(d, cb)
    P = S.Part('buckle')
    P.add(S.custom(fn, None, 'buckle'))
    r = max(hx, hy) + 0.02 * U
    return P, (c - r, c + r)


def dring_part(center, normal, up, r_major=0.055, r_minor=0.011):
    c = np.asarray(center, dtype=np.float64)
    R = S.rot_from_axes(z=normal, y=up)

    def fn(p):
        q = (p - c) @ R
        return S.torus([0, 0, 0], r_major * U, r_minor * U)(q[..., [0, 2, 1]] if False else q)
    P = S.Part('dring')
    P.add(S.custom(fn, None, 'dring'))
    rr = (r_major + r_minor + 0.02) * U
    return P, (c - rr, c + rr)


# ---------------------------------------------------------------- stand-in pack + stowed roll

def pack_part():
    def fn(p):
        d = S.round_box(u(0, 0.555, 2.480), u(0.360, 0.215, 0.470), 0.14 * U)(p)
        lid = S.round_box(u(0, 0.575, 2.840), u(0.345, 0.225, 0.115), 0.10 * U)(p)
        d = S.smin(d, lid, 0.03 * U)
        pocket = S.round_box(u(0, 0.760, 2.320), u(0.250, 0.070, 0.220), 0.07 * U)(p)
        return S.smin(d, pocket, 0.02 * U)
    P = S.Part('pack')
    P.add(S.custom(fn, 'chest', 'pack'))
    return P, (u(-0.62, 0.25, 1.85), u(0.62, 0.98, 3.30))


def roll_part():
    def fn(p):
        roll = S.round_cone(u(-0.48, 0.560, 2.10), u(-0.48, 0.560, 3.22), 0.080 * U, 0.072 * U)(p)
        pole = S.capsule(u(-0.48, 0.560, 1.98), u(-0.48, 0.560, 3.38), 0.028 * U)(p)
        knob = S.sphere(u(-0.48, 0.560, 3.42), 0.045 * U)(p)
        return np.minimum(np.minimum(roll, pole), knob)
    P = S.Part('roll')
    P.add(S.custom(fn, 'chest', 'roll'))
    return P, (u(-0.75, 0.35, 1.90), u(-0.32, 0.78, 3.55))

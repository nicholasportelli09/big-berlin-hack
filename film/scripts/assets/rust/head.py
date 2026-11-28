"""Rust's head: fur head mesh (cranium, muzzle, cheeks, tufts, beard, neck, mouth bag), eyes, lids,
brows, ears, horns, teeth and tongue.

Shapes are written in 'design space' (U units, see design.py) and the whole head group is scaled by
HEAD_SCALE about HEAD_PIVOT (the neck top) into world space: W(p) maps a design point to world,
D(p) maps a world point back to design space, scaled(fn) turns a design SDF into a world SDF.
"""
import math
import numpy as np
from . import sdf as S
from .design import U, u, J, EYE_R, EYE_YAW, EYE_PITCH, HEAD_SCALE as HS, HEAD_PIVOT

H_HEAD = 0.0014   # voxel size for the head (m, world)
PIV = u(HEAD_PIVOT)


def W(p):
    return PIV + (np.asarray(p, dtype=np.float64) - PIV) * HS


def D(p):
    return PIV + (np.asarray(p, dtype=np.float64) - PIV) / HS


def scaled(fn):
    return lambda p: fn(D(p)) * HS


def eye_frame(side):
    """World (centre, R) of the eye on side +1 (left, +X) / -1. R columns: x(right), y(back), z(up)."""
    c = u(J['eye']).copy()
    c[0] *= side
    R = S.rot_euler(EYE_PITCH, 0, side * EYE_YAW)  # yaw outward: left eye turns toward +X
    return W(c), R


def eye_radius():
    return EYE_R * U * HS


# ---------------------------------------------------------------- mouth sheet (design space)

MOUTH_Z0 = 3.452      # U, mouth centre height at the front
MOUTH_W = 0.090       # U, half width to the corners (short smile under the nose)
MOUTH_LIFT = 0.024    # U, corner lift (smile)


def mouth_z(x, y):
    """Height (m, design) of the mouth sheet at design (x, y)."""
    s = np.clip(np.abs(x) / (MOUTH_W * U), 0, 1.6)
    return (MOUTH_Z0 + MOUTH_LIFT * s * s) * U + 0.0 * y


def mouth_slit():
    def fn(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        zm = mouth_z(x, y)
        s = np.clip(np.abs(x) / (MOUTH_W * U), 0, 1.0)
        half = (0.0072 - 0.0022 * s) * U
        d_sheet = np.abs(z - zm) - half
        reg = S.ellipsoid(u(0, -0.43, 3.47), u(0.100, 0.165, 0.10))(p)
        return np.maximum(d_sheet, reg)
    return fn


def mouth_cavity():
    return S.ellipsoid(u(0, -0.335, 3.452), u(0.072, 0.140, 0.046))


# ---------------------------------------------------------------- head SDF (design space)

def blade(base, mid, tip, r0, r1, r2=0.03 * U, flat=1.5, up=(0, 0, 1)):
    """Fur clump: bent tapered tube, flattened across `up`."""
    base, mid, tip = (np.asarray(a, dtype=np.float64) for a in (base, mid, tip))
    R = S.rot_from_axes(x=tip - base, z=np.asarray(up, dtype=np.float64))
    tb = S.tube([base, mid, tip], [r0, r1, r2])

    def fn(p):
        q = (p - base) @ R
        q = q.copy()
        q[..., 2] *= flat
        return tb(base + q @ R.T) / flat ** 0.5
    return fn


EYE_OPEN = 62.0   # deg half-angle of the round eye opening


def _cone(c, R, ang):
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def fn(p):
        q = (p - c) @ R
        h = -q[..., 1]
        r = np.sqrt(q[..., 0] ** 2 + q[..., 2] ** 2)
        return r * ca - h * sa
    return fn


def _eye_design(side):
    c = u(J['eye']).copy()
    c[0] *= side
    return c, S.rot_euler(EYE_PITCH, 0, side * EYE_YAW)


def eye_rim(c, R):
    cone = _cone(c, R, EYE_OPEN + 3.0)
    sph = S.sphere(c, (EYE_R + 0.018) * U)
    return lambda p: np.maximum(sph(p), -cone(p))


def eye_socket(c, R):
    cone = _cone(c, R, EYE_OPEN)
    sph = S.sphere(c, (EYE_R + 0.013) * U)
    return lambda p: np.maximum(sph(p), cone(p))


def head_design():
    P = S.Part('head')
    k = lambda x: x * U
    # round cranium + forehead + soft brow ridges
    P.add(S.ellipsoid(u(0, 0.030, 3.680), u(0.330, 0.310, 0.310), tag='head'))
    P.add(S.ellipsoid(u(0, -0.100, 3.750), u(0.290, 0.210, 0.190), tag='head'), k(0.07))
    for s in (1, -1):
        P.add(S.ellipsoid(u(s * 0.165, -0.282, 3.850), u(0.130, 0.072, 0.055), tag='head'), k(0.045))
        # cheek apples under the eyes so the big eyes sit in the face
        P.add(S.ellipsoid(u(s * 0.175, -0.230, 3.600), u(0.125, 0.085, 0.080), tag='head'), k(0.05))
    # muzzle: shorter, rounder in section, softly tapered
    P.add(S.round_cone(u(0, -0.190, 3.665), u(0, -0.395, 3.550), 0.168 * U, 0.130 * U, tag='head'), k(0.09))
    P.add(S.ellipsoid(u(0, -0.360, 3.480), u(0.158, 0.168, 0.098), tag='head'), k(0.08))
    # full cheeks
    for s in (1, -1):
        P.add(S.ellipsoid(u(s * 0.205, -0.100, 3.525), u(0.180, 0.200, 0.180), tag='head'), k(0.07))
    # lower jaw + chin
    P.add(S.ellipsoid(u(0, -0.320, 3.388), u(0.118, 0.140, 0.068), tag='jaw'), k(0.04))
    for s in (1, -1):
        P.add(S.round_cone(u(s * 0.150, -0.020, 3.420), u(s * 0.080, -0.270, 3.382), 0.100 * U, 0.064 * U,
                           tag='jaw'), k(0.05))
    # neck + throat
    P.add(S.capsule(u(0, 0.07, 2.92), u(0, 0.01, 3.45), 0.215 * U, tag='neck'), k(0.08))
    P.add(S.ellipsoid(u(0, -0.150, 3.225), u(0.190, 0.150, 0.150), tag='neck'), k(0.06))

    # soft pointed chin beard (flattened front-to-back)
    def beard(p):
        q = p.copy()
        q[..., 1] = (q[..., 1] - (-0.38 * U)) * 1.4 + (-0.38 * U)
        return S.tube([u(0, -0.355, 3.335), u(0, -0.382, 3.225), u(0, -0.394, 3.125), u(0, -0.386, 3.045)],
                      [0.088 * U, 0.066 * U, 0.033 * U, 0.009 * U])(q)
    P.add(S.custom(beard, 'jaw', 'beard'), k(0.04))
    # cheek tufts: 2 chunky clumps per side flowing back and slightly down, + a small one behind
    for s in (1, -1):
        P.add(S.custom(blade(u(s * 0.250, -0.070, 3.585), u(s * 0.355, 0.030, 3.550), u(s * 0.420, 0.130, 3.495),
                             0.105 * U, 0.074 * U, 0.042 * U, 1.35), 'head', 'tuft1'), k(0.075))
        P.add(S.custom(blade(u(s * 0.220, -0.105, 3.450), u(s * 0.325, -0.015, 3.390), u(s * 0.385, 0.080, 3.315),
                             0.100 * U, 0.068 * U, 0.040 * U, 1.35), 'head', 'tuft2'), k(0.075))
        P.add(S.custom(blade(u(s * 0.270, 0.090, 3.675), u(s * 0.335, 0.180, 3.640), u(s * 0.365, 0.255, 3.590),
                             0.078 * U, 0.054 * U, 0.032 * U, 1.3), 'head', 'tuft3'), k(0.06))
    # soft fur crest between the horns
    P.add(S.ellipsoid(u(0, 0.030, 3.940), u(0.150, 0.170, 0.070), tag='head'), k(0.06))
    # small soft nose at the tip
    P.add(S.ellipsoid(u(0, -0.508, 3.555), u(0.084, 0.040, 0.054), tag='head'), k(0.026))
    for s in (1, -1):
        P.add(S.ellipsoid(u(s * 0.034, -0.503, 3.574), u(0.054, 0.038, 0.037), tag='head'), k(0.018))
    for s in (1, -1):
        Rn = S.rot_euler(0, s * 30, 0)
        P.sub(S.ellipsoid(u(s * 0.040, -0.538, 3.538), u(0.014, 0.017, 0.007), Rn), k(0.006))
    # eye rims (skin ring outside the opening cone) then cone-limited sockets
    for s in (1, -1):
        c, R = _eye_design(s)
        P.add(S.custom(eye_rim(c, R), 'head', 'eye_rim'), k(0.025))
    for s in (1, -1):
        c, R = _eye_design(s)
        P.sub(S.custom(eye_socket(c, R), None, 'socket'), k(0.010))
    # mouth: short slit into a small cavity (the mouth bag)
    P.sub(S.custom(mouth_slit(), None, 'slit'), k(0.003))
    P.sub(mouth_cavity(), k(0.006))
    return P


class Scaled:
    """World-space wrapper of a design-space Part (keeps tag distances for skinning)."""

    def __init__(self, part):
        self.part = part

    def __call__(self, p):
        return self.part(D(p)) * HS

    def tag_distances(self, p):
        return {k: v * HS for k, v in self.part.tag_distances(D(p)).items()}


def head_part():
    return Scaled(head_design())


HEAD_BOX = (W(u(-0.62, -0.66, 2.86)), W(u(0.62, 0.50, 4.04)))


# ---------------------------------------------------------------- ears (world)

def ear_frame(side):
    base = W(u(side * 0.290, 0.030, 3.790))
    along = np.array([side * 0.93, 0.24, -0.20])
    inner = np.array([side * 0.22, -0.95, 0.12])
    R = S.rot_from_axes(x=along, z=inner)   # x: base->tip, z: inner (pink) normal
    return base, R


EAR_L = 0.42


def ear_bowl_fn():
    L = EAR_L * U * HS
    return S.ellipsoid([0.47 * L, 0, 0.022 * U * HS], [0.46 * L, 0.050 * U * HS, 0.017 * U * HS])


def ear_part(side):
    base, R = ear_frame(side)
    L = EAR_L * U * HS
    r0, rt = 0.066 * U * HS, 0.008 * U * HS
    bowl = ear_bowl_fn()

    def leaf(p):
        q = (p - base) @ R
        q = q.copy()
        q[..., 2] *= 3.4
        d1 = S.round_cone([0, 0, 0], [L, 0, 0], r0, rt)(q)
        d2 = S.ellipsoid([0.40 * L, 0, 0], [0.42 * L, 0.074 * U * HS, 0.074 * U * HS])(q)
        d = S.smin(d1, d2, 0.02 * U) / 2.6
        q2 = (p - base) @ R
        return S.smax(d, -bowl(q2), 0.006 * U)
    P = S.Part('ear')
    P.add(S.custom(leaf, 'ear', 'leaf'))
    return P, (base - 0.42 * U, base + 0.42 * U)


# ---------------------------------------------------------------- horns (world)

def catmull(points, n=48):
    P = np.asarray(points, dtype=np.float64)
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    out = []
    segs = len(P) - 3
    for i in range(segs):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        m = n // segs + 1
        for t in np.linspace(0, 1, m, endpoint=(i == segs - 1)):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def horn_path(side):
    pts = [(0.135, -0.070, 3.870), (0.150, -0.040, 3.990), (0.180, 0.050, 4.095), (0.225, 0.195, 4.170),
           (0.290, 0.355, 4.180), (0.350, 0.490, 4.125), (0.392, 0.578, 4.035)]
    pts = [W(u(side * x, y, z)) for x, y, z in pts]
    return catmull(pts, 72)


def horn_radii(n):
    t = np.linspace(0, 1, n)
    return (0.088 * (1 - t) ** 0.9 + 0.010) * U * HS


def horn_profile_fn(n, rings=11):
    t = np.linspace(0, 1, n)

    def prof(i, a):
        tt = t[i]
        if tt < 0.07 or tt > 0.82:
            return 1.0
        ph = (tt - 0.07) / 0.75 * rings
        ridge = (0.5 + 0.5 * math.cos(2 * math.pi * ph)) ** 3
        return 1.0 + 0.12 * ridge * (1 - tt / 0.82) ** 0.5 * (0.7 + 0.3 * math.cos(a))
    return prof


# ---------------------------------------------------------------- brows (world)

def brow_points(side):
    pts = [u(side * 0.098, -0.346, 3.872), u(side * 0.155, -0.344, 3.902), u(side * 0.225, -0.316, 3.912),
           u(side * 0.292, -0.256, 3.890)]
    return [W(p) for p in pts]


def brow_part(side, head_fn=None):
    pts = brow_points(side)
    if head_fn is not None:
        P = np.array(pts)
        P = S.project(head_fn, P, iters=4)
        n = S.grad(head_fn, P)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        pts = list(P + n * 0.014 * U)
    radii = [0.036 * U * HS, 0.041 * U * HS, 0.035 * U * HS, 0.017 * U * HS]
    tb = S.tube(pts, radii)
    P = S.Part('brow')
    P.add(S.custom(tb, 'brow', 'brow'))
    c = np.mean(pts, axis=0)
    return P, (c - 0.22 * U, c + 0.22 * U), pts


# ---------------------------------------------------------------- lids (world)

LID_IN = 0.004   # U gap above the eyeball
LID_T = 0.0085   # U lid thickness
UP_OPEN = 50.5   # deg: upper lid edge latitude (front) at rest - just touching the iris top
LO_OPEN = -55.0  # deg: lower lid edge latitude at rest


def lid_part(side, upper=True):
    """Lid shell in the eye frame; edge plane passes through the eye centre (great circle)."""
    c, R = eye_frame(side)
    r_mid = (EYE_R + LID_IN + LID_T * 0.5) * U * HS
    half = LID_T * 0.5 * U * HS
    ang = math.radians(UP_OPEN if upper else LO_OPEN)
    nrm = np.array([0.0, math.sin(ang), math.cos(ang)])
    if not upper:
        nrm = -nrm
    rr = eye_radius()

    def fn(p):
        q = (p - c) @ R
        shell = np.abs(np.sqrt(np.einsum('...i,...i->...', q, q)) - r_mid) - half
        cut = -(q @ nrm)
        back = q[..., 1] - 0.45 * rr
        d = S.smax(shell, cut, 0.003 * U)
        return np.maximum(d, back)
    P = S.Part('lid')
    P.add(S.custom(fn, 'lid', 'lid'))
    return P, (c - 0.15 * U, c + 0.15 * U)


# ---------------------------------------------------------------- teeth / tongue (world)

def teeth_part(upper=True):
    off = (0.024 if upper else -0.026) * U

    def fn(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        zc = mouth_z(x, y) + off
        cy = -0.335 * U
        rx, ry = 0.058 * U, 0.125 * U
        e = np.sqrt((x / rx) ** 2 + ((y - cy) / ry) ** 2) - 1.0
        d_ring = np.abs(e) * 0.06 * U - 0.009 * U
        d_z = np.abs(z - zc) - 0.010 * U
        front = (y - cy)
        return np.maximum(np.maximum(d_ring, d_z), front)
    P = S.Part('teeth')
    P.add(S.custom(scaled(fn), 'teeth', 'teeth'))
    return P, (W(u(-0.15, -0.55, 3.36)), W(u(0.15, -0.20, 3.54)))


def tongue_part():
    P = S.Part('tongue')
    P.add(S.custom(scaled(S.ellipsoid(u(0, -0.335, MOUTH_Z0 - 0.024), u(0.052, 0.110, 0.020))), 'tongue'))
    return P, (W(u(-0.12, -0.50, 3.32)), W(u(0.12, -0.18, 3.50)))

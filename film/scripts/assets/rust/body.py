"""Rust's body: the one-piece suit (with collar + bunched hood), split-hoof mitts with fur wrists, and
stand-in crampon boots (replaced by gear-builder's Boots when gear.blend exists)."""
import math
import numpy as np
from . import sdf as S
from .design import U, u, J

H_SUIT = 0.0032
H_MITT = 0.0013


def jm(name, side=1):
    p = u(J[name]).copy()
    p[0] *= side
    return p


def _groove(a, b, r):
    return S.capsule(a, b, r)


def suit_part():
    P = S.Part('suit')
    k = lambda x: x * U
    P.add(S.ellipsoid(u(0, -0.040, 1.730), u(0.490, 0.410, 0.360), tag='hips'))
    P.add(S.ellipsoid(u(0, -0.070, 2.110), u(0.432, 0.385, 0.330), tag='spine'), k(0.09))
    P.add(S.ellipsoid(u(0, -0.070, 2.585), u(0.462, 0.400, 0.415), tag='chest'), k(0.10))
    fwd = np.array([0, -1.0, 0])
    for s in (1, -1):
        L = '.L' if s > 0 else '.R'
        P.add(S.sphere(u(s * 0.400, -0.030, 2.770), 0.178 * U, tag='shoulder' + L), k(0.08))
        a, e, w = jm('arm', s), jm('elbow', s), jm('wrist', s)
        P.add(S.round_cone(a, e, 0.168 * U, 0.152 * U, tag='upper_arm' + L), k(0.06))
        P.add(S.round_cone(e, w, 0.152 * U, 0.150 * U, tag='forearm' + L), k(0.03))
        ax = (w - e) / np.linalg.norm(w - e)
        R = S.rot_from_axes(z=ax, x=[1, 0, 0])
        P.add(S.torus(w - ax * 0.055 * U, 0.146 * U, 0.030 * U, R, tag='forearm' + L), k(0.02))
        # legs: fuller at the knee, tapering into the boot cuff
        P.add(S.round_cone(jm('hip', s), jm('knee', s), 0.272 * U, 0.298 * U, tag='thigh' + L), k(0.08))
        cuff = u(s * 0.432, -0.035, 0.80)
        shin = S.round_cone(jm('knee', s), cuff, 0.300 * U, 0.238 * U)
        cut = S.halfspace(u(0, 0, 0.665), (0, 0, -1))
        P.add(S.custom(lambda p, a_=shin, c_=cut: S.smax(a_(p), c_(p), 0.025 * U), 'shin' + L, 'shin'), k(0.05))
        P.add(S.torus(u(s * 0.432, -0.035, 0.775), 0.228 * U, 0.020 * U, S.rot_euler(0, s * 8, 0),
                      tag='shin' + L), k(0.035))
    # standing padded collar (thinner, with a fold) + soft bunched hood
    P.add(S.cylinder(u(0, 0.010, 3.120), 0.272 * U, 0.120 * U, 0.060 * U, S.rot_euler(-9, 0, 0), tag='neck'),
          k(0.05))
    P.add(S.ellipsoid(u(0, 0.215, 3.130), u(0.330, 0.170, 0.165), tag='chest'), k(0.05))
    for s in (1, -1):
        P.add(S.ellipsoid(u(s * 0.180, 0.175, 3.100), u(0.160, 0.150, 0.130), tag='chest'), k(0.04))
    P.add(S.ellipsoid(u(0, 0.265, 3.245), u(0.220, 0.115, 0.090), tag='chest'), k(0.04))
    # -------- hand-placed folds (grooves)
    P.sub(S.torus(u(0, 0.010, 3.115), 0.272 * U, 0.016 * U, S.rot_euler(-9, 0, 0)), k(0.012))       # collar fold
    P.sub(_groove(u(-0.22, 0.330, 3.180), u(0.22, 0.330, 3.200), 0.016 * U), k(0.014))               # hood fold
    P.sub(_groove(u(-0.16, 0.360, 3.080), u(0.18, 0.350, 3.060), 0.014 * U), k(0.012))
    for s in (1, -1):
        a, e, w = jm('arm', s), jm('elbow', s), jm('wrist', s)
        ua = (e - a) / np.linalg.norm(e - a)
        side = np.cross(ua, fwd); side /= np.linalg.norm(side)
        fa = (w - e) / np.linalg.norm(w - e)
        for off, ln, ang in ((-0.05, 0.11, 0.25), (0.02, 0.12, 0.0), (0.08, 0.09, -0.25)):
            c = e + ua * off * U + fwd * 0.152 * U
            dirv = side + fa * ang
            dirv = dirv / np.linalg.norm(dirv)
            P.sub(_groove(c - dirv * ln * U, c + dirv * ln * U, 0.020 * U), k(0.008))               # elbow creases
        # armpit / shoulder creases toward the chest
        sh = jw_ = jm('arm', s)
        P.sub(_groove(sh + np.array([s * -0.04, -0.20, -0.16]) * U, sh + np.array([s * -0.16, -0.30, -0.30]) * U,
                      0.016 * U), k(0.010))
        kn = jm('knee', s)
        for dz, ln in ((0.05, 0.16), (-0.03, 0.15), (-0.11, 0.12)):
            c = kn + np.array([0, 0.318 * U, dz * U])
            P.sub(_groove(c - np.array([ln * U, -0.04 * U, 0]), c + np.array([ln * U, 0.04 * U, 0.015 * U]),
                          0.021 * U), k(0.010))                                                    # knee back
        for dz, ln, tilt in ((0.12, 0.12, 0.03), (-0.14, 0.13, -0.02)):
            c = kn + np.array([0, -0.305 * U, dz * U])
            P.sub(_groove(c - np.array([ln * U, 0, tilt * U]), c + np.array([ln * U, 0, -tilt * U]), 0.016 * U),
                  k(0.009))                                                                         # knee front
        P.sub(_groove(u(s * 0.06, -0.40, 1.47), u(s * 0.26, -0.40, 1.30), 0.014 * U), k(0.013))      # crotch
        P.sub(_groove(u(s * 0.10, -0.43, 1.58), u(s * 0.30, -0.42, 1.44), 0.012 * U), k(0.012))
        P.sub(_groove(u(s * 0.10, -0.44, 1.93), u(s * 0.38, -0.36, 1.90), 0.017 * U), k(0.009))      # under belt
        P.sub(_groove(u(s * 0.14, -0.45, 1.84), u(s * 0.40, -0.37, 1.80), 0.015 * U), k(0.009))
        P.sub(_groove(u(s * 0.08, -0.42, 2.26), u(s * 0.36, -0.36, 2.24), 0.014 * U), k(0.009))      # above belt
    # openings: neck, sleeves, trouser cuffs
    P.sub(S.capsule(u(0, 0.04, 2.86), u(0, 0.00, 3.60), 0.195 * U), k(0.015))
    for s in (1, -1):
        w, e = jm('wrist', s), jm('elbow', s)
        ax = (w - e) / np.linalg.norm(w - e)
        P.sub(S.capsule(w - ax * 0.10 * U, w + ax * 0.30 * U, 0.118 * U), k(0.012))
        P.sub(S.capsule(u(s * 0.44, -0.03, 0.30), u(s * 0.44, -0.03, 0.745), 0.205 * U), k(0.012))
    return P


SUIT_BOX = (u(-1.08, -0.62, 0.55), u(1.08, 0.62, 3.48))


# ---------------------------------------------------------------- mitts

def hand_frame(side):
    """Origin at the wrist; z down the hand (wrist->pad tips), x lateral (outward), y forward-ish."""
    w = jm('wrist', side)
    t = jm('pad_tip', side)
    ax = (t - w) / np.linalg.norm(t - w)
    lat = np.array([side * 1.0, 0.0, 0.0])
    R = S.rot_from_axes(z=ax, x=lat)
    return w, R, np.linalg.norm(t - w)


def mitt_part(side):
    w, R, L = hand_frame(side)
    Lu = L / U

    def loc(p):
        return (p - w) @ R

    def fn(p):
        q = loc(p)
        # fur wrist emerging from the sleeve
        d = S.round_cone([0, 0, -0.10 * U], [0, 0, 0.20 * U], 0.118 * U, 0.148 * U)(q)
        # hoof body
        d = S.smin(d, S.ellipsoid([0, 0.004 * U, 0.29 * U], [0.172 * U, 0.128 * U, 0.150 * U])(q), 0.06 * U)
        # two digits
        for sx in (1, -1):
            dg = S.round_cone([sx * 0.066 * U, 0.008 * U, 0.30 * U], [sx * 0.058 * U, -0.012 * U, (Lu - 0.035) * U],
                              0.098 * U, 0.034 * U)(q)
            d = S.smin(d, dg, 0.035 * U)
        # cleft between the digits (lower part only)
        cleft = np.maximum(np.abs(q[..., 0]) - 0.007 * U, (0.36 * U) - q[..., 2])
        d = S.smax(d, -cleft, 0.012 * U)
        return d
    P = S.Part('mitt')
    P.add(S.custom(fn, 'hand', 'mitt'))
    c = w + R[:, 2] * L * 0.5
    return P, (c - 0.45 * U, c + 0.45 * U)


# ---------------------------------------------------------------- stand-in boots

def boot_part(side):
    a = jm('ankle', side)
    x = a[0]

    def fn(p):
        d = S.round_cone(np.array([x, 0.0, 0.26 * U]), np.array([x, -0.01 * U, 0.74 * U]), 0.205 * U, 0.212 * U)(p)
        d = S.smin(d, S.round_box(np.array([x, -0.05 * U, 0.215 * U]), u(0.225, 0.385, 0.115), 0.10 * U)(p),
                   0.08 * U)
        d = S.smin(d, S.ellipsoid(np.array([x, -0.30 * U, 0.215 * U]), u(0.225, 0.150, 0.125))(p), 0.05 * U)
        # sole + welt
        d = S.smin(d, S.round_box(np.array([x, -0.04 * U, 0.125 * U]), u(0.245, 0.420, 0.030), 0.02 * U)(p),
                   0.01 * U)
        # cut the top of the shaft flat-ish
        d = np.maximum(d, p[..., 2] - 0.76 * U)
        return d
    P = S.Part('boot')
    P.add(S.custom(fn, 'foot', 'boot'))
    return P, (np.array([x - 0.35 * U, -0.62 * U, 0.06 * U]), np.array([x + 0.35 * U, 0.55 * U, 0.82 * U]))


def crampon_part(side):
    a = jm('ankle', side)
    x = a[0]

    def fn(p):
        # frame rail around the sole
        d = S.round_box(np.array([x, -0.04 * U, 0.088 * U]), u(0.235, 0.400, 0.012), 0.008 * U)(p)
        inner = S.round_box(np.array([x, -0.04 * U, 0.088 * U]), u(0.190, 0.355, 0.05), 0.02 * U)(p)
        d = np.maximum(d, -inner)
        # teeth: pairs along both sides + two front points
        for yy in (-0.30, -0.12, 0.08, 0.26):
            for sx in (1, -1):
                base = np.array([x + sx * 0.205 * U, yy * U, 0.085 * U])
                tip = np.array([x + sx * 0.215 * U, yy * U, 0.0])
                d = np.minimum(d, S.round_cone(base, tip, 0.030 * U, 0.004 * U)(p))
        for sx in (1, -1):
            base = np.array([x + sx * 0.08 * U, -0.40 * U, 0.075 * U])
            tip = np.array([x + sx * 0.08 * U, -0.47 * U, 0.025 * U])
            d = np.minimum(d, S.round_cone(base, tip, 0.028 * U, 0.004 * U)(p))
        # cross bars under the sole
        for yy in (-0.22, 0.18):
            d = np.minimum(d, S.capsule(np.array([x - 0.2 * U, yy * U, 0.085 * U]),
                                        np.array([x + 0.2 * U, yy * U, 0.085 * U]), 0.012 * U)(p))
        return d
    P = S.Part('crampon')
    P.add(S.custom(fn, 'foot', 'crampon'))
    return P, (np.array([x - 0.32 * U, -0.58 * U, -0.02 * U]), np.array([x + 0.32 * U, 0.52 * U, 0.15 * U]))

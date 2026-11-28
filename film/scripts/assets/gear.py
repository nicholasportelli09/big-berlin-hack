"""SUMMIT film: Rust's hard gear (boots + crampons, pack, pennant), built from scratch, headless.

    film/scripts/bl -b --factory-startup -P film/scripts/assets/gear.py              # build all, save gear.blend
    film/scripts/bl -b --factory-startup -P film/scripts/assets/gear.py -- --parts boots --preview

Output: ~/summit-assets/film/blend/gear.blend, collections Boots / Pack / Pennant / GearParts.
Conventions (film/scripts/lib/common.py): metres, Z up, Rust faces -Y, crampon contact plane z = 0.
Usage notes for riggers and shot scripts: film/scripts/assets/GEAR.md.

How the soft shapes are made: each soft part (boot upper, sole, pack body, lid, stowed roll) is a numpy signed
distance field. It is polygonised with naive surface nets on a ~1 mm grid, then every vertex is projected back
onto the exact field (Newton steps), so the surfaces are smooth at close-up. Hard parts (crampon, buckles,
eyelets) are explicit meshes; straps, laces and binding are swept profiles laid onto the soft surfaces.
Materials are procedural Cycles node trees in object space (final renders are Cycles on the cloud GPUs).

This file can also be imported by shot scripts (nothing runs on import): see pennant_wind_keys().
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402

OUT_BLEND = os.path.join(C.BLEND, "gear.blend")
PREV = os.path.join(C.PREVIEWS, "gear")
GEAR_TEX = os.path.join(C.TEX, "gear")
FLAG_LEN, FLAG_HOIST = 0.35, 0.17      # pennant fly length and hoist (m)
POLE_LEN = 0.88                        # deployed pole, ferrule tip (origin) to the top of the wood

# ----------------------------------------------------------------------------------------------------------
# numpy SDF toolkit
# ----------------------------------------------------------------------------------------------------------


def _len(v):
    return np.sqrt(np.einsum('...i,...i->...', v, v))


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def cr_interp(x, xs, ys):
    """Smooth (Catmull-Rom) interpolation of the knots (xs, ys) at x; clamped at the ends."""
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    x = np.clip(x, xs[0], xs[-1] - 1e-9)
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    x0, x1 = xs[i], xs[i + 1]
    t = (x - x0) / (x1 - x0)
    ym1 = ys[np.maximum(i - 1, 0)]
    y0, y1 = ys[i], ys[i + 1]
    y2 = ys[np.minimum(i + 2, len(xs) - 1)]
    xm1 = xs[np.maximum(i - 1, 0)]
    x2 = xs[np.minimum(i + 2, len(xs) - 1)]
    m0 = (y1 - ym1) / np.maximum(x1 - xm1, 1e-9) * (x1 - x0)
    m1 = (y2 - y0) / np.maximum(x2 - x0, 1e-9) * (x1 - x0)
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * y1 + (t3 - t2) * m1


def _hash3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float64) / float(0xFFFFFF)


def vnoise(P, scale, seed=0):
    """Smooth value noise in [-1, 1] (numpy, any (N,3) points)."""
    q = P * scale
    i = np.floor(q).astype(np.int64)
    f = q - i
    u = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1]) * \
                    (u[:, 2] if dz else 1 - u[:, 2])
                out = out + w * _hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out * 2.0 - 1.0


def fbm(P, scale, octaves=3, seed=0):
    s, a, tot = scale, 1.0, 0.0
    out = 0.0
    for o in range(octaves):
        out = out + a * vnoise(P, s, seed + o * 7)
        tot += a
        s *= 2.03
        a *= 0.5
    return out / tot


def sd_ellipsoid(P, c, r):
    q = (P - np.asarray(c)) / np.asarray(r)
    k0 = _len(q)
    k1 = _len((P - np.asarray(c)) / (np.asarray(r) ** 2))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sd_capsule(P, a, b, r):
    a, b = np.asarray(a, float), np.asarray(b, float)
    pa, ba = P - a, b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0.0, 1.0)
    return _len(pa - h[:, None] * ba) - r


def sd_round_box(P, c, half, r):
    q = np.abs(P - np.asarray(c)) - (np.asarray(half) - r)
    return _len(np.maximum(q, 0.0)) + np.minimum(q.max(axis=1), 0.0) - r


def sd_uneven_capsule2(x, y, c1, r1, c2, r2):
    """2D uneven capsule (iq) between circle c1/r1 and circle c2/r2."""
    c1, c2 = np.asarray(c1, float), np.asarray(c2, float)
    ax = c2 - c1
    h = float(np.linalg.norm(ax))
    ax = ax / h
    px, py = x - c1[0], y - c1[1]
    u = px * ax[0] + py * ax[1]
    v = np.abs(-px * ax[1] + py * ax[0])
    b = (r1 - r2) / h
    a = math.sqrt(1 - b * b)
    k = -b * v + a * u
    d0 = np.sqrt(v * v + u * u) - r1
    d1 = np.sqrt(v * v + (u - h) ** 2) - r2
    dm = a * v + b * u - r1
    return np.where(k < 0, d0, np.where(k > a * h, d1, dm))


def grad(f, P, eps=2e-5):
    g = np.empty_like(P)
    for a in range(3):
        d = np.zeros(3)
        d[a] = eps
        g[:, a] = (f(P + d) - f(P - d)) / (2 * eps)
    return g


def project(f, P, iters=4):
    for _ in range(iters):
        d = f(P)
        g = grad(f, P)
        P = P - (d / np.maximum(np.einsum('ij,ij->i', g, g), 1e-12))[:, None] * g
    return P


def normals_of(f, P):
    g = grad(f, P)
    return g / np.maximum(_len(g), 1e-12)[:, None]


def onto_surface(f, P, lift=0.0):
    """Project points onto the zero set, then lift them along the normal."""
    Q = project(f, P, 6)
    N = normals_of(f, Q)
    return Q + N * lift, N


def surface_nets(f, lo, hi, h, chunk=24):
    """Polygonise the SDF f on a grid [lo, hi] with spacing h. Returns verts (V,3) and quads (Q,4)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / h).astype(int) + 1
    xs = lo[0] + h * np.arange(n[0])
    ys = lo[1] + h * np.arange(n[1])
    zs = lo[2] + h * np.arange(n[2])
    F = np.empty((n[0], n[1], n[2]), np.float32)
    YY, ZZ = np.meshgrid(ys, zs, indexing='ij')
    for i0 in range(0, n[0], chunk):
        xx = xs[i0:i0 + chunk]
        P = np.stack(np.broadcast_arrays(xx[:, None, None], YY[None], ZZ[None]), -1).reshape(-1, 3)
        F[i0:i0 + chunk] = f(P).reshape(len(xx), n[1], n[2])
    F[0, :, :] = F[-1, :, :] = F[:, 0, :] = F[:, -1, :] = F[:, :, 0] = F[:, :, -1] = 1.0
    S = F < 0
    nx, ny, nz = S.shape
    cnt = np.zeros((nx - 1, ny - 1, nz - 1), np.uint8)
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                cnt += S[a:a + nx - 1, b:b + ny - 1, c:c + nz - 1]
    act = (cnt > 0) & (cnt < 8)
    ai = np.argwhere(act)
    vid = -np.ones(act.shape, np.int64)
    vid[act] = np.arange(len(ai))
    i, j, k = ai[:, 0], ai[:, 1], ai[:, 2]
    acc = np.zeros((len(ai), 3))
    num = np.zeros(len(ai))
    E = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
         ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
         ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
    for p0, p1 in E:
        f0 = F[i + p0[0], j + p0[1], k + p0[2]].astype(float)
        f1 = F[i + p1[0], j + p1[1], k + p1[2]].astype(float)
        m = (f0 < 0) != (f1 < 0)
        t = f0[m] / (f0[m] - f1[m])
        acc[m] += np.asarray(p0, float) + t[:, None] * (np.asarray(p1, float) - np.asarray(p0, float))
        num[m] += 1
    V = lo + (ai + acc / np.maximum(num, 1)[:, None]) * h
    quads = []
    # x edges
    s0, s1 = S[:-1, 1:-1, 1:-1], S[1:, 1:-1, 1:-1]
    m = s0 != s1
    a_, b_, c_ = np.nonzero(m)
    b_ += 1
    c_ += 1
    q = np.stack([vid[a_, b_ - 1, c_ - 1], vid[a_, b_, c_ - 1], vid[a_, b_, c_], vid[a_, b_ - 1, c_]], 1)
    fl = s1[m]
    q[fl] = q[fl][:, ::-1]
    quads.append(q)
    # y edges
    s0, s1 = S[1:-1, :-1, 1:-1], S[1:-1, 1:, 1:-1]
    m = s0 != s1
    a_, b_, c_ = np.nonzero(m)
    a_ += 1
    c_ += 1
    q = np.stack([vid[a_ - 1, b_, c_ - 1], vid[a_ - 1, b_, c_], vid[a_, b_, c_], vid[a_, b_, c_ - 1]], 1)
    fl = s1[m]
    q[fl] = q[fl][:, ::-1]
    quads.append(q)
    # z edges
    s0, s1 = S[1:-1, 1:-1, :-1], S[1:-1, 1:-1, 1:]
    m = s0 != s1
    a_, b_, c_ = np.nonzero(m)
    a_ += 1
    b_ += 1
    q = np.stack([vid[a_ - 1, b_ - 1, c_], vid[a_, b_ - 1, c_], vid[a_, b_, c_], vid[a_ - 1, b_, c_]], 1)
    fl = s1[m]
    q[fl] = q[fl][:, ::-1]
    quads.append(q)
    Q = np.concatenate(quads, 0)
    Q = Q[(Q >= 0).all(1)]
    return V, Q


def sdf_mesh(f, lo, hi, h, iters=4):
    V, Q = surface_nets(f, lo, hi, h)
    V = project(f, V, iters)
    return V, Q


# ----------------------------------------------------------------------------------------------------------
# mesh accumulation, sweeps and small solids
# ----------------------------------------------------------------------------------------------------------


class MeshAcc:
    """Accumulate polygons (numpy-friendly) with material slot names and per-corner UVs, then build a mesh."""

    def __init__(self):
        self.V, self.F, self.M, self.UV, self.S = [], [], [], [], []
        self.nv = 0
        self.mats = []

    def mat(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, V, faces, mat, uv=None, smooth=True):
        """V (n,3); faces: (m,k) int array or list of lists; uv: list per face of (k,2) or None."""
        V = np.asarray(V, float)
        mi = self.mat(mat)
        self.V.append(V)
        if isinstance(faces, np.ndarray):
            faces = (faces + self.nv).tolist()
        else:
            faces = [[i + self.nv for i in fc] for fc in faces]
        self.F.extend(faces)
        self.M.extend([mi] * len(faces))
        self.S.extend([smooth] * len(faces))
        if uv is None:
            self.UV.extend([None] * len(faces))
        else:
            self.UV.extend(uv)
        self.nv += len(V)

    def build(self, name, materials):
        V = np.concatenate(self.V, 0) if self.V else np.zeros((0, 3))
        me = bpy.data.meshes.new(name)
        me.from_pydata(V.tolist(), [], self.F)
        me.polygons.foreach_set('material_index', np.asarray(self.M, np.int32))
        me.polygons.foreach_set('use_smooth', np.asarray(self.S, bool))
        if any(u is not None for u in self.UV):
            uvl = me.uv_layers.new(name="UVMap")
            arr = np.zeros((len(me.loops), 2), np.float32)
            li = 0
            for fc, u in zip(self.F, self.UV):
                k = len(fc)
                if u is not None:
                    arr[li:li + k] = np.asarray(u, np.float32)[:k]
                li += k
            uvl.data.foreach_set('uv', arr.ravel())
        for mname in self.mats:
            me.materials.append(materials[mname])
        me.validate(clean_customdata=False)
        me.update()
        return me


def path_frames(P, up_hint, closed=False):
    """Tangent / normal / binormal along a polyline; normal is the hint made perpendicular to the tangent."""
    P = np.asarray(P, float)
    if closed:
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        T = np.gradient(P, axis=0)
    T /= np.maximum(_len(T), 1e-12)[:, None]
    U = np.asarray(up_hint, float)
    if U.ndim == 1:
        U = np.tile(U, (len(P), 1))
    N = U - np.einsum('ij,ij->i', U, T)[:, None] * T
    N /= np.maximum(_len(N), 1e-12)[:, None]
    B = np.cross(T, N)
    return T, N, B


def sweep(acc, P, N_hint, profile, mat, closed=False, caps=True, smooth=True, uv_v_scale=None):
    """Sweep a closed 2D profile (k,2) given in (binormal, normal) coordinates along path P.
    UV: u = arc length (m), v = profile perimeter length (m)."""
    P = np.asarray(P, float)
    T, N, B = path_frames(P, N_hint, closed)
    prof = np.asarray(profile, float)
    k = len(prof)
    V = P[:, None, :] + prof[None, :, 0, None] * B[:, None, :] + prof[None, :, 1, None] * N[:, None, :]
    n = len(P)
    seg = np.r_[0.0, np.cumsum(_len(np.diff(P, axis=0)))]
    pl = np.r_[0.0, np.cumsum(_len(np.diff(np.vstack([prof, prof[:1]]), axis=0)))]
    faces, uvs = [], []
    rows = n if closed else n - 1
    for i in range(rows):
        i1 = (i + 1) % n
        u0, u1 = seg[i], (seg[i] + _len(P[i1] - P[i])) if closed and i1 == 0 else seg[i1]
        for j in range(k):
            j1 = (j + 1) % k
            faces.append([i * k + j, i1 * k + j, i1 * k + j1, i * k + j1])
            uvs.append([(u0, pl[j]), (u1, pl[j]), (u1, pl[j + 1]), (u0, pl[j + 1])])
    acc.add(V.reshape(-1, 3), faces, mat, uv=uvs, smooth=smooth)
    if caps and not closed:
        # caps get their own (duplicated) vertices so the tube shading stays clean; start faces -T, end +T
        cv = np.vstack([V[0], V[-1]])
        cf = [list(range(k)), [k + j for j in range(k)][::-1]]
        cu = [[(prof[j, 0], prof[j, 1]) for j in range(k)], [(prof[j, 0], prof[j, 1]) for j in range(k)][::-1]]
        acc.add(cv, cf, mat, uv=cu, smooth=False)
    return V


def rrect(w, t, r, seg=3, center_n=0.0):
    """Rounded rectangle profile (width w along binormal, thickness t along normal), CCW."""
    r = min(r, w / 2 * 0.99, t / 2 * 0.99)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, t / 2 - r, 0), (-w / 2 + r, t / 2 - r, 90), (-w / 2 + r, -t / 2 + r, 180),
                       (w / 2 - r, -t / 2 + r, 270)):
        for s in range(seg + 1):
            a = math.radians(a0 + 90 * s / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a) + center_n))
    return np.asarray(pts)


def circle(r, k=12):
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


def torus(acc, center, axis, R, r, mat, k1=28, k2=10, arc=(0.0, 360.0), smooth=True):
    """Torus (or a partial ring) around 'axis' through 'center'."""
    axis = np.asarray(axis, float)
    axis /= np.linalg.norm(axis)
    a = np.array([1.0, 0, 0]) if abs(axis[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(axis, a)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)
    full = abs(arc[1] - arc[0]) >= 359.9
    th = np.radians(np.linspace(arc[0], arc[1], k1, endpoint=not full))
    P = np.asarray(center) + R * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2)
    Nh = P - np.asarray(center)
    return sweep(acc, P, Nh, circle(r, k2), mat, closed=full, caps=True, smooth=smooth)


def rounded_slab(acc, poly2d, origin, ex, ey, ez, thick, r, mat, seg=2):
    """Extrude a convex-ish 2D polygon (in ex/ey axes) by 'thick' along ez with rounded rims (radius r)."""
    poly = np.asarray(poly2d, float)
    n = len(poly)

    def inset(pl, d):
        out = []
        for i in range(n):
            p0, p1, p2 = pl[i - 1], pl[i], pl[(i + 1) % n]
            e0 = p1 - p0
            e1 = p2 - p1
            n0 = np.array([e0[1], -e0[0]]) / max(np.linalg.norm(e0), 1e-12)
            n1 = np.array([e1[1], -e1[0]]) / max(np.linalg.norm(e1), 1e-12)
            m = n0 + n1
            m /= max(np.linalg.norm(m), 1e-12)
            c = max(np.dot(m, n0), 0.3)
            out.append(p1 - m * d / c)
        return np.asarray(out)

    # orientation: make polygon CCW so the outward normal is (e.y, -e.x)
    area = 0.5 * np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])
    if area < 0:
        poly = poly[::-1]
    rings = []
    angs = np.linspace(-90, 90, 2 * seg + 1)
    for a in angs:
        ar = math.radians(a)
        d_in = r * (1 - math.cos(ar))
        z = (thick / 2 - r) * np.sign(a) + r * math.sin(ar) if a != 0 else 0.0
        if a == 0:
            z = 0.0
        rings.append((inset(poly, d_in), z))
    o = np.asarray(origin, float)
    ex, ey, ez = (np.asarray(v, float) for v in (ex, ey, ez))
    V, F = [], []
    for ring, z in rings:
        for p in ring:
            V.append(o + p[0] * ex + p[1] * ey + z * ez)
    nr = len(rings)
    for ri in range(nr - 1):
        for i in range(n):
            i1 = (i + 1) % n
            F.append([ri * n + i, ri * n + i1, (ri + 1) * n + i1, (ri + 1) * n + i])
    V = np.asarray(V)
    acc.add(V, F, mat, smooth=True)
    caps = np.vstack([V[:n], V[(nr - 1) * n:]])
    acc.add(caps, [list(range(n))[::-1], [n + i for i in range(n)]], mat, smooth=False)


# ----------------------------------------------------------------------------------------------------------
# shader helpers
# ----------------------------------------------------------------------------------------------------------


class NB:
    """Tiny node-tree builder for procedural materials."""

    def __init__(self, mat):
        self.m = mat
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def node(self, typ, **props):
        n = self.nt.nodes.new(typ)
        n.location = (self.x, 0)
        self.x += 40
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def _in(self, node, key):
        if isinstance(key, int):
            return node.inputs[key]
        cands = [s for s in node.inputs if s.name == key and s.enabled]
        if not cands:
            cands = [s for s in node.inputs if s.name == key]
        return cands[0]

    def _out(self, node, key=None):
        if key is None:
            for s in node.outputs:
                if s.enabled:
                    return s
            return node.outputs[0]
        if isinstance(key, int):
            return node.outputs[key]
        cands = [s for s in node.outputs if s.name == key and s.enabled]
        return cands[0] if cands else node.outputs[key]

    def set(self, node, key, val):
        sock = self._in(node, key)
        if hasattr(val, 'is_output') or isinstance(val, bpy.types.NodeSocket):
            self.nt.links.new(val, sock)
        elif isinstance(val, bpy.types.Node):
            self.nt.links.new(self._out(val), sock)
        else:
            if sock.type in ('RGBA',) and len(val) == 3:
                val = (*val, 1.0)
            sock.default_value = val
        return node

    def link(self, out, node, key):
        return self.set(node, key, out)

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            self.set(n, i, v)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        self.set(n, 0, a)
        if b is not None:
            self.set(n, 1, b)
        if scale is not None:
            self.set(n, 'Scale', scale)
        return self._out(n, 'Value' if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else 'Vector')

    def maprange(self, v, a0, a1, b0=0.0, b1=1.0, smooth=False, clamp=True):
        n = self.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR',
                      clamp=clamp)
        self.set(n, 'Value', v)
        self.set(n, 'From Min', a0)
        self.set(n, 'From Max', a1)
        self.set(n, 'To Min', b0)
        self.set(n, 'To Max', b1)
        return n.outputs['Result']

    def mixc(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='RGBA')
        self.set(n, 'Factor', fac)
        ins = [s for s in n.inputs if s.type == 'RGBA']
        for s, v in zip(ins, (a, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.nt.links.new(v, s)
            else:
                s.default_value = (*v, 1.0) if len(v) == 3 else v
        return [s for s in n.outputs if s.type == 'RGBA'][0]

    def mixf(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='FLOAT')
        self.set(n, 'Factor', fac)
        ins = [s for s in n.inputs if s.type == 'VALUE' and s.name in ('A', 'B')]
        for s, v in zip(ins, (a, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.nt.links.new(v, s)
            else:
                s.default_value = v
        return [s for s in n.outputs if s.type == 'VALUE'][0]

    def tc(self):
        if not hasattr(self, '_tc'):
            self._tc = self.node('ShaderNodeTexCoord')
        return self._tc

    def obj(self):
        return self.tc().outputs['Object']

    def sep(self, v):
        n = self.node('ShaderNodeSeparateXYZ')
        self.set(n, 0, v)
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def comb(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self.set(n, i, v)
        return n.outputs[0]

    def noise(self, vec, scale, detail=2.0, rough=0.5, dist=0.0, dims='3D', out='Fac'):
        n = self.node('ShaderNodeTexNoise', noise_dimensions=dims)
        self.set(n, 'Vector', vec)
        self.set(n, 'Scale', scale)
        self.set(n, 'Detail', detail)
        self.set(n, 'Roughness', rough)
        self.set(n, 'Distortion', dist)
        return n.outputs[out]

    def voronoi(self, vec, scale, feature='F1', out='Distance', rand=1.0):
        n = self.node('ShaderNodeTexVoronoi', feature=feature)
        self.set(n, 'Vector', vec)
        self.set(n, 'Scale', scale)
        self.set(n, 'Randomness', rand)
        return n.outputs[out]

    def wave(self, vec, scale, kind='BANDS', direction='X', profile='SIN', dist=0.0, detail=0.0, phase=0.0):
        n = self.node('ShaderNodeTexWave', wave_type=kind, bands_direction=direction, wave_profile=profile)
        self.set(n, 'Vector', vec)
        self.set(n, 'Scale', scale)
        self.set(n, 'Distortion', dist)
        self.set(n, 'Detail', detail)
        self.set(n, 'Phase Offset', phase)
        return n.outputs['Fac']

    def fcurve(self, v, pts):
        """Float curve on a 0..1 input with control points [(x, y), ...] (y in 0..1)."""
        n = self.node('ShaderNodeFloatCurve')
        self.set(n, 'Value', v)
        cv = n.mapping.curves[0]
        while len(cv.points) > 2:
            cv.points.remove(cv.points[-1])
        cv.points[0].location = pts[0]
        cv.points[1].location = pts[-1]
        for p in pts[1:-1]:
            cv.points.new(*p)
        for p in cv.points:
            p.handle_type = 'AUTO'
        n.mapping.use_clip = False
        n.mapping.update()
        return n.outputs[0]

    def bump(self, height, strength, distance, normal=None):
        n = self.node('ShaderNodeBump')
        self.set(n, 'Height', height)
        self.set(n, 'Strength', strength)
        self.set(n, 'Distance', distance)
        if normal is not None:
            self.set(n, 'Normal', normal)
        return n.outputs['Normal']

    def attr_obj(self, name):
        n = self.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name=name)
        return n.outputs['Fac']

    def principled(self, **kw):
        p = self.node('ShaderNodeBsdfPrincipled')
        for k, v in kw.items():
            self.set(p, k.replace('_', ' '), v)
        return p

    def output(self, shader, displacement=None):
        o = self.node('ShaderNodeOutputMaterial', target='ALL')
        self.set(o, 'Surface', shader)
        if displacement is not None:
            self.set(o, 'Displacement', displacement)
        return o

    def mix_shader(self, fac, a, b):
        n = self.node('ShaderNodeMixShader')
        self.set(n, 0, fac)
        self.nt.links.new(self._out(a) if isinstance(a, bpy.types.Node) else a, n.inputs[1])
        self.nt.links.new(self._out(b) if isinstance(b, bpy.types.Node) else b, n.inputs[2])
        return n.outputs[0]


def lin(hex_):
    return C.srgb_to_linear(hex_)


def scale_col(hex_, k):
    c = lin(hex_)
    return tuple(min(1.0, x * k) for x in c)


# ----------------------------------------------------------------------------------------------------------
# materials (procedural, Cycles; object-space so they survive appending and mirroring)
# ----------------------------------------------------------------------------------------------------------


def snow_mix(nb, base_shader, amount_default=0.0, low_z=None, up_bias=0.35, scale=120.0):
    """Mix a frosty caked-snow layer over base_shader. Amount comes from the object's custom property
    'snow' (0..1); the objects set it, shots may animate it."""
    amt = nb.attr_obj("snow")
    nrm = nb.tc().outputs['Normal']
    _, _, nz = nb.sep(nrm)
    up = nb.maprange(nz, up_bias, 0.95, 0.0, 1.0, smooth=True)
    n1 = nb.noise(nb.obj(), scale, detail=5.0, rough=0.62)
    n2 = nb.noise(nb.obj(), scale * 5.0, detail=3.0, rough=0.5)
    patch = nb.math('ADD', n1, nb.math('MULTIPLY', n2, 0.35))
    cover = up
    if low_z is not None:
        ox, oy, oz = nb.sep(nb.obj())
        low = nb.maprange(oz, low_z[1], low_z[0], 0.0, 1.0, smooth=True)
        cover = nb.math('MAXIMUM', up, low)
    # threshold moves with the amount: more snow, lower threshold
    thr = nb.maprange(amt, 0.0, 1.0, 1.25, 0.55)
    m = nb.math('SUBTRACT', nb.math('ADD', patch, nb.math('MULTIPLY', cover, 0.45)), thr)
    m = nb.maprange(m, -0.02, 0.06, 0.0, 1.0, smooth=True)
    m = nb.math('MULTIPLY', m, nb.math('MINIMUM', nb.math('MULTIPLY', amt, 3.0), 0.85))
    sp = nb.voronoi(nb.obj(), 2600.0, out='Color')
    spn = nb.vmath('SUBTRACT', sp, (0.5, 0.5, 0.5))
    snrm = nb.bump(nb.math('MULTIPLY', n2, 1.0), 0.6, 0.0004)
    snow = nb.principled(Base_Color=(0.80, 0.84, 0.90), Roughness=0.55, Subsurface_Weight=0.35,
                         Subsurface_Radius=(0.6, 0.75, 1.0), Subsurface_Scale=0.004, Coat_Weight=0.35,
                         Coat_Roughness=0.06)
    nb.set(snow, 'Normal', snrm)
    cn = nb.node('ShaderNodeNormalMap')
    nb.set(cn, 'Color', nb.vmath('ADD', nb.vmath('SCALE', spn, scale=0.9), (0.5, 0.5, 1.0)))
    nb.set(cn, 'Strength', 1.0)
    nb.set(snow, 'Coat Normal', cn.outputs[0])
    return nb.mix_shader(m, base_shader, snow), m


def mat_boot_upper():
    """Grained graphite leather upper + rubber rand + padded collar + tongue + lining, seams and stitches,
    all placed by object coordinates of the boot (metres, toe -Y, origin on the crampon plane)."""
    m = bpy.data.materials.new("gear_boot_leather")
    nb = NB(m)
    o = nb.obj()
    x, y, z = nb.sep(o)
    ax = nb.math('ABSOLUTE', x)
    rnd = nb.node('ShaderNodeObjectInfo').outputs['Random']
    o2 = nb.vmath('ADD', o, nb.comb(rnd, nb.math('MULTIPLY', rnd, 3.1), 0.0))
    geo = nb.node('ShaderNodeNewGeometry')
    convex = nb.maprange(geo.outputs['Pointiness'], 0.5, 0.56, 0.0, 1.0)
    # --- regions -----------------------------------------------------------------------------------
    yn = nb.maprange(y, -0.17, 0.09, 0.0, 1.0)
    # rand top height (m) along y: the same knots as the geometry (RAND_KNOTS), normalised to 0..1
    kx, kz = RAND_KNOTS
    rt_n = nb.fcurve(yn, [((a + 0.17) / 0.26, (b - 0.045) / 0.04) for a, b in zip(kx, kz)])
    rand_top = nb.maprange(rt_n, 0.0, 1.0, 0.045 - DZ, 0.085 - DZ)
    dz_r = nb.math('SUBTRACT', z, rand_top)
    rand = nb.maprange(dz_r, 0.00025, -0.00025, 0.0, 1.0)            # 1 = rubber
    # collar / lining / tongue
    z = nb.math('SUBTRACT', z, DZ)                                   # heights relative to the design sole
    cy = nb.math('SUBTRACT', 0.024, nb.math('MULTIPLY', z, 0.17))   # shaft centre y(z)
    zr = nb.math('SUBTRACT', z, nb.math('MULTIPLY', nb.math('SUBTRACT', y, cy), 0.16))
    collar = nb.maprange(zr, COLLAR_TOP - 0.0156, COLLAR_TOP - 0.0136, 0.0, 1.0)
    ex = nb.math('DIVIDE', x, 0.0288)
    ey = nb.math('DIVIDE', nb.math('SUBTRACT', y, cy), 0.0328)
    er = nb.math('ADD', nb.math('MULTIPLY', ex, ex), nb.math('MULTIPLY', ey, ey))
    lining = nb.math('MULTIPLY', nb.maprange(er, 1.02, 0.98, 0.0, 1.0),
                     nb.maprange(zr, COLLAR_TOP - 0.033, COLLAR_TOP - 0.029, 0.0, 1.0))
    front = nb.maprange(nb.math('SUBTRACT', y, cy), -0.006, -0.014, 0.0, 1.0)
    tongue = nb.math('MULTIPLY', nb.math('MULTIPLY', nb.maprange(ax, 0.0126, 0.0116, 0.0, 1.0), front),
                     nb.maprange(z, 0.093, 0.099, 0.0, 1.0))
    # toe cap and heel counter overlays (ellipses in plan), seam lines at their borders
    tcx = nb.math('DIVIDE', x, 0.056)
    tcy = nb.math('DIVIDE', nb.math('ADD', y, 0.152), 0.074)
    tcr = nb.math('ADD', nb.math('MULTIPLY', tcx, tcx), nb.math('MULTIPLY', tcy, tcy))
    toecap = nb.maprange(tcr, 1.004, 0.996, 0.0, 1.0)
    hcx = nb.math('DIVIDE', x, 0.054)
    hcy = nb.math('DIVIDE', nb.math('SUBTRACT', y, 0.080), 0.060)
    hcr = nb.math('ADD', nb.math('ADD', nb.math('MULTIPLY', hcx, hcx), nb.math('MULTIPLY', hcy, hcy)),
                  nb.math('MULTIPLY', nb.math('MAXIMUM', nb.math('SUBTRACT', z, 0.07), 0.0), 40.0))
    heelcap = nb.maprange(hcr, 1.004, 0.996, 0.0, 1.0)
    # --- stitches ------------------------------------------------------------------------------------
    ang = nb.math('ARCTAN2', x, nb.math('SUBTRACT', -0.045, y))
    rad = nb.math('LENGTH' if False else 'SQRT', nb.math('ADD', nb.math('MULTIPLY', x, x),
                                                          nb.math('POWER', nb.math('ADD', y, 0.045), 2.0)))
    arc = nb.math('MULTIPLY', ang, rad)
    dash_h = nb.math('SINE', nb.math('MULTIPLY', arc, 2 * math.pi / 0.0034))
    dash_h = nb.maprange(dash_h, 0.05, 0.35, 0.0, 1.0)
    dash_v = nb.maprange(nb.math('SINE', nb.math('MULTIPLY', z, 2 * math.pi / 0.0034)), 0.05, 0.35, 0.0, 1.0)

    def band(v, c, w):
        return nb.maprange(nb.math('ABSOLUTE', nb.math('SUBTRACT', v, c)), w, w * 0.55, 0.0, 1.0)

    st_welt = nb.math('MULTIPLY', band(dz_r, 0.0032, 0.00055), dash_h)
    st_toe = nb.math('MULTIPLY', band(tcr, 0.905, 0.012), dash_h)
    st_heel = nb.math('MULTIPLY', band(hcr, 0.90, 0.012), dash_v)
    st_col = nb.math('MULTIPLY', band(zr, COLLAR_TOP - 0.018, 0.00055), dash_h)
    st_face = nb.math('MULTIPLY', nb.math('MULTIPLY', band(ax, 0.0305, 0.00055), dash_v),
                      nb.math('MULTIPLY', front, nb.maprange(z, 0.098, 0.104, 0.0, 1.0)))
    st_flap = nb.math('MULTIPLY', nb.math('MULTIPLY', band(ax, 0.0152, 0.00055), dash_v),
                      nb.math('MULTIPLY', front, nb.maprange(z, 0.095, 0.10, 0.0, 1.0)))
    stitch = nb.math('MAXIMUM', nb.math('MAXIMUM', st_welt, st_toe), nb.math('MAXIMUM', st_heel, st_col))
    stitch = nb.math('MAXIMUM', stitch, nb.math('MAXIMUM', st_flap, st_face))
    stitch = nb.math('MULTIPLY', stitch, nb.math('SUBTRACT', 1.0, rand))
    # seam steps (overlay edges) as height
    seam_h = nb.math('ADD', nb.math('MULTIPLY', toecap, 0.6), nb.math('MULTIPLY', heelcap, 0.6))
    seam_h = nb.math('ADD', seam_h, nb.math('MULTIPLY', rand, 0.9))
    seam_h = nb.math('SUBTRACT', seam_h, nb.math('MULTIPLY', tongue, 0.8))
    # --- leather surface ------------------------------------------------------------------------------
    grain = nb.voronoi(o2, 520.0, feature='DISTANCE_TO_EDGE')
    grain = nb.maprange(grain, 0.0, 0.09, 0.0, 1.0, smooth=True)
    micro = nb.noise(o2, 2400.0, detail=2.0)
    wr_zone = nb.math('MULTIPLY', nb.math('MULTIPLY', nb.maprange(z, 0.092, 0.105, 0.0, 1.0),
                                            nb.maprange(z, 0.150, 0.138, 0.0, 1.0)),
                      nb.math('MULTIPLY', front, nb.maprange(ax, 0.012, 0.018, 0.0, 1.0)))
    wr = nb.wave(nb.vmath('MULTIPLY', o2, (1.0, 1.0, 1.0)), 95.0, kind='BANDS', direction='Z', dist=6.0,
                 detail=2.0)
    wr = nb.math('MULTIPLY', nb.maprange(wr, 0.55, 1.0, 0.0, 1.0, smooth=True), wr_zone)
    mott = nb.noise(o2, 32.0, detail=4.0, rough=0.55)
    scuffn = nb.noise(o2, 13.0, detail=8.0, rough=0.66)
    wear_zone = nb.math('MAXIMUM', nb.maprange(z, 0.13, 0.07, 0.55, 1.0),
                        nb.maprange(y, -0.09, -0.14, 0.3, 1.0))
    scuff = nb.math('MULTIPLY', nb.maprange(scuffn, 0.47, 0.64, 0.0, 1.0, smooth=True), wear_zone)
    scr = nb.noise(nb.vmath('MULTIPLY', o2, (1.0, 1.0, 14.0)), 160.0, detail=3.0)
    scr = nb.math('MULTIPLY', nb.maprange(scr, 0.66, 0.74, 0.0, 1.0), nb.maprange(scuffn, 0.5, 0.62, 0.0, 1.0))
    ao = nb.node('ShaderNodeAmbientOcclusion', samples=8, only_local=True)
    nb.set(ao, 'Distance', 0.006)
    cav = nb.maprange(ao.outputs['AO'], 0.35, 0.95, 1.0, 0.0)
    leather_c = nb.mixc(nb.maprange(mott, 0.3, 0.7, 0.0, 1.0), scale_col('#29292B', 0.78),
                        scale_col('#29292B', 1.28))
    leather_c = nb.mixc(nb.math('MULTIPLY', scuff, 0.85), leather_c, lin('#5E5B58'))
    dustm = nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, grain), nb.maprange(scuffn, 0.35, 0.6, 0.15, 0.6))
    leather_c = nb.mixc(dustm, leather_c, lin('#4C4B4A'))
    leather_c = nb.mixc(nb.math('MULTIPLY', scr, 0.35), leather_c, lin('#6A655F'))
    leather_c = nb.mixc(nb.math('MULTIPLY', cav, 0.55), leather_c, scale_col('#29292B', 0.45))
    worn = nb.math('MULTIPLY', convex, nb.maprange(nb.math('ABSOLUTE', nb.math('ADD', y, 0.035)), 0.06, 0.1,
                                                   0.0, 1.0))
    leather_c = nb.mixc(nb.math('MULTIPLY', worn, 0.6), leather_c, lin('#66625D'))
    # collar: smoother padded leather, a touch warmer
    leather_c = nb.mixc(nb.math('MULTIPLY', collar, 0.6), leather_c, scale_col('#2C2A29', 1.05))
    # tongue: softer suede-like
    leather_c = nb.mixc(tongue, leather_c, scale_col('#302F2E', 1.0))
    rubber_c = nb.mixc(nb.math('MULTIPLY', scuff, 0.7), scale_col('#232325', 1.0), lin('#4A4846'))
    col = nb.mixc(rand, leather_c, rubber_c)
    col = nb.mixc(nb.math('MULTIPLY', stitch, 0.9), col, lin('#8A7F6E'))
    col = nb.mixc(lining, col, lin('#18181A'))
    rough = nb.math('ADD', 0.56, nb.math('MULTIPLY', grain, 0.09))
    rough = nb.math('SUBTRACT', rough, nb.math('MULTIPLY', convex, 0.2))
    rough = nb.math('ADD', rough, nb.math('MULTIPLY', scuff, 0.3))
    rough = nb.mixf(rand, rough, nb.math('ADD', 0.74, nb.math('MULTIPLY', scuff, 0.1)))
    rough = nb.mixf(tongue, rough, 0.78)
    rough = nb.mixf(lining, rough, 0.92)
    rough = nb.mixf(stitch, rough, 0.8)
    # height for bump
    hgt = nb.math('ADD', nb.math('MULTIPLY', grain, 0.35), nb.math('MULTIPLY', micro, 0.12))
    hgt = nb.mixf(rand, hgt, nb.math('MULTIPLY', micro, 0.25))
    hgt = nb.math('SUBTRACT', hgt, nb.math('MULTIPLY', wr, 0.9))
    hgt = nb.math('ADD', hgt, nb.math('MULTIPLY', stitch, 0.7))
    hgt = nb.math('ADD', hgt, seam_h)
    nrm = nb.bump(hgt, 0.32, 0.0012)
    bsdf = nb.principled(Base_Color=col, Roughness=rough, Coat_Weight=0.06, Coat_Roughness=0.42,
                         Specular_IOR_Level=0.42)
    nb.set(bsdf, 'Normal', nrm)
    nb.set(bsdf, 'Coat Normal', nrm)
    sh, _ = snow_mix(nb, bsdf, up_bias=0.45)
    nb.output(sh)
    return m


def mat_rubber_sole():
    m = bpy.data.materials.new("gear_boot_sole")
    nb = NB(m)
    o = nb.obj()
    x, y, z = nb.sep(o)
    rib = nb.wave(o, 2 * math.pi / (20 * 0.0021), kind='BANDS', direction='Z')
    micro = nb.noise(o, 1800.0, detail=2.0)
    dust = nb.math('MULTIPLY', nb.noise(o, 30.0, detail=6.0), nb.maprange(z, 0.038, 0.031, 0.0, 1.0))
    col = nb.mixc(nb.maprange(dust, 0.3, 0.6, 0.0, 1.0), scale_col('#1D1D1F', 1.0), lin('#4B4743'))
    hgt = nb.math('ADD', nb.math('MULTIPLY', rib, 0.25), nb.math('MULTIPLY', micro, 0.3))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(micro, 0.3, 0.7, 0.72, 0.86))
    nb.set(bsdf, 'Normal', nb.bump(hgt, 0.25, 0.0006))
    sh, _ = snow_mix(nb, bsdf, low_z=(0.028, 0.040), up_bias=0.1)
    nb.output(sh)
    return m


def mat_steel(name="gear_crampon_steel", hex_="#9AA5A9", rough=0.40, grime=1.5, snow_low=(0.0, 0.03)):
    """Brushed steel: metallic 1, roughness ~0.30-0.42 with fine horizontal brushing, grime in recesses."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    o = nb.obj()
    rnd = nb.node('ShaderNodeObjectInfo').outputs['Random']
    ob = nb.vmath('MULTIPLY', nb.vmath('ADD', o, nb.comb(rnd, rnd, 0.0)), (1.0, 1.0, 45.0))
    brush = nb.noise(ob, 260.0, detail=3.0, rough=0.6)
    blot = nb.noise(o, 45.0, detail=5.0, rough=0.6)
    scr = nb.wave(o, 70.0, kind='BANDS', direction='DIAGONAL', dist=18.0, detail=3.0)
    scr = nb.maprange(scr, 0.95, 0.995, 0.0, 1.0)
    ao = nb.node('ShaderNodeAmbientOcclusion', samples=8, only_local=False)
    nb.set(ao, 'Distance', 0.008)
    cav = nb.maprange(ao.outputs['AO'], 0.3, 0.95, 1.0, 0.0)
    g = nb.math('MULTIPLY', nb.math('ADD', nb.math('MULTIPLY', cav, 0.8),
                                    nb.math('MULTIPLY', nb.maprange(blot, 0.45, 0.72, 0.0, 1.0), 0.75)), grime)
    g = nb.math('MINIMUM', g, 1.0)
    geo = nb.node('ShaderNodeNewGeometry')
    edge = nb.maprange(geo.outputs['Pointiness'], 0.515, 0.6, 0.0, 1.0)
    g = nb.math('MULTIPLY', g, nb.math('SUBTRACT', 1.0, edge))
    dent = nb.voronoi(o, 420.0, feature='SMOOTH_F1', out='Distance')
    base = nb.mixc(nb.maprange(brush, 0.35, 0.65, 0.0, 1.0), scale_col(hex_, 0.9), scale_col(hex_, 1.08))
    base = nb.mixc(nb.math('MULTIPLY', g, 0.85), base, (0.22, 0.20, 0.17))   # oily grime, slightly warm
    base = nb.mixc(nb.math('MULTIPLY', scr, 0.6), base, scale_col(hex_, 1.25))
    r = nb.math('ADD', rough, nb.math('MULTIPLY', nb.math('SUBTRACT', brush, 0.5), 0.16))
    r = nb.math('ADD', r, nb.math('MULTIPLY', g, 0.22))
    r = nb.math('SUBTRACT', r, nb.math('MULTIPLY', scr, 0.12))
    base = nb.mixc(nb.math('MULTIPLY', edge, 0.7), base, scale_col(hex_, 1.3))
    r = nb.math('SUBTRACT', r, nb.math('MULTIPLY', edge, 0.12))
    r = nb.mixf(nb.math('MULTIPLY', g, 0.8), r, 0.68)
    metal = nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', g, 0.55))
    bsdf = nb.principled(Base_Color=base, Metallic=metal, Roughness=r, Anisotropic=0.25)
    hb = nb.math('ADD', nb.math('ADD', brush, nb.math('MULTIPLY', scr, -0.5)), nb.math('MULTIPLY', dent, 1.6))
    nb.set(bsdf, 'Normal', nb.bump(hb, 0.12, 0.0003))
    if snow_low is not None:
        sh, _ = snow_mix(nb, bsdf, low_z=snow_low, up_bias=0.5, scale=80.0)
    else:
        sh = bsdf.outputs[0]
    nb.output(sh)
    return m


def mat_webbing(name="gear_webbing", hex_="#364044"):
    """Dense woven nylon webbing; uses the sweep UVs (u along the strap, v around its section, metres)."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    uv = nb.tc().outputs['UV']
    u, v, _ = nb.sep(uv)
    tw = nb.wave(nb.comb(u, v, 0.0), 2 * math.pi / (10 * 0.0017), kind='BANDS', direction='DIAGONAL')
    rib = nb.wave(nb.comb(v, 0.0, 0.0), 2 * math.pi / (20 * 0.00055), kind='BANDS', direction='X')
    weave = nb.math('ADD', nb.math('MULTIPLY', tw, 0.6), nb.math('MULTIPLY', rib, 0.4))
    o = nb.obj()
    dirt = nb.noise(o, 22.0, detail=6.0)
    fuzz = nb.noise(o, 900.0, detail=2.0)
    col = nb.mixc(nb.maprange(weave, 0.0, 1.0, 0.0, 1.0), scale_col(hex_, 0.78), scale_col(hex_, 1.12))
    col = nb.mixc(nb.math('MULTIPLY', nb.maprange(dirt, 0.55, 0.72, 0.0, 1.0), 0.6), col, lin('#5C5A55'))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(fuzz, 0.3, 0.7, 0.66, 0.8), Sheen_Weight=0.35,
                         Sheen_Roughness=0.4, Sheen_Tint=(0.6, 0.65, 0.68))
    nb.set(bsdf, 'Normal', nb.bump(weave, 0.35, 0.0004))
    sh, _ = snow_mix(nb, bsdf, up_bias=0.55, scale=70.0)
    nb.output(sh)
    return m


def mat_lace():
    m = bpy.data.materials.new("gear_boot_lace")
    nb = NB(m)
    uv = nb.tc().outputs['UV']
    u, v, _ = nb.sep(uv)
    a = nb.wave(nb.comb(u, v, 0.0), 2 * math.pi / (10 * 0.0021), kind='BANDS', direction='DIAGONAL')
    b = nb.wave(nb.comb(u, nb.math('MULTIPLY', v, -1.0), 0.0), 2 * math.pi / (10 * 0.0021), kind='BANDS',
                direction='DIAGONAL')
    braid = nb.math('MULTIPLY', a, b)
    o = nb.obj()
    fl = nb.noise(o, 300.0, detail=2.0)
    col = nb.mixc(nb.maprange(braid, 0.0, 0.6, 0.0, 1.0), lin('#3A3936'), lin('#6E6C66'))
    col = nb.mixc(nb.maprange(fl, 0.62, 0.7, 0.0, 0.5), col, lin('#2E2D2A'))
    bsdf = nb.principled(Base_Color=col, Roughness=0.8, Sheen_Weight=0.5, Sheen_Roughness=0.45)
    nb.set(bsdf, 'Normal', nb.bump(braid, 0.5, 0.0004))
    sh, _ = snow_mix(nb, bsdf, up_bias=0.6, scale=90.0)
    nb.output(sh)
    return m


def mat_pack_nylon(name="gear_pack_nylon", hex_="#30464B"):
    """Matte coated nylon (pack petrol), fine plain weave, faded high points, grime low down."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    o = nb.obj()
    x, y, z = nb.sep(o)
    p = 0.0007
    wx = nb.math('SINE', nb.math('MULTIPLY', x, 2 * math.pi / p))
    wy = nb.math('SINE', nb.math('MULTIPLY', y, 2 * math.pi / p))
    wz = nb.math('SINE', nb.math('MULTIPLY', z, 2 * math.pi / p))
    weave = nb.math('ADD', nb.math('MULTIPLY', wx, wz), nb.math('MULTIPLY', wy, wz))
    weave = nb.math('ADD', nb.math('MULTIPLY', weave, 0.5), 0.5)
    geo = nb.node('ShaderNodeNewGeometry')
    convex = nb.maprange(geo.outputs['Pointiness'], 0.5, 0.56, 0.0, 1.0)
    mott = nb.noise(o, 18.0, detail=6.0, rough=0.6)
    dirt = nb.math('MULTIPLY', nb.noise(o, 9.0, detail=8.0), nb.maprange(z, -0.06, -0.13, 0.0, 1.0))
    col = nb.mixc(nb.maprange(mott, 0.3, 0.7, 0.0, 1.0), scale_col(hex_, 0.85), scale_col(hex_, 1.15))
    col = nb.mixc(nb.math('MULTIPLY', convex, 0.8), col, scale_col(hex_, 1.7))
    scuff = nb.maprange(nb.noise(o, 14.0, detail=8.0, rough=0.65), 0.55, 0.68, 0.0, 1.0)
    col = nb.mixc(nb.math('MULTIPLY', scuff, 0.45), col, lin('#5E6B6B'))
    col = nb.mixc(nb.maprange(dirt, 0.4, 0.7, 0.0, 0.7), col, lin('#3B3A35'))
    rough = nb.maprange(mott, 0.3, 0.7, 0.64, 0.76)
    bsdf = nb.principled(Base_Color=col, Roughness=rough, Sheen_Weight=0.25, Sheen_Roughness=0.5,
                         Specular_IOR_Level=0.45)
    hgt = nb.math('ADD', nb.math('MULTIPLY', weave, 0.4), nb.math('MULTIPLY', nb.noise(o, 300.0, detail=2.0), 0.3))
    nb.set(bsdf, 'Normal', nb.bump(hgt, 0.18, 0.0004))
    sh, _ = snow_mix(nb, bsdf, up_bias=0.55)
    nb.output(sh)
    return m


def mat_binding():
    m = bpy.data.materials.new("gear_pack_binding")
    nb = NB(m)
    uv = nb.tc().outputs['UV']
    u, v, _ = nb.sep(uv)
    rib = nb.wave(nb.comb(u, 0.0, 0.0), 2 * math.pi / (20 * 0.0012), kind='BANDS', direction='X')
    col = nb.mixc(nb.maprange(rib, 0, 1, 0, 1), scale_col('#26363A', 0.8), scale_col('#26363A', 1.15))
    bsdf = nb.principled(Base_Color=col, Roughness=0.7, Sheen_Weight=0.3)
    nb.set(bsdf, 'Normal', nb.bump(rib, 0.4, 0.0004))
    nb.output(bsdf)
    return m


def flag_print_image():
    """Off-white mountain-peak graphic (no lettering, no brand) in flag UV space, generated and packed."""
    im = bpy.data.images.get("gear_pennant_print")
    if im:
        return im
    W, H = 2048, 1024
    shape = [(0.00, 0.18), (0.42, 1.00), (0.60, 0.66), (0.74, 0.82), (1.00, 0.18), (0.88, 0.33), (0.78, 0.22),
             (0.67, 0.39), (0.56, 0.25), (0.45, 0.45), (0.34, 0.27), (0.23, 0.39), (0.12, 0.25)]
    # flag space (m): u in [0, 0.35], v in [0, 0.17]; graphic box centred near the hoist third
    poly = np.array([(0.058 + 0.150 * a, 0.040 + 0.088 * b) for a, b in shape])
    us = (np.arange(W) + 0.5) / W * FLAG_LEN
    vs = (np.arange(H) + 0.5) / H * FLAG_HOIST
    U, Vv = np.meshgrid(us, vs)
    P = np.stack([U.ravel(), Vv.ravel()], 1)
    inside = np.zeros(len(P), bool)
    dmin = np.full(len(P), 1e9)
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        cond = ((a[1] > P[:, 1]) != (b[1] > P[:, 1])) & \
            (P[:, 0] < (b[0] - a[0]) * (P[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
        inside ^= cond
        ab = b - a
        t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
        dmin = np.minimum(dmin, _len(P - (a + t[:, None] * ab)))
    px = FLAG_LEN / W
    sd = np.where(inside, dmin, -dmin)
    alpha = np.clip(0.5 + sd / (1.2 * px), 0, 1).reshape(H, W)
    rgba = np.zeros((H, W, 4), np.float32)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = alpha
    rgba[..., 3] = 1.0
    im = bpy.data.images.new("gear_pennant_print", W, H, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


def mat_ripstop(name="gear_ripstop", roll=False):
    """Rust ripstop (shell/flag colour #A75434) with a 5 mm ripstop grid and the pale peak print.
    Flag: UVs in [0,1] over (FLAG_LEN, FLAG_HOIST). Roll: cylindrical projection so a piece of the print shows."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    if roll:
        o = nb.obj()
        x, y, z = nb.sep(o)
        ang = nb.math('ARCTAN2', y, x)
        uu = nb.math('ADD', 0.30, nb.math('MULTIPLY', ang, 0.135 / (2 * math.pi) / FLAG_LEN))
        vv = nb.maprange(z, -0.105, 0.105, 0.0, 1.0, clamp=False)
        uv = nb.comb(uu, vv, 0.0)
        um, vm = nb.math('MULTIPLY', uu, FLAG_LEN), nb.math('MULTIPLY', vv, FLAG_HOIST)
        gx, gy = nb.math('MULTIPLY', ang, ROLL_R), z
    else:
        uvn = nb.tc().outputs['UV']
        uu, vv, _ = nb.sep(uvn)
        uv = uvn
        um, vm = nb.math('MULTIPLY', uu, FLAG_LEN), nb.math('MULTIPLY', vv, FLAG_HOIST)
        gx, gy = um, vm
    img = nb.node('ShaderNodeTexImage', interpolation='Cubic', extension='CLIP')
    img.image = flag_print_image()
    nb.set(img, 'Vector', uv)
    prn = img.outputs['Color']
    prn = nb.math('MULTIPLY', nb.math('MAXIMUM', prn, 0.0), 0.0 if roll else 1.0)
    gp = 0.005
    gl1 = nb.maprange(nb.math('ABSOLUTE', nb.math('SINE', nb.math('MULTIPLY', gx, math.pi / gp))), 0.96, 1.0)
    gl2 = nb.maprange(nb.math('ABSOLUTE', nb.math('SINE', nb.math('MULTIPLY', gy, math.pi / gp))), 0.96, 1.0)
    grid = nb.math('MAXIMUM', gl1, gl2)
    fine = nb.math('MULTIPLY', nb.math('SINE', nb.math('MULTIPLY', gx, 2 * math.pi / 0.0005)),
                   nb.math('SINE', nb.math('MULTIPLY', gy, 2 * math.pi / 0.0005)))
    pos = nb.comb(gx, gy, 0.0)
    mott = nb.noise(pos, 25.0, detail=5.0)
    crack = nb.maprange(nb.noise(pos, 900.0, detail=3.0), 0.62, 0.7, 0.0, 1.0)
    base = nb.mixc(nb.maprange(mott, 0.3, 0.7, 0.0, 1.0), scale_col('#A75434', 0.88), scale_col('#A75434', 1.1))
    base = nb.mixc(nb.math('MULTIPLY', grid, 0.35), base, scale_col('#A75434', 0.72))
    pr = nb.math('MULTIPLY', prn, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', crack, 0.5)))
    col = nb.mixc(pr, base, lin('#E8E0D0'))
    rough = nb.mixf(pr, nb.maprange(mott, 0.3, 0.7, 0.52, 0.62), 0.7)
    bsdf = nb.principled(Base_Color=col, Roughness=rough, Sheen_Weight=0.3, Sheen_Roughness=0.4,
                         Subsurface_Weight=0.0)
    hgt = nb.math('ADD', nb.math('MULTIPLY', grid, 0.6), nb.math('MULTIPLY', fine, 0.15))
    hgt = nb.math('ADD', hgt, nb.math('MULTIPLY', pr, 0.25))
    nb.set(bsdf, 'Normal', nb.bump(hgt, 0.25, 0.0003))
    if not roll:
        # thin fabric: let a little warm light through
        tr = nb.node('ShaderNodeBsdfTranslucent')
        nb.set(tr, 'Color', nb.mixc(pr, scale_col('#A75434', 0.9), (0.6, 0.55, 0.45)))
        sh = nb.mix_shader(0.22, bsdf, tr)
        sh, _ = snow_mix(nb, sh, up_bias=0.7) if False else (sh, None)
        nb.output(sh)
    else:
        sh, _ = snow_mix(nb, bsdf, up_bias=0.55)
        nb.output(sh)
    return m


def mat_wood(name="gear_pole_wood", hex_="#3A2A21", rough=0.38):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    o = nb.obj()
    st = nb.vmath('MULTIPLY', o, (60.0, 60.0, 1.2))
    grain = nb.noise(st, 6.0, detail=6.0, rough=0.6, dist=1.5)
    rings = nb.wave(nb.vmath('MULTIPLY', o, (1.0, 1.0, 0.05)), 40.0, kind='RINGS', dist=4.0, detail=3.0)
    col = nb.mixc(nb.maprange(grain, 0.3, 0.7, 0.0, 1.0), scale_col(hex_, 0.7), scale_col(hex_, 1.35))
    col = nb.mixc(nb.math('MULTIPLY', rings, 0.3), col, scale_col(hex_, 0.6))
    wear = nb.noise(o, 20.0, detail=5.0)
    r = nb.maprange(wear, 0.3, 0.7, rough - 0.06, rough + 0.12)
    bsdf = nb.principled(Base_Color=col, Roughness=r, Coat_Weight=0.25, Coat_Roughness=0.25)
    nb.set(bsdf, 'Normal', nb.bump(grain, 0.15, 0.0003))
    nb.output(bsdf)
    return m


def gear_materials():
    M = {}
    M['leather'] = mat_boot_upper()
    M['sole'] = mat_rubber_sole()
    M['steel'] = mat_steel()
    M['hardware'] = mat_steel("gear_hardware_metal", "#7E878B", rough=0.33, grime=0.7, snow_low=None)
    M['eyelet'] = mat_steel("gear_eyelet_metal", "#8A9296", rough=0.32, grime=0.6, snow_low=None)
    M['webbing'] = mat_webbing()
    M['lace'] = mat_lace()
    M['nylon'] = mat_pack_nylon()
    M['nylon_lid'] = mat_pack_nylon("gear_pack_nylon_lid", "#2F444A")
    M['binding'] = mat_binding()
    M['ripstop_roll'] = mat_ripstop("gear_ripstop_roll", roll=True)
    M['ripstop'] = mat_ripstop("gear_ripstop_flag")
    M['wood'] = mat_wood()
    M['wood_dark'] = mat_wood("gear_pole_finial", "#262019", rough=0.32)
    return M


# ----------------------------------------------------------------------------------------------------------
# BOOTS (Boot.L is modelled; Boot.R is its mirror). Local frame: origin on the crampon contact plane (tooth
# tips) under the ankle, toe toward -Y, Boot.L lateral side +X (Rust's left), medial -X.
# ----------------------------------------------------------------------------------------------------------

HEEL_C, HEEL_R = (0.0, 0.031), 0.036
FORE_C, FORE_R = (-0.003, -0.095), 0.047
Z_SOLE_BOT, Z_SOLE_TOP = 0.0315, 0.0545
Z_UP_BOT = 0.048
Z_RAIL0, Z_RAIL1 = 0.0280, 0.0470
DZ = Z_SOLE_TOP - 0.0465        # heights of the upper were designed for a 46.5 mm sole top
COLLAR_TOP = 0.160              # collar height (design units, tilted: z ~0.16 front / 0.175 back); the suit cuff
                                # (rust.blend, bottom at z 0.143) covers the top 2-3 cm as on the turnaround
RAND_KNOTS = ([-0.17, -0.145, -0.125, -0.10, -0.072, -0.01, 0.038, 0.0692, 0.09],
              [0.0790, 0.0770, 0.0705, 0.0620, 0.0560, 0.0540, 0.0560, 0.0600, 0.0605])


def shaft_cy(z):
    return 0.024 - 0.17 * z


def collar_z(y, z):
    """Height measured against the tilted collar (the collar top is higher at the back)."""
    return z - 0.16 * (y - shaft_cy(z))


def boot_plan(x, y):
    d = sd_uneven_capsule2(x, y, HEEL_C, HEEL_R, FORE_C, FORE_R)
    # a touch of medial arch waist
    d = d + 0.0028 * np.exp(-((y + 0.012) / 0.03) ** 2) * sstep(0.0, -0.03, x)
    return d


def boot_base(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    dp = boot_plan(x, y)
    zt = cr_interp(y, [-0.17, -0.145, -0.125, -0.10, -0.075, -0.05, -0.03, -0.005, 0.02, 0.05, 0.09],
                   [0.093, 0.099, 0.104, 0.1085, 0.1155, 0.127, 0.138, 0.143, 0.12, 0.10, 0.095]) + DZ \
        - 6.5 * x * x
    foot = smax(dp, (z - zt) * 0.88, 0.036)
    foot = smax(foot, Z_UP_BOT - z, 0.004)
    zs = z - DZ
    cy = shaft_cy(zs)
    rx = cr_interp(zs, [0.05, 0.10, 0.13, 0.16, 0.19, 0.21], [0.041, 0.0385, 0.0366, 0.0368, 0.0384, 0.0398])
    ryf = cr_interp(zs, [0.05, 0.10, 0.13, 0.16, 0.19, 0.21], [0.045, 0.0425, 0.0408, 0.0412, 0.0428, 0.0440])
    ryb = cr_interp(zs, [0.05, 0.10, 0.125, 0.145, 0.165, 0.19, 0.21],
                    [0.048, 0.045, 0.0392, 0.0380, 0.0398, 0.0428, 0.0448])
    ry = np.where(y > cy, ryb, ryf)
    q = np.sqrt((x / rx) ** 2 + ((y - cy) / ry) ** 2)
    sh = (q - 1.0) * rx
    zr = zs - 0.16 * (y - cy)
    sh = smax(sh, zr - COLLAR_TOP, 0.008)
    sh = smax(sh, 0.05 - zs, 0.01)
    d = smin(foot, sh, 0.036)
    # padded collar roll with a crease under it
    c0 = COLLAR_TOP - 0.0165
    d = d - 0.0032 * sstep(c0, c0 + 0.009, zr) + 0.0011 * np.exp(-((zr - (c0 + 0.0001)) / 0.0014) ** 2)
    # leg opening
    qh = np.sqrt((x / 0.027) ** 2 + ((y - cy) / 0.031) ** 2)
    hole = smax((qh - 1.0) * 0.027, (COLLAR_TOP - 0.031) - zr, 0.008)
    d = smax(d, -hole, 0.004)
    return d


def boot_detail(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    zs = z - DZ
    cy = shaft_cy(zs)
    front = sstep(-0.004, -0.014, y - cy)
    zm = sstep(0.093, 0.101, zs)
    chan = (1.0 - sstep(0.0115, 0.0135, ax))
    flap = sstep(0.0115, 0.0135, ax) * (1.0 - sstep(0.027, 0.032, ax))
    dd = 0.0022 * chan * front * zm - 0.0005 * flap * front * zm
    rt = cr_interp(y, *RAND_KNOTS)
    rand = 1.0 - sstep(rt - 0.001, rt + 0.001, z)
    dd -= 0.0008 * rand
    tcr = (x / 0.056) ** 2 + ((y + 0.152) / 0.074) ** 2
    hcr = (x / 0.054) ** 2 + ((y - 0.080) / 0.060) ** 2 + np.maximum(zs - 0.07, 0) * 40.0
    dd -= 0.00045 * (1.0 - sstep(0.96, 1.04, tcr)) * (1 - rand)
    dd -= 0.00045 * (1.0 - sstep(0.96, 1.04, hcr)) * (1 - rand)
    # flex creases across the vamp and the ankle front, a little irregular
    n1 = fbm(P, 90.0, 2, seed=3)
    vamp = np.exp(-((y + 0.074 + 0.006 * n1) / 0.0022) ** 2) * sstep(0.084, 0.092, zs) * (1 - rand) * (1 - chan)
    vamp += 0.6 * np.exp(-((y + 0.083 + 0.006 * n1) / 0.0016) ** 2) * sstep(0.084, 0.092, zs) * (1 - rand) * (1 - chan)
    ank = np.maximum(np.sin(2 * np.pi * zs / 0.0085 + 2.5 * n1), 0) ** 3
    ank *= sstep(0.100, 0.108, zs) * (1 - sstep(0.136, 0.146, zs)) * front * sstep(0.015, 0.022, ax)
    vamp += 0.7 * np.exp(-((y + 0.064 + 0.005 * n1) / 0.0018) ** 2) * sstep(0.088, 0.096, zs) * (1 - rand) * (1 - chan)
    dd += 0.0012 * vamp + 0.00055 * ank
    # gentle leather unevenness
    dd += 0.00035 * fbm(P, 45.0, 3, seed=11)
    return dd


def boot_sdf(P):
    d = boot_base(P)
    near = np.abs(d) < 0.006
    if near.any():
        d[near] = d[near] + boot_detail(P[near])
    return d


def sole_sdf(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    dp = boot_plan(x, y) - 0.0025
    d = smax(dp, z - Z_SOLE_TOP, 0.0015)
    d = smax(d, Z_SOLE_BOT - z, 0.0025)
    # lug grooves (chevrons) on the bottom 3.5 mm, plus a waist recess
    per = 0.0095
    s = np.mod(y + 0.35 * np.abs(x) + 0.2, per) - per / 2
    g = np.abs(s) - 0.0016
    g = np.minimum(g, np.abs(x) - 0.0018)
    grooves = smax(g, z - (Z_SOLE_BOT + 0.0035), 0.0005)
    d = smax(d, -grooves, 0.0006)
    return d


def ray_hit(f, O, D, tmax=0.2, step=0.0005):
    """First outside->inside crossing of f along O + t D (vectorised); returns the points (nan if none)."""
    O = np.atleast_2d(np.asarray(O, float))
    D = np.atleast_2d(np.asarray(D, float))
    D = D / _len(D)[:, None]
    hit = np.full(len(O), np.nan)
    prev = f(O)
    t = step
    while t <= tmax and np.isnan(hit).any():
        cur = f(O + t * D)
        cr = (prev > 0) & (cur <= 0) & np.isnan(hit)
        hit[cr] = t
        prev = cur
        t += step
    lo_t, hi_t = hit - step, hit.copy()
    ok = ~np.isnan(hit)
    for _ in range(25):
        mid = (lo_t + hi_t) / 2
        fm = np.full(len(O), 1.0)
        fm[ok] = f(O[ok] + mid[ok, None] * D[ok])
        inside = fm <= 0
        hi_t = np.where(inside, mid, hi_t)
        lo_t = np.where(inside, lo_t, mid)
    return O + hi_t[:, None] * D


def outline_loop(offset, n=240, center=(0.0, -0.035)):
    """Closed loop on the plan outline offset outward by 'offset' (2D), arc-length resampled, CCW from +Z.
    Starts at the toe front (-Y) and goes toward +X first."""
    ang = np.linspace(0, 2 * np.pi, 1440, endpoint=False)
    dirs = np.stack([np.sin(ang), -np.cos(ang)], 1)
    lo = np.zeros(len(ang))
    hi = np.full(len(ang), 0.2)
    cx, cy = center
    for _ in range(40):
        mid = (lo + hi) / 2
        px, py = cx + dirs[:, 0] * mid, cy + dirs[:, 1] * mid
        inside = boot_plan(px, py) - offset < 0
        lo = np.where(inside, mid, lo)
        hi = np.where(inside, hi, mid)
    pts = np.stack([cx + dirs[:, 0] * lo, cy + dirs[:, 1] * lo], 1)
    seg = _len(np.diff(np.vstack([pts, pts[:1]]), axis=0))
    s = np.r_[0, np.cumsum(seg)]
    L = s[-1]
    st = np.linspace(0, L, n, endpoint=False)
    xs = np.interp(st, s, np.r_[pts[:, 0], pts[0, 0]])
    ys = np.interp(st, s, np.r_[pts[:, 1], pts[0, 1]])
    P = np.stack([xs, ys], 1)
    # make it CCW seen from +Z
    area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    if area < 0:
        P = P[::-1]
        P = np.roll(P, 1, 0)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= _len(T)[:, None]
    Nout = np.stack([T[:, 1], -T[:, 0]], 1)  # right of the tangent = outward for CCW
    return P, T, Nout


def loop_at(P2, y_target, side):
    """Index on the loop nearest to y_target on the side (+1 lateral/+X, -1 medial/-X)."""
    cand = np.where(np.sign(P2[:, 0]) == side)[0]
    return cand[np.argmin(np.abs(P2[cand, 1] - y_target))]


def build_crampon(acc, mat='steel'):
    rail_mid = 0.0030 + 0.0020
    P2, T2, N2 = outline_loop(rail_mid, n=260)
    zc = (Z_RAIL0 + Z_RAIL1) / 2
    P = np.c_[P2, np.full(len(P2), zc)]
    Nh = np.c_[N2, np.zeros(len(N2))]
    # rail band: section width along B (vertical), thickness along N (outward)
    T3 = np.c_[T2, np.zeros(len(T2))]
    B = np.cross(T3, Nh)
    hb = Z_RAIL1 - Z_RAIL0
    prof = rrect(hb, 0.0040, 0.0013, seg=3)
    if B[0, 2] < 0:
        prof = prof.copy()
        prof[:, 0] *= -1
        prof = prof[::-1]
    sweep(acc, P, Nh, prof, mat, closed=True)
    ez = np.array([0, 0, 1.0])

    def tooth(i, lean=0.0, h0=Z_RAIL0 + 0.005, width=0.025, tip_z=0.0, thick=0.0045, splay=0.12):
        t = np.r_[T2[i], 0.0]
        n = np.r_[N2[i], 0.0]
        o = np.r_[P2[i], 0.0]
        # tooth lies in the rail plane (ex = tangent, ey = up), leaning by 'lean' along t, splayed out a bit
        up = ez * math.cos(splay) - n * math.sin(splay)
        ey = up * math.cos(lean) - t * math.sin(lean)
        ex = t
        ezz = np.cross(ex, ey)
        hw = width / 2
        H = h0 - tip_z
        poly = [(-hw, H), (hw, H), (0.0017, 0.0013), (0.0, 0.0), (-0.0017, 0.0013)]
        rounded_slab(acc, poly, o + ez * tip_z + n * (H * math.sin(splay)), ex, ey, ezz, thick, 0.0013, mat,
                     seg=1)

    # side and heel points: 2 per side at the forefoot, 2 per side at the heel
    for side in (1, -1):
        for yt in (-0.090, -0.050, 0.016, 0.050):
            tooth(loop_at(P2, yt, side))
        # secondary front points at the toe corners, leaning forward
        i = loop_at(P2, -0.126, side)
        lean = math.radians(30) * (1 if T2[i][1] > 0 else -1)
        tooth(i, lean=-lean, width=0.022)
    # two horizontal-ish front points projecting ~19 mm past the sole
    for xs in (0.0185, -0.0215):
        cand = np.where(P2[:, 1] < -0.10)[0]
        i = cand[np.argmin(np.abs(P2[cand, 0] - xs))]
        o = np.array([P2[i, 0], P2[i, 1], 0.0])
        ex = np.array([0, -1.0, 0])
        ey = ez
        ezz = np.cross(ex, ey)
        poly = [(-0.005, Z_RAIL1 - 0.002), (-0.005, Z_RAIL0 - 0.003), (0.008, 0.0125), (0.0176, 0.0068),
                (0.0196, 0.0084), (0.0187, 0.0120), (0.011, 0.0245), (0.003, 0.0375)]
        rounded_slab(acc, poly, o, ex, ey, ezz, 0.0056, 0.0013, mat, seg=1)
    # cross bars under the sole and the linking bar
    zb = Z_SOLE_BOT - 0.0016
    for yb, w in ((-0.086, 0.013), (0.034, 0.012)):
        il, im = loop_at(P2, yb, 1), loop_at(P2, yb, -1)
        x0, x1 = P2[im, 0], P2[il, 0]
        poly = [(x0, yb - w / 2), (x1, yb - w / 2), (x1, yb + w / 2), (x0, yb + w / 2)]
        rounded_slab(acc, poly, (0, 0, zb), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.003, 0.0007, mat, seg=1)
    poly = [(-0.0062, -0.088), (0.0062, -0.088), (0.0062, 0.036), (-0.0062, 0.036)]
    rounded_slab(acc, poly, (0, 0, zb - 0.0012), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.0026, 0.0007, mat, seg=1)
    # binding posts: front ring tabs and taller heel posts
    posts = {}
    for side in (1, -1):
        for key, yt, top in (('front', -0.068, Z_RAIL1 + 0.011), ('heel', 0.034, Z_RAIL1 + 0.020)):
            i = loop_at(P2, yt, side)
            t = np.r_[T2[i], 0.0]
            n = np.r_[N2[i], 0.0]
            o = np.r_[P2[i], 0.0]
            ezz = np.cross(t, ez)
            poly = [(-0.006, Z_RAIL1 - 0.004), (0.006, Z_RAIL1 - 0.004), (0.0048, top), (-0.0048, top)]
            rounded_slab(acc, poly, o, t, ez, ezz, 0.0026, 0.0008, mat, seg=1)
            posts[(key, side)] = (o + ez * top, t, n)
    # front bail: a steel rod arching over the toe welt from the rail sides
    Pb, Tb, Nb = outline_loop(0.0062, n=200)
    fr = np.where(Pb[:, 1] < -0.112)[0]
    fr = fr[np.argsort(np.arctan2(Pb[fr, 0], -(Pb[fr, 1] + 0.10)))]
    bp = np.c_[Pb[fr], np.zeros(len(fr))]
    u = np.linspace(-1, 1, len(fr))
    bp[:, 2] = Z_RAIL1 + 0.002 + (Z_SOLE_TOP + 0.007 - Z_RAIL1) * (1 - u ** 2) ** 0.35
    bp = np.vstack([bp[0] - np.array([0, 0, 0.007]), bp, bp[-1] - np.array([0, 0, 0.007])])
    sweep(acc, bp, np.tile(ez, (len(bp), 1)), circle(0.0017, 10), mat, closed=False)
    for e in (bp[0], bp[-1]):
        rounded_slab(acc, circle(0.0035, 10), e + np.array([0, 0, 0.002]), np.array([1.0, 0, 0]),
                     np.array([0, 1.0, 0]), ez, 0.006, 0.001, mat, seg=1)
    # heel lever: a strap of steel around the heel welt with a tab at the back
    hb_ = np.where(Pb[:, 1] > 0.028)[0]
    hb_ = hb_[np.argsort(np.arctan2(Pb[hb_, 0], (Pb[hb_, 1] - 0.02)))]
    hp = np.c_[Pb[hb_], np.full(len(hb_), Z_SOLE_TOP + 0.006)]
    hn = np.c_[Nb[hb_], np.zeros(len(hb_))]
    sweep(acc, hp, hn, rrect(0.0035, 0.009, 0.0012, seg=2)[:, ::-1], mat, closed=False)
    ib = hb_[np.argmin(np.abs(Pb[hb_, 0]))]
    back = np.r_[Pb[ib], 0.0]
    nbk = np.r_[Nb[ib], 0.0]
    tab_up = (ez * 0.94 + nbk * 0.34)
    tab_up /= np.linalg.norm(tab_up)
    rounded_slab(acc, [(-0.008, 0.0), (0.008, 0.0), (0.0065, 0.026), (-0.0065, 0.026)],
                 back + ez * (Z_SOLE_TOP + 0.002) + nbk * 0.0025, np.cross(tab_up, nbk), tab_up,
                 np.cross(np.cross(tab_up, nbk), tab_up), 0.0035, 0.001, mat, seg=1)
    # rivets on the rail
    for side in (1, -1):
        for yt in (-0.090, -0.050, 0.016, 0.050, -0.070, 0.033):
            i = loop_at(P2, yt, side)
            t = np.r_[T2[i], 0.0]
            n = np.r_[N2[i], 0.0]
            o = np.r_[P2[i], 0.0] + n * 0.0013 + ez * (zc + 0.003)
            rounded_slab(acc, circle(0.0016, 10), o, t, ez, n, 0.0012, 0.0005, mat, seg=1)
    return posts


def build_straps_and_laces(acc, posts):
    f = boot_sdf
    ez = np.array([0, 0, 1.0])
    W, TH = 0.016, 0.0018
    strap_prof = rrect(W, TH, 0.0007, seg=2)
    # --- ankle strap loop (closed), a tilted ellipse around the shaft, laid on the surface by rays -----
    th = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    zz = 0.090 + 0.022 * np.cos(th) + DZ
    cyz = shaft_cy(zz - DZ)
    O = np.stack([0.12 * np.sin(th), cyz - 0.12 * np.cos(th), zz], 1)
    Dd = np.stack([-np.sin(th), np.cos(th), np.zeros_like(th)], 1)
    S = ray_hit(f, O, Dd, tmax=0.12)
    S, Nn = onto_surface(f, S, lift=TH / 2 + 0.0007)
    # smooth the path a little (keeps the strap from following every leather crease)
    for _ in range(3):
        S = (np.roll(S, 1, 0) + 2 * S + np.roll(S, -1, 0)) / 4
    S, Nn = onto_surface(f, S, lift=TH / 2 + 0.0007)
    sweep(acc, S, Nn, strap_prof, 'webbing', closed=True)
    # buckle on the lateral side + free tail
    ib = int(np.argmin(np.abs(th - 1.05)))
    buckle_at(acc, S[ib], Nn[ib], S[(ib + 1) % len(S)] - S[ib - 1])
    tail = S[ib:ib + 22] + Nn[ib:ib + 22] * (TH + 0.0006)
    tn = Nn[ib:ib + 22]
    sweep(acc, tail, tn, strap_prof, 'webbing', closed=False)
    # --- instep strap: from the lateral front post over the instep to the medial front post ----------
    pa, ta, na = posts[('front', 1)]
    pb, tb, nb_ = posts[('front', -1)]
    s = np.linspace(0, 1, 70)
    G = np.stack([0.075 * np.cos(np.pi * s), -0.070 - 0.014 * np.sin(np.pi * s),
                  0.052 + DZ + 0.072 * np.sin(np.pi * s)], 1)
    cen = np.array([0.0, -0.07, 0.06])
    Dd = cen - G
    S2 = ray_hit(f, G, Dd, tmax=0.12)
    S2, N2 = onto_surface(f, S2, lift=TH / 2 + 0.0007)
    for _ in range(2):
        S2[1:-1] = (S2[:-2] + 2 * S2[1:-1] + S2[2:]) / 4
    S2, N2 = onto_surface(f, S2, lift=TH / 2 + 0.0007)
    # end loops down to the rings
    S2 = np.vstack([pa + ez * 0.004, S2[3:-3], pb + ez * 0.004])
    N2 = np.vstack([na, N2[3:-3], nb_])
    sweep(acc, S2, N2, strap_prof, 'webbing', closed=False)
    for (pp, tt, nn), S_end in ((posts[('front', 1)], S2[1]), (posts[('front', -1)], S2[-2])):
        axis = S_end - pp
        torus(acc, pp + ez * 0.004, axis, 0.0062, 0.0013, 'hardware', k1=24, k2=8)
    # --- lacing: 3 eyelets + 2 hooks per side -----------------------------------------------------------
    zs = np.array([0.1035, 0.1145, 0.1255, 0.1365, 0.1480]) + DZ
    pts = {}
    for side in (1, -1):
        O = np.stack([np.full(len(zs), side * 0.0195), np.full(len(zs), -0.2), zs], 1)
        Hh = ray_hit(f, O, np.tile([0, 1.0, 0], (len(zs), 1)), tmax=0.25)
        Hh, Nh = onto_surface(f, Hh, lift=0.0)
        pts[side] = (Hh, Nh)
    for side in (1, -1):
        Hh, Nh = pts[side]
        for k in range(len(zs)):
            p, n = Hh[k], Nh[k]
            if k < 4:
                torus(acc, p + n * 0.0007, n, 0.0042, 0.00125, 'eyelet', k1=24, k2=8)
            else:
                # speed hook: rivet + a curved hook opening toward the throat centre
                torus(acc, p + n * 0.0004, n, 0.0019, 0.0010, 'eyelet', k1=16, k2=8)
                d_in = np.array([-side, 0, 0.0])
                d_in -= n * np.dot(d_in, n)
                d_in /= np.linalg.norm(d_in)
                c = p + n * 0.0033
                axis = np.cross(n, d_in)
                e1, e2 = -n, -d_in
                ang = np.radians(np.linspace(0, 215, 14))
                Pk = c + 0.0031 * (np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2)
                sweep(acc, Pk, Pk - c, circle(0.00095, 8), 'eyelet', closed=False)
    # laces: criss-cross over the tongue; LR = lace radius
    LR = 0.0016
    L, R = pts[1], pts[-1]

    def lace_seg(a, na, b, nb2, lift_mid=0.0, dip_a=-0.0006, dip_b=-0.0006, k=26):
        s = np.linspace(0, 1, k)
        A = a + na * (LR + dip_a)
        Bp = b + nb2 * (LR + dip_b)
        P = A[None] * (1 - s)[:, None] + Bp[None] * s[:, None]
        Nl = na[None] * (1 - s)[:, None] + nb2[None] * s[:, None]
        Nl /= _len(Nl)[:, None]
        # keep it above the leather, plus a crossing lift
        Q, Nq = onto_surface(f, P, lift=LR + 0.0004)
        d = f(P)
        lift = np.where((d < LR + 0.0004)[:, None], (Q - P), 0.0)
        P = P + lift
        P = P + Nl * (lift_mid * np.sin(np.pi * s))[:, None]
        sweep(acc, P, Nl, circle(LR, 10), 'lace', closed=False)

    lace_seg(L[0][0], L[1][0], R[0][0], R[1][0], lift_mid=0.0004)
    for k in range(len(zs) - 1):
        hook_k1 = (k + 1) >= 4
        db = 0.0028 if hook_k1 else -0.0006
        lace_seg(L[0][k], L[1][k], R[0][k + 1], R[1][k + 1], lift_mid=0.0014, dip_b=db)
        lace_seg(R[0][k], R[1][k], L[0][k + 1], L[1][k + 1], lift_mid=0.0001, dip_b=db)
    # knot + bow at the top front, tucked under the suit cuff in the film
    top = 0.5 * (L[0][-1] + R[0][-1])
    Nk = normals_of(f, top[None])[0]
    knot_c = onto_surface(f, (top + np.array([0, 0, 0.007]))[None], lift=0.0035)[0][0]
    rounded_slab(acc, circle(0.0035, 12), knot_c, np.array([1.0, 0, 0]), np.cross(Nk, [1.0, 0, 0]), Nk,
                 0.0035, 0.0012, 'lace', seg=1)
    for side in (1, -1):
        hk = L if side == 1 else R
        lace_seg(hk[0][-1], hk[1][-1], knot_c - Nk * 0.0025, Nk, lift_mid=0.001, dip_a=0.0028, dip_b=0.0)
        # bow loop
        ang = np.linspace(0, 2 * np.pi, 30)
        side_v = np.array([side * 1.0, 0, 0])
        down = np.array([0, -0.35, -1.0])
        down /= np.linalg.norm(down)
        loop = knot_c[None] + (0.009 * (1 - np.cos(ang)))[:, None] * (side_v * 0.85 + down * 0.5)[None] + \
            (0.0045 * np.sin(ang))[:, None] * np.cross(side_v, Nk)[None] + Nk[None] * 0.0015
        sweep(acc, loop, np.tile(Nk, (len(loop), 1)), circle(LR, 10), 'lace', closed=False)
        # tail with an aglet
        tl = np.linspace(0, 1, 16)
        tail = knot_c[None] + (0.026 * tl)[:, None] * (down * 0.9 + side_v * 0.25)[None] + \
            Nk[None] * (0.002 + 0.004 * tl)[:, None]
        sweep(acc, tail, np.tile(Nk, (len(tail), 1)), circle(LR, 10), 'lace', closed=False)
        sweep(acc, tail[-3:] + (tail[-1] - tail[-3]) * 0.6, np.tile(Nk, (3, 1)), circle(LR * 1.12, 10),
              'eyelet', closed=False)


BUCKLE = {}


def buckle_profile_loop(w=0.021, h=0.019, r=0.003, k=40):
    """Rounded-rectangle centre line of a buckle frame (2D)."""
    pts = rrect(w, h, r, seg=6)
    return pts


def buckle_at(acc, p, n, tdir, scale=1.0, mat='hardware'):
    """Flat steel frame buckle with a centre bar, lying on the surface (normal n), long side across tdir."""
    n = n / np.linalg.norm(n)
    t = tdir - n * np.dot(tdir, n)
    t /= np.linalg.norm(t)
    b = np.cross(n, t)
    loop = buckle_profile_loop(0.0205 * scale, 0.0175 * scale, 0.003 * scale)
    P = p[None] + n[None] * 0.0021 + loop[:, 0:1] * b[None] + loop[:, 1:2] * t[None]
    sweep(acc, P, np.tile(n, (len(P), 1)), rrect(0.0026 * scale, 0.0018 * scale, 0.0008, seg=2), mat,
          closed=True)
    bar = p[None] + n[None] * 0.0023 + np.linspace(-0.0098, 0.0098, 6)[:, None] * scale * b[None]
    sweep(acc, bar, np.tile(n, (6, 1)), circle(0.0011 * scale, 8), mat, closed=False)
    # prong
    pr = p[None] + n[None] * (0.0028 + np.linspace(0, 0.0004, 5)[:, None]) + \
        np.linspace(0.0, 0.0085, 5)[:, None] * scale * t[None]
    sweep(acc, pr, np.tile(n, (5, 1)), circle(0.0007 * scale, 6), mat, closed=False)


def build_boot_parts(M, h=0.0011):
    t0 = time.time()
    up = MeshAcc()
    V, Q = sdf_mesh(boot_sdf, (-0.064, -0.152, Z_UP_BOT - 0.004), (0.064, 0.076, COLLAR_TOP + 0.04), h)
    up.add(V, Q[:, ::-1] if False else Q, 'leather', smooth=True)
    print(f"[gear] upper: {len(V)} verts {len(Q)} quads  {time.time() - t0:.1f}s", flush=True)
    V, Q = sdf_mesh(sole_sdf, (-0.062, -0.152, Z_SOLE_BOT - 0.003), (0.062, 0.076, Z_SOLE_TOP + 0.003), h * 0.9)
    up.add(V, Q, 'sole', smooth=True)
    print(f"[gear] sole: {len(V)} verts  {time.time() - t0:.1f}s", flush=True)
    cr = MeshAcc()
    posts = build_crampon(cr)
    print(f"[gear] crampon built {time.time() - t0:.1f}s", flush=True)
    build_straps_and_laces(up, posts)
    print(f"[gear] straps + laces built {time.time() - t0:.1f}s", flush=True)
    return up, cr


def acc_to_object(acc, name, M, mirror=False, coll=None):
    if mirror:
        m2 = MeshAcc()
        m2.mats = acc.mats
        V = np.concatenate(acc.V, 0).copy()
        V[:, 0] *= -1
        m2.V = [V]
        m2.nv = len(V)
        m2.F = [list(reversed(fc)) for fc in acc.F]
        m2.UV = [None if u is None else list(reversed(u)) for u in acc.UV]
        m2.M, m2.S = acc.M, acc.S
        acc = m2
    me = acc.build(name, M_slots(acc, M))
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def M_slots(acc, M):
    return {k: M[k] for k in acc.mats}


def build_boots(M, coll):
    up, cr = build_boot_parts(M)
    allv = np.concatenate(up.V + cr.V, 0)
    print("[gear] Boot.L bounds min", allv.min(0).round(4), "max", allv.max(0).round(4), flush=True)
    boots = {}
    for side, mirror in (('L', False), ('R', True)):
        ob = acc_to_object(up, f"Boot.{side}", M, mirror=mirror, coll=coll)
        oc = acc_to_object(cr, f"Boot.{side}.crampon", M, mirror=mirror, coll=coll)
        oc.parent = ob
        for o in (ob, oc):
            o["snow"] = 0.15
        boots[side] = ob
    boots['L'].location = (0.075, 0.0, 0.0)
    boots['R'].location = (-0.075, 0.0, 0.0)
    return boots


# ----------------------------------------------------------------------------------------------------------
# PACK (origin at the centre of the back panel, the face that touches Rust's back; the body extends toward +Y,
# so with Rust in rest pose facing -Y the pack needs no rotation). Rust's right = -X: the pennant roll is there.
# ----------------------------------------------------------------------------------------------------------

PACK_HALF = (0.104, 0.049, 0.129)
PACK_C = (0.0, 0.050, 0.0)
ROLL_X, ROLL_Y, ROLL_R = -0.129, 0.052, 0.0215


def pack_base(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    # a little narrower at the top, fuller at the bottom
    taper = 1.0 - 0.06 * sstep(-0.12, 0.13, z)
    q = P.copy()
    q[:, 0] = x / taper
    d = sd_round_box(q, PACK_C, (0.098, 0.044, 0.122), 0.040) * taper
    fx = np.clip(1 - (x / 0.105) ** 2, 0, 1)
    fz = np.clip(1 - (z / 0.13) ** 2, 0, 1)
    d -= 0.016 * fx ** 0.8 * fz ** 0.8 * sstep(0.02, 0.09, y)        # pillowed front panel
    d -= 0.006 * np.clip(1 - ((y - 0.05) / 0.05) ** 2, 0, 1) * fz * sstep(0.05, 0.1, np.abs(x))  # sides
    d -= 0.005 * sstep(-0.06, -0.12, z) * fx                         # sagging bottom
    d -= 0.006 * sstep(0.06, 0.12, z) * fx * sstep(0.0, 0.06, y)     # rounded, stuffed top
    return d


def pack_body_sdf(P):
    d = pack_base(P)
    near = np.abs(d) < 0.006
    if near.any():
        Q = P[near]
        d[near] += 0.0011 * fbm(Q, 28.0, 3, seed=21) + 0.0005 * fbm(Q, 90.0, 2, seed=5)
    return d


def lid_z(y):
    return 0.028 + (0.112 - 0.028) * sstep(0.075, 0.012, y)


def pack_lid_sdf(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    b = pack_base(P)
    shell = np.abs(b - 0.0055) - 0.0055
    lid = smax(shell, lid_z(y) - z, 0.0025)
    lid = smax(lid, 0.006 - y, 0.002)
    # padded, slightly domed lid top
    lid -= 0.004 * np.clip(1 - (x / 0.1) ** 2, 0, 1) * sstep(0.08, 0.125, z) * sstep(0.01, 0.05, y)
    near = np.abs(lid) < 0.006
    if near.any():
        lid[near] += 0.0009 * fbm(P[near], 32.0, 3, seed=8)
    return lid


def roll_sdf(P):
    """Rolled pennant around its pole, local frame: axis Z, centre of the cloth roll at the origin."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    r = np.sqrt(x * x + y * y)
    th = np.arctan2(y, x)
    # spiral: the outer layer's free edge runs as a gentle helix; radius steps up by one cloth layer across it
    ph = np.mod(th - 1.2 - 9.0 * z, 2 * np.pi) / (2 * np.pi)
    rr = ROLL_R - 0.0012 * ph + 0.0012 * np.sin(np.pi * np.clip((z + 0.105) / 0.21, 0, 1)) \
        + 0.0012 * np.exp(-((z - 0.07) / 0.012) ** 2) - 0.0018 * np.exp(-((z + 0.035) / 0.008) ** 2)
    d = r - rr
    d = smax(d, np.abs(z) - 0.105, 0.006)
    near = np.abs(d) < 0.005
    if near.any():
        d[near] += 0.0006 * fbm(P[near], 70.0, 2, seed=13)
    return d


def surface_point(f, O, D):
    H = ray_hit(f, O, D, tmax=0.4)
    return onto_surface(f, H, lift=0.0)


def build_pack(M, coll):
    t0 = time.time()
    acc = MeshAcc()
    V, Q = sdf_mesh(pack_body_sdf, (-0.125, -0.012, -0.15), (0.125, 0.118, 0.15), 0.0016)
    acc.add(V, Q, 'nylon', smooth=True)
    V, Q = sdf_mesh(pack_lid_sdf, (-0.125, -0.006, -0.0), (0.125, 0.125, 0.155), 0.0014)
    acc.add(V, Q, 'nylon_lid', smooth=True)
    print(f"[gear] pack shells {time.time() - t0:.1f}s", flush=True)
    both = lambda P: np.minimum(pack_body_sdf(P), pack_lid_sdf(P))
    # woven binding: lid edge, front-panel seam, back-panel seam
    xs = np.linspace(-0.088, 0.088, 50)
    Ff, _ = surface_point(pack_base, np.c_[xs, np.full(50, 0.3), np.full(50, lid_z(0.1))],
                          np.tile([0, -1.0, 0], (50, 1)))
    side = []
    for sgn in (1, -1):
        ys = np.linspace(0.008, 0.082, 26)
        Fs, _ = surface_point(pack_base, np.c_[np.full(26, sgn * 0.3), ys, lid_z(ys)],
                              np.tile([-sgn, 0, 0.0], (26, 1)))
        side.append(Fs)
    edge = np.vstack([side[1], Ff, side[0][::-1]])
    for _ in range(6):
        edge[1:-1] = (edge[:-2] + 2 * edge[1:-1] + edge[2:]) / 4
    edge, en = onto_surface(pack_base, edge, lift=0.0045)
    sweep(acc, edge, en, circle(0.0036, 10), 'binding', closed=False)

    def panel_loop(yc, ny):
        hx, hz, r = PACK_HALF[0] - 0.034, PACK_HALF[2] - 0.034, 0.034
        pts = rrect(2 * hx + 1e-4, 2 * hz + 1e-4, 1e-4, seg=1)
        a = np.linspace(0, 2 * np.pi, 160, endpoint=False)
        ring = np.stack([np.clip(np.cos(a) * 10, -1, 1) * hx, np.clip(np.sin(a) * 10, -1, 1) * hz], 1)
        nrm = np.stack([np.cos(a), np.sin(a)], 1)
        G = np.c_[ring[:, 0] + nrm[:, 0] * r * 0.72, np.full(len(a), yc + ny * r * 0.7),
                  ring[:, 1] + nrm[:, 1] * r * 0.72]
        G = onto_surface(pack_body_sdf, G, lift=0.0)[0]
        for _ in range(4):
            G = (np.roll(G, 1, 0) + 2 * G + np.roll(G, -1, 0)) / 4
        return onto_surface(pack_body_sdf, G, lift=0.0012)

    for yc, ny in ((0.05 + 0.049 - 0.034, 1.0), (0.05 - 0.049 + 0.034, -1.0)):
        G, Gn = panel_loop(yc, ny)
        keep = G[:, 2] < lid_z(G[:, 1]) - 0.002 if ny > 0 else np.ones(len(G), bool)
        if keep.all():
            sweep(acc, G, Gn, circle(0.0026, 8), 'binding', closed=True)
        else:
            idx = np.where(keep)[0]
            # longest run (the loop is cut by the lid)
            runs = np.split(idx, np.where(np.diff(idx) != 1)[0] + 1)
            if len(runs) > 1 and runs[0][0] == 0 and runs[-1][-1] == len(G) - 1:
                runs = [np.r_[runs[-1], runs[0]]] + runs[1:-1]
            run = max(runs, key=len)
            sweep(acc, G[run], Gn[run], circle(0.0026, 8), 'binding', closed=False)
    W, TH = 0.018, 0.0022
    sp = rrect(W, TH, 0.0008, seg=2)
    buckles = []
    # two lid straps: from the back of the lid, over the top, down the front to buckles at the lid edge
    for xs_ in (0.052, -0.052):
        th = np.radians(np.linspace(-38, 128, 70))
        O = np.c_[np.full(70, xs_), 0.05 + 0.35 * np.sin(th), 0.0 + 0.35 * np.cos(th)]
        D = np.c_[np.zeros(70), -np.sin(th), -np.cos(th)]
        S, Sn = surface_point(both, O, D)
        for _ in range(3):
            S[1:-1] = (S[:-2] + 2 * S[1:-1] + S[2:]) / 4
        S, Sn = onto_surface(both, S, lift=TH / 2 + 0.0008)
        sweep(acc, S, Sn, sp, 'webbing', closed=False)
        k = int(np.argmin(np.abs(S[:, 2] - (lid_z(0.1) - 0.006)) + 10 * (S[:, 1] < 0.08)))
        buckles.append((S[k], Sn[k], S[min(k + 1, len(S) - 1)] - S[k - 1]))
    # side compression straps (left side gets a buckle; right side carries the roll loops)
    for sgn in (1, -1):
        ys = np.linspace(0.004, 0.094, 40)
        z0 = -0.035
        S, Sn = surface_point(both, np.c_[np.full(40, sgn * 0.3), ys, np.full(40, z0)],
                              np.tile([-sgn, 0, 0.0], (40, 1)))
        S, Sn = onto_surface(both, S, lift=TH / 2 + 0.0008)
        sweep(acc, S, Sn, sp, 'webbing', closed=False)
        if sgn > 0:
            k = 24
            buckles.append((S[k], Sn[k], S[k + 1] - S[k - 1]))
    # bottom front strap and a centre tab
    xs2 = np.linspace(-0.098, 0.098, 50)
    S, Sn = surface_point(both, np.c_[xs2, np.full(50, 0.3), np.full(50, -0.088)], np.tile([0, -1.0, 0], (50, 1)))
    S, Sn = onto_surface(both, S, lift=TH / 2 + 0.0008)
    sweep(acc, S, Sn, sp, 'webbing', closed=False)
    buckles.append((S[25], Sn[25], S[26] - S[24]))
    # haul loop on top
    a = np.linspace(0, np.pi, 24)
    hl = np.c_[0.022 * np.cos(a), np.full(24, 0.012), 0.129 + 0.006 + 0.016 * np.sin(a)]
    sweep(acc, hl, np.tile([0, 1.0, 0], (24, 1)), rrect(0.014, 0.0024, 0.0008), 'webbing', closed=False)
    # roll loops on the right side (-X): two webbing loops around the roll, sewn to the side panel
    for zl in (0.052, -0.058):
        a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        Lp = np.c_[ROLL_X + (ROLL_R + 0.0024) * np.cos(a), ROLL_Y + (ROLL_R + 0.0024) * np.sin(a), np.full(48, zl)]
        # pull the inner side of the loop onto the pack panel
        inner = np.cos(a) > 0.55
        Lp[inner, 0] = ROLL_X + ROLL_R * 0.6 + (ROLL_R + 0.0024) * 0.4 * np.cos(a[inner])
        Ln = np.c_[np.cos(a), np.sin(a), np.zeros(48)]
        sweep(acc, Lp, Ln, rrect(0.016, TH, 0.0008, seg=2)[:, ::-1] * [1, 1], 'webbing', closed=True)
    me = acc.build("Pack", M_slots(acc, M))
    ob = bpy.data.objects.new("Pack", me)
    coll.objects.link(ob)
    ob["snow"] = 0.1
    # shared buckle mesh (linked duplicates)
    bm = buckle_mesh(M)
    for i, (p, n, t) in enumerate(buckles):
        n = n / np.linalg.norm(n)
        t = t - n * np.dot(t, n)
        t /= np.linalg.norm(t)
        b = np.cross(n, t)
        mw = Matrix(((-b[0], t[0], n[0], p[0]), (-b[1], t[1], n[1], p[1]), (-b[2], t[2], n[2], p[2]),
                     (0, 0, 0, 1)))
        bo = bpy.data.objects.new(f"Pack.buckle.{i:02d}", bm)
        coll.objects.link(bo)
        bo.parent = ob
        bo.matrix_parent_inverse = Matrix.Identity(4)
        bo.matrix_basis = mw
    # shoulder-strap stubs (optional; the rig may hide them or replace them with full straps)
    st = MeshAcc()
    for sx in (0.05, -0.05):
        sp2 = np.array([[sx, 0.006, 0.100], [sx, -0.010, 0.116], [sx, -0.034, 0.122], [sx, -0.058, 0.114],
                        [sx * 1.06, -0.076, 0.094], [sx * 1.1, -0.084, 0.070]])
        t_ = np.linspace(0, 1, 40)
        Pp = np.stack([cr_interp(t_ * 5, np.arange(6), sp2[:, k]) for k in range(3)], 1)
        Nn = np.gradient(Pp, axis=0)
        Nn = np.cross(Nn, np.tile([1.0, 0, 0], (40, 1)))
        Nn *= -np.sign(Nn[:, 2:3] + 1e-9)
        sweep(st, Pp, Nn, rrect(0.034, 0.008, 0.0035, seg=3), 'webbing', closed=False)
    so = bpy.data.objects.new("Pack.ShoulderStubs", st.build("Pack.ShoulderStubs", M_slots(st, M)))
    coll.objects.link(so)
    so.parent = ob
    # the stowed pennant roll
    ro = build_roll(M, coll)
    ro.parent = ob
    ro.location = (ROLL_X, ROLL_Y, 0.0)
    print(f"[gear] pack done {time.time() - t0:.1f}s", flush=True)
    return ob


def buckle_mesh(M):
    me = bpy.data.meshes.get("Buckle")
    if me:
        return me
    acc = MeshAcc()
    buckle_at(acc, np.zeros(3), np.array([0, 0, 1.0]), np.array([0, 1.0, 0]), mat='hardware')
    me = acc.build("Buckle", M_slots(acc, M))
    return me


def build_roll(M, coll):
    acc = MeshAcc()
    V, Q = sdf_mesh(roll_sdf, (-0.03, -0.03, -0.116), (0.03, 0.03, 0.116), 0.0011)
    acc.add(V, Q, 'ripstop_roll', smooth=True)
    pole_mesh(acc, z0=-0.135, z1=0.16, ferrule=True, finial=True)
    me = acc.build("Pack.PennantRoll", M_slots(acc, M))
    ob = bpy.data.objects.new("Pack.PennantRoll", me)
    coll.objects.link(ob)
    ob["snow"] = 0.05
    return ob


def pole_mesh(acc, z0, z1, r=0.0080, ferrule=True, finial=True):
    """Dark wooden pole along Z from z0 to z1 with a steel ferrule (pointed) and a ball finial."""
    zs = np.linspace(z0 + (0.055 if ferrule else 0.0), z1, 40)
    sweep(acc, np.c_[np.zeros(40), np.zeros(40), zs], np.tile([1.0, 0, 0], (40, 1)), circle(r, 16), 'wood',
          closed=False)
    if ferrule:
        prof = [(0.0, z0), (0.0022, z0 + 0.004), (0.0060, z0 + 0.022), (r + 0.0008, z0 + 0.030),
                (r + 0.0008, z0 + 0.058), (r + 0.0002, z0 + 0.060)]
        lathe(acc, prof, 'hardware')
    if finial:
        a = np.linspace(-np.pi / 2, np.pi / 2, 12)
        prof = [(r * 0.8, z1 - 0.002), (r + 0.0012, z1 + 0.001), (0.0065, z1 + 0.004)]
        prof += [(0.0115 * math.cos(t), z1 + 0.016 + 0.0115 * math.sin(t)) for t in a[1:]]
        lathe(acc, prof, 'wood_dark')


def lathe(acc, prof, mat, k=20):
    """Revolve a (radius, z) profile around Z (closed at the poles where radius ~ 0)."""
    prof = np.asarray(prof, float)
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    V = []
    for rr, zz in prof:
        for t in a:
            V.append((max(rr, 1e-5) * math.cos(t), max(rr, 1e-5) * math.sin(t), zz))
    F = []
    n = len(prof)
    for i in range(n - 1):
        for j in range(k):
            j1 = (j + 1) % k
            F.append([i * k + j, i * k + j1, (i + 1) * k + j1, (i + 1) * k + j])
    acc.add(np.asarray(V), F, mat, smooth=True)


# ----------------------------------------------------------------------------------------------------------
# PENNANT (deployed). 'Pennant' = pole, origin at the ferrule tip, pole along +Z; child 'Pennant.Flag' flies
# toward +X. Its wind is a baked cloth simulation stored as ABSOLUTE shape keys (no disk cache):
#   Pennant.Flag.data.shape_keys.eval_time = 10 * sim_frame        (linear between frames)
# Sim timeline: 1..LIMP_END the flag hangs limp (light breeze), the wind rises over OPEN_START..OPEN_END,
# then it flies and flutters until SIM_FRAMES. See pennant_wind_keys() and GEAR.md.
# ----------------------------------------------------------------------------------------------------------

FLAG_Z0 = POLE_LEN - 0.028 - FLAG_HOIST
SIM_FRAMES, LIMP_END, OPEN_START, OPEN_END = 284, 64, 66, 104
FLY_LOOP = 180                          # frames 104..284 loop: frame 104 + n*180 has the same flying shape
WIND = dict(strength=float(os.environ.get("GEAR_WIND", "2.2")), noise=float(os.environ.get("GEAR_WNOISE", "1.4")),
            turb=float(os.environ.get("GEAR_TURB", "1.2")), mass=float(os.environ.get("GEAR_MASS", "0.004")),
            bend=float(os.environ.get("GEAR_BEND", "0.02")), breeze=0.12,
            air=float(os.environ.get("GEAR_AIR", "0.3")), yaw=float(os.environ.get("GEAR_YAW", "25")))


def flag_mesh(name, nu=44, nv=22):
    s_ = np.linspace(0, 1, nu + 1)
    t_ = np.linspace(0, 1, nv + 1)
    S, T = np.meshgrid(s_, t_, indexing='ij')
    notch = 0.075
    L = FLAG_LEN - notch * (1 - np.abs(2 * T - 1))
    u = S * L
    Hs = FLAG_HOIST * (1 - 0.30 * S)
    v = FLAG_HOIST * (0.5 + 0.10 * S) + (T - 0.5) * Hs - 0.10 * S * FLAG_HOIST * 0.5
    V = np.stack([0.0095 + u, np.zeros_like(u), FLAG_Z0 + v], -1).reshape(-1, 3)
    F, UV = [], []
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            q = [a, a + nv + 1, a + nv + 2, a + 1]
            F.append(q)
            UV.append([(u.ravel()[k] / FLAG_LEN, v.ravel()[k] / FLAG_HOIST) for k in q])
    acc = MeshAcc()
    acc.add(V, F, 'ripstop', uv=UV, smooth=True)
    return acc, (nu, nv)


def bake_flag(flag, nu, nv, pole_r=0.0095):
    """Per-frame local vertex positions of the flag (list of (V,3)).
    Frames 1..LIMP_END: cloth simulation under gravity only (falls from flat and hangs limp, sways a little).
    Frames > LIMP_END: procedural wind (Blender's WIND only pushes along face normals, so a sim flag lying in
    the wind never lifts); the gust opens it from the hoist outward, then travelling waves with gust envelope.
    The flying part loops every FLY_LOOP frames (all wave frequencies complete whole cycles)."""
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, LIMP_END
    vg = flag.vertex_groups.new(name="pin")
    vg.add([j for j in range(nv + 1)], 1.0, 'REPLACE')
    cm = flag.modifiers.new("Cloth", 'CLOTH')
    cs = cm.settings
    cs.quality = 12
    cs.mass = 0.02
    cs.air_damping = 0.6
    cs.tension_stiffness = cs.compression_stiffness = 30.0
    cs.shear_stiffness = 12.0
    cs.bending_stiffness = 0.03
    cs.tension_damping = cs.compression_damping = 4.0
    cs.shear_damping = 4.0
    cs.bending_damping = 0.4
    cs.vertex_group_mass = "pin"
    cm.collision_settings.use_collision = True
    cm.collision_settings.distance_min = 0.0015
    cm.point_cache.frame_start = 1
    cm.point_cache.frame_end = LIMP_END
    acc = MeshAcc()
    sweep(acc, np.c_[np.zeros(2), np.zeros(2), [FLAG_Z0 - 0.4, POLE_LEN]], np.tile([1.0, 0, 0], (2, 1)),
          circle(pole_r - 0.001, 16), 'wood', closed=False)
    me = acc.build("pole_collider", {'wood': bpy.data.materials.new("tmp")})
    col = bpy.data.objects.new("pole_collider", me)
    sc.collection.objects.link(col)
    col.modifiers.new("Collision", 'COLLISION')
    col.collision.thickness_outer = 0.001
    bpy.ops.object.effector_add(type='TURBULENCE', location=(0.2, 0.0, FLAG_Z0))
    tb = bpy.context.object
    tb.field.size = 0.3
    tb.field.strength = 6.0
    tb.field.seed = 3
    frames = []
    t0 = time.time()
    for f in range(1, LIMP_END + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = flag.evaluated_get(dg)
        co = np.empty(len(ev.data.vertices) * 3, np.float32)
        ev.data.vertices.foreach_get('co', co)
        frames.append(co.reshape(-1, 3).copy())
    flag.modifiers.remove(cm)
    for o in (col, tb):
        bpy.data.objects.remove(o)
    sc.frame_set(1)
    print(f"[gear] limp sim {LIMP_END} frames in {time.time() - t0:.1f}s", flush=True)
    # ---- procedural wind ---------------------------------------------------------------------------------
    rest = np.empty(len(flag.data.vertices) * 3, np.float32)
    flag.data.vertices.foreach_get('co', rest)
    rest = rest.reshape(nu + 1, nv + 1, 3).astype(float)
    S = np.linspace(0, 1, nu + 1)[:, None] * np.ones((1, nv + 1))
    T = np.ones((nu + 1, 1)) * np.linspace(0, 1, nv + 1)[None, :]
    du = np.linalg.norm(np.diff(rest[:, :, [0, 2]], axis=0), axis=2)      # rest spacing along each row
    hoist = rest[0]                                                          # (nv+1, 3)
    loop_s = FLY_LOOP / 24.0
    f1, f2, f3, fg = 17 / loop_s, 31 / loop_s, 43 / loop_s, 2 / loop_s
    limp = frames[-1].reshape(nu + 1, nv + 1, 3)
    amp = WIND.get('amp', 1.3)

    def flying(tau):
        g = 1.0 + 0.22 * math.sin(2 * math.pi * fg * tau) + 0.08 * math.sin(2 * math.pi * 3 * fg * tau + 1.3)
        y = amp * g * (0.040 * S ** 1.35 * np.sin(2 * np.pi * (1.10 * S - f1 * tau) + 0.7 * T)
                       + 0.011 * S ** 1.2 * np.sin(2 * np.pi * (2.3 * S - f2 * tau) + 1.6 * T + 1.0)
                       + 0.010 * np.clip(S - 0.72, 0, 1) ** 1.0 * np.sin(2 * np.pi * (f3 * tau) + 6.0 * T))
        y = y + amp * 0.012 * np.sin(np.pi * np.clip(S * 1.15, 0, 1)) * (0.6 + 0.4 * np.sin(np.pi * T)) * g
        w = amp * g * 0.014 * S ** 2 * np.sin(2 * np.pi * (0.9 * S - f1 * tau) + 2.0)
        # walk each row from the hoist keeping the rest length (no stretching)
        dy = np.diff(y, axis=0)
        dw = np.diff(w, axis=0)
        dx = np.sqrt(np.maximum(du ** 2 - dy ** 2 - dw ** 2, (0.35 * du) ** 2))
        x = np.vstack([np.zeros((1, nv + 1)), np.cumsum(dx, axis=0)])
        droop = 0.11 + 0.16 * S ** 2 - 0.05 * (g - 1.0) / 0.3
        X = hoist[None, :, 0] + x * np.cos(droop)
        Z = hoist[None, :, 2] - x * np.sin(droop) + w
        return np.stack([X, y, Z], -1)

    for f in range(LIMP_END + 1, SIM_FRAMES + 1):
        tau = (f - OPEN_START) / 24.0
        fly = flying(tau)
        k = np.clip((f - OPEN_START - 16.0 * S) / 20.0, 0.0, 1.0)
        k = k * k * (3 - 2 * k)
        P = limp * (1 - k[..., None]) + fly * k[..., None]
        frames.append(P.reshape(-1, 3).astype(np.float32))
    return frames


def frames_to_shape_keys(flag, frames):
    flag.shape_key_add(name="Basis", from_mix=False)
    for i, co in enumerate(frames, start=1):
        k = flag.shape_key_add(name=f"wind{i:03d}", from_mix=False)
        k.data.foreach_set('co', co.ravel())
    key = flag.data.shape_keys
    key.use_relative = False
    for kb in key.key_blocks:
        kb.interpolation = 'KEY_LINEAR'
    key.name = "Pennant.Flag.wind"
    # default timing: plays the simulation in real time from scene frame 1
    pennant_wind_keys(flag, [(1, 1), (SIM_FRAMES, SIM_FRAMES)])


def pennant_wind_keys(flag, pairs, interp='LINEAR'):
    """Retime the pennant's baked wind: pairs of (scene_frame, sim_frame). Replaces earlier keys.
    e.g. shot 12 (48 frames, wind opens it from frame 22): [(1, 44), (22, 64), (48, 64 + 26 + 8)]
    Sim frames: 1..40 the flag drops from flat, 40..64 hangs limp (slight sway), 66..104 the gust opens it
    (hoist first, tail last), 104..284 flying and fluttering (loops: 104 + n*180)."""
    key = flag.data.shape_keys
    if key.animation_data and key.animation_data.action:
        key.animation_data.action = None
    for fr, simf in pairs:
        key.eval_time = 10.0 * float(simf)
        key.keyframe_insert('eval_time', frame=fr)
    act = key.animation_data.action
    for fc in getattr(act, 'fcurves', []) or []:
        for kp in fc.keyframe_points:
            kp.interpolation = interp
    return key


def build_pennant(M, coll):
    t0 = time.time()
    acc = MeshAcc()
    pole_mesh(acc, z0=0.0, z1=POLE_LEN, ferrule=True, finial=True)
    # hoist sleeve and two clamps
    zs = np.linspace(FLAG_Z0 - 0.004, FLAG_Z0 + FLAG_HOIST + 0.004, 12)
    sweep(acc, np.c_[np.zeros(12), np.zeros(12), zs], np.tile([1.0, 0, 0], (12, 1)), circle(0.0098, 20),
          'ripstop', closed=False)
    for zc in (FLAG_Z0 - 0.002, FLAG_Z0 + FLAG_HOIST + 0.002):
        torus(acc, np.array([0, 0, zc]), np.array([0, 0, 1.0]), 0.0102, 0.0017, 'hardware', k1=24, k2=8)
    me = acc.build("Pennant", M_slots(acc, M))
    pole = bpy.data.objects.new("Pennant", me)
    coll.objects.link(pole)
    facc, (nu, nv) = flag_mesh("Pennant.Flag")
    fme = facc.build("Pennant.Flag", M_slots(facc, M))
    flag = bpy.data.objects.new("Pennant.Flag", fme)
    coll.objects.link(flag)
    flag.parent = pole
    frames = bake_flag(flag, nu, nv)
    frames_to_shape_keys(flag, frames)
    sd = flag.modifiers.new("Subdivision", 'SUBSURF')
    sd.levels, sd.render_levels = 1, 2
    flag["sim_limp"] = [1, LIMP_END]
    flag["sim_opening"] = [OPEN_START, OPEN_END]
    flag["sim_flying"] = [OPEN_END, SIM_FRAMES]
    for o in (pole, flag):
        o["snow"] = 0.0
    print(f"[gear] pennant done {time.time() - t0:.1f}s", flush=True)
    return pole, flag


# ----------------------------------------------------------------------------------------------------------
# review scenes (not saved into gear.blend)
# ----------------------------------------------------------------------------------------------------------


def _img(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im


def mat_snow_ground(tile=2.0):
    """Snow from the Poly Haven snow_02 2k set (2 m tile), UVs in metres / tile."""
    m = bpy.data.materials.new("preview_snow")
    nb = NB(m)
    base = os.path.join(C.TEX, "snow_02", "snow_02_")
    uv = nb.tc().outputs['UV']

    def tex(name, data):
        n = nb.node('ShaderNodeTexImage', interpolation='Cubic')
        n.image = _img(base + name, data)
        nb.set(n, 'Vector', uv)
        return n
    dif = tex("diff_2k.jpg", False)
    nor = tex("nor_gl_2k.jpg", True)
    rgh = tex("rough_2k.jpg", True)
    nm = nb.node('ShaderNodeNormalMap')
    nb.set(nm, 'Color', nor.outputs['Color'])
    nb.set(nm, 'Strength', 0.8)
    col = nb.mixc(0.35, dif.outputs['Color'], (0.86, 0.89, 0.93))
    sp = nb.voronoi(nb.tc().outputs['Object'], 1800.0, out='Color')
    spn = nb.vmath('SUBTRACT', sp, (0.5, 0.5, 0.5))
    cn = nb.node('ShaderNodeNormalMap')
    nb.set(cn, 'Color', nb.vmath('ADD', nb.vmath('SCALE', spn, scale=1.1), (0.5, 0.5, 1.0)))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(rgh.outputs['Color'], 0, 1, 0.45, 0.85),
                         Subsurface_Weight=0.3, Subsurface_Radius=(0.7, 0.85, 1.0), Subsurface_Scale=0.03,
                         Coat_Weight=0.25, Coat_Roughness=0.05)
    nb.set(bsdf, 'Normal', nm.outputs[0])
    nb.set(bsdf, 'Coat Normal', cn.outputs[0])
    nb.output(bsdf)
    return m


def snow_patch(name, size=(1.2, 1.0), step=0.0025, center=(0, 0), tile=2.0, disp=0.02, coll=None):
    nx, ny = int(size[0] / step) + 1, int(size[1] / step) + 1
    xs = center[0] - size[0] / 2 + step * np.arange(nx)
    ys = center[1] - size[1] / 2 + step * np.arange(ny)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    V = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    ii, jj = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1), indexing='ij')
    a = (ii * ny + jj).ravel()
    Q = np.stack([a, a + ny, a + ny + 1, a + 1], 1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.astype(np.float32).ravel())
    me.loops.add(len(Q) * 4)
    me.loops.foreach_set('vertex_index', Q.astype(np.int32).ravel())
    me.polygons.add(len(Q))
    me.polygons.foreach_set('loop_start', np.arange(0, len(Q) * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    uvl = me.uv_layers.new(name="UVMap")
    uvs = V[Q.ravel(), :2] / tile
    uvl.data.foreach_set('uv', uvs.astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(Q), bool))
    me.validate()
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    tx = bpy.data.textures.new(name + "_disp", 'IMAGE')
    tx.image = _img(os.path.join(C.TEX, "snow_02", "snow_02_disp_2k.jpg"), True)
    md = ob.modifiers.new("snowdisp", 'DISPLACE')
    md.texture = tx
    md.texture_coords = 'UV'
    md.strength = disp
    md.mid_level = 0.5
    return ob


def add_contact(ground, targets, depth=0.006, rim=0.004, near=0.002, mid=0.010, far=0.032, tag="c"):
    """Planted-foot contact on a snow mesh: snow under/around the targets is pressed down by 'depth' and a
    crumbly rim of 'rim' height is pushed up around the footprint. Pure modifiers (vertex-weight proximity
    + displace), so it follows animated feet frame by frame. The mesh needs ~2-3 mm vertex spacing there."""
    allv = list(range(len(ground.data.vertices)))

    def group(name):
        g = ground.vertex_groups.get(name) or ground.vertex_groups.new(name=name)
        g.add(allv, 0.0, 'REPLACE')
        return name

    def prox(gname, t, d0, d1):
        pm = ground.modifiers.new(f"{gname}_prox", 'VERTEX_WEIGHT_PROXIMITY')
        pm.vertex_group = gname
        pm.target = t
        pm.proximity_mode = 'GEOMETRY'
        pm.proximity_geometry = {'FACE'}
        pm.min_dist = d1
        pm.max_dist = d0
        pm.falloff_type = 'SMOOTH'

    def mix(a, b, mode):
        mx = ground.modifiers.new(f"{a}_{b}_{mode}", 'VERTEX_WEIGHT_MIX')
        mx.vertex_group_a = a
        mx.vertex_group_b = b
        mx.mix_mode = mode
        mx.mix_set = 'ALL'

    gn, gf = group(f"{tag}_near"), group(f"{tag}_rim")
    for i, t in enumerate(targets):
        a, b = (gn, gf) if i == 0 else (group(f"{tag}_near{i}"), group(f"{tag}_rim{i}"))
        prox(a, t, near, mid)
        prox(b, t, mid * 0.5, far)
        if i:
            mix(gn, a, 'MAX')
            mix(gf, b, 'MAX')
    mix(gf, gn, 'SUB')
    dm = ground.modifiers.new(f"{tag}_press", 'DISPLACE')
    dm.direction = 'Z'
    dm.mid_level = 0.0
    dm.strength = -depth
    dm.vertex_group = gn
    tx = bpy.data.textures.get("gear_contact_crumbs") or bpy.data.textures.new("gear_contact_crumbs", 'CLOUDS')
    tx.noise_scale = 0.006
    tx.noise_depth = 2
    rm = ground.modifiers.new(f"{tag}_rim", 'DISPLACE')
    rm.direction = 'Z'
    rm.texture = tx
    rm.texture_coords = 'GLOBAL'
    rm.mid_level = 0.15
    rm.strength = rim
    rm.vertex_group = gf


def light_rig(elev=13.0, az=(1.0, 0.6), sun=45.0):
    rot = C.sun_rot_for_azimuth(*az)
    C.world_sky(elev, rot, strength=1.0)
    C.sun_lamp(elev, rot, strength=sun)


def preview_boots(boots):
    sc = bpy.context.scene
    C.setup_render("CYCLES", res=(960, 540), samples=32)
    sc.cycles.use_denoising = True
    light_rig(13.0, (1.0, -0.35))
    g = snow_patch("PreviewSnow", size=(1.3, 1.0), step=0.0022, center=(0.05, 0.05), disp=0.010)
    g.data.materials.append(mat_snow_ground())
    far = snow_patch("PreviewSnowFar", size=(40, 40), step=0.25, center=(0, 15), disp=0.05)
    far.location.z = -0.004
    far.data.materials.append(g.data.materials[0])
    bR, bL = boots['R'], boots['L']
    bR.location = (-0.10, -0.075, -0.030)
    bR.rotation_euler = (0, 0, math.radians(90))
    bL.location = (0.20, 0.075, 0.045)
    bL.rotation_euler = (0, math.radians(9), math.radians(90))
    bR["snow"] = 0.3
    bR.children[0]["snow"] = 0.5
    add_contact(g, [bR.children[0], bR])
    cam = C.camera("PrevCam", focal=50, loc=(0.03, -0.92, 0.085), target=(0.06, 0.02, 0.06), fstop=4.0)
    cam.data.dof.focus_distance = 0.95
    out = C.render_still(os.path.join(PREV, "boots_snow.png"))
    print("[gear] wrote", out, flush=True)
    # close side view of one boot (shape check against the turnaround side view)
    cam.location = (0.21, -0.55, 0.075)
    C.look_at(cam, (0.21, 0.075, 0.09))
    cam.data.dof.focus_distance = 0.62
    out = C.render_still(os.path.join(PREV, "boot_side.png"))
    print("[gear] wrote", out, flush=True)
    # front three-quarter of the hovering boot (gear.png angle)
    cam.location = (0.62, -0.42, 0.20)
    C.look_at(cam, (0.20, 0.075, 0.085))
    cam.data.dof.focus_distance = (Vector((0.20, 0.075, 0.085)) - cam.location).length
    out = C.render_still(os.path.join(PREV, "boot_3q.png"))
    print("[gear] wrote", out, flush=True)
    # studio three-quarter of Boot.R alone (same angle as the character sheet's gear plate)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob not in (bR, bR.children[0]):
            ob.hide_render = True
    bR.location = (0, 0, 0)
    bR.rotation_euler = (0, 0, 0)
    bR["snow"] = 0.0
    bR.children[0]["snow"] = 0.0
    w = bpy.data.worlds.new("studio")
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.40, 0.47, 0.60, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
    sc.world = w
    bpy.data.objects['Sun'].hide_render = True
    sc.view_settings.exposure = 0.0
    sc.view_settings.look = 'AgX - Medium High Contrast'
    ld = bpy.data.lights.new("key", 'AREA')
    ld.energy = 40.0
    ld.size = 0.8
    kl = bpy.data.objects.new("key", ld)
    sc.collection.objects.link(kl)
    kl.location = (-0.6, -0.5, 0.8)
    C.look_at(kl, (0, -0.03, 0.08))
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    fl = bpy.context.object
    fl.data.materials.append(C.new_material("studiofloor", "#8E9AAC", rough=0.8))
    cam.location = (-0.46, -0.40, 0.21)
    C.look_at(cam, (0.0, -0.035, 0.085))
    cam.data.dof.use_dof = False
    out = C.render_still(os.path.join(PREV, "boot_studio.png"))
    print("[gear] wrote", out, flush=True)


def preview_pack_pennant(pack, pennant):
    sc = bpy.context.scene
    C.setup_render("CYCLES", res=(960, 540), samples=32)
    light_rig(14.0, (1.0, -0.2))
    g = snow_patch("PreviewSnow", size=(3.0, 3.0), step=0.01, center=(0.0, 0.5), disp=0.02)
    g.data.materials.append(mat_snow_ground())
    far = snow_patch("PreviewSnowFar", size=(60, 60), step=0.4, center=(0, 25), disp=0.05)
    far.location.z = -0.006
    far.data.materials.append(g.data.materials[0])
    # pack standing on the snow, seen like the turnaround back view (roll on the image right = Rust's right)
    pack.location = (0.0, 0.0, 0.132)
    cam = C.camera("PrevCam", focal=50, loc=(0.0, 1.05, 0.30), target=(0.0, 0.05, 0.11), fstop=5.6)
    cam.data.dof.focus_distance = 1.0
    pennant.location = (3.0, 3.0, 0.0)
    out = C.render_still(os.path.join(PREV, "pack_back.png"))
    print("[gear] wrote", out, flush=True)
    cam.location = (-0.75, 0.62, 0.26)
    C.look_at(cam, (0.0, 0.05, 0.12))
    cam.data.dof.focus_distance = (Vector((0, 0.05, 0.12)) - cam.location).length
    out = C.render_still(os.path.join(PREV, "pack_side_roll.png"))
    print("[gear] wrote", out, flush=True)
    cam.location = (0.62, -0.55, 0.22)
    C.look_at(cam, (0.0, 0.05, 0.12))
    cam.data.dof.focus_distance = (Vector((0, 0.05, 0.12)) - cam.location).length
    out = C.render_still(os.path.join(PREV, "pack_front3q.png"))
    print("[gear] wrote", out, flush=True)
    # deployed pennant planted in the snow, low camera looking up (shots 12-13), three wind states
    pack.location = (5.0, 5.0, 0.0)
    pennant.location = (0.0, 0.6, -0.12)
    pennant.rotation_euler = (math.radians(-4), math.radians(3), math.radians(-18))
    cam.location = (-0.20, -0.30, 0.42)
    C.look_at(cam, (0.12, 0.6, 0.66))
    cam.data.lens = 45
    cam.data.dof.focus_distance = (Vector((0.05, 0.6, 0.62)) - cam.location).length
    flag = [c for c in pennant.children if c.name.startswith("Pennant.Flag")][0]
    key = flag.data.shape_keys
    if key.animation_data:
        key.animation_data.action = None
    for tag, simf in (("limp", 60), ("opening", 84), ("wind_a", 170), ("wind_b", 176)):
        key.eval_time = 10.0 * simf
        out = C.render_still(os.path.join(PREV, f"pennant_{tag}.png"))
        print("[gear] wrote", out, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"parts": "all", "preview": False, "save": True}
    i = 0
    while i < len(argv):
        if argv[i] == "--parts":
            a["parts"] = argv[i + 1]
            i += 1
        elif argv[i] == "--preview":
            a["preview"] = True
        elif argv[i] == "--no-save":
            a["save"] = False
        i += 1
    return a


def main():
    a = parse_args()
    parts = {"boots", "pack", "pennant"} if a["parts"] == "all" else set(a["parts"].split(","))
    C.reset()
    t0 = time.time()
    M = gear_materials()
    made = {}
    if "boots" in parts:
        cb = bpy.data.collections.new("Boots")
        bpy.context.scene.collection.children.link(cb)
        made["boots"] = build_boots(M, cb)
    if "pack" in parts:
        cp = bpy.data.collections.new("Pack")
        bpy.context.scene.collection.children.link(cp)
        made["pack"] = build_pack(M, cp)
    if "pennant" in parts:
        cn = bpy.data.collections.new("Pennant")
        bpy.context.scene.collection.children.link(cn)
        made["pennant"] = build_pennant(M, cn)
    # shared hardware for other builders (not rendered)
    gp = bpy.data.collections.new("GearParts")
    bpy.context.scene.collection.children.link(gp)
    bo = bpy.data.objects.new("Buckle", buckle_mesh(M))
    gp.objects.link(bo)
    bo.hide_render = True
    gp.hide_render = True
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, SIM_FRAMES
    bpy.context.scene.frame_set(1)
    print(f"[gear] built {sorted(parts)} in {time.time() - t0:.1f}s", flush=True)
    if a["save"]:
        C.save(OUT_BLEND)
        print("[gear] saved", OUT_BLEND, flush=True)
    if a["preview"]:
        if "boots" in made and a.get("pv", "all") in ("all", "boots"):
            preview_boots(made["boots"])
        elif "pack" in made and "pennant" in made:
            preview_pack_pennant(made["pack"], made["pennant"][0])


if __name__ == "__main__":
    main()

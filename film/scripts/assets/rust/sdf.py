"""Tiny signed-distance modelling kit for Rust (numpy + OpenVDB, both bundled with Blender 5.2).

A part is a list of primitives combined in order with smooth union / subtraction. Each primitive carries a
`tag` (usually a bone name) so skin weights can be computed from the same shapes that built the mesh.
`mesh_from_sdf` samples the field on a grid, meshes the zero level set with OpenVDB (quads), then pulls
the vertices onto the exact surface with a few Newton steps.
"""
import math
import numpy as np

F = np.float32


def v3(x):
    return np.asarray(x, dtype=np.float64).reshape(3)


def _norm(a):
    return np.sqrt(np.einsum('...i,...i->...', a, a))


def rot_from_axes(x=None, y=None, z=None):
    """3x3 matrix whose columns are the local axes (any two given; orthonormalised)."""
    if z is not None and y is not None:
        z = v3(z); z /= np.linalg.norm(z)
        x = np.cross(v3(y), z); x /= np.linalg.norm(x)
        y = np.cross(z, x)
    elif z is not None and x is not None:
        z = v3(z); z /= np.linalg.norm(z)
        y = np.cross(z, v3(x)); y /= np.linalg.norm(y)
        x = np.cross(y, z)
    elif x is not None and y is not None:
        x = v3(x); x /= np.linalg.norm(x)
        z = np.cross(x, v3(y)); z /= np.linalg.norm(z)
        y = np.cross(z, x)
    else:
        raise ValueError("need two axes")
    return np.stack([x, y, z], axis=1)


def rot_euler(rx=0.0, ry=0.0, rz=0.0):
    """XYZ euler in degrees -> 3x3 (same convention as Blender's XYZ euler)."""
    rx, ry, rz = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


# ---------------------------------------------------------------- primitives (p: (...,3) -> (...))

class Prim:
    def __init__(self, fn, tag=None, name=""):
        self.fn, self.tag, self.name = fn, tag, name

    def __call__(self, p):
        return self.fn(p)


def sphere(c, r, tag=None):
    c = v3(c)
    return Prim(lambda p: _norm(p - c) - r, tag, "sphere")


def ellipsoid(c, radii, R=None, tag=None):
    """Approximate (bound) SDF of an ellipsoid; R columns are the local axes."""
    c, radii = v3(c), v3(radii)
    Rm = None if R is None else np.asarray(R, dtype=np.float64)

    def fn(p):
        q = p - c
        if Rm is not None:
            q = q @ Rm
        k0 = _norm(q / radii)
        k1 = _norm(q / (radii * radii))
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    return Prim(fn, tag, "ellipsoid")


def capsule(a, b, r, tag=None):
    a, b = v3(a), v3(b)
    ba = b - a
    bb = float(ba @ ba)

    def fn(p):
        pa = p - a
        h = np.clip((pa @ ba) / bb, 0.0, 1.0)
        return _norm(pa - h[..., None] * ba) - r
    return Prim(fn, tag, "capsule")


def round_cone(a, b, ra, rb, tag=None):
    """Exact SDF of a round cone (sphere ra at a, sphere rb at b, tangent cone between) - iq."""
    a, b = v3(a), v3(b)
    ba = b - a
    l2 = float(ba @ ba)
    rr = ra - rb
    a2 = l2 - rr * rr
    il2 = 1.0 / l2

    def fn(p):
        pa = p - a
        y = pa @ ba
        z = y - l2
        xv = pa * l2 - y[..., None] * ba
        x2 = np.einsum('...i,...i->...', xv, xv)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        out = (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - ra
        m1 = np.sign(z) * a2 * z2 > k
        m2 = np.sign(y) * a2 * y2 < k
        out = np.where(m1, np.sqrt(x2 + z2) * il2 - rb, out)
        out = np.where(m2, np.sqrt(x2 + y2) * il2 - ra, out)
        return out
    return Prim(fn, tag, "round_cone")


def tube(points, radii, tag=None):
    """Chain of round cones through points with per-point radii (a tapered, bent tube)."""
    pts = [v3(p) for p in points]
    prims = [round_cone(pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)]

    def fn(p):
        d = prims[0](p)
        for pr in prims[1:]:
            d = np.minimum(d, pr(p))
        return d
    return Prim(fn, tag, "tube")


def round_box(c, half, r, R=None, tag=None):
    c, half = v3(c), v3(half)
    Rm = None if R is None else np.asarray(R, dtype=np.float64)

    def fn(p):
        q = p - c
        if Rm is not None:
            q = q @ Rm
        q = np.abs(q) - (half - r)
        return _norm(np.maximum(q, 0.0)) + np.minimum(np.max(q, axis=-1), 0.0) - r
    return Prim(fn, tag, "round_box")


def cylinder(c, radius, half_h, rr=0.0, R=None, tag=None):
    """Capped cylinder along local Z with rounded edges (rr)."""
    c = v3(c)
    Rm = None if R is None else np.asarray(R, dtype=np.float64)

    def fn(p):
        q = p - c
        if Rm is not None:
            q = q @ Rm
        wx = np.sqrt(q[..., 0] ** 2 + q[..., 1] ** 2) - (radius - rr)
        wy = np.abs(q[..., 2]) - (half_h - rr)
        return (np.minimum(np.maximum(wx, wy), 0.0) + np.sqrt(np.maximum(wx, 0) ** 2 + np.maximum(wy, 0) ** 2)
                - rr)
    return Prim(fn, tag, "cylinder")


def torus(c, R_major, r_minor, R=None, tag=None):
    """Torus in the local XY plane (axis = local Z)."""
    c = v3(c)
    Rm = None if R is None else np.asarray(R, dtype=np.float64)

    def fn(p):
        q = p - c
        if Rm is not None:
            q = q @ Rm
        qxy = np.sqrt(q[..., 0] ** 2 + q[..., 1] ** 2) - R_major
        return np.sqrt(qxy * qxy + q[..., 2] ** 2) - r_minor
    return Prim(fn, tag, "torus")


def slab(c, normal, half_thick, tag=None):
    """Infinite slab around a plane (use intersect to bound it)."""
    c, n = v3(c), v3(normal)
    n = n / np.linalg.norm(n)
    return Prim(lambda p: np.abs((p - c) @ n) - half_thick, tag, "slab")


def halfspace(c, normal, tag=None):
    """Negative on the side opposite the normal (i.e. 'below' the plane)."""
    c, n = v3(c), v3(normal)
    n = n / np.linalg.norm(n)
    return Prim(lambda p: (p - c) @ n, tag, "halfspace")


def custom(fn, tag=None, name="custom"):
    return Prim(fn, tag, name)


# ---------------------------------------------------------------- operators

def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


class Part:
    """Ordered CSG list: ('add'|'sub'|'int', prim, k)."""

    def __init__(self, name):
        self.name = name
        self.ops = []

    def add(self, prim, k=0.0):
        self.ops.append(('add', prim, k)); return self

    def sub(self, prim, k=0.0):
        self.ops.append(('sub', prim, k)); return self

    def inter(self, prim, k=0.0):
        self.ops.append(('int', prim, k)); return self

    def eval(self, p):
        d = None
        for op, prim, k in self.ops:
            v = prim(p)
            if d is None:
                d = v if op == 'add' else -v
            elif op == 'add':
                d = smin(d, v, k)
            elif op == 'sub':
                d = smax(d, -v, k)
            else:
                d = smax(d, v, k)
        return d

    __call__ = eval

    def tag_distances(self, p):
        """{tag: min distance over that tag's additive primitives} at points p."""
        out = {}
        for op, prim, k in self.ops:
            if op != 'add' or prim.tag is None:
                continue
            d = prim(p)
            out[prim.tag] = d if prim.tag not in out else np.minimum(out[prim.tag], d)
        return out


# ---------------------------------------------------------------- meshing

def sample_grid(fn, bmin, bmax, h, chunk=2_000_000):
    bmin, bmax = v3(bmin), v3(bmax)
    n = np.ceil((bmax - bmin) / h).astype(int) + 1
    xs = [bmin[i] + np.arange(n[i]) * h for i in range(3)]
    out = np.empty(tuple(n), dtype=F)
    # evaluate slab by slab along x to bound memory
    per = max(1, chunk // (n[1] * n[2]))
    Y, Z = np.meshgrid(xs[1], xs[2], indexing='ij')
    for i0 in range(0, n[0], per):
        i1 = min(n[0], i0 + per)
        X = xs[0][i0:i1][:, None, None] * np.ones((1, n[1], n[2]))
        P = np.stack([X, np.broadcast_to(Y, X.shape), np.broadcast_to(Z, X.shape)], axis=-1)
        out[i0:i1] = fn(P).astype(F)
    return out, bmin


def sample_grid_nb(fn, bmin, bmax, h, block=8, margin=1.6):
    """Narrow-band sampling: evaluate block centres first, then only the blocks near the surface.
    Far blocks get their centre value (right sign, roughly right magnitude) - enough for meshing."""
    bmin, bmax = v3(bmin), v3(bmax)
    n = np.ceil((bmax - bmin) / h).astype(int) + 1
    nb = (n + block - 1) // block
    n = nb * block
    centers = np.stack(np.meshgrid(*[bmin[i] + (np.arange(nb[i]) * block + (block - 1) * 0.5) * h
                                     for i in range(3)], indexing='ij'), axis=-1).reshape(-1, 3)
    dc = fn(centers)
    half_diag = 0.5 * math.sqrt(3) * (block - 1) * h
    near = np.abs(dc) < half_diag * margin + 2 * h
    out = np.repeat(np.repeat(np.repeat(dc.reshape(tuple(nb)).astype(F), block, 0), block, 1), block, 2)
    idx = np.nonzero(near)[0]
    if len(idx):
        bi = np.stack(np.unravel_index(idx, tuple(nb)), axis=1)          # (k,3) block indices
        off = np.stack(np.meshgrid(*[np.arange(block)] * 3, indexing='ij'), axis=-1).reshape(-1, 3)
        per = max(1, 1_500_000 // len(off))
        for s0 in range(0, len(bi), per):
            b = bi[s0:s0 + per]
            vox = (b[:, None, :] * block + off[None, :, :]).reshape(-1, 3)
            P = bmin + vox * h
            vals = fn(P).astype(F)
            out[vox[:, 0], vox[:, 1], vox[:, 2]] = vals
    return out, bmin


def grad(fn, p, eps=2e-4):
    g = np.zeros_like(p)
    for i in range(3):
        d = np.zeros(3); d[i] = eps
        g[:, i] = (fn(p + d) - fn(p - d)) / (2 * eps)
    return g


def project(fn, p, iters=3, max_step=None):
    for _ in range(iters):
        d = fn(p)
        g = grad(fn, p)
        gg = np.maximum(np.einsum('ij,ij->i', g, g), 1e-12)
        step = (d / gg)[:, None] * g
        if max_step is not None:
            L = _norm(step)
            s = np.minimum(1.0, max_step / np.maximum(L, 1e-12))
            step = step * s[:, None]
        p = p - step
    return p


def mesh_from_sdf(fn, bmin, bmax, h, project_iters=3, adaptivity=0.0):
    """Returns (verts (N,3) float64, quads (M,4) int) with outward-facing winding."""
    import openvdb as vdb
    grid, origin = sample_grid_nb(fn, bmin, bmax, h)
    # make sure the boundary is outside (closed surface)
    grid[0, :, :] = np.maximum(grid[0, :, :], h); grid[-1, :, :] = np.maximum(grid[-1, :, :], h)
    grid[:, 0, :] = np.maximum(grid[:, 0, :], h); grid[:, -1, :] = np.maximum(grid[:, -1, :], h)
    grid[:, :, 0] = np.maximum(grid[:, :, 0], h); grid[:, :, -1] = np.maximum(grid[:, :, -1], h)
    g = vdb.FloatGrid(background=float(h * 3))
    g.copyFromArray(grid, ijk=(0, 0, 0))
    pts, quads = g.convertToQuads(0.0)
    pts = np.asarray(pts, dtype=np.float64) * h + origin
    quads = np.asarray(quads, dtype=np.int64)
    if project_iters:
        pts = project(fn, pts, project_iters, max_step=h)
    # orientation: VDB emits quads whose normals point toward increasing values (outside); verify
    if len(quads):
        a, b, c = pts[quads[:, 0]], pts[quads[:, 1]], pts[quads[:, 2]]
        n = np.cross(b - a, c - a)
        cen = (a + c) * 0.5
        gdir = grad(fn, cen)
        if np.einsum('ij,ij->i', n, gdir).mean() < 0:
            quads = quads[:, ::-1].copy()
    return pts, quads


def laplacian_smooth(verts, quads, iters=1, lam=0.5, pin=None):
    """Simple umbrella smoothing on a quad mesh (pin: bool mask of verts to keep)."""
    n = len(verts)
    e = np.concatenate([quads[:, [0, 1]], quads[:, [1, 2]], quads[:, [2, 3]], quads[:, [3, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    v = verts.copy()
    deg = np.bincount(e[:, 0], minlength=n).astype(np.float64)
    deg[deg == 0] = 1
    for _ in range(iters):
        acc = np.zeros_like(v)
        np.add.at(acc, e[:, 0], v[e[:, 1]])
        avg = acc / deg[:, None]
        nv = v + lam * (avg - v)
        if pin is not None:
            nv[pin] = v[pin]
        v = nv
    return v

"""Glacier set + snow-bridge collapse (shots 01, 02, 07-10) -> ~/summit-assets/film/blend/glacier.blend

    film/scripts/bl -b --factory-startup -P film/scripts/assets/glacier.py [-- --preview [names]] [--nosim]

Set frame: metres, Z up, origin = centre of the small triangular stone at snow level. Rust walks uphill +Y.
Collections
  Glacier    Snow_Ground, Snow_DetourClean / Snow_DetourPrints (swap: prints of the detour exist only
             from shot 09 on), Stone, rocks
  Crevasse   ice walls (Ice_Near, Ice_Far), Snow_Rim (cut snow around the hole), Snow_CoverUnder, icicles
  Bridge     Bridge_Intact (frames 1..REL0-1), Bridge_Piece_* (baked collapse, keyframes), Powder_*
             (volume puffs), Spray (procedural falling grains, geometry nodes, frame driven)
  GlacierBG  real terrain (Rothorn shoulder, NE of the Matterhorn), sea of clouds, Sun
World "WK_GlacierSky" (physical sky). Frame range 1..60 = shot 10 (the collapse starts at REL0 = 7).
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldkit as W  # noqa: E402
C = W.C

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(W.BLEND, "glacier.blend")

# ---------------------------------------------------------------- layout (see LAYOUT.md)
VANTAGE = (13833.0, 10740.0, 3030.0)   # terrain coords of the set origin (Rothorn shoulder, 3030 m)
AZ = 222.0                            # real azimuth of local +Y (Matterhorn ~23 deg right of +Y)
SUN_ELEV, SUN_ROT = 10.0, 71.0        # sun toward (+X, +0.35Y); late warm light (golden hour on the crest)
SUN_COLOR, SUN_STRENGTH = "#FFD0A0", 44.0
DECK_ALT_G = 3000.0                   # valley clouds 30 m below the set: they show past the snowfield's edge
BC = (1.35, 0.3)                      # bridge centre (stone on its left lip)
BA, BB = 1.30, 0.50                   # bridge half extents: a long narrow slot opening, 2.6 x 1.0 m
SUPER_P = 2.6
SLOT_YC = 0.30                        # crevasse centre line (y), slot along X
SLOT_HW = 0.62                        # half width of the slot at the top of the ice (1.24 m):
                                      # the snow cover overhangs it on both sides (cornices)
COVER_Z = -0.26                       # underside of the snow cover = top of the ice walls
LIP_Z = COVER_Z


def cover_z(y):
    """Underside of the snow cover (top of the ice): 26 cm thick on the near side, 12 cm on the far side."""
    return COVER_Z + 0.14 * W.smoothstep(SLOT_YC - 0.2, SLOT_YC + 0.5, np.asarray(y, float))
SLOT_X0, SLOT_X1 = -4.5, 6.5
SLOT_DEPTH = -25.0                    # never visible: the walls converge and go black
FRAMES = 60
REL0 = 7                              # first frame of the collapse
DECK_Z = DECK_ALT_G - VANTAGE[2]
APPROACH = ((1.2, -6.0), (1.2, -1.3))
HOLE_TOP = None
DETOUR = ((1.75, -1.52), (2.5, -1.35), (3.15, -1.15), (3.6, -0.95), (3.85, -0.25), (3.98, 0.6), (4.0, 1.6))


def softplus(v, k):
    return k * np.logaddexp(0.0, np.asarray(v) / k)


# ---------------------------------------------------------------- bridge outline + ground height
def _wob(th):
    c, sn = np.cos(th), np.sin(th)
    return (0.9 * W.fbm(c * 1.3 + 5.0, sn * 1.3 - 2.0, 3, seed=77)
            + 0.55 * W.fbm(c * 4.5 + 1.0, sn * 4.5 + 3.0, 2, seed=78)
            - 0.75 * np.abs(W.perlin(c * 8.0 + 9.0, sn * 8.0 - 4.0, 79))
            - 0.35 * np.abs(W.perlin(c * 17.0 - 3.0, sn * 17.0 + 6.0, 80)))


def bridge_dnorm(x, y):
    dx = (np.asarray(x) - BC[0]) / BA
    dy = (np.asarray(y) - BC[1]) / BB
    rho = (np.abs(dx) ** SUPER_P + np.abs(dy) ** SUPER_P) ** (1.0 / SUPER_P)
    th = np.arctan2(dy, dx)
    return rho / (1.0 + 0.10 * _wob(th))


def bridge_din(x, y):
    """~signed distance inside the bridge outline (m), positive inside."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    dn = np.maximum(bridge_dnorm(x, y), 1e-6)
    v = np.hypot(x - BC[0], y - BC[1])
    rb = np.where(dn > 1e-5, v / dn, min(BA, BB))
    return rb * (1.0 - dn)


def _base(x, y):
    r = np.hypot(x, y)
    z = 0.030 * softplus(x - 8.0, 5.0) + 0.018 * softplus(y - 6.0, 5.0)
    z = z - 0.022 * softplus(-x - 10.0, 6.0)
    u = (y - x) * 0.7071
    z = z - 0.38 * softplus(u - 42.0, 14.0)
    z = z - 0.30 * softplus(-y - 30.0, 12.0)
    z = z - 0.45 * softplus(r - 240.0, 45.0)
    return z


_B00 = None


def ground_height(x, y, sag=True):
    global _B00
    if _B00 is None:
        _B00 = float(_base(np.array(0.0), np.array(0.0)))
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    r = np.hypot(x, y)
    z = _base(x, y) - _B00
    a = 0.006 + 0.10 * W.smoothstep(7.0, 30.0, r) + 1.6 * W.smoothstep(30.0, 220.0, r)
    n = (W.fbm(x / 7.0, y / 7.0, 3, seed=31) * 0.6 + W.fbm(x / 30.0, y / 30.0, 3, seed=32)
         + W.fbm(x / 2.2, y / 2.2, 2, seed=33) * 0.25)
    z = z + a * n
    sa = W.fbm(x / 1.8, y / 0.32, 3, seed=34)                  # sastrugi along X (wind from +X)
    z = z + (0.007 + 0.05 * W.smoothstep(6.0, 40.0, r)) * sa
    rs2 = x ** 2 + y ** 2                                          # drift around the stone
    z = z + 0.035 * np.exp(-rs2 / 0.05) + 0.016 * np.exp(-((x + 0.32) / 0.30) ** 2 - (y / 0.11) ** 2) \
        - 0.010 * np.exp(-((x - 0.26) / 0.10) ** 2 - (y / 0.18) ** 2)
    if sag:
        z = z - 0.032 * W.smoothstep(-0.32, 0.42, bridge_din(x, y))
    return z


def _steps(path, stride=0.30, lateral=0.085, start_left=True):
    """Footprint centres + headings along a polyline."""
    pts = np.array(path, float)
    seg = np.diff(pts, axis=0)
    L = np.hypot(seg[:, 0], seg[:, 1])
    total = L.sum()
    out = []
    s, k = 0.0, 0
    while s <= total:
        i = min(np.searchsorted(np.cumsum(L), s), len(L) - 1)
        s0 = np.cumsum(L)[i] - L[i]
        t = (s - s0) / L[i]
        p = pts[i] + seg[i] * t
        d = seg[i] / L[i]
        nrm = np.array([d[1], -d[0]])
        side = 1 if (k % 2 == 0) == start_left else -1
        out.append((p - nrm * lateral * side, math.atan2(d[0], d[1])))
        s += stride
        k += 1
    return out


def prints_dz(x, y, steps, depth=0.010):
    dz = np.zeros_like(x)
    for (c, head) in steps:
        cx, cy = c
        m = (np.abs(x - cx) < 0.25) & (np.abs(y - cy) < 0.25)
        if not m.any():
            continue
        lx = (x[m] - cx) * math.cos(head) - (y[m] - cy) * math.sin(head)
        ly = (x[m] - cx) * math.sin(head) + (y[m] - cy) * math.cos(head)
        e = np.sqrt((lx / 0.05) ** 2 + (ly / 0.095) ** 2)
        d = -depth * (1.0 - W.smoothstep(0.45, 1.05, e)) + 0.004 * np.exp(-((e - 1.15) / 0.16) ** 2)
        dz[m] = dz[m] + d
    return dz


def patch_mask(x, y):
    return ((x > 1.55) & (x < 5.4) & (y > -2.3) & (y < -0.75)) | \
           ((x > 2.75) & (x < 5.4) & (y > -0.75) & (y < 2.2))


# ---------------------------------------------------------------- ground, patches, plug
def build_ground(colls, mats):
    t0 = time.time()
    xs = W.geometric_axis(-3.0, 6.0, 0.02, -700.0, 700.0, 1.05)
    ys = W.geometric_axis(-7.5, 4.5, 0.02, -700.0, 700.0, 1.05)
    X, Y = np.meshgrid(xs, ys)
    ny, nx = X.shape
    Z = ground_height(X, Y)
    app = _steps(APPROACH)
    Z = Z + prints_dz(X, Y, app)
    FX = 0.25 * (X[:-1, :-1] + X[:-1, 1:] + X[1:, 1:] + X[1:, :-1])
    FY = 0.25 * (Y[:-1, :-1] + Y[:-1, 1:] + Y[1:, 1:] + Y[1:, :-1])
    bridge_f = bridge_dnorm(FX, FY) < 1.0
    # remove diagonal-only contacts (pinch vertices) so the plug and the hole stay manifold
    for _ in range(6):
        a, b_, c, d = bridge_f[:-1, :-1], bridge_f[:-1, 1:], bridge_f[1:, :-1], bridge_f[1:, 1:]
        diag = (a & d & ~b_ & ~c) | (b_ & c & ~a & ~d)
        if not diag.any():
            break
        ii, jj = np.nonzero(diag)
        bridge_f[ii, jj] = True
        bridge_f[ii, jj + 1] = True
        bridge_f[ii + 1, jj] = True
        bridge_f[ii + 1, jj + 1] = True
    patch_f = patch_mask(FX, FY) & ~bridge_f
    quads = W.grid_faces(ny, nx)
    bf, pf = bridge_f.ravel(), patch_f.ravel()
    co = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)

    def mk(name, faceset, coll, cof=co):
        c2, q2, used = W.compact(cof, quads[faceset])
        me = W.mesh_from_arrays(name, c2, q2)
        W.set_point_attr(me, "rest", c2)
        me.materials.append(mats['snow'])
        return W.new_object(name, me, coll), used

    ground, _ = mk("Snow_Ground", ~bf & ~pf, colls['Glacier'])
    pa, used_p = mk("Snow_DetourClean", pf, colls['Glacier'])
    cob = co.copy()
    det = _steps(DETOUR, stride=0.29, lateral=0.08)
    inner = patch_mask(cob[:, 0], cob[:, 1])
    cob[inner, 2] += prints_dz(cob[inner, 0], cob[inner, 1], det)
    pb, _ = mk("Snow_DetourPrints", pf, colls['Glacier'], cob)
    pb.hide_render = True
    pb.hide_viewport = True
    # plug (bridge) top: the same grid faces
    c2, q2, used = W.compact(co, quads[bf])
    global HOLE_TOP
    HOLE_TOP = (c2, q2)
    print(f"[glacier] ground {len(ground.data.vertices)} verts, bridge top {len(q2)} faces "
          f"{time.time() - t0:.1f}s", flush=True)
    return c2, q2


def plug_bottom(x, y, ztop):
    din = bridge_din(x, y)
    zb = cover_z(y) + 0.01 + 0.05 * W.smoothstep(0.0, 0.35, din) \
        + 0.02 * W.fbm(x / 0.25, y / 0.25, 2, seed=91) * W.smoothstep(0.0, 0.1, din)
    return np.minimum(zb, ztop - 0.10)


def plug_bmesh(top_co, top_q):
    """Closed plug: top grid + bottom copy + side walls along the boundary. Material 0 = top."""
    n = len(top_co)
    zb = plug_bottom(top_co[:, 0], top_co[:, 1], top_co[:, 2])
    bot = top_co.copy()
    bot[:, 2] = zb
    bm = bmesh.new()
    vt = [bm.verts.new(c) for c in top_co]
    vb = [bm.verts.new(c) for c in bot]
    for q in top_q:
        f = bm.faces.new([vt[i] for i in q])
        f.material_index = 0
    for q in top_q:
        f = bm.faces.new([vb[i] for i in q[::-1]])
        f.material_index = 1
    vmap = {v: i for i, v in enumerate(vt)}
    # boundary edges of the top grid -> side quads
    for e in list(bm.edges):
        if len(e.link_faces) == 1 and e.verts[0] in vmap and e.verts[1] in vmap:
            f0 = e.link_faces[0]
            loop = [l for l in f0.loops if l.edge == e][0]
            i0, i1 = vmap[loop.vert], vmap[loop.link_loop_next.vert]
            f = bm.faces.new([vt[i1], vt[i0], vb[i0], vb[i1]])
            f.material_index = 1
    bm.verts.index_update()
    return bm


def mark_sharp(bm, angle=0.7):
    for e in bm.edges:
        if len(e.link_faces) == 2:
            f1, f2 = e.link_faces
            if f1.material_index != f2.material_index or f1.normal.angle(f2.normal, 0) > angle:
                e.smooth = False


def bm_to_object(name, bm, coll, mats, rest=True, origin=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    for m in mats:
        me.materials.append(m)
    me.shade_smooth()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    if rest:
        W.set_point_attr(me, "rest", co)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if origin is not None:
        me.transform(Matrix.Translation(-Vector(origin)))
        ob.location = origin
    return ob


def poisson_seeds(rng):
    """Seeds inside the outline: small blocks along the near lip, big slabs across the span."""
    pts = []
    tries = 0
    while tries < 40000 and len(pts) < 110:
        tries += 1
        x = rng.uniform(BC[0] - BA, BC[0] + BA)
        y = rng.uniform(BC[1] - BB, BC[1] + BB)
        if bridge_dnorm(x, y) > 0.97:
            continue
        rel = (y - (BC[1] - BB)) / (2 * BB)        # 0 near lip .. 1 far lip
        dmin = 0.13 if rel < 0.25 else (0.27 if rel < 0.75 else 0.22)
        if all(math.hypot(x - a, y - b) > min(dmin, dm) for (a, b, dm) in pts):
            pts.append((x, y, dmin))
    return np.array([(a, b) for a, b, _ in pts])


def fracture(top_co, top_q, colls, mats):
    rng = np.random.default_rng(1234)
    seeds = poisson_seeds(rng)
    template = plug_bmesh(top_co, top_q)
    # intact plug (shown before the collapse)
    bmi = template.copy()
    mark_sharp(bmi)
    intact = bm_to_object("Bridge_Intact", bmi, colls['Bridge'], [mats['snow'], mats['section']])
    bmi.free()
    # static twin for every shot before the collapse (no animation)
    static = bpy.data.objects.new("Bridge_Static", intact.data)
    colls['BridgeIntact'].objects.link(static)
    tilt = rng.uniform(-0.18, 0.18, size=(len(seeds), len(seeds)))
    pieces = []
    for i, s in enumerate(seeds):
        bm = template.copy()
        for j, t in enumerate(seeds):
            if j == i:
                continue
            d = t - s
            if math.hypot(*d) > 1.5:
                continue
            tz = tilt[min(i, j), max(i, j)] * (1 if i < j else -1)
            no = Vector((d[0], d[1], tz)).normalized()
            mid = Vector(((s[0] + t[0]) / 2, (s[1] + t[1]) / 2, -0.2))
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=mid, plane_no=no,
                                         clear_outer=True)
            cut = [e for e in res['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
            if cut:
                fill = bmesh.ops.holes_fill(bm, edges=cut, sides=0)
                for f in fill['faces']:
                    f.material_index = 1
        if len(bm.verts) < 8:
            bm.free()
            continue
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mark_sharp(bm)
        vol = bm.calc_volume(signed=False)
        cen = np.mean([v.co[:] for v in bm.verts], axis=0)
        ob = bm_to_object(f"Bridge_Piece_{len(pieces):02d}", bm, colls['Bridge'],
                          [mats['snow'], mats['section']], origin=cen)
        ob["volume"] = vol
        ob["seed_xy"] = (float(s[0]), float(s[1]))
        bm.free()
        pieces.append(ob)
    template.free()
    print(f"[glacier] fractured into {len(pieces)} pieces", flush=True)
    return intact, pieces


# ---------------------------------------------------------------- crevasse
def slot_hw(x):
    taper = W.smoothstep(SLOT_X0, SLOT_X0 + 1.5, x) * W.smoothstep(SLOT_X1, SLOT_X1 - 1.5, x)
    return (SLOT_HW + 0.06 * W.fbm(x / 1.3, 0.3, 2, seed=51)) * np.maximum(taper, 0.0)


def slot_yc(x):
    return SLOT_YC + 0.05 * np.sin(x * 0.9 + 0.4)


def wall_y(side, X, Z):
    """Ice wall position. Near wall (-1): a little undercut, then slowly converging. Far wall (+1):
    leans toward the camera side over the first ~2 m so it faces up into the light of the opening."""
    d = np.maximum(cover_z(slot_yc(X) + side * slot_hw(X)) - Z, 0.0)
    hw0 = slot_hw(X)
    # bell-shaped below the cornices (the walls recede, the opening looks black-blue inside), then a
    # slow V that nearly closes 25 m down
    if side < 0:
        hw = hw0 * (1.0 + 0.22 * W.smoothstep(0.0, 1.5, d)) - 0.030 * d
    else:   # far wall: ~vertical for 0.4 m (catches the light under the thin lip), then recedes
        hw = hw0 * (1.0 - 0.05 * W.smoothstep(0.0, 0.3, d) + 0.5 * W.smoothstep(0.35, 2.4, d)) - 0.030 * d
    n1 = W.fbm(X / 0.9, Z / 1.4 + side * 7.0, 3, seed=60 + side)
    n2 = W.fbm(X / 0.22, Z / 0.3 + side * 3.0, 2, seed=62 + side)
    hw = hw + (0.06 * n1 + 0.015 * n2) * W.smoothstep(0.0, 0.1, hw0)
    yc = slot_yc(X)
    y = yc + side * hw
    # keep the walls apart (never cross)
    if side > 0:
        ynear = yc - (hw0 * (1.0 + 0.22 * W.smoothstep(0.0, 1.5, d)) - 0.030 * d)
        y = np.maximum(y, ynear + 0.05)
    return y


def _rim_loop():
    """Boundary edges of the hole (from the bridge top grid) as (a, b) vertex index pairs."""
    tco, tq = HOLE_TOP
    edges = {}
    for q in tq:
        for k in range(4):
            a, b_ = int(q[k]), int(q[(k + 1) % 4])
            key = (min(a, b_), max(a, b_))
            edges[key] = None if key in edges else (a, b_)
    return tco, [v for v in edges.values() if v is not None]


def build_crevasse(colls, mats):
    xs = np.arange(SLOT_X0, SLOT_X1 + 1e-6, 0.03)
    zs = [COVER_Z + 0.2]
    dz = 0.02
    while zs[-1] > SLOT_DEPTH:
        zs.append(zs[-1] - dz)
        dz = min(dz * 1.04, 0.5)
    zs = np.array(zs)
    for side, name in ((-1, "Ice_Near"), (1, "Ice_Far")):
        Xg, Zg = np.meshgrid(xs, zs)
        ztop = cover_z(slot_yc(Xg) + side * slot_hw(Xg)) + 0.05
        Zg = np.minimum(Zg, ztop)
        Yg = wall_y(side, Xg, Zg)
        Xa, Ya, Za = Xg, Yg, Zg
        if side > 0:
            Xa, Ya, Za = Xa[:, ::-1], Ya[:, ::-1], Za[:, ::-1]
        me, _ = W.grid_mesh(name, Xa, Ya, Za)
        co = np.stack([Xa.ravel(), Ya.ravel(), Za.ravel()], 1)
        W.set_point_attr(me, "rest", co)
        me.materials.append(mats['ice'])
        W.new_object(name, me, colls['Crevasse'])
    # cut snow around the hole: from the surface down to the cover underside, undercut (the cornice
    # overhangs the slot), jagged
    tco, bnd = _rim_loop()
    bverts = sorted({i for e in bnd for i in e})
    rows = 12
    vid, pts = {}, []
    for i in bverts:
        x, y, z = tco[i]
        rad = np.array([(x - BC[0]) / BA, (y - BC[1]) / BB])
        rad /= max(np.linalg.norm(rad), 1e-6)
        zb = float(cover_z(y)) - 0.02 + 0.02 * float(W.fbm(np.array(x * 3), np.array(y * 3), 2, seed=70))
        for r in range(rows):
            t = r / (rows - 1)
            jag = float(W.fbm(np.array(x * 13 + t * 6), np.array(y * 13 - t * 4), 3, seed=71))
            und = 0.07 * math.sin(math.pi * 0.5 * t) ** 1.5 + 0.035 * jag * min(1.0, t * 5)
            vid[(i, r)] = len(pts)
            pts.append((x + rad[0] * und, y + rad[1] * und, z * (1 - t) + zb * t))
    quads = []
    for (a, b_) in bnd:
        for r in range(rows - 1):
            quads.append((vid[(b_, r)], vid[(a, r)], vid[(a, r + 1)], vid[(b_, r + 1)]))
    pts = np.array(pts)
    me = W.mesh_from_arrays("Snow_Rim", pts, np.array(quads))
    W.set_point_attr(me, "rest", pts)
    me.materials.append(mats['section'])
    W.new_object("Snow_Rim", me, colls['Crevasse'])
    me.update()
    flip = 0
    for pol in me.polygons[:300]:
        out = np.array([pol.center.x - BC[0], pol.center.y - BC[1]])
        flip += 1 if out.dot([pol.normal.x, pol.normal.y]) > 0 else -1
    if flip > 0:
        me.flip_normals()
    # underside of the snow cover over the slot, facing down (cornices + the covered slot)
    xs2 = np.arange(SLOT_X0 - 0.2, SLOT_X1 + 0.2, 0.035)
    vs = np.linspace(-1, 1, 51)
    Xu, Vu = np.meshgrid(xs2, vs)
    Yu = slot_yc(Xu) + Vu * (slot_hw(Xu) + 0.30)
    Zu = cover_z(Yu) - 0.03 + 0.03 * W.fbm(Xu / 0.35, Yu / 0.35, 3, seed=72) \
        - 0.06 * (1 - Vu ** 2) * W.smoothstep(0.0, 0.3, slot_hw(Xu))
    FXu = 0.25 * (Xu[:-1, :-1] + Xu[:-1, 1:] + Xu[1:, 1:] + Xu[1:, :-1])
    FYu = 0.25 * (Yu[:-1, :-1] + Yu[:-1, 1:] + Yu[1:, 1:] + Yu[1:, :-1])
    keep = bridge_dnorm(FXu, FYu) > 1.08
    me, _ = W.grid_mesh("Snow_CoverUnder", Xu, Yu, Zu, keep=keep)
    me.flip_normals()
    cu = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", cu)
    W.set_point_attr(me, "rest", cu.reshape(-1, 3))
    me.materials.append(mats['section'])
    W.new_object("Snow_CoverUnder", me, colls['Crevasse'])
    # icicles and rime cones under the cornices, densest right below the lip
    rng = np.random.default_rng(5)
    bm = bmesh.new()
    rb = [pts[vid[(i, rows - 1)]] for i in bverts]
    for k in range(170):
        if k < 120:
            px, py, pz = rb[rng.integers(0, len(rb))]
            pz -= 0.005
        else:
            px = rng.uniform(BC[0] - BA * 1.3, BC[0] + BA * 1.3)
            sd = rng.choice([-1, 1])
            py = float(wall_y(sd, np.array(px), np.array(COVER_Z - 0.02))) - sd * 0.01
            pz = COVER_Z - 0.01
        L = rng.uniform(0.03, 0.12) * (2.6 if rng.random() < 0.15 else 1.0)
        r = rng.uniform(0.005, 0.014) * (1.5 if L > 0.2 else 1.0)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=r, radius2=0.0006, depth=L,
                              matrix=Matrix.Translation((px, py, pz - L / 2)) @ Matrix.Rotation(math.pi, 4, 'X'))
    me = bpy.data.meshes.new("Icicles")
    bm.to_mesh(me)
    bm.free()
    cu = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", cu)
    W.set_point_attr(me, "rest", cu.reshape(-1, 3))
    me.materials.append(mats['icicle'])
    me.shade_smooth()
    W.new_object("Icicles", me, colls['Crevasse'])


# ---------------------------------------------------------------- stone + rocks
def build_stone(colls, mats):
    rng = np.random.default_rng(8)
    pts = [(0.015, 0.01, 0.215)]
    for k, a in enumerate((math.radians(25), math.radians(150), math.radians(268))):
        rr = 0.165 + rng.uniform(-0.015, 0.015)
        pts.append((rr * math.cos(a), rr * math.sin(a), -0.09))
        pts.append((rr * 0.93 * math.cos(a + 0.12), rr * 0.93 * math.sin(a + 0.12), -0.02))
    for _ in range(14):
        a = rng.uniform(0, 2 * math.pi)
        h = rng.uniform(-0.08, 0.17)
        rr = 0.15 * (1 - (h + 0.08) / 0.32) * rng.uniform(0.75, 0.98)
        pts.append((rr * math.cos(a), rr * math.sin(a), h))
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(3):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    for v in bm.verts:
        c = v.co
        n = W.perlin(np.array(c.x * 30 + c.z * 9), np.array(c.y * 30 - c.z * 5), 3)
        n2 = W.perlin(np.array(c.x * 90), np.array(c.y * 90 + c.z * 40), 4)
        v.co += c.normalized() * float(0.004 * n + 0.0012 * n2) if c.length > 0 else Vector()
    me = bpy.data.meshes.new("Stone")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mats['stone'])
    ob = W.new_object("Stone", me, colls['Glacier'])
    ob.rotation_euler = (0.0, 0.0, math.radians(-12))
    return ob


ROCKS = [  # (x, y, size, seed, buried fraction)
    (-2.6, 5.2, 0.22, 1, 0.45), (6.8, 4.1, 0.35, 2, 0.5), (-4.5, -3.8, 0.18, 3, 0.4),
    (9.5, 12.0, 0.6, 4, 0.5), (14.0, 6.5, 1.1, 5, 0.45), (-9.0, 16.0, 0.8, 6, 0.5),
    (22.0, 18.0, 1.6, 7, 0.4), (27.0, 26.0, 2.6, 8, 0.4), (31.0, 14.0, 1.2, 9, 0.45),
    (36.0, 33.0, 3.8, 10, 0.35), (44.0, 21.0, 2.2, 11, 0.4), (52.0, 40.0, 5.5, 12, 0.35),
    (60.0, 28.0, 3.0, 13, 0.4), (70.0, 55.0, 7.0, 14, 0.35), (85.0, 38.0, 4.5, 15, 0.4),
    (-30.0, 48.0, 2.4, 16, 0.45), (-18.0, 70.0, 3.5, 17, 0.4), (105.0, 70.0, 9.0, 18, 0.35),
    (40.0, 95.0, 6.0, 19, 0.4), (130.0, 110.0, 12.0, 20, 0.35), (-55.0, 25.0, 3.0, 21, 0.45),
    (18.0, -14.0, 1.4, 22, 0.45), (-14.0, -20.0, 2.0, 23, 0.45), (160.0, 40.0, 14.0, 24, 0.35),
]


def build_rocks(colls, mats):
    obs = []
    for (x, y, s, seed, bur) in ROCKS:
        rng = np.random.default_rng(seed)
        size = (s * rng.uniform(0.8, 1.3), s * rng.uniform(0.7, 1.1), s * rng.uniform(0.45, 0.8))
        me = W.make_rock(f"Rock_{seed:02d}", size=size, seed=seed, noise_amp=0.07)
        me.materials.append(mats['rock'])
        ob = W.new_object(f"Rock_{seed:02d}", me, colls['Glacier'])
        z = float(ground_height(np.array(x), np.array(y)))
        ob.location = (x, y, z - size[2] * bur * 0.9)
        ob.rotation_euler = (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rng.uniform(0, 6.28))
        obs.append(ob)
    return obs


# ---------------------------------------------------------------- materials
def ice_material():
    m, b = W.new_mat("WK_CrevasseIce")
    p = W.attr(b, "rest")
    px, py, pz = b.sep(p)
    cz = b.add(COVER_Z, b.mul(b.sstep(py, SLOT_YC - 0.2, SLOT_YC + 0.5), 0.14))
    depth = b.mul(b.sub(pz, cz), -1.0)
    wob = b.noise(p, 0.8, 3.0, 0.55)['Fac']
    zz = b.add(pz, b.mul(b.sub(wob, 0.5), 0.35))
    band1 = b.math('SINE', b.mul(zz, 7.3))
    band2 = b.math('SINE', b.mul(zz, 23.0))
    dirt = b.sstep(b.math('SINE', b.mul(zz, 2.9)), 0.965, 0.995)
    bubbly = b.sstep(b.add(b.mul(band1, 0.6), b.mul(band2, 0.4)), 0.15, 0.75)
    glow = b.mul(b.math('EXPONENT', b.div(depth, -0.35)), b.sstep(depth, -0.05, 0.08))
    base = b.mix(bubbly, (0.02, 0.26, 0.50), (0.22, 0.52, 0.72))
    base = b.mix(b.mul(dirt, 0.5), base, (0.10, 0.12, 0.14))
    deep = b.sstep(depth, 0.12, 1.6)
    base = b.mix(deep, base, (0.002, 0.012, 0.035))
    # rime / hoar frost feathers just under the cornice
    rime = b.mul(b.sstep(b.noise(p, 22.0, 4.0, 0.7)['Fac'], 0.5, 0.62), b.sstep(depth, 0.35, 0.05))
    base = b.mix(b.mul(rime, 0.85), base, (0.80, 0.86, 0.92))
    n1 = b.noise(p, 3.0, 4.0, 0.55)['Fac']
    n2 = b.voronoi(p, 9.0, 'SMOOTH_F1')['Distance']
    rn = b.noise(p, 60.0, 3.0, 0.6)['Fac']
    nb = b.bump(b.add(b.add(n1, b.mul(n2, 0.5)), b.mul(b.mul(rn, rime), 0.6)), strength=0.3, distance=0.03)
    ice = b.principled(Base_Color=base, Roughness=b.mixf(b.math('MAXIMUM', bubbly, rime), 0.06, 0.4), Normal=nb)
    ice.inputs['IOR'].default_value = 1.31
    ice.inputs['Subsurface Weight'].default_value = 1.0
    ice.inputs['Subsurface Radius'].default_value = (0.08, 0.45, 1.3)
    ice.inputs['Subsurface Scale'].default_value = 0.35
    ice.inputs['Coat Weight'].default_value = 0.6
    ice.inputs['Coat Roughness'].default_value = 0.05
    ice.subsurface_method = 'RANDOM_WALK'
    # light transmitted through the snow cover: cyan-blue glow right below the lip, gone by ~1.5 m
    ice.inputs['Emission Color'].default_value = (0.04, 0.42, 1.0, 1.0)
    b.link(b.mul(b.mul(glow, b.mixf(bubbly, 1.5, 0.6)), b.sub(1.0, rime)), ice.inputs['Emission Strength'])
    b.out(ice.outputs[0])
    return m


def icicle_material():
    m, b = W.new_mat("WK_Icicle")
    g = b.principled(Base_Color=(0.8, 0.9, 1.0), Roughness=0.05)
    g.inputs['Transmission Weight'].default_value = 0.9
    g.inputs['IOR'].default_value = 1.31
    g.inputs['Emission Color'].default_value = (0.3, 0.7, 1.0, 1.0)
    g.inputs['Emission Strength'].default_value = 0.15
    b.out(g.outputs[0])
    return m


def stone_material():
    m, b = W.new_mat("WK_Stone")
    tc = b.texcoord()
    p = tc['Object']
    T = W.tex("rock_face_03")
    v = b.mapping(p, rot=(0.3, 1.2, 0.2), scale=(1 / 0.45, 1 / 0.45, 1 / 0.45))
    dif = b.image(T['diff'], v, proj='BOX', blend=0.35)
    dsp = b.image(T['disp'], v, colorspace='Non-Color', proj='BOX', blend=0.35)
    lum = b.N.new('ShaderNodeRGBToBW')
    b.link(dif['Color'], lum.inputs[0])
    grey = b.mix(0.85, dif['Color'], b.comb(lum.outputs[0], lum.outputs[0], lum.outputs[0]))
    col = b.mix(0.5, grey, (0.36, 0.355, 0.34), blend='MULTIPLY')
    col = b.mix(0.35, col, (0.30, 0.30, 0.29))
    stri = b.noise(b.mapping(p, rot=(0.4, 0.0, 0.3), scale=(1.0, 1.0, 14.0)), 9.0, 3.0, 0.6)['Fac']
    col = b.mix(b.mul(b.sstep(stri, 0.55, 0.7), 0.4), col, (0.5, 0.49, 0.47))
    nb = b.bump(b.add(dsp['Color'], b.mul(stri, 0.4)), strength=0.6, distance=0.004)
    st = b.principled(Base_Color=col, Roughness=0.78, Normal=nb)
    # frost / snow dust in the low crevices and on top-facing facets
    nz = b.sep(b.geometry()['Normal'])[2]
    fr = b.mul(b.sstep(nz, 0.55, 0.85), b.sstep(b.noise(p, 40.0, 3.0, 0.6)['Fac'], 0.55, 0.62))
    low = b.sstep(b.mul(b.sep(p)[2], -1.0), -0.02, 0.03)
    fr = b.math('MAXIMUM', fr, b.mul(low, 0.9))
    sn = b.principled(Base_Color=(0.85, 0.87, 0.9), Roughness=0.6)
    sn.inputs['Subsurface Weight'].default_value = 0.4
    sn.inputs['Subsurface Scale'].default_value = 0.01
    ms = b.N.new('ShaderNodeMixShader')
    b.link(fr, ms.inputs[0])
    b.link(st.outputs[0], ms.inputs[1])
    b.link(sn.outputs[0], ms.inputs[2])
    b.out(ms.outputs[0])
    return m


def powder_material():
    m, b = W.new_mat("WK_Powder")
    tc = b.texcoord()
    p = tc['Object']
    a = b.attr('powder', 'OBJECT')['Fac']
    r = b.vmath('LENGTH', p)
    fall = b.sstep(b.sub(1.0, r), 0.0, 0.6)
    sd = b.attr('seed', 'OBJECT')['Fac']
    n = b.noise(b.vmath('ADD', p, b.comb(b.mul(sd, 3.7), b.mul(sd, 1.3), 0.0)), 2.2, 5.0, 0.62, distortion=0.7)['Fac']
    d = b.mul(b.mul(b.sstep(n, 0.45, 0.75), fall), b.mul(a, 9.0))
    vol = b.N.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.98, 0.99, 1.0, 1.0)
    vol.inputs['Anisotropy'].default_value = 0.55
    b.link(d, vol.inputs['Density'])
    b.out(volume=vol.outputs[0])
    return m


def grain_material():
    m, b = W.new_mat("WK_SnowGrain")
    s = b.principled(Base_Color=(0.88, 0.9, 0.94), Roughness=0.5)
    s.inputs['Subsurface Weight'].default_value = 0.3
    s.inputs['Subsurface Scale'].default_value = 0.005
    b.out(s.outputs[0])
    return m


# ---------------------------------------------------------------- collapse
def piece_release_frame(ob):
    x, y = ob["seed_xy"]
    rel = (y - (BC[1] - BB)) / (2 * BB)
    if rel < 0.28:                       # near lip lets go first
        f = REL0 + abs(x - 1.25) * 0.9
    elif rel < 0.72:                     # the span folds
        f = REL0 + 2.5 + abs(x - 1.2) * 1.5
    else:                                # far lip last
        f = REL0 + 5.0 + abs(x - 1.1) * 1.8
    return int(round(f))


def simulate(pieces, intact, colliders):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.frame_set(1)
    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_add()
    rbw = sc.rigidbody_world
    rbw.point_cache.frame_start = 1
    rbw.point_cache.frame_end = FRAMES
    rbw.substeps_per_frame = 30
    rbw.solver_iterations = 30
    rbw.use_split_impulse = True
    for ob in colliders:
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
            bpy.ops.rigidbody.object_add(type='PASSIVE')
    for ob in pieces:
        ob.scale = (0.975, 0.975, 0.975)
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
            bpy.ops.rigidbody.object_add(type='ACTIVE')
    for ob in colliders:
        if ob.name.startswith("COL_Rail"):
            drop = REL0 + 6 if "Near" in ob.name else REL0 + 12
            ob.rigid_body.kinematic = True
            ob.location = (0, 0, 0)
            ob.keyframe_insert('location', frame=drop - 1)
            ob.location = (0, 0, -1.5)
            ob.keyframe_insert('location', frame=drop + 2)
    for ob in colliders:
        ob.rigid_body.type = 'PASSIVE'
        ob.rigid_body.collision_shape = 'MESH'
        ob.rigid_body.friction = 0.9
        ob.rigid_body.restitution = 0.0
        ob.rigid_body.use_margin = True
        ob.rigid_body.collision_margin = 0.002
    for ob in pieces:
        rb = ob.rigid_body
        rb.type = 'ACTIVE'
        rb.collision_shape = 'CONVEX_HULL'
        rb.mass = max(ob["volume"] * 420.0, 0.2)
        rb.friction = 0.5
        rb.restitution = 0.02
        rb.linear_damping = 0.08
        rb.angular_damping = 0.25
        rb.use_margin = True
        rb.collision_margin = 0.001
        f = piece_release_frame(ob)
        ob["release"] = f
        rb.kinematic = True
        ob.keyframe_insert('rigid_body.kinematic', frame=1)
        ob.keyframe_insert('rigid_body.kinematic', frame=f - 1)
        rb.kinematic = False
        ob.keyframe_insert('rigid_body.kinematic', frame=f)
        # the span sags a few cm just before it lets go (kinematic pre-motion)
        x, y = ob["seed_xy"]
        rel = (y - (BC[1] - BB)) / (2 * BB)
        ob["rest_loc"] = tuple(ob.location)
        if 0.32 < rel < 0.68 and f - 1 > REL0:      # middle band only (never pushed into a rail)
            base = ob.location.copy()
            ob["presag"] = 0.035 * (1 - abs(rel - 0.5) * 2)
            ob.keyframe_insert('location', frame=REL0 - 1)
            ob.location = base + Vector((0, 0, -0.035 * (1 - abs(rel - 0.5) * 2)))
            ob.keyframe_insert('location', frame=f - 1)
            ob.location = base
    # record (before its release a piece follows its kinematic keys: rest pose + the pre-sag)
    t0 = time.time()
    rec = {ob.name: [] for ob in pieces}
    for fr in range(1, FRAMES + 1):
        sc.frame_set(fr)
        for ob in pieces:
            if fr < ob["release"]:
                base = Vector(ob["rest_loc"])
                sag = ob.get("presag", 0.0)
                f = ob["release"]
                t = 0.0 if fr <= REL0 - 1 else min(1.0, (fr - (REL0 - 1)) / max(1, (f - 1) - (REL0 - 1)))
                t = t * t * (3 - 2 * t)
                rec[ob.name].append(Matrix.Translation(base + Vector((0, 0, -sag * t))))
            else:
                rec[ob.name].append(ob.matrix_world.copy())
    print(f"[glacier] simulated {FRAMES} frames in {time.time() - t0:.1f}s", flush=True)
    # strip rigid bodies, bake to keyframes
    for ob in pieces + colliders:
        if ob.rigid_body:
            with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
                bpy.ops.rigidbody.object_remove()
    coll_rb = rbw.collection
    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_remove()
    for ob in pieces:
        ob.animation_data_clear()
        ob.scale = (1.0, 1.0, 1.0)
        ob.rotation_mode = 'QUATERNION'
        qprev = None
        for fr, M in enumerate(rec[ob.name], start=1):
            loc, rot, _ = M.decompose()
            if qprev is not None and qprev.dot(rot) < 0:
                rot = -rot
            qprev = rot
            ob.location = loc
            ob.rotation_quaternion = rot
            ob.keyframe_insert('location', frame=fr)
            ob.keyframe_insert('rotation_quaternion', frame=fr)
    if coll_rb is not None and coll_rb.name in bpy.data.collections:
        bpy.data.collections.remove(coll_rb)
    # visibility swap: intact plug until REL0-1, pieces from REL0
    for ob, vis_before in ((intact, True),) + tuple((p, False) for p in pieces):
        for fr, hidden in ((1, not vis_before), (REL0, vis_before)):
            ob.hide_render = hidden
            ob.hide_viewport = hidden
            ob.keyframe_insert('hide_render', frame=fr)
            ob.keyframe_insert('hide_viewport', frame=fr)
    sc.frame_set(1)


def crumble(pieces, mats, voxel=0.014):
    """After the bake: voxel-remesh every piece and push its cut faces into lumps, so the falling
    blocks read as broken snow, not cut sugar. Top facets keep the snow material."""
    t0 = time.time()
    sc = bpy.context.scene
    sc.frame_set(REL0 + 1)
    for ob in pieces:
        ob.hide_viewport = False
        me = ob.data
        mod = ob.modifiers.new("Remesh", 'REMESH')
        mod.mode = 'VOXEL'
        mod.voxel_size = voxel
        mod.use_smooth_shade = True
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = ob.evaluated_get(dg)
        new = bpy.data.meshes.new_from_object(ev)
        ob.modifiers.remove(mod)
        n = len(new.vertices)
        co = np.empty(n * 3, np.float32)
        new.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        nr = np.empty(n * 3, np.float32)
        new.vertices.foreach_get("normal", nr)
        nr = nr.reshape(-1, 3)
        # rest position of the remeshed verts (piece origin at its rest location)
        rest = co + np.array(ob["rest_loc"], np.float32)
        side = 1.0 - W.smoothstep(0.55, 0.85, nr[:, 2])
        lump = W.fbm(rest[:, 0] / 0.06 + rest[:, 2] * 9, rest[:, 1] / 0.06 - rest[:, 2] * 7, 3, seed=401)
        lump2 = W.fbm(rest[:, 0] / 0.02 + rest[:, 2] * 31, rest[:, 1] / 0.02 - rest[:, 2] * 23, 2, seed=402)
        co = co + nr * ((0.016 * lump + 0.004 * lump2) * side)[:, None]
        new.vertices.foreach_set("co", co.ravel())
        W.set_point_attr(new, "rest", rest)
        new.materials.clear()
        new.materials.append(mats['snow'])
        new.materials.append(mats['section'])
        new.update()
        fn = np.empty(len(new.polygons) * 3, np.float32)
        new.polygons.foreach_get("normal", fn)
        fn = fn.reshape(-1, 3)
        new.polygons.foreach_set("material_index", (fn[:, 2] < 0.8).astype(np.int32))
        new.shade_smooth()
        old = ob.data
        ob.data = new
        new.name = ob.name
        bpy.data.meshes.remove(old)
    sc.frame_set(1)
    print(f"[glacier] crumbled {len(pieces)} pieces {time.time() - t0:.1f}s "
          f"({sum(len(o.data.polygons) for o in pieces)} faces)", flush=True)


def make_colliders(colls):
    """Physics-only: ice walls + two thin rails under the near and far edge of the plug, so the
    slabs hinge down over the lips (removed after the bake)."""
    coll = colls['Bridge']
    obs = []
    for name in ("Ice_Near", "Ice_Far"):
        src = bpy.data.objects[name]
        me = src.data.copy()
        me.name = "COL_" + name
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        co[:, 2] = np.minimum(co[:, 2], cover_z(co[:, 1]) - 0.035)
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        ob = bpy.data.objects.new("COL_" + name, me)
        coll.objects.link(ob)
        obs.append(ob)
    tco, bnd = _rim_loop()
    rail_pts = []
    for (a, b_) in bnd:
        x, y, z = tco[a]
        if abs(y - BC[1]) > 0.3:
            rail_pts.append((x, y))
    for nm, sel in (("COL_RailNear", lambda y: y < BC[1]), ("COL_RailFar", lambda y: y > BC[1])):
        bm = bmesh.new()
        for (x, y) in rail_pts:
            if not sel(y):
                continue
            inward = -0.06 if y > BC[1] else 0.06
            zb = float(plug_bottom(np.array(x), np.array(y), np.array(0.0)))
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((x, y + inward * 0.4, zb - 0.040))
                                  @ Matrix.Diagonal((0.05, 0.05, 0.06, 1.0)))
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(nm, me)
        coll.objects.link(ob)
        obs.append(ob)
    return obs


def _puff(colls, mats, name, keys, r0, seed):
    """keys: list of (frame, (x, y, z), radius, density)."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=keys[0][1])
    ob = bpy.context.active_object
    ob.name = name
    for c in ob.users_collection:
        c.objects.unlink(ob)
    colls['Bridge'].objects.link(ob)
    ob.data.materials.append(mats['powder'])
    ob["seed"] = float(seed)
    ob.hide_render = True
    ob.keyframe_insert('hide_render', frame=1)
    ob.hide_render = False
    ob.keyframe_insert('hide_render', frame=max(2, keys[0][0] - 1))
    for (f, loc, rad, dens) in keys:
        ob.location = loc
        ob.scale = (rad, rad * 0.85, rad * 0.75)
        ob["powder"] = dens
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('scale', frame=f)
        ob.keyframe_insert('["powder"]', frame=f)
    return ob


def build_powder(colls, mats):
    """Snow dust: quick puffs where the cracks open, big puffs rising out of the slot after the
    slabs hit the walls (drifting with the wind toward -X), and a thin haze hanging in the low sun."""
    rng = np.random.default_rng(21)
    obs = []
    k = 0
    for (x, y, f0) in ((0.7, -0.12, REL0), (1.45, -0.15, REL0 + 1), (2.2, -0.1, REL0 + 2),
                       (1.0, 0.72, REL0 + 5), (1.9, 0.7, REL0 + 6)):
        obs.append(_puff(colls, mats, f"Powder_{k:02d}", [
            (f0, (x, y, -0.05), 0.08, 0.0), (f0 + 3, (x, y, 0.05), 0.24, 0.9),
            (f0 + 16, (x - 0.12, y, 0.22), 0.40, 0.0)], 0.2, k))
        k += 1
    for (x, y, f0, r) in ((0.8, 0.3, REL0 + 7, 0.5), (1.5, 0.32, REL0 + 9, 0.58), (2.25, 0.27, REL0 + 12, 0.5),
                          (1.15, 0.25, REL0 + 15, 0.62), (0.45, 0.32, REL0 + 19, 0.5), (1.95, 0.3, REL0 + 22, 0.6)):
        dx = rng.uniform(-0.1, 0.1)
        obs.append(_puff(colls, mats, f"Powder_{k:02d}", [
            (f0, (x, y, -0.7), r * 0.35, 0.0), (f0 + 5, (x + dx, y, -0.15), r * 0.85, 0.85),
            (f0 + 14, (x + dx - 0.2, y + 0.05, 0.25), r * 1.15, 0.45),
            (f0 + 32, (x + dx - 0.55, y + 0.12, 0.65), r * 1.6, 0.0)], r, k))
        k += 1
    for (x, y, f0, r) in ((1.05, 0.3, REL0 + 20, 1.15), (1.85, 0.32, REL0 + 28, 1.05)):
        obs.append(_puff(colls, mats, f"Powder_{k:02d}", [
            (f0, (x, y, -0.2), r * 0.6, 0.0), (f0 + 10, (x - 0.1, y, 0.15), r, 0.13),
            (FRAMES + 4, (x - 0.5, y + 0.1, 0.55), r * 1.4, 0.06)], r, k))
        k += 1
    return obs


def build_spray(colls, mats):
    """Snow grains, evaluated ballistically per frame in geometry nodes (no cache, deterministic):
    a burst along the cracks, streams pouring over the lips, fine dust hanging in the sun."""
    rng = np.random.default_rng(33)
    tco, bnd = _rim_loop()
    lip = np.array([tco[a] for (a, b_) in bnd])
    P0, V0, T0, GF, LIFE, SIZE = [], [], [], [], [], []

    def add(p, v, t, g, life, size):
        P0.append(p); V0.append(v); T0.append(t); GF.append(g); LIFE.append(life); SIZE.append(size)
    # 1) burst when the bridge cracks (from the plug area)
    for _ in range(1100):
        th = rng.uniform(0, 2 * np.pi)
        rr = np.sqrt(rng.uniform(0.0, 1.0))
        x, y = BC[0] + BA * rr * np.cos(th), BC[1] + BB * rr * np.sin(th)
        z = float(ground_height(np.array(x), np.array(y))) - rng.uniform(0.0, 0.2)
        add((x, y, z), (rng.normal(0, 0.3), rng.normal(0, 0.3), rng.uniform(-0.3, 0.9)),
            rng.uniform(REL0, REL0 + 10), 1.0, 2.5, rng.uniform(0.002, 0.007))
    # 2) streams of loose snow pouring over the lips
    for k in range(10):
        c = lip[rng.integers(0, len(lip))]
        inward = np.array([BC[0] - c[0], BC[1] - c[1]])
        inward /= max(np.linalg.norm(inward), 1e-6)
        t_start = rng.uniform(REL0 + 6, REL0 + 30)
        dur = rng.uniform(10, 26)
        for _ in range(340):
            off = rng.normal(0, 0.035, 2)
            add((c[0] + off[0], c[1] + off[1], c[2] - rng.uniform(0.0, 0.05)),
                (inward[0] * rng.uniform(0.05, 0.25), inward[1] * rng.uniform(0.05, 0.25), rng.uniform(-0.15, 0.0)),
                t_start + rng.uniform(0, dur), 1.0, 2.0, rng.uniform(0.0015, 0.005))
    # 3) fine dust hanging in the low sun, drifting with the wind (-X), slowly settling
    for _ in range(450):
        x = BC[0] + rng.uniform(-1.1, 1.0)
        y = BC[1] + rng.uniform(-0.6, 0.6)
        add((x, y, rng.uniform(-0.5, 0.25)), (rng.uniform(-0.25, -0.05), rng.normal(0, 0.05), rng.uniform(0.05, 0.35)),
            rng.uniform(REL0 + 8, REL0 + 40), rng.uniform(0.02, 0.08), 5.0, rng.uniform(0.0007, 0.0018))
    P0 = np.array(P0); V0 = np.array(V0)
    N = len(P0)
    me = bpy.data.meshes.new("SprayPts")
    me.vertices.add(N)
    me.vertices.foreach_set("co", P0.astype(np.float32).ravel())
    W.set_point_attr(me, "p0", P0)
    W.set_point_attr(me, "v0", V0)
    for nm, arr in (("t0", T0), ("gf", GF), ("life", LIFE), ("size", SIZE)):
        W.set_point_attr(me, nm, np.array(arr), 'FLOAT')
    ob = W.new_object("Spray", me, colls['Bridge'])
    ng = bpy.data.node_groups.new("WK_Spray", 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N_ = ng.nodes
    L = ng.links
    gi = N_.new('NodeGroupInput')
    go = N_.new('NodeGroupOutput')

    def named(name, dtype):
        n = N_.new('GeometryNodeInputNamedAttribute')
        n.data_type = dtype
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def math(op, a, b=None):
        n = N_.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def vmath(op, a, b=None, sc=None):
        n = N_.new('ShaderNodeVectorMath')
        n.operation = op
        L.new(a, n.inputs[0])
        if b is not None:
            L.new(b, n.inputs[1])
        if sc is not None:
            if isinstance(sc, (int, float)):
                n.inputs['Scale'].default_value = sc
            else:
                L.new(sc, n.inputs['Scale'])
        return n.outputs['Vector']

    st = N_.new('GeometryNodeInputSceneTime')
    dt = math('DIVIDE', math('SUBTRACT', st.outputs['Frame'], named('t0', 'FLOAT')), 24.0)
    dtc = math('MAXIMUM', dt, 0.0)
    drag = math('MAXIMUM', math('SUBTRACT', 1.0, math('MULTIPLY', dtc, 0.22)), 0.3)
    vel = vmath('SCALE', named('v0', 'FLOAT_VECTOR'), sc=math('MULTIPLY', dtc, drag))
    grav = N_.new('ShaderNodeCombineXYZ')
    L.new(math('MULTIPLY', math('MULTIPLY', math('MULTIPLY', dtc, dtc), -4.6), named('gf', 'FLOAT')), grav.inputs[2])
    pos = vmath('ADD', vmath('ADD', named('p0', 'FLOAT_VECTOR'), vel), grav.outputs[0])
    sp = N_.new('GeometryNodeSetPosition')
    L.new(gi.outputs[0], sp.inputs['Geometry'])
    L.new(pos, sp.inputs['Position'])
    alive = math('MULTIPLY', math('GREATER_THAN', dt, 0.0), math('LESS_THAN', dt, named('life', 'FLOAT')))
    sep = N_.new('ShaderNodeSeparateXYZ')
    L.new(pos, sep.inputs[0])
    alive = math('MULTIPLY', alive, math('GREATER_THAN', sep.outputs[2], -5.0))
    # dead grains are deleted (zero-scale instances corrupt Cycles' BVH: holes in nearby surfaces)
    dele = N_.new('GeometryNodeDeleteGeometry')
    dele.domain = 'POINT'
    L.new(sp.outputs[0], dele.inputs['Geometry'])
    L.new(math('LESS_THAN', alive, 0.5), dele.inputs['Selection'])
    ico = N_.new('GeometryNodeMeshIcoSphere')
    ico.inputs['Radius'].default_value = 1.0
    ico.inputs['Subdivisions'].default_value = 1
    iop = N_.new('GeometryNodeInstanceOnPoints')
    L.new(dele.outputs[0], iop.inputs['Points'])
    L.new(ico.outputs['Mesh'], iop.inputs['Instance'])
    L.new(named('size', 'FLOAT'), iop.inputs['Scale'])
    sm = N_.new('GeometryNodeSetMaterial')
    sm.inputs['Material'].default_value = mats['grain']
    L.new(iop.outputs[0], sm.inputs['Geometry'])
    L.new(sm.outputs[0], go.inputs[0])
    mod = ob.modifiers.new("Spray", 'NODES')
    mod.node_group = ng
    return ob


# ---------------------------------------------------------------- background + light
def build_bg(colls):
    bg = colls['GlacierBG']
    W.append_terrain(bg, VANTAGE, AZ, hide_radius=1300.0, sun=(SUN_ELEV, SUN_ROT))
    haze = bpy.data.node_groups.get("WK_Haze")
    deck = W.cloud_deck("CloudDeck", bg, DECK_Z, r0=90.0, r1=60000.0, n_ang=1440, n_rings=230, seed=40,
                        amp=1.2, amp_large=0.25)
    deck.data.materials.append(W.cloud_material(haze))
    W.set_alt_offset(VANTAGE[2])
    w = W.world_look(SUN_ELEV, SUN_ROT, "WK_GlacierSky")
    sun = C.sun_lamp(SUN_ELEV, SUN_ROT, strength=SUN_STRENGTH, color=SUN_COLOR, name="Sun_Glacier")
    for mat in bpy.data.materials:                         # crisper mountains: less haze than the crest
        if mat.node_tree:
            for nd in mat.node_tree.nodes:
                if nd.bl_idname == 'ShaderNodeGroup' and nd.node_tree and nd.node_tree.name.startswith("WK_Haze"):
                    nd.inputs['Density'].default_value = 0.75 if mat.name.startswith("WK_Terrain") else 1.4
    for c in sun.users_collection:
        c.objects.unlink(sun)
    bg.objects.link(sun)
    return deck, sun


# ---------------------------------------------------------------- cameras (recommendations)
CAMS = {
    # name: (lens, loc, target)
    "CAM_s10": (40.0, (0.05, -2.75, 1.0), (1.95, 0.95, 0.12)),
    "CAM_s01": (50.0, (2.25, -2.05, 0.13), (0.75, -0.2, 0.02)),
    "CAM_s02": (28.0, (2.45, -2.95, 0.78), (0.2, 1.4, 0.05)),
    "CAM_s09": (50.0, (-1.35, -3.6, 0.48), (0.95, -0.55, 0.28)),
}


def build_cams():
    coll = W.collection("GlacierCams")
    for name, (lens, loc, tgt) in CAMS.items():
        cam = C.camera(name, focal=lens, loc=loc, target=tgt, clip=(0.02, 120000.0))
        for c in cam.users_collection:
            c.objects.unlink(cam)
        coll.objects.link(cam)
    return coll


# ---------------------------------------------------------------- main
def main():
    t0 = time.time()
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, FRAMES
    colls = {n: W.collection(n) for n in ("Glacier", "Crevasse", "Bridge", "BridgeIntact", "GlacierBG")}
    mats = {
        'snow': W.snow_material("WK_Snow"),
        'section': W.snow_section_material("WK_SnowSection"),
        'ice': ice_material(),
        'icicle': icicle_material(),
        'stone': stone_material(),
        'rock': W.rock_material("WK_Rock", "rock_boulder_cracked", scale=1.4),
        'powder': powder_material(),
        'grain': grain_material(),
    }
    top_co, top_q = build_ground(colls, mats)
    build_stone(colls, mats)
    build_rocks(colls, mats)
    build_crevasse(colls, mats)
    intact, pieces = fracture(top_co, top_q, colls, mats)
    if "--nosim" not in ARGS:
        cols = make_colliders(colls)
        simulate(pieces, intact, cols)
        for ob in cols:
            bpy.data.objects.remove(ob)
    crumble(pieces, mats)
    build_powder(colls, mats)
    build_spray(colls, mats)
    build_bg(colls)
    build_cams()
    sc.camera = bpy.data.objects["CAM_s10"]
    C.setup_render(engine="CYCLES", res=(960, 540), samples=32)
    sc.frame_start, sc.frame_end = 1, FRAMES
    C.save(OUT)
    print(f"[glacier] saved {OUT} ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()

"""Shot 01 - The missed step (36 frames, 1.5 s, 24 fps).

Storyboard v5: 50 mm at boot height. Start on the moving front crampon and let side light show a faint dip next
to the stone. The rear boot stays planted. He arrests the front foot above the patch at the sound.

Builds a self-contained render package (PRODUCTION.md section 0) on the world-builder's glacier set:

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot01.py              # -> remote/shot-01/
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot01.py -- --still 18 # + a 960x540 look-dev still

Package: ~/summit-assets/film/remote/shot-01/shot-01.blend (+ shot.json): everything appended and packed, no
linked libraries, relative paths only, Cycles final settings, output //frames/####.png (0001-0036).

Layout (glacier.py / LAYOUT): stone at the origin, snow bridge centred (1.2, 0.3) with its faint sag, Rust at
(1.2, -1.0) walking +Y (rust_pose 'step_hover': the LEFT foot is the front one). His right boot is planted at
(1.29, -1.11) with the teeth in the snow; his left boot swings in from behind, brakes hard and hangs 4-5 cm above
the edge of the patch. Camera: 50 mm, 15 cm above the snow on his right, boots in profile walking screen-right,
the stone and the dip just right of the front crampon (the v5 still's composition); slow push in.
Legs: Rust's real rig + suit (rust_pose) with the gear boots attached to the foot bones (--legs rust, default);
--legs tubes builds stand-in suit legs (shape keys) when rust.blend is not available.
"""
import bpy, sys, os, math, json, time
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, os.path.join(HERE, "..", "assets"))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import gear as G  # noqa: E402
import glacier_common as GC  # noqa: E402  (shared glacier-shot helpers: intact bridge set, sun cheat, ground)

FRAMES = 36
PKG = os.path.join(C.ASSETS, "remote", "shot-01")
GLACIER = os.path.join(C.BLEND, "glacier.blend")
GEAR = os.path.join(C.BLEND, "gear.blend")
PREV = os.path.join(C.PREVIEWS, "gear")

RIG_XY, STANCE = (1.2, -1.0), 0.092      # Rust's root (between the feet) and half the stance width (rig)
REAR_BACK = 0.10                                       # rear foot behind the root
HIPS_LOC = (0.0, -0.075, 0.02)    # hips bone local: y = down (-), z = forward; low enough for the IK to reach both feet
REAR_XY = (RIG_XY[0] + STANCE, RIG_XY[1] - REAR_BACK)  # right boot, planted (stance foot)
FRONT_X = RIG_XY[0] - STANCE                         # left boot, swinging in
# front (left) foot keys: (frame, forward of the rig root, origin height above the rig ground, toe-down deg)
FRONT_KEYS = [(1, 0.010, 0.090, -8.0), (8, 0.088, 0.081, -3.0), (14, 0.140, 0.070, 2.5), (18, 0.160, 0.0635, 6.5),
              (21, 0.1655, 0.0610, 7.8), (25, 0.1605, 0.0650, 5.8), (30, 0.1622, 0.0640, 6.4),
              (36, 0.1616, 0.0645, 6.1)]
# Camera on Rust's right at boot height: boots in profile walking screen-right, stone + dip right of the front
# crampon (as in the v5 still); sun from camera right, a little ahead of the camera.
CAM0 = (Vector((2.20, -1.10, 0.150)), Vector((0.50, -0.70, 0.030)))
CAM1 = (Vector((2.122, -1.081, 0.145)), Vector((0.50, -0.69, 0.030)))   # end of the slow push in
FINAL_SPP = 256          # + OIDN; measured on the Mac: 1080p frame 20 at 64 spp + motion blur = 64 s (Metal)
# Per-shot sun cheat (PRODUCTION.md 3): low warm sun from camera right and a little ahead of the camera, so it
# rakes across the snow and the faint sag next to the stone reads. The glacier set's own sun is elev 13, rot 71.
SUN_ELEV, SUN_DIR = 11.5, (-0.20, 0.98)


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"still": [], "save": True, "legs": "rust", "blocking": False, "spp": 12, "est": 50.0, "fresh": False}
    for i, v in enumerate(a):
        if v == "--still":
            out["still"] = [int(x) for x in a[i + 1].split(",") if x]
        if v == "--legs":
            out["legs"] = a[i + 1]
        if v == "--blocking":
            out["blocking"] = True
        if v == "--fresh":
            out["fresh"] = True
        if v == "--spp":
            out["spp"] = int(a[i + 1])
        if v == "--est":
            out["est"] = float(a[i + 1])
        if v == "--no-save":
            out["save"] = False
    return out


def append(path, colls=(), worlds=()):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in colls]
        dst.worlds = [w for w in src.worlds if w in worlds]
    for c in dst.collections:
        bpy.context.scene.collection.children.link(c)
    return dst


# ----------------------------------------------------------------------------------------------------------
# ground queries (snow + bridge surfaces only)
# ----------------------------------------------------------------------------------------------------------

class Ground:
    def __init__(self, names):
        dg = bpy.context.evaluated_depsgraph_get()
        self.trees = []
        for n in names:
            ob = bpy.data.objects[n]
            self.trees.append((BVHTree.FromObject(ob, dg), ob.matrix_world.copy()))

    def z(self, x, y, default=0.0):
        best = None
        for tree, mw in self.trees:
            inv = mw.inverted()
            o = inv @ Vector((x, y, 3.0))
            d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
            hit = tree.ray_cast(o, d, 10.0)
            if hit[0] is not None:
                zz = (mw @ hit[0]).z
                best = zz if best is None else max(best, zz)
        return default if best is None else best


# ----------------------------------------------------------------------------------------------------------
# animation
# ----------------------------------------------------------------------------------------------------------

def key_obj(ob, frame, loc=None, rot=None):
    if loc is not None:
        ob.location = loc
        ob.keyframe_insert('location', frame=frame)
    if rot is not None:
        ob.rotation_euler = rot
        ob.keyframe_insert('rotation_euler', frame=frame)


def fcurves_of(idb):
    ad = idb.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    fcs = list(getattr(act, 'fcurves', []) or [])
    if not fcs:
        for layer in getattr(act, 'layers', []):
            for strip in layer.strips:
                for cb in getattr(strip, 'channelbags', []):
                    fcs += list(cb.fcurves)
    return fcs


def set_interp(idb, interp='BEZIER', handles='AUTO_CLAMPED'):
    for fc in fcurves_of(idb):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == 'BEZIER':
                kp.handle_left_type = kp.handle_right_type = handles
        fc.update()


def animate_boots(rear, front, gz):
    """Rear (left) boot planted; front (right) boot swings in, brakes, overshoots a hair and hangs."""
    yaw = math.radians(180.0)
    zr = gz(*REAR_XY) - 0.033
    rear.location = (REAR_XY[0], REAR_XY[1], zr)
    rear.rotation_euler = (math.radians(-0.6), 0.0, yaw - math.radians(3.0))
    # front boot: (frame, y, height of the origin above the local snow, toe pitch deg (+ = toe up), roll deg)
    keys = [(f, RIG_XY[1] + fw, h - 0.008, -p, r) for (f, fw, h, p), r in
            zip(FRONT_KEYS, (-2.0, -1.0, 0.5, 1.0, 0.8, 0.3, 0.5, 0.4))]
    prev = None
    for f, y, h, pitch, roll in keys:
        z = gz(FRONT_X, y + 0.08) + h
        # boot faces +Y (yaw 180): a toe-up pitch rotates +Y toward +Z, i.e. about world +X; roll about +Y
        rot = (Euler((0, 0, yaw - math.radians(2.0)), 'XYZ').to_matrix().to_4x4())
        rot = Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Rotation(math.radians(roll), 4, 'Y') @ rot
        e = rot.to_euler('XYZ', prev) if prev is not None else rot.to_euler('XYZ')
        prev = e
        key_obj(front, f, loc=(FRONT_X, y, z), rot=e)
    set_interp(front)
    # keep the swing fast at the start (linear-ish out of frame 1)
    for fc in fcurves_of(front):
        kp = fc.keyframe_points[0]
        kp.handle_right_type = 'VECTOR'
    return keys


_MATS = {}


def boot_matrix_at(ob, f):
    if (ob.name, f) not in _MATS:
        sc = bpy.context.scene
        for ff in range(1, FRAMES + 1):
            sc.frame_set(ff)
            for o in bpy.data.objects:
                if o.name.startswith("Boot."):
                    _MATS[(o.name, ff)] = o.matrix_world.copy()
    return _MATS[(ob.name, f)]


# ----------------------------------------------------------------------------------------------------------
# stand-in lower legs (suit cuffs + shins), baked as absolute shape keys
# ----------------------------------------------------------------------------------------------------------

def mat_suit():
    m = bpy.data.materials.new("shot01_suit_ripstop")
    nb = G.NB(m)
    uv = nb.tc().outputs['UV']
    u, v, _ = nb.sep(uv)
    gp = 0.005
    g1 = nb.maprange(nb.math('ABSOLUTE', nb.math('SINE', nb.math('MULTIPLY', u, math.pi / gp))), 0.95, 1.0)
    g2 = nb.maprange(nb.math('ABSOLUTE', nb.math('SINE', nb.math('MULTIPLY', v, math.pi / gp))), 0.95, 1.0)
    grid = nb.math('MAXIMUM', g1, g2)
    fine = nb.math('MULTIPLY', nb.math('SINE', nb.math('MULTIPLY', u, 2 * math.pi / 0.0006)),
                   nb.math('SINE', nb.math('MULTIPLY', v, 2 * math.pi / 0.0006)))
    o = nb.obj()
    mott = nb.noise(o, 22.0, detail=6.0)
    wear = nb.maprange(nb.noise(o, 9.0, detail=8.0, rough=0.65), 0.55, 0.7, 0.0, 1.0)
    col = nb.mixc(nb.maprange(mott, 0.3, 0.7, 0.0, 1.0), G.scale_col('#A75434', 0.86), G.scale_col('#A75434', 1.1))
    col = nb.mixc(nb.math('MULTIPLY', grid, 0.3), col, G.scale_col('#A75434', 0.7))
    col = nb.mixc(nb.math('MULTIPLY', wear, 0.4), col, G.lin('#8C5A44'))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(mott, 0.3, 0.7, 0.55, 0.66), Sheen_Weight=0.35,
                         Sheen_Roughness=0.45)
    hgt = nb.math('ADD', nb.math('MULTIPLY', grid, 0.5), nb.math('MULTIPLY', fine, 0.2))
    nb.set(bsdf, 'Normal', nb.bump(hgt, 0.22, 0.0003))
    sh, _ = G.snow_mix(nb, bsdf, up_bias=0.25, scale=150.0)
    nb.output(sh)
    return m


def leg_geometry(A, axis, K, H, seed=0, nring=40, nseg=56):
    """Swept suit leg: hem at A, up the boot axis, through the knee K toward the hip H. Returns V, faces, uv."""
    P0 = [A, A + axis * 0.05, K, H]
    P0 = np.asarray([np.asarray(p) for p in P0])
    # Catmull-Rom through the 4 points, arc-length resampled
    t = np.linspace(0, 3, 300)
    pts = np.stack([G.cr_interp(t, np.arange(4), P0[:, k]) for k in range(3)], 1)
    seg = np.r_[0, np.cumsum(G._len(np.diff(pts, axis=0)))]
    st = np.linspace(0, seg[-1], nseg)
    path = np.stack([np.interp(st, seg, pts[:, k]) for k in range(3)], 1)
    T, N, B = G.path_frames(path, np.tile([1.0, 0.0, 0.0], (nseg, 1)))
    a = np.linspace(0, 2 * np.pi, nring, endpoint=False)
    s = st
    r = np.interp(s, [0.0, 0.012, 0.03, 0.07, 0.13, 0.22, 0.30, 0.45], [0.047, 0.054, 0.059, 0.055, 0.049, 0.048,
                                                                         0.052, 0.060])
    V, UV = [], []
    for i in range(nseg):
        q = np.stack([np.cos(a) * 2.0, np.sin(a) * 2.0, np.full(nring, s[i] * 22.0)], 1) + seed
        fold = 0.0050 * G.vnoise(q, 1.0, seed=seed) + 0.0030 * G.vnoise(q * 2.3, 1.0, seed=seed + 5)
        fold += 0.0035 * G.vnoise(np.stack([np.cos(a) * 5.0, np.sin(a) * 5.0, np.full(nring, s[i] * 6.0)], 1) + seed,
                                  1.0, seed=seed + 9)
        bunch = 0.0042 * np.sin(2 * np.pi * s[i] / 0.019 + 2.2 * np.sin(a * 3 + seed)) * (s[i] < 0.13)
        rr = r[i] + fold + bunch
        ring = path[i] + rr[:, None] * (np.cos(a)[:, None] * N[i] + np.sin(a)[:, None] * B[i])
        V.append(ring)
    V = np.concatenate(V, 0)
    F, UVs = [], []
    per = 2 * np.pi * 0.05
    for i in range(nseg - 1):
        for j in range(nring):
            j1 = (j + 1) % nring
            F.append([i * nring + j, (i + 1) * nring + j, (i + 1) * nring + j1, i * nring + j1])
            u0, u1 = s[i], s[i + 1]
            v0, v1 = j / nring * per, (j + 1) / nring * per
            UVs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    return V, F, UVs


def build_legs(rear, front, mat):
    sc = bpy.context.scene
    legs = []
    for boot, side, knee_keys in (
            (rear, 'R', [(1, (REAR_XY[0] - 0.01, -1.03, 0.36)), (36, (REAR_XY[0] - 0.01, -1.02, 0.365))]),
            (front, 'L', [(1, (FRONT_X + 0.01, -1.06, 0.355)), (14, (FRONT_X + 0.012, -0.95, 0.37)),
                          (21, (FRONT_X + 0.012, -0.925, 0.372)), (36, (FRONT_X + 0.012, -0.928, 0.371))])):
        hip = np.array([boot.location.x * 0.4 + 1.2 * 0.6, -1.04, 0.66])
        frames = []
        F = UV = None
        for f in range(1, FRAMES + 1):
            mw = boot_matrix_at(boot, f)
            A = np.array(mw @ Vector((0.0, 0.003, 0.150)))
            axis = np.array((mw.to_3x3() @ Vector((0, 0, 1))).normalized())
            kk = np.array(knee_keys[0][1], float)
            for (f0, k0), (f1, k1) in zip(knee_keys[:-1], knee_keys[1:]):
                if f0 <= f <= f1:
                    tt = (f - f0) / (f1 - f0)
                    tt = tt * tt * (3 - 2 * tt)
                    kk = np.array(k0) * (1 - tt) + np.array(k1) * tt
            if f > knee_keys[-1][0]:
                kk = np.array(knee_keys[-1][1])
            V, F, UV = leg_geometry(A, axis, kk, hip, seed=3 if side == 'L' else 11)
            frames.append(V)
        acc = G.MeshAcc()
        acc.add(frames[0], F, 'suit', uv=UV, smooth=True)
        me = acc.build(f"Leg.{side}", {'suit': mat})
        ob = bpy.data.objects.new(f"Leg.{side}", me)
        sc.collection.objects.link(ob)
        ob.shape_key_add(name="Basis", from_mix=False)
        for i, V in enumerate(frames, start=1):
            k = ob.shape_key_add(name=f"f{i:02d}", from_mix=False)
            k.data.foreach_set('co', V.astype(np.float32).ravel())
        key = ob.data.shape_keys
        key.use_relative = False
        for kb in key.key_blocks:
            kb.interpolation = 'KEY_LINEAR'
        key.eval_time = 10.0
        key.keyframe_insert('eval_time', frame=1)
        key.eval_time = 10.0 * FRAMES
        key.keyframe_insert('eval_time', frame=FRAMES)
        set_interp(key, 'LINEAR')
        ob["snow"] = 0.35
        legs.append(ob)
    sc.frame_set(1)
    return legs


# ----------------------------------------------------------------------------------------------------------
# Rust's real legs (rust_pose rig) wearing the gear boots
# ----------------------------------------------------------------------------------------------------------

def build_rust(gz):
    import rust_pose as RP
    sc = bpy.context.scene
    rig = GC.add_rust(fur='none')          # only the shins are in frame
    RP.place(rig, (RIG_XY[0], RIG_XY[1], 0.0), heading=180)
    for n in ("Rust_boot.L", "Rust_boot.R", "Rust_crampon.L", "Rust_crampon.R"):
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = o.hide_viewport = True
    if bpy.data.objects.get("Boot.L") is None:
        append(GEAR, colls=("Boots",))
    print("[shot01] boots:", [o.name for o in bpy.data.objects if o.name.startswith("Boot")], flush=True)
    rig.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    for side, sx in (('L', STANCE), ('R', -STANCE)):
        b = bpy.data.objects[f"Boot.{side}"]
        mw = rig.matrix_world @ Matrix.Translation((sx, 0.0, 0.0))
        b.parent = rig
        b.parent_type = 'BONE'
        b.parent_bone = f"foot.{side}"
        b.matrix_parent_inverse = Matrix.Identity(4)
        bpy.context.view_layer.update()
        b.matrix_world = mw
    rig.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    zr = gz(*REAR_XY) - 0.033
    for f, fw, h, toe in FRONT_KEYS:
        RP.pose(rig, "step_hover")
        hp = rig.pose.bones['hips']
        hp.location = HIPS_LOC
        pl = rig.pose.bones['foot_ctrl.L']
        pl.location = (0.0, fw, h)
        pl.rotation_euler = (math.radians(toe), 0.0, 0.0)
        pr = rig.pose.bones['foot_ctrl.R']
        pr.location = (0.0, -REAR_BACK, zr)
        pr.rotation_euler = (math.radians(-0.6), 0.0, math.radians(3.0))
        tp = rig.pose.bones.get('toe_pivot.R')
        if tp:
            tp.rotation_euler = (math.radians(-3.0), 0.0, 0.0)
        RP.key(rig, f)
    sc.frame_set(1)
    return rig, bpy.data.objects["Boot.R"], bpy.data.objects["Boot.L"]


# ----------------------------------------------------------------------------------------------------------
# contact patch (2 mm snow under the planted boot) and falling snow grains
# ----------------------------------------------------------------------------------------------------------

def contact_patch(ground, snow_mat, center, size=(0.90, 0.70), step=0.0025):
    nx, ny = int(size[0] / step) + 1, int(size[1] / step) + 1
    xs = center[0] - size[0] / 2 + step * np.arange(nx)
    ys = center[1] - size[1] / 2 + step * np.arange(ny)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    Z = np.empty_like(X)
    for i in range(nx):
        for j in range(ny):
            Z[i, j] = ground.z(X[i, j], Y[i, j])
    # sit 0.3 mm above the ground, and sink 1 mm under it over a 4 cm border: no visible edge
    R0 = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    bx = np.minimum(np.arange(nx), np.arange(nx)[::-1])[:, None] * step
    by = np.minimum(np.arange(ny), np.arange(ny)[::-1])[None, :] * step
    border = np.minimum(bx, by)
    t = np.clip(border / 0.04, 0.0, 1.0)
    Z = Z + (-0.0010 + 0.0013 * (t * t * (3 - 2 * t)))
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    ii, jj = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1), indexing='ij')
    a = (ii * ny + jj).ravel()
    Q = np.stack([a, a + ny, a + ny + 1, a + 1], 1)
    me = bpy.data.meshes.new("Snow_ContactPatch")
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.astype(np.float32).ravel())
    me.loops.add(len(Q) * 4)
    me.loops.foreach_set('vertex_index', Q.astype(np.int32).ravel())
    me.polygons.add(len(Q))
    me.polygons.foreach_set('loop_start', np.arange(0, len(Q) * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(Q), bool))
    rest = me.attributes.new("rest", 'FLOAT_VECTOR', 'POINT')
    rest.data.foreach_set('vector', R0.astype(np.float32).ravel())
    me.materials.append(snow_mat)
    ob = bpy.data.objects.new("Snow_ContactPatch", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def grain_meshes(snow_mat, rng, k_count=4):
    bm_me = []
    for k in range(k_count):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0)
        o = bpy.context.object
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3) * (1 + 0.35 * rng.standard_normal((len(co) // 3, 1)))
        o.data.vertices.foreach_set('co', co.ravel())
        o.data.materials.append(snow_mat)
        rest = o.data.attributes.new("rest", 'FLOAT_VECTOR', 'POINT')
        rest.data.foreach_set('vector', (co * 0.003).astype(np.float32).ravel())
        bm_me.append(o.data)
        bpy.data.objects.remove(o)
    return bm_me


def planted_crumbs(rear, snow_mat, ground, n=70, seed=9):
    """Loose snow kicked up around the planted crampon (static)."""
    rng = np.random.default_rng(seed)
    meshes = grain_meshes(snow_mat, rng)
    coll = bpy.data.collections.new("SnowCrumbs")
    bpy.context.scene.collection.children.link(coll)
    P2, T2, N2 = G.outline_loop(0.006, n=400)
    mw = boot_matrix_at(rear, 1)
    for i in range(n):
        j = int(rng.integers(0, len(P2)))
        off = rng.uniform(0.002, 0.030) ** 1.3 / 0.030 ** 0.3
        lp = Vector((P2[j, 0] + N2[j, 0] * off, P2[j, 1] + N2[j, 1] * off, 0.03))
        wp = mw @ lp
        size = rng.uniform(0.0015, 0.0055) * (1.2 - off / 0.035)
        z = ground.z(wp.x, wp.y)
        ob = bpy.data.objects.new(f"crumb.{i:02d}", meshes[i % len(meshes)])
        coll.objects.link(ob)
        ob.location = (wp.x, wp.y, z + size * 0.15)
        ob.scale = (size, size * rng.uniform(0.7, 1.2), size * rng.uniform(0.45, 0.8))
        ob.rotation_euler = tuple(rng.uniform(0, 6.28, 3))
    return coll


def snow_grains(front, snow_mat, ground, n=46, seed=4):
    """Crumbs of snow stuck in the front crampon; the hard stop shakes them loose and they fall."""
    rng = np.random.default_rng(seed)
    sc = bpy.context.scene
    mats = [boot_matrix_at(front, f) for f in range(1, FRAMES + 1)]
    bm_me = grain_meshes(snow_mat, rng)
    coll = bpy.data.collections.new("SnowGrains")
    sc.collection.children.link(coll)
    g = -9.81
    dt = 1.0 / 24.0
    for i in range(n):
        # a point on the teeth/frame in boot space (toe area and side rails), z 2-30 mm
        side = rng.choice([-1, 1])
        y_loc = rng.uniform(-0.16, 0.06)
        x_loc = side * rng.uniform(0.035, 0.055) if y_loc > -0.125 else rng.uniform(-0.04, 0.04)
        lp = Vector((x_loc, y_loc, rng.uniform(0.004, 0.032)))
        rel = int(rng.integers(15, 22)) if rng.random() < 0.8 else int(rng.integers(23, 31))
        size = rng.uniform(0.0025, 0.0060)
        ob = bpy.data.objects.new(f"grain.{i:02d}", bm_me[i % 4])
        coll.objects.link(ob)
        ob.scale = (size, size * rng.uniform(0.7, 1.2), size * rng.uniform(0.6, 1.0))
        ob.rotation_euler = tuple(rng.uniform(0, 6.28, 3))
        pos = None
        vel = None
        landed = False
        for f in range(1, FRAMES + 1):
            if f <= rel:
                pos = np.array(mats[f - 1] @ lp)
                if f > 1:
                    vel = (pos - np.array(mats[f - 2] @ lp)) / dt
            else:
                if vel is None:
                    vel = np.zeros(3)
                if f == rel + 1:
                    vel = vel * 1.1 + np.array([rng.normal(0, 0.06), rng.normal(0.05, 0.06), rng.normal(0.02, 0.05)])
                if not landed:
                    for _ in range(4):
                        vel = vel + np.array([0, 0, g]) * dt / 4 - vel * 0.6 * dt / 4
                        pos = pos + vel * dt / 4
                    gz = ground.z(pos[0], pos[1])
                    if pos[2] <= gz + size * 0.5:
                        pos[2] = gz + size * 0.3
                        landed = True
            ob.location = tuple(pos)
            ob.keyframe_insert('location', frame=f)
        set_interp(ob, 'LINEAR')
    return coll


# ----------------------------------------------------------------------------------------------------------
# camera, render settings, package
# ----------------------------------------------------------------------------------------------------------

def camera_rig(front):
    sc = bpy.context.scene
    cam = C.camera("CAM_shot01", focal=50.0, loc=tuple(CAM0[0]), target=tuple(CAM0[1]), fstop=4.0,
                   clip=(0.02, 120000.0))
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.dof.focus_object = front
    tgt = bpy.data.objects.new("CAM_shot01_target", None)
    sc.collection.objects.link(tgt)
    for f, (loc, aim) in ((1, CAM0), (FRAMES, CAM1)):
        cam.location = loc
        tgt.location = aim
        cam.keyframe_insert('location', frame=f)
        tgt.keyframe_insert('location', frame=f)
    # ease in: starts with a slow drift, still moving at the cut
    for ob in (cam, tgt):
        for fc in fcurves_of(ob):
            for kp in fc.keyframe_points:
                kp.interpolation = 'SINE'
                kp.easing = 'EASE_IN'
            fc.update()
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    return cam


def render_settings(sc, preview=False):
    C.setup_render("CYCLES", res=(1920, 1080), pct=100, samples=FINAL_SPP)
    cy = sc.cycles
    cy.adaptive_threshold = 0.008
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    # NOT persistent data: with it Cycles drops the shape-keyed legs to black after a few frames (seen on Metal)
    sc.render.use_persistent_data = False
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.filepath = "//frames/####.png"
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    sc.render.use_file_extension = True


def main():
    a = args()
    t0 = time.time()
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, FRAMES
    GC.load_set(detour_prints=False, crevasse=False)      # LAYOUT.md: static BridgeIntact, no collapse keys
    GC.set_sun(SUN_ELEV, C.sun_rot_for_azimuth(*SUN_DIR))   # per-shot cheat: every sky texture + the sun lamp
    print(f"[shot01] glacier appended {time.time() - t0:.1f}s", flush=True)
    ground = GC.Ground()
    gz = ground.z
    snow_mat = bpy.data.materials["WK_Snow"]
    rig = None
    if a["legs"] == "rust" and os.path.exists(os.path.expanduser("~/summit-assets/film/blend/rust.blend")):
        rig, rear, front = build_rust(gz)
    else:
        append(GEAR, colls=("Boots",))
        rear, front = bpy.data.objects["Boot.R"], bpy.data.objects["Boot.L"]
        animate_boots(rear, front, gz)
        build_legs(rear, front, mat_suit())
    rear["snow"], front["snow"] = 0.40, 0.45
    rear.children[0]["snow"], front.children[0]["snow"] = 0.75, 0.6
    print(f"[shot01] boots + legs {time.time() - t0:.1f}s", flush=True)
    patch = contact_patch(ground, snow_mat, (REAR_XY[0] + 0.05, REAR_XY[1] + 0.05))
    G.add_contact(patch, [rear.children[0], rear], depth=0.008, rim=0.009, near=0.002, mid=0.010, far=0.034)
    snow_grains(front, snow_mat, ground)
    planted_crumbs(rear, snow_mat, ground)
    print(f"[shot01] contact + grains {time.time() - t0:.1f}s", flush=True)
    cam = camera_rig(front)
    render_settings(sc)
    sc.frame_set(1)
    if a["save"]:
        os.makedirs(os.path.join(PKG, "frames"), exist_ok=True)
        path = os.path.join(PKG, "shot-01.blend")
        for im in bpy.data.images:
            print("[shot01] image", im.name, im.filepath, "packed" if im.packed_file else "", flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True)
        bpy.ops.file.pack_all()
        bpy.ops.file.make_paths_relative()
        bpy.ops.wm.save_mainfile(compress=True)
        missing = [im.name for im in bpy.data.images if not im.packed_file and im.source == 'FILE']
        print("[shot01] unpacked images:", missing, "libraries:", list(bpy.data.libraries), flush=True)
        info = {
            "shot": "01", "title": "The missed step", "frames": [1, FRAMES], "fps": 24,
            "resolution": [1920, 1080], "engine": "CYCLES", "samples": FINAL_SPP,
            "adaptive_threshold": 0.008, "denoiser": "OPENIMAGEDENOISE", "motion_blur": True,
            "output": "//frames/####.png", "camera": "CAM_shot01",
            "est_vram_gb": 6.0, "est_s_per_frame": a["est"],
            "measured_mac": "frame 20, 1920x1080, 64 spp + motion blur, Metal (M5 Pro, busy machine): 64 s",
            "notes": ("Glacier set + gear appended and packed. Heavy BG: Terrain 2.5M verts, Snow_Ground 641k, "
                      "boots 2x180k. Persistent data OFF (on = shape-keyed meshes render black). AgX Medium High "
                      "Contrast, exposure -3. "
                      + ("Rust rig (rust.blend, fur off: only the shins show) wearing the gear.blend boots on "
                         "foot.L/R. " if rig else "Stand-in suit legs (shape keys). ")
                      + "Snow contact patch under the planted boot uses vertex-weight proximity + displace "
                        "modifiers (evaluated per frame); 46 grains + 70 crumbs keyed."),
        }
        with open(os.path.join(PKG, "shot.json"), "w") as fh:
            json.dump(info, fh, indent=2)
        print("[shot01] saved", path, f"{time.time() - t0:.1f}s", flush=True)
    # everything below only renders (the package was saved above)
    for f in a["still"]:
        sc.frame_set(f)
        C.setup_render("CYCLES", res=(960, 540), samples=48)
        sc.render.use_motion_blur = True
        sc.render.use_persistent_data = False
        sc.render.filepath = os.path.join(PREV, f"shot01_f{f:02d}.png")
        bpy.ops.render.render(write_still=True)
        print("[shot01] wrote", sc.render.filepath, f"{time.time() - t0:.1f}s", flush=True)
    if a["blocking"]:
        # frame by frame: keeps frames already on disk, retries a frame after a GPU failure (the Mac's GPU memory
        # is shared with the other shots' renders), falls back to the CPU for that frame
        out = os.path.join(C.ASSETS, "renders", "blocking", "shot-01")
        os.makedirs(out, exist_ok=True)
        if a["fresh"]:
            for fn in os.listdir(out):
                if fn.endswith(".png"):
                    os.remove(os.path.join(out, fn))
        C.setup_render("CYCLES", res=(960, 540), samples=a["spp"])
        sc.cycles.adaptive_threshold = 0.05
        sc.render.use_motion_blur = True
        sc.render.use_persistent_data = False
        tb, n = time.time(), 0
        for f in range(1, FRAMES + 1):
            path = os.path.join(out, f"{f:04d}.png")
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                continue
            for attempt in range(4):
                sc.cycles.device = 'CPU' if attempt >= 2 else 'GPU'
                sc.frame_set(f)
                sc.render.filepath = path
                try:
                    bpy.ops.render.render(write_still=True)
                except Exception as e:
                    print(f"[shot01] frame {f} attempt {attempt}: {e}", flush=True)
                if os.path.exists(path) and os.path.getsize(path) > 1000:
                    n += 1
                    break
                time.sleep(15)
        spf = (time.time() - tb) / max(n, 1)
        mp4 = os.path.join(PREV, "shot01_blocking.mp4")
        import subprocess
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "24", "-i", os.path.join(out, "%04d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", mp4], check=False)
        have = len([x for x in os.listdir(out) if x.endswith(".png")])
        print(f"[shot01] blocking {have}/{FRAMES} frames ({n} new, {spf:.1f} s/frame) -> {out}, {mp4}", flush=True)


if __name__ == "__main__":
    main()

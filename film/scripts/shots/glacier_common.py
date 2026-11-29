"""Shared building blocks for the glacier shots 02, 05 and 09 (layout-glacier).

Each shot script builds its scene from scratch, headless, then renders / packages it:

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot02.py -- [options]

Options (after --):
    --blocking            playblast: 960x540, Cycles 12 spp + OIDN -> renders/blocking/shot-XX/####.png,
                          previews/glacier-shots/shotXX_blocking.mp4 + a contact sheet
    --still 1,12,24       look-dev stills -> previews/glacier-shots/shotXX_fNNNN.png (+ a sheet)
    --frames A-B          limit the playblast to these frames
    --spp N  --res WxH  --fur none|preview|final  --engine CYCLES|EEVEE  --tag NAME
    --package             self-contained cloud package -> remote/shot-XX/shot-XX.blend + shot.json
    --save PATH           save the built scene (inspection)

Layout (PRODUCTION.md section 5, glacier.py): origin = centre of the small triangular stone at snow level,
Rust walks uphill along +Y, the snow bridge is centred (1.2, 0.3) with a faint 3 cm sag, the detour goes right
(+X). Rust stands at (1.2, -1.0) after shot 01 (facing +Y = heading 180 in rust_pose terms).
"""
import bpy, sys, os, math, json, time, subprocess
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.normpath(os.path.join(HERE, "..", "lib"))
ASSET_PY = os.path.normpath(os.path.join(HERE, "..", "assets"))
for _p in (LIB, ASSET_PY):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import common as C  # noqa: E402
import rust_pose as RP  # noqa: E402

GLACIER = os.path.join(C.BLEND, "glacier.blend")
BLOCKING = os.path.join(C.ASSETS, "renders", "blocking")
WIP = os.path.join(C.ASSETS, "renders", "wip")
PREV = os.path.join(C.PREVIEWS, "glacier-shots")
REMOTE = os.path.join(C.ASSETS, "remote")
FFMPEG = "ffmpeg"

SUN_ELEV, SUN_ROT = 13.0, 71.0        # glacier.py: sun toward (+X, +0.35 Y)
STONE = Vector((0.0, 0.0, 0.0))
BRIDGE_C = Vector((1.2, 0.3, 0.0))
RUST_START = Vector((1.2, -1.0, 0.0))  # where shot 01 leaves him
HEAD_UP = 180.0                        # rust_pose heading that faces +Y (uphill)
FINAL_SPP = 256

# leg reach is read from the rig in bake_root_and_feet (thigh + shin, 0.214 m in the 19:50 rig)


# ----------------------------------------------------------------------------------------------------------
# arguments
# ----------------------------------------------------------------------------------------------------------

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"blocking": False, "still": [], "frames": None, "spp": None, "res": None, "fur": None,
           "engine": "CYCLES", "package": False, "save": None, "tag": "", "sheet": True, "mblur": False,
           "pct": 100, "device": os.environ.get("FILM_DEVICE", "GPU")}
    i = 0
    while i < len(a):
        v = a[i]
        nxt = a[i + 1] if i + 1 < len(a) else None
        if v == "--blocking":
            out["blocking"] = True
        elif v == "--still":
            out["still"] = [int(x) for x in nxt.split(",") if x]
            i += 1
        elif v == "--frames":
            f0, f1 = nxt.split("-")
            out["frames"] = (int(f0), int(f1))
            i += 1
        elif v == "--spp":
            out["spp"] = int(nxt)
            i += 1
        elif v == "--res":
            w, h = nxt.lower().split("x")
            out["res"] = (int(w), int(h))
            i += 1
        elif v == "--pct":
            out["pct"] = int(nxt)
            i += 1
        elif v == "--fur":
            out["fur"] = nxt
            i += 1
        elif v == "--engine":
            out["engine"] = nxt.upper()
            i += 1
        elif v == "--package":
            out["package"] = True
        elif v == "--save":
            out["save"] = os.path.expanduser(nxt)
            i += 1
        elif v == "--tag":
            out["tag"] = nxt
            i += 1
        elif v == "--no-sheet":
            out["sheet"] = False
        elif v == "--mblur":
            out["mblur"] = True
        elif v == "--device":
            out["device"] = nxt.upper()
            i += 1
        i += 1
    return out


def log(shot, *a):
    print(f"[shot{shot}]", *a, flush=True)


# ----------------------------------------------------------------------------------------------------------
# set
# ----------------------------------------------------------------------------------------------------------

def load_set(detour_prints=False, crevasse=False):
    """Append the glacier set with the INTACT snow bridge and its world (LAYOUT.md: collection `BridgeIntact`
    = `Bridge_Static`; older glacier.blend files only have the animated `Bridge`, then keep `Bridge_Intact`
    and clear its visibility keys)."""
    sc = bpy.context.scene
    with bpy.data.libraries.load(GLACIER, link=False) as (src, dst):
        avail = list(src.collections)
        names = ["Glacier", "GlacierBG"] + (["BridgeIntact"] if "BridgeIntact" in avail else ["Bridge"])
        names += ["Crevasse"] if crevasse else []
        dst.collections = [c for c in avail if c in names]
        dst.worlds = [w for w in src.worlds if w == "WK_GlacierSky"]
    for c in dst.collections:
        sc.collection.children.link(c)
    sc.world = bpy.data.worlds["WK_GlacierSky"]
    if "Bridge" in bpy.data.collections:
        for o in list(bpy.data.collections["Bridge"].all_objects):
            if o.name != "Bridge_Intact":
                bpy.data.objects.remove(o, do_unlink=True)
        bi = bpy.data.objects["Bridge_Intact"]
        bi.animation_data_clear()          # keyed hidden from the collapse (frame 7) on
        bi.hide_render = bi.hide_viewport = False
    for nm, show in (("Snow_DetourPrints", detour_prints), ("Snow_DetourClean", not detour_prints)):
        ob = bpy.data.objects.get(nm)
        if ob:
            ob.animation_data_clear()
            ob.hide_render = ob.hide_viewport = not show
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    return bpy.data.objects.get("Sun_Glacier")


def set_sun(elev=SUN_ELEV, rot=SUN_ROT, strength=None):
    """Aim every sky texture (world + aerial-perspective groups) and the sun lamp (per-shot cheat)."""
    trees = [w.node_tree for w in bpy.data.worlds if w.node_tree]
    trees += [g for g in bpy.data.node_groups]
    trees += [m.node_tree for m in bpy.data.materials if m.node_tree]
    for nt in trees:
        for n in nt.nodes:
            if n.bl_idname == 'ShaderNodeTexSky':
                n.sun_elevation = math.radians(elev)
                n.sun_rotation = math.radians(rot)
    sun = bpy.data.objects.get("Sun_Glacier")
    if sun:
        d = C.sun_dir(elev, rot)
        sun.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        if strength is not None:
            sun.data.energy = strength
    return sun


SNOW_OBJECTS = ("Snow_Ground", "Snow_DetourClean", "Snow_DetourPrints", "Bridge_Static", "Bridge_Intact")


def graze_light(elev=6.0, rot=SUN_ROT, main_elev=SUN_ELEV, main_strength=45.0, color="#FFD9A8"):
    """Cheat so the faint snow-bridge dip reads: the snow is lit only by a low grazing sun (same azimuth),
    strength-matched so flat snow keeps its brightness (E * sin(elev) constant); Rust, rocks and the mountains
    keep the main sun (light linking, Cycles). Side effect: shadows on the snow are longer (low sun)."""
    sc = bpy.context.scene
    snow = [bpy.data.objects[n] for n in SNOW_OBJECTS if n in bpy.data.objects]
    inc = bpy.data.collections.get("LL_SnowInclude") or bpy.data.collections.new("LL_SnowInclude")
    exc = bpy.data.collections.get("LL_SnowExclude") or bpy.data.collections.new("LL_SnowExclude")
    for o in snow:
        if o.name not in inc.objects:
            inc.objects.link(o)
        if o.name not in exc.objects:
            exc.objects.link(o)
    for co in exc.collection_objects:
        co.light_linking.link_state = 'EXCLUDE'
    main = bpy.data.objects.get("Sun_Glacier")
    if main:
        main.light_linking.receiver_collection = exc
    ld = bpy.data.lights.get("Sun_Graze") or bpy.data.lights.new("Sun_Graze", 'SUN')
    ld.energy = main_strength * math.sin(math.radians(main_elev)) / math.sin(math.radians(elev))
    ld.color = C.srgb_to_linear(color)
    ld.angle = math.radians(0.6)
    g = bpy.data.objects.get("Sun_Graze") or bpy.data.objects.new("Sun_Graze", ld)
    if g.name not in sc.collection.objects:
        sc.collection.objects.link(g)
    d = C.sun_dir(elev, rot)
    g.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    g.light_linking.receiver_collection = inc
    return g


class Ground:
    """Ray-cast height of the snow (+ the intact bridge) at world x, y."""

    def __init__(self, names=("Snow_Ground", "Bridge_Static", "Bridge_Intact", "Snow_DetourClean",
                              "Snow_DetourPrints")):
        dg = bpy.context.evaluated_depsgraph_get()
        self.trees = []
        for n in names:
            ob = bpy.data.objects.get(n)
            if ob is None or ob.hide_render:
                continue
            self.trees.append((BVHTree.FromObject(ob, dg), ob.matrix_world.copy()))

    def hit(self, x, y):
        best = None
        for tree, mw in self.trees:
            inv = mw.inverted()
            o = inv @ Vector((x, y, 5.0))
            d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
            loc, nrm, _, _ = tree.ray_cast(o, d, 20.0)
            if loc is not None:
                wl = mw @ loc
                wn = (mw.to_3x3().inverted().transposed() @ nrm).normalized()
                if best is None or wl.z > best[0].z:
                    best = (wl, wn)
        return best

    def z(self, x, y, default=0.0):
        h = self.hit(x, y)
        return default if h is None else h[0].z

    def normal(self, x, y):
        h = self.hit(x, y)
        return Vector((0, 0, 1)) if h is None else h[1]


# ----------------------------------------------------------------------------------------------------------
# curves
# ----------------------------------------------------------------------------------------------------------

def pchip(xk, yk, x):
    """Monotone cubic (Fritsch-Carlson) through (xk, yk): eases into holds, never overshoots."""
    xk = np.asarray(xk, float)
    yk = np.asarray(yk, float)
    x = np.asarray(x, float)
    if len(xk) == 1:
        return np.full_like(x, yk[0])
    h = np.diff(xk)
    d = np.diff(yk) / h
    m = np.zeros_like(yk)
    for k in range(1, len(xk) - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    m[0], m[-1] = 0.0, 0.0
    idx = np.clip(np.searchsorted(xk, x) - 1, 0, len(xk) - 2)
    t = (x - xk[idx]) / h[idx]
    t = np.clip(t, 0.0, 1.0)
    h00 = 2 * t ** 3 - 3 * t ** 2 + 1
    h10 = t ** 3 - 2 * t ** 2 + t
    h01 = -2 * t ** 3 + 3 * t ** 2
    h11 = t ** 3 - t ** 2
    y = h00 * yk[idx] + h10 * h[idx] * m[idx] + h01 * yk[idx + 1] + h11 * h[idx] * m[idx + 1]
    y = np.where(x <= xk[0], yk[0], y)
    y = np.where(x >= xk[-1], yk[-1], y)
    return y


def hermite01(t, v0=1.0, v1=1.0):
    """Progress 0..1 with start/end velocities v0, v1 (1 = linear). v > 0 keeps the camera moving at the cut."""
    t = np.clip(np.asarray(t, float), 0.0, 1.0)
    return (2 * t ** 3 - 3 * t ** 2 + 1) * 0 + (t ** 3 - 2 * t ** 2 + t) * v0 + (-2 * t ** 3 + 3 * t ** 2) + \
        (t ** 3 - t ** 2) * v1


def smooth(a, sigma):
    a = np.asarray(a, float)
    if sigma <= 0:
        return a
    r = int(3 * sigma) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.pad(a, r, mode='edge')
    return np.convolve(pad, k, mode='valid')


def fcurves_of(idb):
    ad = idb.animation_data
    if not ad or not ad.action:
        return []
    return RP._fcurves(ad.action)


def set_interp(idb, interp='LINEAR', path_prefix=None):
    for fc in fcurves_of(idb):
        if path_prefix and not fc.data_path.startswith(path_prefix):
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interp
        fc.update()


# ----------------------------------------------------------------------------------------------------------
# Rust
# ----------------------------------------------------------------------------------------------------------

FOOT_BONES = ('foot_ctrl.L', 'foot_ctrl.R', 'heel_pivot.L', 'heel_pivot.R', 'toe_pivot.L', 'toe_pivot.R')


def add_rust(fur='preview'):
    """Append Rust; make sure every skinned mesh is parented to the rig (rust.blend 19:09 left the suit,
    head, mitts and harness unparented, so moving the rig object sheared them at the origin)."""
    rig = RP.append_rust()
    bpy.context.view_layer.update()
    for o in rig.users_collection[0].all_objects:
        if o is rig or o.parent is not None:
            continue
        mw = o.matrix_world.copy()
        o.parent = rig
        o.parent_type = 'OBJECT'
        o.matrix_parent_inverse = rig.matrix_world.inverted()
        o.matrix_world = mw
    RP.set_fur(rig, fur)
    rig.animation_data_create()
    return rig


EAR_BONES = ('ear.L', 'ear.R')
LID_BONES = ('lid_up.L', 'lid_up.R', 'lid_lo.L', 'lid_lo.R')


def body_bones(rig, exclude=EAR_BONES):
    return [pb.name for pb in rig.pose.bones if pb.name not in FOOT_BONES and pb.name not in exclude]


class Unkeyed:
    """Pose with the action detached. rust_pose.pose()/expression()/look_at() call view_layer.update(), which
    re-applies the action's keyed values over the new pose; with the action detached the pose survives, and
    re-attaching it (no update in between) lets key_body() key what was posed."""

    def __init__(self, rig):
        self.rig = rig

    def __enter__(self):
        ad = self.rig.animation_data
        self.act = ad.action if ad else None
        self.slot = getattr(ad, 'action_slot', None) if ad else None
        if self.act is not None:
            ad.action = None
        return self

    def __exit__(self, *exc):
        if self.act is not None:
            ad = self.rig.animation_data
            ad.action = self.act
            if self.slot is not None and getattr(ad, 'action_slot', None) != self.slot:
                try:
                    ad.action_slot = self.slot
                except Exception:
                    pass
        return False


def key_body(rig, frame, interp='BEZIER', exclude=EAR_BONES):
    """Key every bone except the feet (solved per frame in world space) and the ears (keyed on their own)."""
    RP.key(rig, frame, bones=body_bones(rig, exclude), interp=interp)


def key_blink(rig, closed_frames, amount=1.0):
    """Close the lids on these frames (the open keys around them come from the expression keys)."""
    for f in closed_frames:
        for s in ('.L', '.R'):
            up, lo = rig.pose.bones['lid_up' + s], rig.pose.bones['lid_lo' + s]
            up.rotation_mode = lo.rotation_mode = 'XYZ'
            up.rotation_euler = (math.radians(-62 * amount), 0, 0)
            lo.rotation_euler = (math.radians(34 * amount), 0, 0)
            up.keyframe_insert('rotation_euler', frame=f)
            lo.keyframe_insert('rotation_euler', frame=f)


def key_ears(rig, keys):
    """keys: [(frame, droop_deg, back_deg)] for both ears (overlap / secondary motion)."""
    for f, droop, back in keys:
        for s, sg in (('.L', 1), ('.R', -1)):
            pb = rig.pose.bones['ear' + s]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (math.radians(back), 0, math.radians(sg * droop))
            pb.keyframe_insert('rotation_euler', frame=f)


def heading_vec(hd):
    r = math.radians(hd)
    return Vector((math.sin(r), -math.cos(r), 0.0))


class RootTrack:
    """Rust's world placement per frame: keys (frame, x, y, z_offset, heading) through a monotone cubic."""

    def __init__(self, keys):
        self.keys = sorted(keys, key=lambda k: k[0])

    def eval(self, frames):
        fk = [k[0] for k in self.keys]
        cols = []
        for j in range(1, 5):
            cols.append(pchip(fk, [k[j] for k in self.keys], frames))
        return np.stack(cols, 1)   # x, y, z_off, heading


class FootTrack:
    """One foot in world space: planted holds (with optional heel/toe roll) and swings between them.

    hold(f0, f1, x, y, heading): planted from f0 to f1.  Between two holds the foot swings on an arc
    (lift peak `lift`, toe pitch on take-off / landing)."""

    def __init__(self, side):
        self.side = side
        self.holds = []        # (f0, f1, x, y, heading, opts)

    def hold(self, f0, f1, x, y, heading, **opts):
        self.holds.append((f0, f1, x, y, heading, opts))
        self.holds.sort(key=lambda h: h[0])
        return self

    def state(self, f):
        """(x, y, lift, heading, pitch_deg, heel_deg, toe_deg) at frame f (float)."""
        hs = self.holds
        for i, (f0, f1, x, y, hd, o) in enumerate(hs):
            if f0 <= f <= f1:
                heel = 0.0
                toe = 0.0
                # roll the heel up before take-off (toe stays planted), toe down after a backward landing
                if 'peel' in o:          # (frames before f1, heel-up degrees at f1)
                    n, deg = o['peel']
                    if f > f1 - n:
                        heel = deg * ((f - (f1 - n)) / n) ** 1.5
                if 'land_toe' in o:      # (frames after f0, toe-first landing degrees at f0)
                    n, deg = o['land_toe']
                    if f < f0 + n:
                        tt = (f - f0) / n
                        heel = deg * (1 - tt) ** 2
                if 'land_heel' in o:     # heel-first landing: toe up at contact
                    n, deg = o['land_heel']
                    if f < f0 + n:
                        tt = (f - f0) / n
                        toe = deg * (1 - tt) ** 2
                if 'heel_curve' in o:    # [(frame, heel-up deg)] while planted (rise onto the toes)
                    fk = [k[0] for k in o['heel_curve']]
                    heel = max(heel, float(pchip(fk, [k[1] for k in o['heel_curve']], [f])[0]))
                return x, y, 0.0, hd, 0.0, heel, toe
            if i + 1 < len(hs) and f1 < f < hs[i + 1][0]:
                g0, g1, x2, y2, hd2, o2 = hs[i + 1]
                t = (f - f1) / (g0 - f1)
                s = t * t * (3 - 2 * t)
                lift = o2.get('lift', 0.035)
                apex = o2.get('apex', 0.45)            # where the arc peaks (0..1)
                if t < apex:
                    la = math.sin(0.5 * math.pi * t / apex)
                else:
                    la = math.cos(0.5 * math.pi * (t - apex) / (1 - apex))
                xx = x + (x2 - x) * s
                yy = y + (y2 - y) * s
                hh = hd + (hd2 - hd) * s
                pitch = o2.get('swing_pitch', 0.0) * math.sin(math.pi * t)
                heel0 = o.get('peel', (0, 0))[1]
                heel = heel0 * (1 - t) ** 2 * (t < 0.5)
                land_toe = o2.get('land_toe', (0, 0))[1]
                land_heel = o2.get('land_heel', (0, 0))[1]
                pitch += -land_toe * max(0.0, (t - 0.55) / 0.45) ** 1.2 + land_heel * max(0.0, (t - 0.55) / 0.45)
                return xx, yy, lift * la, hh, pitch, heel, 0.0
        # before the first / after the last hold
        h = hs[0] if f < hs[0][0] else hs[-1]
        return h[2], h[3], 0.0, h[4], 0.0, 0.0, 0.0


def foot_on_body(root, frame, side, ahead=0.0, out=0.075, toe_out=4.0):
    """(x, y, heading) of a foot planted relative to the body at `frame`: `ahead` m along his facing, `out` m to
    his side (L = his left). Rust's legs are 0.21 m: keep |ahead| <= ~0.09 or the body has to crouch."""
    x, y, _, hd = root.eval(np.array([float(frame)]))[0]
    fwd = heading_vec(hd)
    left = Vector((-fwd.y, fwd.x, 0.0))          # his left = facing rotated +90 deg (CCW from above)
    sg = 1.0 if side == 'L' else -1.0
    p = Vector((x, y, 0.0)) + fwd * ahead + left * (out * sg)
    return p.x, p.y, hd + sg * toe_out


FOOT_SINK = 0.012                      # crampon teeth bite into the snow (m)


def foot_world_matrix(ground, x, y, lift, heading, pitch, align=0.6, sink=None):
    hit = ground.hit(x, y)
    p = hit[0] if hit else Vector((x, y, 0.0))
    n = hit[1] if hit else Vector((0, 0, 1))
    n = (Vector((0, 0, 1)).lerp(n, align)).normalized()
    fwd = heading_vec(heading)
    fwd = (fwd - n * fwd.dot(n)).normalized()
    # toe pitch about the foot's lateral axis (+ = toe up)
    xax = fwd.cross(n)
    q = Quaternion(xax, math.radians(pitch))
    fwd2 = q @ fwd
    up2 = q @ n
    xax2 = fwd2.cross(up2)
    m = Matrix((xax2, fwd2, up2)).transposed().to_4x4()
    sk = FOOT_SINK if sink is None else sink
    m.translation = p + up2 * lift - Vector((0, 0, 1)) * sk * max(0.0, 1.0 - lift / 0.01)
    return m


def bake_root_and_feet(rig, sc, ground, root, feet, f0, f1, auto_drop=True, drop_extra=None):
    """Key the rig object (location + heading) and both foot controls every frame from world tracks.
    auto_drop lowers the body where a leg could not reach its planted foot (short legs: 0.25 m)."""
    frames = np.arange(f0, f1 + 1)
    R = root.eval(frames)
    base_z = np.array([ground.z(R[i, 0], R[i, 1]) for i in range(len(frames))])
    # the body follows the ground under it, smoothed (no jitter from the snow grain)
    base_z = smooth(base_z, 2.0)
    extra = np.zeros(len(frames)) if drop_extra is None else np.asarray(drop_extra, float)
    foot_m = {s: [] for s in feet}
    pivots = {s: [] for s in feet}
    for s, tr in feet.items():
        for f in frames:
            x, y, lift, hd, pitch, heel, toe = tr.state(float(f))
            foot_m[s].append(foot_world_matrix(ground, x, y, lift, hd, pitch))
            pivots[s].append((heel, toe))

    def apply(zoff):
        for i, f in enumerate(frames):
            x, y, zo, hd = R[i]
            rig.location = (x, y, base_z[i] + zo - zoff[i])
            rig.rotation_mode = 'XYZ'
            rig.rotation_euler = (0.0, 0.0, math.radians(hd))
            rig.keyframe_insert('location', frame=int(f))
            rig.keyframe_insert('rotation_euler', frame=int(f))
            mw_inv = (Matrix.Translation(rig.location) @ rig.rotation_euler.to_matrix().to_4x4()).inverted()
            for s in feet:
                pb = rig.pose.bones['foot_ctrl.' + s]
                pb.matrix = mw_inv @ foot_m[s][i]
                pb.keyframe_insert('location', frame=int(f))
                pb.keyframe_insert('rotation_euler', frame=int(f))
                heel, toe = pivots[s][i]
                tp = rig.pose.bones['toe_pivot.' + s]
                hp = rig.pose.bones['heel_pivot.' + s]
                tp.rotation_mode = hp.rotation_mode = 'XYZ'
                tp.rotation_euler = (math.radians(heel), 0, 0)      # toe_pivot +X = heel up (tested)
                hp.rotation_euler = (math.radians(toe), 0, 0)
                tp.keyframe_insert('rotation_euler', frame=int(f))
                hp.keyframe_insert('rotation_euler', frame=int(f))

    leg_max = 0.985 * (rig.data.bones['thigh.L'].length + rig.data.bones['shin.L'].length)
    zoff = extra.copy()
    apply(zoff)
    set_interp(rig, 'LINEAR', path_prefix='location')
    set_interp(rig, 'LINEAR', path_prefix='rotation_euler')
    for s in feet:
        for nm in ('foot_ctrl.', 'toe_pivot.', 'heel_pivot.'):
            set_interp(rig, 'LINEAR', path_prefix=f'pose.bones["{nm}{s}"]')
    if not auto_drop:
        return zoff
    # measure the reach per frame, lower the body where needed
    need = np.zeros(len(frames))
    for i, f in enumerate(frames):
        sc.frame_set(int(f))
        mw = rig.matrix_world
        for s in feet:
            hip = mw @ rig.pose.bones['thigh.' + s].head
            ank = mw @ rig.pose.bones['foot_ik.' + s].head
            d = hip - ank
            dh = math.hypot(d.x, d.y)
            if dh >= leg_max:
                dz = d.z
            else:
                dz = d.z - math.sqrt(leg_max ** 2 - dh ** 2)
            need[i] = max(need[i], dz)
    need = np.maximum(need, 0.0)
    if need.max() > 1e-4:
        r = 3
        dil = np.array([need[max(0, i - r):i + r + 1].max() for i in range(len(need))])
        sm = smooth(dil, 2.0)
        zoff = extra + np.maximum(sm, need)
        apply(zoff)
    return zoff


# ----------------------------------------------------------------------------------------------------------
# props
# ----------------------------------------------------------------------------------------------------------

def focus_empty(rig, bone='head', offset=(0.0, 0.0, 0.0), name="Focus_Rust"):
    """Empty riding on a rig bone (DOF focus object)."""
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    RP.attach(e, rig, bone, Matrix.Translation(offset))
    return e


def add_phone(rig, in_hand=True, screen="#1A222B", glow=0.35):
    """Phone in the left hoof. Any material whose image file can't be found (the UI plate paths in phone.blend are
    relative to that file and break on append -> magenta) is replaced by a plain lit screen: in 05 and 09 the
    screen faces Rust, away from the camera."""
    root = RP.append_phone()
    if in_hand:
        RP.hold_phone(rig, root)
    phone_dir = os.path.dirname(RP.PHONE)
    for im in bpy.data.images:
        if im.source in ('FILE', 'SEQUENCE') and not im.packed_file:
            fp = bpy.path.abspath(im.filepath)
            if not os.path.exists(fp):
                alt = os.path.normpath(os.path.join(phone_dir, im.filepath.lstrip('/').replace('//', '', 1)))
                if os.path.exists(alt):
                    im.filepath = alt
    bad = set()
    for o in [root] + list(root.children_recursive):
        if o.type != 'MESH':
            continue
        for slot in o.material_slots:
            m = slot.material
            if m and m.node_tree and any(n.bl_idname == 'ShaderNodeTexImage' and (
                    n.image is None or (not n.image.packed_file and n.image.source == 'FILE' and
                                        not os.path.exists(bpy.path.abspath(n.image.filepath))))
                    for n in m.node_tree.nodes):
                bad.add(m.name)
    if bad:
        scr = bpy.data.materials.get("GL_PhoneScreen") or C.new_material("GL_PhoneScreen", screen, rough=0.08)
        p = scr.node_tree.nodes.get('Principled BSDF')
        p.inputs['Emission Color'].default_value = (0.55, 0.62, 0.70, 1.0)
        p.inputs['Emission Strength'].default_value = glow
        for o in [root] + list(root.children_recursive):
            if o.type == 'MESH':
                for slot in o.material_slots:
                    if slot.material and slot.material.name in bad:
                        slot.material = scr
    return root


def phone_objects(root):
    return [root] + list(root.children_recursive)


def key_visible(obs, frame, visible):
    for o in obs:
        o.hide_render = not visible
        o.hide_viewport = not visible
        o.keyframe_insert('hide_render', frame=frame)
        o.keyframe_insert('hide_viewport', frame=frame)
        for fc in fcurves_of(o):
            if fc.data_path.startswith('hide'):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'


# ----------------------------------------------------------------------------------------------------------
# camera
# ----------------------------------------------------------------------------------------------------------

def camera_track(name, lens, keys, f0, f1, v0=0.7, v1=0.7, fstop=None, focus=None, sensor=36.0,
                 shake=0.0, seed=3, roll=0.0):
    """Per-frame camera from keys [(t 0..1, loc, target)] (Catmull-Rom through the keys) with an eased global
    progress (start/end velocities v0/v1 > 0: still moving at the cuts). `focus`: callable(frame)->distance
    or an object. `shake`: tiny handheld drift amplitude (m)."""
    sc = bpy.context.scene
    cam = C.camera(name, focal=lens, loc=tuple(keys[0][1]), target=tuple(keys[0][2]), sensor=sensor,
                   clip=(0.02, 120000.0))
    cam.data.sensor_fit = 'HORIZONTAL'
    if fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = fstop
        if isinstance(focus, bpy.types.Object):
            cam.data.dof.focus_object = focus
    ts = np.array([k[0] for k in keys], float)
    L = np.array([k[1] for k in keys], float)
    T = np.array([k[2] for k in keys], float)
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6.28, 6)

    def interp(P, u):
        if len(P) == 2:
            return P[0] + (P[1] - P[0]) * u
        # piecewise Catmull-Rom over the key params
        out = []
        for c in range(3):
            out.append(np.interp(u, ts, P[:, c]) if len(P) < 3 else _cr(ts, P[:, c], u))
        return np.array(out)

    n = f1 - f0
    prev = None
    for f in range(f0, f1 + 1):
        t = (f - f0) / n
        u = float(hermite01(t, v0, v1))
        loc = interp(L, u)
        tgt = interp(T, u)
        if shake:
            tt = f / 24.0
            loc = loc + shake * np.array([math.sin(tt * 1.3 + ph[0]) + 0.5 * math.sin(tt * 2.9 + ph[1]),
                                          math.sin(tt * 1.1 + ph[2]) * 0.6,
                                          math.sin(tt * 1.7 + ph[3]) + 0.4 * math.sin(tt * 3.3 + ph[4])])
        cam.location = Vector(loc)
        q = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y')
        e = q.to_euler('XYZ', prev) if prev is not None else q.to_euler('XYZ')
        if roll:
            e = (e.to_matrix() @ Matrix.Rotation(math.radians(roll(f) if callable(roll) else roll), 3, 'Z')
                 ).to_euler('XYZ', e)
        prev = e
        cam.rotation_euler = e
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        if fstop and callable(focus):
            cam.data.dof.focus_distance = focus(f, Vector(loc))
            cam.data.dof.keyframe_insert('focus_distance', frame=f)
    set_interp(cam, 'LINEAR')
    if cam.data.animation_data:
        set_interp(cam.data, 'LINEAR')
    sc.camera = cam
    return cam


def _cr(ts, ys, u):
    """Catmull-Rom (centripetal-ish via param ts) of scalar values ys at param u."""
    i = int(np.clip(np.searchsorted(ts, u) - 1, 0, len(ts) - 2))
    t0, t1 = ts[i], ts[i + 1]
    s = (u - t0) / (t1 - t0) if t1 > t0 else 0.0
    p0 = ys[i - 1] if i > 0 else ys[i] - (ys[i + 1] - ys[i])
    p1, p2 = ys[i], ys[i + 1]
    p3 = ys[i + 2] if i + 2 < len(ys) else ys[i + 1] + (ys[i + 1] - ys[i])
    return 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s * s +
                  (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3)


# ----------------------------------------------------------------------------------------------------------
# render settings, playblast, stills, mp4, package
# ----------------------------------------------------------------------------------------------------------

def preview_settings(sc, a, spp=12):
    eng = a.get("engine", "CYCLES")
    res = a.get("res") or (960, 540)
    C.setup_render("EEVEE" if eng == "EEVEE" else "CYCLES", res=res, pct=a.get("pct", 100),
                   samples=a.get("spp") or spp)
    if eng != "EEVEE":
        cy = sc.cycles
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.05
        cy.max_bounces = 4
        cy.diffuse_bounces = 2
        cy.glossy_bounces = 2
        cy.transmission_bounces = 4
        cy.transparent_max_bounces = 16
        cy.use_denoising = True
        cy.denoiser = 'OPENIMAGEDENOISE'
        try:
            cy.denoising_use_gpu = True
        except Exception:
            pass
        sc.render.use_persistent_data = False   # True renders shape-keyed meshes black (gear-builder, 23:5x)
        if a.get("device", "GPU") == "CPU":
            cy.device = 'CPU'
            sc.render.threads_mode = 'AUTO'
    sc.render.use_motion_blur = bool(a.get("mblur"))
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'


def final_settings(sc, frames, spp=FINAL_SPP):
    C.setup_render("CYCLES", res=(1920, 1080), pct=100, samples=spp)
    cy = sc.cycles
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    try:
        cy.denoising_use_gpu = True
    except Exception:
        pass
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 24
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_persistent_data = False   # True renders shape-keyed meshes black (gear-builder, 23:5x)
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.filepath = "//frames/####.png"
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    sc.render.use_file_extension = True


def render_frames(sc, shot, out_dir, frames):
    os.makedirs(out_dir, exist_ok=True)
    times = []
    for f in frames:
        t = time.time()
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out_dir, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        times.append(time.time() - t)
        log(shot, f"frame {f} {times[-1]:.1f}s -> {sc.render.filepath}")
    return times


def mp4(png_dir, out, fps=24, pattern="%04d.png", start=1):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [FFMPEG, "-v", "error", "-y", "-framerate", str(fps), "-start_number", str(start), "-i",
           os.path.join(png_dir, pattern), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset",
           "medium", out]
    subprocess.run(cmd, check=True)
    return out


def sheet(paths, out, cols=4, width=480):
    """Contact sheet of PNGs (OpenImageIO via numpy; no Blender UI)."""
    import OpenImageIO as oiio
    ims = []
    for p in paths:
        b = oiio.ImageBuf(p)
        sp = b.spec()
        h = int(round(width * sp.height / sp.width))
        r = oiio.ImageBufAlgo.resize(b, roi=oiio.ROI(0, width, 0, h, 0, 1, 0, 3))
        a = r.get_pixels(oiio.FLOAT)[..., :3]
        ims.append(a)
    if not ims:
        return None
    h, w = ims[0].shape[:2]
    rows = (len(ims) + cols - 1) // cols
    canvas = np.ones((rows * h + (rows - 1) * 4, cols * w + (cols - 1) * 4, 3), np.float32) * 0.1
    for i, a in enumerate(ims):
        r, c = divmod(i, cols)
        canvas[r * (h + 4):r * (h + 4) + h, c * (w + 4):c * (w + 4) + w] = a[:h, :w]
    o = oiio.ImageBuf(oiio.ImageSpec(canvas.shape[1], canvas.shape[0], 3, oiio.UINT8))
    o.set_pixels(oiio.ROI(), canvas)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    o.write(out)
    return out


def run_outputs(shot, sc, nframes, a, still_default=None):
    """Handle --still / --blocking / --save after the shot is built."""
    os.makedirs(PREV, exist_ok=True)
    tag = ("_" + a["tag"]) if a.get("tag") else ""
    if a.get("save"):
        bpy.ops.wm.save_as_mainfile(filepath=a["save"], compress=True)
        log(shot, "saved", a["save"])
    if a["still"]:
        preview_settings(sc, a, spp=16)
        outs = []
        for f in a["still"]:
            p = os.path.join(PREV, f"shot{shot}{tag}_f{f:04d}.png")
            t = time.time()
            sc.frame_set(f)
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            log(shot, f"still f{f} {time.time() - t:.1f}s -> {p}")
            outs.append(p)
        if len(outs) > 1:
            sheet(outs, os.path.join(PREV, f"shot{shot}{tag}_stills_sheet.png"), cols=min(4, len(outs)))
    if a["blocking"]:
        preview_settings(sc, a, spp=12)
        f0, f1 = a["frames"] or (1, nframes)
        out_dir = os.path.join(BLOCKING, f"shot-{shot}")
        times = render_frames(sc, shot, out_dir, range(f0, f1 + 1))
        log(shot, f"playblast {len(times)} frames, mean {np.mean(times):.1f}s/frame")
        if (f0, f1) == (1, nframes):
            m = mp4(out_dir, os.path.join(PREV, f"shot{shot}_blocking{tag}.mp4"))
            log(shot, "mp4", m)
        if a.get("sheet", True):
            pick = sorted(set([f0] + list(range(f0, f1 + 1, max(1, (f1 - f0) // 11))) + [f1]))[:16]
            sh = sheet([os.path.join(out_dir, f"{f:04d}.png") for f in pick],
                       os.path.join(PREV, f"shot{shot}_blocking{tag}_sheet.png"), cols=4)
            log(shot, "sheet", sh)


def save_package(shot, sc, nframes, title, cam_name, notes, spp=FINAL_SPP, est_s=60.0, extra=None):
    """Self-contained render package (PRODUCTION.md section 0)."""
    pkg = os.path.join(REMOTE, f"shot-{shot}")
    os.makedirs(os.path.join(pkg, "frames"), exist_ok=True)
    final_settings(sc, nframes, spp)
    sc.frame_set(1)
    path = os.path.join(pkg, f"shot-{shot}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True)
    bpy.ops.file.pack_all()
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    missing = [im.name for im in bpy.data.images if not im.packed_file and im.source == 'FILE']
    info = {
        "shot": shot, "title": title, "frames": [1, nframes], "fps": 24, "resolution": [1920, 1080],
        "engine": "CYCLES", "samples": spp, "adaptive_threshold": 0.01, "denoiser": "OPENIMAGEDENOISE",
        "motion_blur": True, "output": "//frames/####.png", "camera": cam_name,
        "est_s_per_frame": est_s, "est_vram_gb": 8.0, "notes": notes,
        "unpacked_images": missing, "libraries": [l.filepath for l in bpy.data.libraries],
    }
    if extra:
        info.update(extra)
    with open(os.path.join(pkg, "shot.json"), "w") as fh:
        json.dump(info, fh, indent=2)
    log(shot, "package saved", path, "unpacked:", missing, "libraries:", list(bpy.data.libraries))
    return path

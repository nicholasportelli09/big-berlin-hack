"""Crest shots 11, 12, 13 (layout-crest lane): shared set, Rust, pennant, camera, playblast and package helpers.

Each shot script builds its whole scene from scratch, headless, through the slot wrapper:

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot11.py -- --blocking         # playblast
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot11.py -- --stills 1,15,72   # review stills
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot11.py -- --package          # cloud package

Options: --proxy (force the proxy crest), --no-terrain, --engine EEVEE|CYCLES, --spp N, --res 960x540,
--fur none|preview|final, --frames a-b (playblast sub-range), --tag name (still names).

Local crest frame (metres, Z up)
- Origin = the summit pad at snow level, where Rust stands in shot 13. Local +Y = real azimuth AZ (222 deg,
  the view toward the Matterhorn, which sits ~23 deg right of +Y, 11.9 km away). Every crest camera looks
  roughly along +Y, so the low warm sun (SUN_ROT, toward +X+Y) is in front of the lens on the right.
- The approach ridge (shot 11) climbs from -Y and bends right into the summit; the left flank (-X) falls to
  the sea of clouds, the right flank (+X) carries the rock outcrops. The flag stands at FLAG_XY from shot 12 on.
- Until the world-builder's crest.blend exists (collections Crest, Clouds, CrestBG + LAYOUT.md) the set is a
  proxy built here with the world-builder's own kit (worldkit: real Zermatt terrain, sea of clouds, snow, rock).
"""
import bpy, bmesh, math, os, sys, json, time, subprocess, shutil
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "assets")):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import common as C  # noqa: E402
import worldkit as W  # noqa: E402
import rust_pose as RP  # noqa: E402

FPS = 24
FRAMES = {"11": 72, "12": 48, "13": 84}
CREST_BLEND = os.path.join(C.BLEND, "crest.blend")
GEAR_BLEND = os.path.join(C.BLEND, "gear.blend")
BLOCK_DIR = os.path.join(C.ASSETS, "renders", "blocking")
WIP_DIR = os.path.join(C.ASSETS, "renders", "wip")
PREV_DIR = os.path.join(C.PREVIEWS, "crest")
REMOTE = os.path.join(C.ASSETS, "remote")
STATUS = os.path.join(C.ASSETS, "status", "crest-shots.md")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"

# ---------------------------------------------------------------- layout (proxy; see the module docstring)
VANTAGE = (13833.0, 10740.0, 2990.0)    # terrain coords of the summit (Rothorn, as the glacier set)
AZ = 222.0                              # real azimuth of local +Y (Matterhorn ~23 deg right of +Y)
SUN_ELEV, SUN_ROT = 13.0, 62.0          # low warm sun from camera right (crest cameras look ~+Y); within 10 deg of
                                        # the glacier set's sun (same vantage + AZ, sun_rot 71)
SUN_STRENGTH, SUN_COLOR = 45.0, "#FFD9A8"
DECK_Z = W.DECK_ALT - VANTAGE[2]        # sea of clouds, ~40 m below the summit
FLAG_XY = (0.50, 0.06)                  # where the pennant goes in (shot 12) and stays (13, 14)
FLAG_DEPTH = 0.11                       # ferrule below the snow surface once planted
CAM_COLL = "CrestCams"


def log(*a):
    print("[crest]", *a, flush=True)


# ================================================================ arguments
def parse_args(shot):
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = dict(shot=shot, blocking=False, stills=[], package=False, proxy=False, terrain=True, engine="EEVEE",
             spp=None, res=(960, 540), fur="none", frames=None, tag="", save_wip=False, sheet=True,
             overview=False)
    i = 0
    while i < len(a):
        k = a[i]
        nxt = a[i + 1] if i + 1 < len(a) else None
        if k == "--blocking":
            o["blocking"] = True
        elif k == "--stills":
            o["stills"] = [int(x) for x in nxt.split(",") if x]
            i += 1
        elif k == "--package":
            o["package"] = True
        elif k == "--proxy":
            o["proxy"] = True
        elif k == "--no-terrain":
            o["terrain"] = False
        elif k == "--engine":
            o["engine"] = nxt.upper()
            i += 1
        elif k == "--spp":
            o["spp"] = int(nxt)
            i += 1
        elif k == "--res":
            w, h = nxt.lower().split("x")
            o["res"] = (int(w), int(h))
            i += 1
        elif k == "--fur":
            o["fur"] = nxt
            i += 1
        elif k == "--frames":
            f0, f1 = nxt.split("-")
            o["frames"] = (int(f0), int(f1))
            i += 1
        elif k == "--tag":
            o["tag"] = nxt
            i += 1
        elif k == "--save-wip":
            o["save_wip"] = True
        elif k == "--no-sheet":
            o["sheet"] = False
        elif k == "--overview":
            o["overview"] = True
        i += 1
    return o


# ================================================================ small math
def sstep(e0, e1, x):
    return float(W.smoothstep(e0, e1, x))


def hermite(keys, f):
    """C1 Catmull-Rom/Hermite spline through keys [(frame, value), ...] (value: float or sequence);
    one-sided tangents at the ends, so the motion keeps its velocity at the cut."""
    ts = [float(k[0]) for k in keys]
    vs = [np.asarray(k[1], dtype=np.float64) for k in keys]
    n = len(ts)
    if n == 1:
        return vs[0]

    def tan(i):
        if i == 0:
            return (vs[1] - vs[0]) / (ts[1] - ts[0])
        if i == n - 1:
            return (vs[-1] - vs[-2]) / (ts[-1] - ts[-2])
        return (vs[i + 1] - vs[i - 1]) / (ts[i + 1] - ts[i - 1])
    if f <= ts[0]:
        return vs[0] + tan(0) * (f - ts[0])
    if f >= ts[-1]:
        return vs[-1] + tan(n - 1) * (f - ts[-1])
    i = max(j for j in range(n - 1) if ts[j] <= f)
    h = ts[i + 1] - ts[i]
    u = (f - ts[i]) / h
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    return h00 * vs[i] + h10 * h * tan(i) + h01 * vs[i + 1] + h11 * h * tan(i + 1)


def ease_io(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# ================================================================ the crest line (proxy)
def _heading_up(s):
    """Azimuth (deg from +Y toward +X) of the uphill direction at horizontal distance s below the summit:
    the ridge bends right as it rises (0 deg low down -> 34 deg on the summit), inside shot 11's view."""
    return 34.0 * (1.0 - sstep(0.3, 2.8, s))


def _slope_up(s):
    """Slope (deg) of the approach ridge at distance s below the summit: a small rounded pad on top, ~30 deg
    on the last metres (shot 11: Rust's legs reach only 0.25 m), steepening into the clouds."""
    return 5.0 + 18.0 * sstep(0.22, 0.85, s) + 4.0 * sstep(1.5, 4.0, s) + 8.0 * sstep(4.0, 10.0, s) + \
        16.0 * sstep(10.0, 25.0, s)


def _heading_far(s):
    return 34.0 + 8.0 * sstep(1.0, 8.0, s)


def _slope_far(s):
    return 6.0 + 26.0 * sstep(0.25, 1.6, s) + 18.0 * sstep(3.0, 16.0, s)


def spine(ds=0.02, length=70.0):
    """Crest line as (n, 3) points from the far end of the approach ridge, through the summit (origin), down
    the far side. Returns (points, s_signed) with s < 0 on the approach side, 0 at the summit."""
    back = [(0.0, 0.0, 0.0)]
    x = y = z = 0.0
    s = 0.0
    while s < length:
        hd = math.radians(_heading_up(s + ds * 0.5))
        sl = math.radians(_slope_up(s + ds * 0.5))
        x -= math.sin(hd) * ds
        y -= math.cos(hd) * ds
        z -= math.tan(sl) * ds
        s += ds
        back.append((x, y, z))
    far = []
    x = y = z = 0.0
    s = 0.0
    while s < length:
        hd = math.radians(_heading_far(s + ds * 0.5))
        sl = math.radians(_slope_far(s + ds * 0.5))
        x += math.sin(hd) * ds
        y += math.cos(hd) * ds
        z -= math.tan(sl) * ds
        s += ds
        far.append((x, y, z))
    pts = np.array(back[::-1] + far, dtype=np.float64)
    nb = len(back) - 1
    ss = (np.arange(len(pts)) - nb) * ds
    return pts, ss


_SPINE = None


def spine_cached():
    global _SPINE
    if _SPINE is None:
        pts, ss = spine()
        kd = KDTree(len(pts))
        for i, p in enumerate(pts):
            kd.insert((p[0], p[1], 0.0), i)
        kd.balance()
        tang = np.gradient(pts[:, :2], axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        _SPINE = (pts, ss, kd, tang)
    return _SPINE


def spine_at(s_signed):
    """Point (x, y, z) on the crest line at signed distance s (negative = below the summit, approach side)
    and the uphill walking heading there in rust_pose.place() convention (0 = facing -Y)."""
    pts, ss, kd, tang = spine_cached()
    i = int(np.clip(np.searchsorted(ss, s_signed), 1, len(ss) - 1))
    t = (s_signed - ss[i - 1]) / (ss[i] - ss[i - 1])
    p = pts[i - 1] * (1 - t) + pts[i] * t
    d = tang[i]
    az = math.degrees(math.atan2(d[0], d[1]))       # direction of increasing s (uphill on the approach)
    return Vector(p), 180.0 - az


def crest_frame(s_signed):
    """Right-handed frame on the crest line at s: (origin, fwd (uphill, horizontal), right, up)."""
    p, hd = spine_at(s_signed)
    a = math.radians(180.0 - hd)
    fwd = Vector((math.sin(a), math.cos(a), 0.0))
    right = Vector((fwd.y, -fwd.x, 0.0))
    return p, fwd, right, Vector((0, 0, 1))


def path_point(s_back, d=0.0, h=0.0, ground=None):
    """World point s_back metres (horizontal, along the crest) below the summit, d to the right, h above the
    ground (exact ground if `ground` is given, else above the crest line)."""
    p, fwd, right, up = crest_frame(-s_back)
    q = p + right * d
    if ground is not None:
        q.z = ground.z(q.x, q.y)
    return q + Vector((0, 0, h))


def _ridge_height(X, Y):
    """Height field of the proxy crest (numpy, any shape)."""
    pts, ss, kd, tang = spine_cached()
    shp = X.shape
    xs, ys = X.ravel(), Y.ravel()
    idx = np.empty(len(xs), dtype=np.int64)
    for k in range(len(xs)):
        idx[k] = kd.find((xs[k], ys[k], 0.0))[1]
    P = pts[idx]
    T = tang[idx]
    dx, dy = xs - P[:, 0], ys - P[:, 1]
    along = dx * T[:, 0] + dy * T[:, 1]
    s = ss[idx] + along
    d = dx * T[:, 1] - dy * T[:, 0]                      # + = right of the uphill direction
    zc = P[:, 2] + along * np.interp(s, ss, np.gradient(pts[:, 2], ss))
    widen = 1.0 + 1.7 * np.exp(-0.5 * (s / 0.65) ** 2)   # the summit pad is rounder and wider
    left = d < 0
    w = np.where(left, 0.30, 0.52) * widen
    c1 = np.where(left, 1.40, 0.92)
    c2 = np.where(left, 0.55, 0.36)
    d0 = np.where(left, 2.2, 3.2)
    ad = np.abs(d)
    drop = w * c1 * (np.sqrt(1.0 + (ad / w) ** 2) - 1.0) + c2 * np.maximum(ad - d0, 0.0) ** 1.55
    # snow surface: soft wind-sculpted undulation (cm near the path, decimetres-metres on the flanks)
    n1 = W.fbm(xs / 0.45, ys / 0.45, 3, seed=301) * 0.010
    n2 = W.fbm(xs / 1.6, ys / 1.6, 3, seed=302) * 0.030
    n3 = W.fbm(xs / 4.5, ys / 4.5, 4, seed=303) * 0.35 * W.smoothstep(0.9, 3.0, ad)
    n4 = W.fbm(xs / 18.0, ys / 18.0, 4, seed=304) * 2.5 * W.smoothstep(4.0, 16.0, ad)
    # a small cornice lip on the cloud side of the summit (reads in shots 12-13)
    lip = 0.05 * np.exp(-0.5 * ((d + 0.55 * widen) / 0.18) ** 2) * np.exp(-0.5 * (s / 1.2) ** 2)
    z = zc - drop + n1 + n2 + n3 + n4 + lip
    return z.reshape(shp)


def build_ridge(coll, snow_mat):
    t0 = time.time()
    xs = W.geometric_axis(-3.2, 3.4, 0.025, -48.0, 48.0, growth=1.075)
    ys = W.geometric_axis(-4.2, 3.2, 0.025, -56.0, 52.0, growth=1.075)
    X, Y = np.meshgrid(xs, ys)
    Z = _ridge_height(X, Y)
    me, used = W.grid_mesh("Crest_Snow", X, Y, Z)
    co = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)[used]
    W.set_point_attr(me, "rest", co)
    me.materials.append(snow_mat)
    ob = W.new_object("Crest_Snow", me, coll)
    log(f"ridge {len(co)} verts in {time.time() - t0:.1f}s")
    return ob


# rocks: (s_signed, d, size xyz, sink fraction, seed, yaw deg)
ROCKS = [
    # right flank outcrops along the approach (shot 11 frame right)
    (-1.55, 0.95, (0.55, 0.42, 0.34), 0.45, 11, 20), (-2.35, 1.10, (0.85, 0.60, 0.48), 0.45, 12, -10),
    (-0.95, 1.25, (0.45, 0.38, 0.30), 0.50, 13, 40), (-3.40, 1.55, (1.30, 0.85, 0.70), 0.45, 14, 5),
    (-4.60, 1.40, (0.75, 0.55, 0.42), 0.50, 15, 70), (-1.95, 1.85, (1.10, 0.75, 0.55), 0.50, 16, -30),
    (-0.45, 1.05, (0.38, 0.30, 0.24), 0.45, 17, 15), (-5.80, 2.10, (1.70, 1.10, 0.80), 0.50, 18, 25),
    # summit rocks (shots 12-14)
    (0.75, -0.45, (0.42, 0.34, 0.26), 0.45, 21, 10), (0.95, 0.55, (0.55, 0.45, 0.32), 0.45, 22, -25),
    (0.20, 1.05, (0.40, 0.32, 0.22), 0.40, 23, 60), (-0.15, -0.95, (0.36, 0.30, 0.20), 0.45, 24, -50),
    (1.50, 0.05, (0.70, 0.55, 0.40), 0.50, 25, 5), (0.55, 1.45, (0.65, 0.50, 0.40), 0.50, 26, 30),
    # left flank, snowier and smaller
    (-1.30, -1.10, (0.40, 0.32, 0.22), 0.55, 31, 0), (-2.80, -1.45, (0.60, 0.45, 0.30), 0.55, 32, 45),
    (-0.60, -1.25, (0.30, 0.26, 0.18), 0.55, 33, -20),
]


def build_rocks(coll, rock_mat):
    obs = []
    for i, (s, d, size, sink, seed, yaw) in enumerate(ROCKS):
        p, fwd, right, up = crest_frame(s)
        q = p + right * d
        z = float(_ridge_height(np.array([[q.x]]), np.array([[q.y]]))[0, 0])
        me = W.make_rock(f"Crest_Rock.{i:02d}", size=size, seed=seed, npts=26, subdiv=2, noise_amp=0.07)
        me.materials.append(rock_mat)
        ob = W.new_object(f"Crest_Rock.{i:02d}", me, coll, loc=(q.x, q.y, z - size[2] * sink))
        ob.rotation_euler = (math.radians(4.0 * ((seed % 5) - 2)), math.radians(3.0 * ((seed % 3) - 1)),
                             math.radians(yaw))
        obs.append(ob)
    return obs


def build_proxy_set(terrain=True):
    """Proxy crest + sea of clouds + real terrain background + sky and sun (world-builder kit)."""
    t0 = time.time()
    sc = bpy.context.scene
    root = W.collection("CrestProxy")
    c_crest = W.collection("Crest", root)
    c_clouds = W.collection("Clouds", root)
    c_bg = W.collection("CrestBG", root)
    W.world(SUN_ELEV, SUN_ROT)
    sun = C.sun_lamp(SUN_ELEV, SUN_ROT, strength=SUN_STRENGTH, color=SUN_COLOR, angle_deg=0.6)
    if terrain and os.path.exists(os.path.join(C.BLEND, "terrain.blend")):
        W.append_terrain(c_bg, VANTAGE, AZ, hide_radius=1300.0, deck_alt=W.DECK_ALT, sun=(SUN_ELEV, SUN_ROT))
        log(f"terrain appended {time.time() - t0:.1f}s")
    haze = None
    for ng in bpy.data.node_groups:
        if ng.name.startswith("WK_Haze"):
            W.set_haze_sky(ng, SUN_ELEV, SUN_ROT)
            haze = haze or ng
    if haze is None:
        haze = W.haze_group(sky=dict(elev=SUN_ELEV, rot=SUN_ROT))
    snow = W.snow_material("CR_Snow", sparkle=0.35, ripple_dir=math.radians(30.0), ripple=0.6)
    rock = W.rock_material("CR_Rock", texset="rock_face_03", scale=0.9, snow_cover=0.75)
    ridge = build_ridge(c_crest, snow)
    build_rocks(c_crest, rock)
    deck = W.cloud_deck("Cloud_Deck", c_clouds, DECK_Z, r0=14.0, r1=60000.0, n_ang=1080, n_rings=220, seed=40,
                        amp=0.55)
    deck.data.materials.append(W.cloud_material(haze, name="CR_Cloud", mfp=18.0))
    W.set_alt_offset(VANTAGE[2])
    log(f"proxy set built {time.time() - t0:.1f}s")
    return dict(ground=["Crest_Snow"], sun=sun, ridge=ridge, deck=deck)


def crest_blend_ready():
    if not os.path.exists(CREST_BLEND):
        return False
    try:
        with bpy.data.libraries.load(CREST_BLEND, link=False) as (src, dst):
            names = list(src.collections)
        return all(n in names for n in ("Crest", "Clouds", "CrestBG"))
    except Exception:
        return False


def build_set(opts):
    if not opts["proxy"] and crest_blend_ready():
        log("crest.blend is ready but the swap is not wired yet: using the proxy (see crest-shots.md)")
    return build_proxy_set(terrain=opts["terrain"])


# ================================================================ ground queries
class Ground:
    """Ray casts straight down onto the set's snow surfaces (evaluated meshes)."""

    def __init__(self, names):
        dg = bpy.context.evaluated_depsgraph_get()
        self.trees = []
        for n in names:
            ob = bpy.data.objects.get(n)
            if ob is None:
                continue
            self.trees.append((BVHTree.FromObject(ob, dg), ob.matrix_world.copy()))

    def hit(self, x, y):
        best = None
        for tree, mw in self.trees:
            inv = mw.inverted()
            o = inv @ Vector((x, y, 200.0))
            d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
            loc, nrm, _, _ = tree.ray_cast(o, d, 1000.0)
            if loc is not None:
                wl = mw @ loc
                wn = (mw.to_3x3().inverted().transposed() @ nrm).normalized()
                if best is None or wl.z > best[0].z:
                    best = (wl, wn)
        return best

    def z(self, x, y, default=0.0):
        h = self.hit(x, y)
        return default if h is None else h[0].z

    def normal(self, x, y, radius=0.06):
        """Smoothed normal from a small finite-difference stencil (no facet noise)."""
        zx1, zx0 = self.z(x + radius, y), self.z(x - radius, y)
        zy1, zy0 = self.z(x, y + radius), self.z(x, y - radius)
        return Vector((-(zx1 - zx0) / (2 * radius), -(zy1 - zy0) / (2 * radius), 1.0)).normalized()


# ================================================================ Rust
def load_rust(fur="none"):
    rig = RP.append_rust()
    RP.set_fur(rig, fur)
    rig.animation_data_clear()
    RP.reset(rig)
    return rig


def rust_objects(rig):
    obs = set()
    for c in rig.users_collection:
        obs.update(c.all_objects)
    return obs


def hide_stowed_pennant(rig, hidden=True):
    for ob in rust_objects(rig):
        if "roll" in ob.name.lower():
            ob.hide_render = ob.hide_viewport = hidden


def heading_vec(heading_deg):
    a = math.radians(heading_deg)
    return Vector((math.sin(a), -math.cos(a), 0.0))


def foot_matrix(ground, xy, heading_deg, lift=0.0, pitch=0.0, roll=0.0, align=0.8, sink=0.0):
    """World matrix for a foot_ctrl bone: contact point under the ankle on the ground at xy, toes along
    heading, tilted toward the surface normal by `align`, raised by `lift`, pitched (toe up +) and rolled."""
    x, y = xy[0], xy[1]
    z = ground.z(x, y)
    n = ground.normal(x, y)
    up = Vector((0, 0, 1)).lerp(n, align).normalized()
    fwd = heading_vec(heading_deg)
    fwd = (fwd - up * fwd.dot(up)).normalized()
    xax = fwd.cross(up)
    M = Matrix((xax, fwd, up)).transposed().to_4x4()
    if pitch:
        M = M @ Matrix.Rotation(math.radians(pitch), 4, 'X')
    if roll:
        M = M @ Matrix.Rotation(math.radians(roll), 4, 'Y')
    M.translation = Vector((x, y, z - sink)) + up * lift
    return M


def set_bone_world(rig, bone, Mw):
    pb = rig.pose.bones[bone]
    pb.matrix = rig.matrix_world.inverted() @ Mw
    bpy.context.view_layer.update()


def bone_head_world(rig, bone):
    return rig.matrix_world @ rig.pose.bones[bone].head


def leg_stretch(rig, side):
    """(hip-joint -> ankle distance) / (thigh + shin length) for the current pose; > ~0.985 = leg too long."""
    L = '.' + side
    th, sh = rig.pose.bones['thigh' + L], rig.pose.bones['shin' + L]
    reach = th.bone.length + sh.bone.length
    hip = rig.matrix_world @ th.head
    ank = rig.matrix_world @ rig.pose.bones['foot_ik' + L].head
    return (ank - hip).length / reach


def set_hips(rig, P_world, heading_deg, lean=0.0, roll=0.0, twist=0.0, stretch=0.95, drop=0.5):
    """Place the hips bone head at (x, y) of P_world, as high as P_world.z allows while both legs stay within
    `stretch` of full reach (binary search; lower stretch = more bent knees). The body is yawed to heading_deg,
    leaned forward by `lean` degrees, rolled (+ = drop the left hip) and twisted. Returns the world point."""
    pb = rig.pose.bones['hips']
    rest = pb.bone.matrix_local
    rig_h = math.degrees(rig.matrix_world.to_euler().z)
    R = (Matrix.Rotation(math.radians(heading_deg - rig_h + twist), 4, 'Z') @
         Matrix.Rotation(math.radians(lean), 4, 'X') @ Matrix.Rotation(math.radians(-roll), 4, 'Y'))
    inv = rig.matrix_world.inverted()
    P = Vector(P_world)

    def put(z):
        Pa = inv @ Vector((P.x, P.y, z))
        pb.matrix = Matrix.Translation(Pa) @ R @ rest.to_3x3().to_4x4()
        bpy.context.view_layer.update()
        return max(leg_stretch(rig, 'L'), leg_stretch(rig, 'R'))
    if put(P.z) <= stretch:
        return P
    lo, hi = P.z - drop, P.z
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        if put(mid) <= stretch:
            lo = mid
        else:
            hi = mid
    put(lo)
    return Vector((P.x, P.y, lo))


def apply_pose(rig, spec, weight=1.0):
    """Blend a pose dict (rust_pose format, or a named pose) onto the current body pose without resetting."""
    RP.pose(rig, spec, weight=weight, reset_body=False)


def key_rig(rig, frame, interp='BEZIER'):
    RP.key(rig, frame, interp=interp)


def fcurves_of(idb):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return []
    return RP._fcurves(ad.action)


def set_interp(idb, interp='BEZIER', handles='AUTO_CLAMPED'):
    for fc in fcurves_of(idb):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == 'BEZIER':
                kp.handle_left_type = kp.handle_right_type = handles
        fc.update()


# ================================================================ pennant (gear.blend)
def load_pennant():
    """Append the deployed pennant (pole origin = ferrule tip, flag flies toward local +X)."""
    with bpy.data.libraries.load(GEAR_BLEND, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == "Pennant"]
    coll = dst.collections[0]
    bpy.context.scene.collection.children.link(coll)
    pole = bpy.data.objects["Pennant"]
    flag = bpy.data.objects["Pennant.Flag"]
    return pole, flag


def pennant_wind(flag, pairs):
    import gear as G
    G.pennant_wind_keys(flag, pairs)


def flag_base(ground):
    """World point where the ferrule enters the snow at FLAG_XY."""
    return Vector((FLAG_XY[0], FLAG_XY[1], ground.z(*FLAG_XY)))


# ================================================================ snow spray (keyed debris, no simulation)
def snow_spray(name, origin, frame, ground, snow_mat, count=40, speed=(0.6, 1.4), up=(0.5, 1.2),
               spread_dir=None, size=(0.006, 0.016), seed=7, frames_total=72, life=14):
    """Small snow clumps kicked up at `frame` from `origin`: ballistic arcs, drag, then they settle and fade
    (scale to 0). Keyed per frame, deterministic, packs into the .blend."""
    rng = np.random.default_rng(seed)
    coll = W.collection(name)
    base = []
    for k in range(3):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        for v in bm.verts:
            v.co *= rng.uniform(0.75, 1.2)
        me = bpy.data.meshes.new(f"{name}_clump{k}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(snow_mat)
        base.append(me)
    g = -9.81
    dt = 1.0 / FPS
    for i in range(count):
        ob = bpy.data.objects.new(f"{name}.{i:02d}", base[i % 3])
        coll.objects.link(ob)
        r = rng.uniform(*size)
        ang = rng.uniform(0, 2 * math.pi)
        dirh = Vector((math.cos(ang), math.sin(ang), 0))
        if spread_dir is not None:
            dirh = (dirh * 0.6 + Vector(spread_dir) * 0.8).normalized()
        v = dirh * rng.uniform(*speed) * 0.5 + Vector((0, 0, rng.uniform(*up)))
        p = Vector(origin) + dirh * rng.uniform(0.0, 0.05) + Vector((0, 0, 0.01))
        landed_at = None
        for f in range(frame - 1, min(frames_total, frame + life + 8) + 1):
            if f < frame:
                ob.scale = (0, 0, 0)
            else:
                if f > frame:
                    for _ in range(4):
                        v = v + Vector((0, 0, g)) * (dt / 4) - v * 2.2 * (dt / 4)
                        p = p + v * (dt / 4)
                    gz = ground.z(p.x, p.y)
                    if p.z < gz + r * 0.4:
                        p.z = gz + r * 0.4
                        v = Vector((0, 0, 0))
                        landed_at = landed_at or f
                age = f - frame
                fade = 1.0 - sstep(life * 0.6, life, age)
                ob.scale = (r * fade,) * 3
            ob.location = p
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('scale', frame=f)
        set_interp(ob, 'LINEAR')
    return coll


# ================================================================ camera
def make_camera(name, lens, sensor=36.0, clip=(0.02, 150000.0)):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start, cd.clip_end = clip
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def aim_matrix(loc, target, roll_deg=0.0):
    d = Vector(target) - Vector(loc)
    q = d.to_track_quat('-Z', 'Y')
    M = q.to_matrix().to_4x4()
    if roll_deg:
        M = M @ Matrix.Rotation(math.radians(roll_deg), 4, 'Z')
    M.translation = Vector(loc)
    return M


def key_camera(cam, f0, f1, fn, sub=1):
    """Key the camera every frame from fn(frame) -> (loc, target, roll_deg, lens). Euler continuity kept."""
    prev = None
    for f in range(f0, f1 + 1):
        loc, tgt, roll, lens = fn(float(f))
        M = aim_matrix(loc, tgt, roll)
        e = M.to_euler('XYZ', prev) if prev is not None else M.to_euler('XYZ')
        prev = e
        cam.location = M.translation
        cam.rotation_euler = e
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        if lens is not None:
            cam.data.lens = lens
            cam.data.keyframe_insert('lens', frame=f)
    set_interp(cam, 'LINEAR')
    set_interp(cam.data, 'LINEAR')


def camera_info(cam, frame):
    sc = bpy.context.scene
    sc.frame_set(frame)
    mw = cam.matrix_world
    loc = mw.translation
    e = mw.to_euler('XYZ')
    fwd = -(mw.to_3x3() @ Vector((0, 0, 1)))
    return dict(frame=frame, loc=[round(v, 4) for v in loc], rot_deg=[round(math.degrees(v), 3) for v in e],
                forward=[round(v, 4) for v in fwd], lens=round(cam.data.lens, 3))


# ================================================================ render
def setup_preview_render(opts):
    sc = bpy.context.scene
    eng = opts["engine"]
    spp = opts["spp"] or (16 if eng == "EEVEE" else 12)
    C.setup_render("EEVEE" if eng == "EEVEE" else "CYCLES", res=opts["res"], pct=100, samples=spp)
    if eng == "EEVEE":
        ee = sc.eevee
        ee.use_raytracing = False
        ee.shadow_ray_count = 1
        ee.shadow_step_count = 6
        ee.use_volumetric_shadows = False
        try:
            ee.use_shadow_jitter_viewport = False
        except Exception:
            pass
    else:
        cy = sc.cycles
        cy.device = 'CPU' if C.model_lane_busy() else 'GPU'
        cy.adaptive_threshold = 0.05
        cy.max_bounces = 4
        cy.diffuse_bounces = 2
        cy.glossy_bounces = 2
        cy.transmission_bounces = 4
        try:
            cy.denoising_use_gpu = cy.device == 'GPU'
            cy.denoising_prefilter = 'FAST'
        except Exception:
            pass
        sc.render.threads_mode = 'FIXED'
        sc.render.threads = 10
    sc.render.use_motion_blur = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    return sc


def render_frames(outdir, frames, prefix=""):
    sc = bpy.context.scene
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    done = 0
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(outdir, f"{prefix}{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        done += 1
        if done in (1, 3) or done % 12 == 0:
            log(f"rendered {done}/{len(frames)} ({(time.time() - t0) / done:.1f}s/frame)")
    return (time.time() - t0) / max(1, done)


def make_mp4(frames_dir, mp4, fps=FPS, start=1):
    os.makedirs(os.path.dirname(mp4), exist_ok=True)
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-framerate", str(fps), "-start_number", str(start),
           "-i", os.path.join(frames_dir, "%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
           "-preset", "medium", mp4]
    subprocess.run(cmd, check=False)
    return mp4


def contact_sheet(frames_dir, out_png, frames, cols=6, width=320):
    """Numbered contact sheet of selected frames (ffmpeg, no fonts needed: frame order = reading order)."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix="crest_sheet_")
    for i, f in enumerate(frames):
        src = os.path.join(frames_dir, f"{f:04d}.png")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(tmp, f"{i:04d}.png"))
    n = len(frames)
    rows = (n + cols - 1) // cols
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", os.path.join(tmp, "%04d.png"), "-vf",
           f"scale={width}:-1,tile={cols}x{rows}:padding=4:margin=4", "-frames:v", "1", out_png]
    subprocess.run(cmd, check=False)
    shutil.rmtree(tmp, ignore_errors=True)
    return out_png


def playblast(opts, shot):
    n = FRAMES[shot]
    f0, f1 = opts["frames"] or (1, n)
    outdir = os.path.join(BLOCK_DIR, f"shot-{shot}")
    if opts["frames"] is None and os.path.isdir(outdir):
        for fn in os.listdir(outdir):
            if fn.endswith(".png"):
                os.remove(os.path.join(outdir, fn))
    spf = render_frames(outdir, list(range(f0, f1 + 1)))
    mp4 = os.path.join(PREV_DIR, f"shot{shot}_blocking.mp4")
    if (f0, f1) == (1, n):
        make_mp4(outdir, mp4)
    if opts["sheet"]:
        step = max(1, n // 18)
        frames = list(range(1, n + 1, step))
        contact_sheet(outdir, os.path.join(PREV_DIR, f"shot{shot}_blocking_sheet.png"), frames)
    log(f"playblast shot {shot}: {f1 - f0 + 1} frames, {spf:.1f}s/frame -> {outdir}, {mp4}")
    return outdir, mp4, spf


def stills(opts, shot, frames):
    tag = ("_" + opts["tag"]) if opts["tag"] else ""
    outdir = os.path.join(PREV_DIR, f"shot{shot}_stills{tag}")
    spf = render_frames(outdir, frames)
    if len(frames) > 1:
        contact_sheet(outdir, os.path.join(PREV_DIR, f"shot{shot}_stills{tag}_sheet.png"), frames,
                      cols=min(4, len(frames)), width=480)
    log(f"stills shot {shot} {frames}: {spf:.1f}s/frame -> {outdir}")
    return outdir


# ================================================================ cloud package (PRODUCTION.md section 0)
def package(shot, cam, final_spp=256, est_s_per_frame=None, notes=""):
    """Save remote/shot-XX/shot-XX.blend: Cycles final settings, all images packed, no libraries,
    relative output //frames/####.png, + shot.json."""
    sc = bpy.context.scene
    n = FRAMES[shot]
    C.setup_render("CYCLES", res=(1920, 1080), pct=100, samples=final_spp)
    cy = sc.cycles
    cy.device = 'GPU'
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
    cy.volume_bounces = 1
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_persistent_data = True
    sc.frame_start, sc.frame_end = 1, n
    sc.camera = cam
    sc.render.filepath = "//frames/####.png"
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    RP.set_fur(next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("Rust_rig")),
               'final')
    pkg = os.path.join(REMOTE, f"shot-{shot}")
    os.makedirs(pkg, exist_ok=True)
    path = os.path.join(pkg, f"shot-{shot}.blend")
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(filepath=path, compress=True)
    info = dict(shot=shot, frames=n, frame_start=1, frame_end=n, fps=FPS, resolution=[1920, 1080],
                samples=final_spp, adaptive_threshold=0.01, denoise="OIDN (GPU)", motion_blur=True,
                output="//frames/####.png", est_s_per_frame=est_s_per_frame, est_vram_gb=6,
                size_mb=round(os.path.getsize(path) / 1e6, 1), notes=notes,
                built=time.strftime("%Y-%m-%d %H:%M"))
    json.dump(info, open(os.path.join(pkg, "shot.json"), "w"), indent=2)
    log(f"package {path} ({info['size_mb']} MB)")
    return path


def scene_base(shot):
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, FRAMES[shot]
    return sc


def overview(shot, frame=1, views=None):
    """Wide layout check views (not the shot camera): side, high three-quarter and top."""
    sc = bpy.context.scene
    keep = sc.camera
    views = views or [("wide_left", (-6.5, -6.0, 2.2), (0.0, -0.6, -0.3), 28.0),
                      ("high_back", (1.5, -7.5, 3.5), (-0.3, -0.5, -0.2), 28.0),
                      ("top", (0.0, -0.8, 14.0), (0.0, -0.8, 0.0), 35.0),
                      ("view_plusY", (0.2, -6.0, 1.2), (0.0, 30.0, -1.5), 24.0)]
    cam = make_camera("CAM_overview", 28.0)
    sc.frame_set(frame)
    outdir = os.path.join(PREV_DIR, f"shot{shot}_overview")
    os.makedirs(outdir, exist_ok=True)
    for name, loc, tgt, lens in views:
        cam.data.lens = lens
        cam.matrix_world = aim_matrix(loc, tgt)
        sc.camera = cam
        sc.render.filepath = os.path.join(outdir, f"{name}.png")
        bpy.ops.render.render(write_still=True)
    sc.camera = keep
    log("overview ->", outdir)

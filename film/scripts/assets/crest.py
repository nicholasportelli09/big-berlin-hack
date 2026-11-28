"""Crest set + sea of clouds (shots 11-14) -> ~/summit-assets/film/blend/crest.blend

    film/scripts/bl -b --factory-startup -P film/scripts/assets/crest.py

Layout = the one layout-crest blocked shots 11-13 on (film/scripts/shots/crest_common.py proxy), so foot
placements, cameras and path coordinates carry over unchanged:
- Origin = the summit pad at snow level (Rust stands there in 13/14). Local +Y = azimuth 222 deg (same
  Rothorn vantage + AZ as the glacier set): the Matterhorn ~23 deg right of +Y, 11.9 km away.
- Summit at 2990 m, sea of clouds at 2950 m (local z -40), sun 13 deg / sun_rot 62 (camera right looking +Y).
- The crest line (`spine`) climbs from -Y and bends right into the summit (heading 0 -> 34 deg), ~23-30 deg
  over Rust's last steps; the left flank (-X) falls to the clouds with a cornice lip, rock bands and big
  buried blocks on the right flank. Flag point FLAG_XY (0.50, 0.06).
Collections: Crest (Crest_Snow ground: snow + granite by slope; Crest_Rock.*), Clouds (CloudDeck SSS surface,
CloudWisp_* thin volumes), CrestBG (Terrain, TerrainFar, Sun_Crest). World "WK_CrestSky". Cameras: CrestCams.
"""
import bpy, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldkit as W  # noqa: E402
C = W.C

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(W.BLEND, "crest.blend")

VANTAGE = (13833.0, 10740.0, 2990.0)
AZ = 222.0
SUN_ELEV, SUN_ROT = 7.0, 62.0          # golden hour on the summit (lead, 22:20): low, warm, raking
SUN_COLOR, SUN_STRENGTH = "#FFC890", 42.0
DECK_Z = W.DECK_ALT - VANTAGE[2]        # -40 m
FLAG_XY = (0.50, 0.06)


def sstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- crest line (identical to crest_common)
def _heading_up(s):
    return 34.0 * (1.0 - sstep(0.3, 2.8, s))


def _slope_up(s):
    return 5.0 + 18.0 * sstep(0.22, 0.85, s) + 4.0 * sstep(1.5, 4.0, s) + 8.0 * sstep(4.0, 10.0, s) + \
        16.0 * sstep(10.0, 25.0, s)


def _heading_far(s):
    return 34.0 + 8.0 * sstep(1.0, 8.0, s)


def _slope_far(s):
    return 6.0 + 26.0 * sstep(0.25, 1.6, s) + 18.0 * sstep(3.0, 16.0, s)


def spine(ds=0.02, length=70.0):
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


_SP = None


def spine_cached():
    global _SP
    if _SP is None:
        pts, ss = spine()
        kd = KDTree(len(pts))
        for i, p in enumerate(pts):
            kd.insert((p[0], p[1], 0.0), i)
        kd.balance()
        tang = np.gradient(pts[:, :2], axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        _SP = (pts, ss, kd, tang)
    return _SP


def crest_coords(X, Y):
    """(s along the crest, d right of the uphill direction, crest-line z) for numpy points."""
    pts, ss, kd, tang = spine_cached()
    xs, ys = np.ravel(X), np.ravel(Y)
    idx = np.fromiter((kd.find((a, b, 0.0))[1] for a, b in zip(xs, ys)), dtype=np.int64, count=len(xs))
    P = pts[idx]
    T = tang[idx]
    dx, dy = xs - P[:, 0], ys - P[:, 1]
    along = dx * T[:, 0] + dy * T[:, 1]
    s = ss[idx] + along
    d = dx * T[:, 1] - dy * T[:, 0]
    zc = P[:, 2] + along * np.interp(s, ss, np.gradient(pts[:, 2], ss))
    return s, d, zc


def crest_height(X, Y):
    """Snow surface: crest_common's ridge profile (same top line Rust walks on), narrowed a little, a cornice
    lip on the cloud side, granite steps and outcrops on the right flank, rougher flanks."""
    shp = np.shape(X)
    xs, ys = np.ravel(X).astype(float), np.ravel(Y).astype(float)
    s, d, zc = crest_coords(xs, ys)
    widen = 1.0 + 0.85 * np.exp(-0.5 * (s / 0.6) ** 2)
    left = d < 0
    w = np.where(left, 0.22, 0.40) * widen
    c1 = np.where(left, 2.1, 1.35)
    c2 = np.where(left, 0.62, 0.40)
    d0 = np.where(left, 1.9, 3.0)
    ad = np.abs(d)
    drop = w * c1 * (np.sqrt(1.0 + (ad / w) ** 2) - 1.0) + c2 * np.maximum(ad - d0, 0.0) ** 1.55
    n1 = W.fbm(xs / 0.45, ys / 0.45, 3, seed=301) * 0.010
    n2 = W.fbm(xs / 1.6, ys / 1.6, 3, seed=302) * 0.030
    n3 = W.fbm(xs / 4.5, ys / 4.5, 4, seed=303) * 0.35 * W.smoothstep(0.9, 3.0, ad)
    n4 = W.fbm(xs / 18.0, ys / 18.0, 4, seed=304) * 2.5 * W.smoothstep(4.0, 16.0, ad)
    # cornice on the cloud side: a crisp wind lip all along the upper crest, then a steeper face below it
    lipd = d + 0.45 * widen + 0.06 * W.fbm(xs / 0.8, ys / 0.8, 2, seed=310)
    lipm = np.exp(-0.5 * (s / 6.0) ** 2) * (s > -14.0)
    lip = 0.11 * np.exp(-0.5 * (lipd / 0.09) ** 2) * lipm
    face = -0.55 * W.smoothstep(0.0, 0.35, -lipd) * lipm
    # granite steps on the right flank: terraces with steep risers (rock shows on the risers)
    rk = W.smoothstep(0.7, 1.4, d) * (s < 1.5)
    steps = 0.22 * np.floor((d * 1.3 + W.fbm(xs / 1.2, ys / 1.2, 2, seed=311) * 0.8)) * 0.0
    stair = (0.45 * np.sin(d * 2.4 + 1.3 * W.fbm(xs / 2.0, ys / 2.0, 2, seed=312)) ** 3) * rk
    z = zc - drop + n1 + n2 + n3 + n4 + lip + face + stair + steps
    return z.reshape(shp)


def build_ground(coll, mat):
    t0 = time.time()
    xs = W.geometric_axis(-3.0, 3.2, 0.022, -90.0, 90.0, growth=1.06)
    ys = W.geometric_axis(-6.5, 3.0, 0.022, -110.0, 90.0, growth=1.06)
    X, Y = np.meshgrid(xs, ys)
    Z = crest_height(X, Y)
    Z = np.maximum(Z, DECK_Z - 45.0)
    me, used = W.grid_mesh("Crest_Snow", X, Y, Z)
    co = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)[used]
    W.set_point_attr(me, "rest", co)
    me.materials.append(mat)
    ob = W.new_object("Crest_Snow", me, coll)
    print(f"[crest] ground {len(co)} verts {time.time() - t0:.1f}s", flush=True)
    return ob


def crest_material(haze):
    """Wind-packed snow on the crest top and ledges, granite (rock_face_03) on steep risers and flanks."""
    m, b = W.new_mat("WK_CrestGround")
    p = W.attr(b, "rest")
    geo = b.geometry()
    nz = b.sep(geo['Normal'])[2]
    T = W.tex("rock_face_03")
    v1 = b.mapping(p, scale=(1 / 1.6, 1 / 1.6, 1 / 1.6))
    v2 = b.mapping(p, loc=(0.3, 0.7, 0.1), scale=(1 / 7.0, 1 / 7.0, 1 / 7.0))
    r1 = b.image(T['diff'], v1, proj='BOX', blend=0.3)
    r2 = b.image(T['diff'], v2, proj='BOX', blend=0.3)
    d1 = b.image(T['disp'], v1, colorspace='Non-Color', proj='BOX', blend=0.3)
    rock = b.mix(0.5, r1['Color'], r2['Color'])
    rock = b.mix(0.45, rock, (0.22, 0.20, 0.18), blend='MULTIPLY')
    rock = b.mix(0.3, rock, (0.25, 0.23, 0.21))
    lich = b.sstep(b.noise(p, 1.3, 4.0, 0.6)['Fac'], 0.6, 0.7)
    rock = b.mix(b.mul(lich, 0.3), rock, (0.34, 0.28, 0.14))
    n1 = b.noise(p, 0.6, 4.0, 0.6)['Fac']
    n2 = b.noise(p, 3.0, 3.0, 0.6)['Fac']
    snowm = b.sstep(b.add(nz, b.add(b.mul(b.sub(n1, 0.5), 0.45), b.mul(b.sub(n2, 0.5), 0.2))), 0.68, 0.80)
    streak = b.noise(b.mapping(p, scale=(1.0, 1.0, 0.2)), 0.9, 3.0, 0.55)['Fac']
    snowm = b.math('MAXIMUM', snowm, b.mul(b.sstep(nz, 0.35, 0.6), b.sstep(streak, 0.56, 0.64)))
    cracks = b.mul(b.sstep(b.sub(1.0, d1['Color']), 0.62, 0.72), b.sstep(nz, 0.1, 0.4))
    snowm = b.math('MAXIMUM', snowm, b.mul(cracks, 0.9))
    rk = b.principled(Base_Color=rock, Roughness=0.85,
                      Normal=b.bump(b.add(d1['Color'], b.mul(n2, 0.3)), strength=0.8, distance=0.04))
    T2 = W.tex("snow_02")
    vt = b.mapping(p, scale=(1 / 0.9, 1 / 0.9, 1 / 0.9))
    nimg = b.image(T2['nor'], vt, colorspace='Non-Color', proj='BOX', blend=0.3)
    nm = b.N.new('ShaderNodeNormalMap')
    b.link(nimg['Color'], nm.inputs['Color'])
    nm.inputs['Strength'].default_value = 0.6
    g1 = b.voronoi(p, 260.0, 'F1')['Distance']
    rip = b.noise(b.mapping(p, rot=(0, 0, 0.5), scale=(1.0, 5.0, 1.0)), 1.4, 4.0, 0.55, distortion=0.4)['Fac']
    sb = b.bump(b.add(b.mul(g1, 0.25), b.mul(rip, 1.2)), strength=0.18, distance=0.004, normal=nm.outputs[0])
    sn = b.principled(Base_Color=(0.86, 0.885, 0.92), Roughness=0.6, Normal=sb)
    sn.inputs['Subsurface Weight'].default_value = 0.5
    sn.inputs['Subsurface Radius'].default_value = (0.55, 0.75, 1.0)
    sn.inputs['Subsurface Scale'].default_value = 0.025
    sn.inputs['IOR'].default_value = 1.31
    sn.inputs['Sheen Weight'].default_value = 0.15
    sn.subsurface_method = 'RANDOM_WALK'
    vo = b.voronoi(p, 230.0, 'F1')
    sel = b.sstep(b.sep(vo['Color'])[0], 0.93, 0.95)
    pn = b.vmath('NORMALIZE', b.vmath('ADD', geo['Normal'],
                                      b.vmath('SCALE', b.vmath('SUBTRACT', vo['Color'], (0.5, 0.5, 0.5)), scale=0.9)))
    gl = b.N.new('ShaderNodeBsdfGlossy')
    gl.inputs['Roughness'].default_value = 0.10
    b.link(pn, gl.inputs['Normal'])
    ms = b.N.new('ShaderNodeMixShader')
    b.link(b.mul(sel, 0.35), ms.inputs[0])
    b.link(sn.outputs[0], ms.inputs[1])
    b.link(gl.outputs[0], ms.inputs[2])
    mix = b.N.new('ShaderNodeMixShader')
    b.link(snowm, mix.inputs[0])
    b.link(rk.outputs[0], mix.inputs[1])
    b.link(ms.outputs[0], mix.inputs[2])
    pz = b.sep(p)[2]
    cl = b.sstep(b.sub(DECK_Z + 12.0, pz), 0.0, 22.0)          # flanks melt into the cloud sea
    cloud = b.principled(Base_Color=(0.9, 0.91, 0.93), Roughness=1.0)
    cloud.inputs['Specular IOR Level'].default_value = 0.0
    mc = b.N.new('ShaderNodeMixShader')
    b.link(cl, mc.inputs[0])
    b.link(mix.outputs[0], mc.inputs[1])
    b.link(cloud.outputs[0], mc.inputs[2])
    hz = b.group(haze)
    b.link(mc.outputs[0], hz.inputs['Shader'])
    b.out(hz.outputs['Shader'])
    return m


# rocks: (s_signed, d, size xyz, sink, seed, yaw): fewer pebbles, bigger buried blocks on the right flank
ROCKS = [
    (-1.55, 1.05, (0.60, 0.45, 0.36), 0.45, 11, 20), (-2.40, 1.25, (0.95, 0.65, 0.50), 0.45, 12, -10),
    (-3.50, 1.70, (1.50, 0.95, 0.80), 0.45, 14, 5), (-5.00, 1.60, (1.10, 0.80, 0.60), 0.50, 15, 70),
    (-6.20, 2.40, (2.20, 1.40, 1.10), 0.50, 18, 25), (-8.50, 2.60, (2.60, 1.70, 1.30), 0.50, 19, -15),
    (-11.0, 3.20, (3.20, 2.00, 1.60), 0.50, 20, 40), (-2.0, 2.6, (1.8, 1.2, 0.9), 0.55, 16, -30),
    (0.95, 0.60, (0.55, 0.45, 0.32), 0.45, 22, -25), (1.55, 0.10, (0.75, 0.55, 0.42), 0.50, 25, 5),
    (0.65, 1.50, (0.70, 0.55, 0.42), 0.50, 26, 30), (2.6, 1.2, (1.6, 1.1, 0.9), 0.5, 27, 10),
    (3.8, -0.4, (2.2, 1.5, 1.2), 0.55, 28, -20),
    (-1.30, -1.10, (0.42, 0.32, 0.22), 0.55, 31, 0), (-3.20, -1.60, (0.70, 0.50, 0.34), 0.55, 32, 45),
    (0.35, -1.05, (0.85, 0.6, 0.55), 0.45, 41, 15), (1.2, -1.2, (1.1, 0.8, 0.7), 0.5, 42, -35),
    (2.2, 0.6, (1.4, 1.0, 0.8), 0.5, 43, 50), (-0.6, 1.35, (0.9, 0.7, 0.55), 0.45, 44, 5),
    (1.9, 1.9, (1.6, 1.1, 0.9), 0.5, 45, -10), (-0.9, -1.45, (0.6, 0.45, 0.35), 0.5, 46, 70),
]


def crest_frame(s_signed):
    pts, ss, kd, tang = spine_cached()
    i = int(np.clip(np.searchsorted(ss, s_signed), 1, len(ss) - 1))
    t = (s_signed - ss[i - 1]) / (ss[i] - ss[i - 1])
    p = pts[i - 1] * (1 - t) + pts[i] * t
    d = tang[i]
    fwd = Vector((d[0], d[1], 0.0)).normalized()
    right = Vector((fwd.y, -fwd.x, 0.0))
    return Vector(p), fwd, right


def build_rocks(coll, mat):
    for i, (s, d, size, sink, seed, yaw) in enumerate(ROCKS):
        p, fwd, right = crest_frame(s)
        q = p + right * d
        z = float(crest_height(np.array([[q.x]]), np.array([[q.y]]))[0, 0])
        me = W.make_rock(f"Crest_Rock.{i:02d}", size=size, seed=seed, npts=26, subdiv=2, noise_amp=0.08)
        me.materials.append(mat)
        ob = W.new_object(f"Crest_Rock.{i:02d}", me, coll, loc=(q.x, q.y, z - size[2] * sink))
        ob.rotation_euler = (math.radians(4.0 * ((seed % 5) - 2)), math.radians(3.0 * ((seed % 3) - 1)),
                             math.radians(yaw))


def build_wisps(coll):
    """Thin cloud volumes clinging to the flanks where they meet the deck (Cycles volumes, static)."""
    m, b = W.new_mat("WK_CloudWisp")
    p = b.texcoord()['Object']
    r = b.vmath('LENGTH', p)
    fall = b.sstep(b.sub(1.0, r), 0.0, 0.55)
    n = b.noise(p, 1.6, 6.0, 0.62, distortion=0.5)['Fac']
    d = b.mul(b.mul(b.sstep(n, 0.46, 0.72), fall), 0.10)
    vol = b.N.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.95, 0.96, 0.98, 1.0)
    vol.inputs['Anisotropy'].default_value = 0.5
    b.link(d, vol.inputs['Density'])
    b.out(volume=vol.outputs[0])
    for k, (x, y, z, r_) in enumerate(((-16, 6, DECK_Z + 10, 14), (-12, -14, DECK_Z + 9, 12), (10, 18, DECK_Z + 8, 16),
                                       (14, -10, DECK_Z + 8, 13), (-4, 26, DECK_Z + 6, 18))):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, z))
        ob = bpy.context.active_object
        ob.name = f"CloudWisp_{k}"
        for c in ob.users_collection:
            c.objects.unlink(ob)
        coll.objects.link(ob)
        ob.scale = (r_, r_ * 0.8, r_ * 0.35)
        ob.data.materials.append(m)


def _vol_mat(name, density, scale, lo, hi, aniso=0.55, height=None):
    m, b = W.new_mat(name)
    p = b.texcoord()['Object']
    n = b.noise(p, scale, 6.0, 0.62, distortion=0.4)['Fac']
    d = b.sstep(n, lo, hi)
    if height is not None:                      # object z in [-1, 1]: denser low, fading to the top
        z = b.sep(p)[2]
        d = b.mul(d, b.sstep(b.mul(z, -1.0), -height, 0.6))
    r = b.vmath('LENGTH', b.vmath('MULTIPLY', p, (1.0, 1.0, 0.0)))
    d = b.mul(b.mul(d, b.sstep(b.sub(1.0, r), 0.0, 0.25)), density)
    vol = b.N.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.97, 0.975, 0.985, 1.0)
    vol.inputs['Anisotropy'].default_value = aniso
    b.link(d, vol.inputs['Density'])
    b.out(volume=vol.outputs[0])
    try:
        m.cycles.volume_step_rate = 6.0          # coarse steps: the features are tens of metres
        m.cycles.volume_interpolation = 'LINEAR'
    except Exception:
        pass
    return m


def build_cloud_skin(coll):
    """Soft volumetric tops: a thin fog skin over the deck around the crest (fills the troughs, blurs the
    heaps' edges), so the deck reads as cloud and not as snow dunes."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.0, depth=2.0, location=(0, 160.0, DECK_Z + 12.0))
    ob = bpy.context.active_object
    ob.name = "CloudSkin"
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll.objects.link(ob)
    ob.scale = (380.0, 380.0, 22.0)
    ob.data.materials.append(_vol_mat("WK_CloudSkin", 0.022, 2.2, 0.40, 0.74, height=0.2))


def build_far_wisps(coll):
    """A few wisps rising from the sea of clouds in front of the far ridges."""
    m = _vol_mat("WK_CloudFarWisp", 0.012, 1.6, 0.42, 0.75, aniso=0.6, height=0.4)
    spots = [(-900, 2600, 160, 90), (700, 3200, 220, 120), (1900, 4200, 260, 140), (-2200, 3800, 300, 120),
             (300, 1700, 120, 60), (3200, 2500, 260, 120), (-400, 5200, 400, 160), (1300, 2300, 150, 70)]
    for k, (x, y, r, h) in enumerate(spots):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, DECK_Z + h * 0.35))
        ob = bpy.context.active_object
        ob.name = f"CloudFarWisp_{k}"
        for c in ob.users_collection:
            c.objects.unlink(ob)
        coll.objects.link(ob)
        ob.scale = (r, r * 0.7, h)
        ob.data.materials.append(m)


CAMS = {
    "CAM_s14": (24.0, (-0.30, -8.6, 2.2), (0.15, 6.0, 1.05)),
    "CAM_s14_end": (24.0, (-0.45, -11.0, 3.0), (0.15, 6.0, 1.65)),
    "CAM_s12": (45.0, (-1.10, -1.65, 0.25), (0.45, 0.20, 0.55)),
    "CAM_wide_overview": (24.0, (-14.0, -22.0, 9.0), (0.0, 0.0, -2.0)),
}


def main():
    t0 = time.time()
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = 24
    colls = {n: W.collection(n) for n in ("Crest", "Clouds", "CrestBG")}
    W.append_terrain(colls['CrestBG'], VANTAGE, AZ, hide_radius=1300.0, sun=(SUN_ELEV, SUN_ROT))
    haze = bpy.data.node_groups["WK_Haze"]
    W.set_haze_sky(haze, SUN_ELEV, SUN_ROT)
    gmat = crest_material(haze)
    rmat = W.rock_material("WK_CrestRock", "rock_face_03", scale=1.0, snow_cover=0.85, dark=(0.23, 0.21, 0.19))
    build_ground(colls['Crest'], gmat)
    build_rocks(colls['Crest'], rmat)
    deck = W.cloud_deck("CloudDeck", colls['Clouds'], DECK_Z, r0=12.0, r1=60000.0, n_ang=1800, n_rings=290,
                        seed=40, amp=1.5, amp_large=0.28)
    cm = W.cloud_material(haze, mfp=5.0)
    for nd in cm.node_tree.nodes:
        if nd.bl_idname == 'ShaderNodeGroup' and nd.node_tree and nd.node_tree.name.startswith("WK_Haze"):
            nd.inputs['Density'].default_value = 1.8
    deck.data.materials.append(cm)
    build_wisps(colls['Clouds'])
    build_cloud_skin(colls['Clouds'])
    build_far_wisps(colls['Clouds'])
    W.set_alt_offset(VANTAGE[2])
    W.SKY_LOOK.update(aerosol=0.9, ozone=1.6)          # golden hour: warmer glow toward the sun
    W.world_look(SUN_ELEV, SUN_ROT, "WK_CrestSky")
    sun = C.sun_lamp(SUN_ELEV, SUN_ROT, strength=SUN_STRENGTH, color=SUN_COLOR, name="Sun_Crest")
    for c in sun.users_collection:
        c.objects.unlink(sun)
    colls['CrestBG'].objects.link(sun)
    camc = W.collection("CrestCams")
    for name, (lens, loc, tgt) in CAMS.items():
        cam = C.camera(name, focal=lens, loc=loc, target=tgt, clip=(0.02, 150000.0))
        for c in cam.users_collection:
            c.objects.unlink(cam)
        camc.objects.link(cam)
    sc.camera = bpy.data.objects["CAM_s14"]
    C.setup_render(engine="CYCLES", res=(960, 540), samples=32)
    bpy.context.preferences.filepaths.save_version = 0
    C.save(OUT)
    print(f"[crest] saved {OUT} ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()

"""Crest set + sea of clouds (shots 11-14) -> ~/summit-assets/film/blend/crest.blend

    film/scripts/bl -b --factory-startup -P film/scripts/assets/crest.py

Set frame: metres, Z up, origin = the summit snow surface where Rust stands for 12-14 (the flag goes in at
FLAG). Local +Y looks WSW (azimuth 242.5 deg): the Matterhorn ~23 deg right of +Y, 9.8 km away.
Real place: the Gornergrat ridge (LV95 E 2626810 / N 1092480), summit snow at 3090 m, sea of clouds at
2950 m (140 m below), the real terrain within 1.3 km pushed under the clouds.
Collections
  Crest     Crest_Ground (snowy granite crest: summit dome + the approach ridge Rust climbs in 11, cornice-like
            edge on the right, steep rock flanks into the clouds), Crest_Rock_* boulders
  Clouds    CloudDeck (random-walk SSS surface, fine near the crest), CloudWisps (thin Cycles volumes on
            the flanks)
  CrestBG   Terrain, TerrainFar, Sun_Crest
World "WK_CrestSky".
"""
import bpy, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldkit as W  # noqa: E402
C = W.C

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(W.BLEND, "crest.blend")

VANTAGE = (12810.0, 6480.0, 3090.0)    # terrain coords of the summit point (Gornergrat ridge)
AZ = 242.5                            # real azimuth of local +Y (shot 14 looks along +Y)
SUN_ELEV, SUN_ROT = 13.0, 54.5        # real azimuth 297 deg: off frame right in shot 14, in frame in 12/13
DECK_Z = W.DECK_ALT - VANTAGE[2]      # -140 m
FLAG = (0.62, 0.08)                   # flag pole foot (x, y); Rust stands at the origin facing -Y
# approach ridge (Rust climbs it in shot 11): centreline from the summit down toward -Y, bending left
RIDGE = np.array([(0.0, 0.0, 0.0), (-0.35, -2.5, -0.55), (-1.2, -6.0, -1.5), (-2.8, -10.0, -3.0),
                  (-4.8, -15.0, -5.2), (-7.5, -22.0, -8.8), (-10.5, -31.0, -14.0), (-14.0, -45.0, -23.0),
                  (-18.0, -70.0, -42.0), (-22.0, -110.0, -80.0)])


def _ridge_param(x, y):
    """Nearest point on the ridge polyline: returns (signed distance, ridge altitude, t along)."""
    best_d = np.full(x.shape, 1e9)
    best_z = np.zeros(x.shape)
    best_s = np.zeros(x.shape)
    best_t = np.zeros(x.shape)
    acc = 0.0
    for i in range(len(RIDGE) - 1):
        a, b = RIDGE[i], RIDGE[i + 1]
        ab = b[:2] - a[:2]
        L2 = ab @ ab
        L = math.sqrt(L2)
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / L2, 0.0, 1.0)
        px, py = a[0] + ab[0] * t, a[1] + ab[1] * t
        dx, dy = x - px, y - py
        d = np.hypot(dx, dy)
        side = np.sign(ab[0] * dy - ab[1] * dx)          # + = right of the ridge going down (toward -Y)
        m = d < best_d
        best_d = np.where(m, d, best_d)
        best_s = np.where(m, side, best_s)             # + = right (+X) when walking UP the ridge (+Y)
        best_z = np.where(m, a[2] + (b[2] - a[2]) * t, best_z)
        best_t = np.where(m, acc + L * t, best_t)
        acc += L
    return best_d * best_s, best_z, best_t


def crest_height(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    sd, zr, along = _ridge_param(x, y)
    d = np.abs(sd)
    # crest top width grows a bit down the ridge; right side (sd > 0) steeper with a sharp edge
    w = 0.9 + 0.025 * along
    steep = np.where(sd > 0, 1.55, 1.05)
    prof = np.where(d < w, 0.22 * d ** 2 / w, 0.22 * w + (d - w) * steep * W.smoothstep(w, w + 3.0, d)
                    + (d - w) * 0.35 * (1 - W.smoothstep(w, w + 3.0, d)))
    z = zr - prof
    # summit dome and the drop beyond it (+Y side): steep fall into the clouds
    r0 = np.hypot(x - 0.1, y - 0.2)
    beyond = W.smoothstep(0.5, 4.0, y) * W.smoothstep(-0.5, 1.5, y - 0.3 * np.abs(x))
    z = z - beyond * (np.maximum(r0 - 1.6, 0.0) * 1.35 + 0.08 * r0 ** 2 * (r0 < 1.6))
    # everything ends in the cloud sea
    z = np.maximum(z, DECK_Z - 60.0)
    # rock texture: rougher away from the walkable crest top
    rough = W.smoothstep(0.8, 3.5, d) + W.smoothstep(1.5, 6.0, y)
    n = (W.ridged(x / 6.0, y / 6.0, 4, seed=81) - 0.45) * 1.6 + W.fbm(x / 1.7, y / 1.7, 3, seed=82) * 0.45
    z = z + n * rough * (0.4 + 0.02 * np.minimum(d, 60.0))
    # walkable snow on the crest: small wind ripples, a flat standing spot at the summit
    z = z + 0.015 * W.fbm(x / 0.35, y / 1.1, 3, seed=83) * (1 - W.smoothstep(0.5, 2.0, d))
    flat = np.exp(-((x - 0.25) ** 2 + (y - 0.0) ** 2) / 0.9)
    z = z * (1 - 0.6 * flat)
    return z


def build_ground(coll, mat):
    t0 = time.time()
    xs = W.geometric_axis(-4.5, 4.5, 0.025, -320.0, 320.0, 1.055)
    ys = W.geometric_axis(-16.0, 4.0, 0.025, -320.0, 320.0, 1.055)
    X, Y = np.meshgrid(xs, ys)
    Z = crest_height(X, Y)
    me, _ = W.grid_mesh("Crest_Ground", X, Y, Z)
    co = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    W.set_point_attr(me, "rest", co)
    me.materials.append(mat)
    ob = W.new_object("Crest_Ground", me, coll)
    print(f"[crest] ground {len(me.vertices)} verts {time.time() - t0:.1f}s", flush=True)
    return ob


def crest_material():
    """Wind-packed snow on the crest top and ledges, granite on the steep flanks (rock_face_03)."""
    m, b = W.new_mat("WK_CrestGround")
    p = W.attr(b, "rest")
    geo = b.geometry()
    nz = b.sep(geo['Normal'])[2]
    T = W.tex("rock_face_03")
    v1 = b.mapping(p, scale=(1 / 2.2, 1 / 2.2, 1 / 2.2))
    v2 = b.mapping(p, loc=(0.3, 0.7, 0.1), scale=(1 / 9.0, 1 / 9.0, 1 / 9.0))
    r1 = b.image(T['diff'], v1, proj='BOX', blend=0.3)
    r2 = b.image(T['diff'], v2, proj='BOX', blend=0.3)
    d1 = b.image(T['disp'], v1, colorspace='Non-Color', proj='BOX', blend=0.3)
    rock = b.mix(0.5, r1['Color'], r2['Color'])
    rock = b.mix(0.45, rock, (0.22, 0.20, 0.18), blend='MULTIPLY')
    rock = b.mix(0.3, rock, (0.24, 0.22, 0.2))
    lich = b.sstep(b.noise(p, 1.3, 4.0, 0.6)['Fac'], 0.6, 0.7)
    rock = b.mix(b.mul(lich, 0.3), rock, (0.32, 0.27, 0.14))
    n1 = b.noise(p, 0.35, 4.0, 0.6)['Fac']
    n2 = b.noise(p, 2.5, 3.0, 0.6)['Fac']
    snowm = b.sstep(b.add(nz, b.add(b.mul(b.sub(n1, 0.5), 0.5), b.mul(b.sub(n2, 0.5), 0.2))), 0.52, 0.68)
    snowm = b.math('MAXIMUM', snowm, b.mul(b.sstep(nz, 0.25, 0.5), b.sstep(d1['Color'], 0.62, 0.7)))
    rough_rock = b.bump(b.add(d1['Color'], b.mul(n2, 0.3)), strength=0.8, distance=0.05)
    rk = b.principled(Base_Color=rock, Roughness=0.85, Normal=rough_rock)
    # snow (same recipe as WK_Snow, wind-packed)
    T2 = W.tex("snow_02")
    vt = b.mapping(p, scale=(1 / 0.9, 1 / 0.9, 1 / 0.9))
    nimg = b.image(T2['nor'], vt, colorspace='Non-Color', proj='BOX', blend=0.3)
    nm = b.N.new('ShaderNodeNormalMap')
    b.link(nimg['Color'], nm.inputs['Color'])
    nm.inputs['Strength'].default_value = 0.6
    g1 = b.voronoi(p, 260.0, 'F1')['Distance']
    rip = b.noise(b.mapping(p, scale=(1.0, 5.0, 1.0)), 1.4, 4.0, 0.55, distortion=0.4)['Fac']
    sb = b.bump(b.add(b.mul(g1, 0.25), b.mul(rip, 1.5)), strength=0.18, distance=0.004, normal=nm.outputs[0])
    sn = b.principled(Base_Color=(0.86, 0.885, 0.92), Roughness=0.6, Normal=sb)
    sn.inputs['Subsurface Weight'].default_value = 0.5
    sn.inputs['Subsurface Radius'].default_value = (0.55, 0.75, 1.0)
    sn.inputs['Subsurface Scale'].default_value = 0.025
    sn.inputs['IOR'].default_value = 1.31
    sn.inputs['Sheen Weight'].default_value = 0.15
    sn.subsurface_method = 'RANDOM_WALK'
    vo = b.voronoi(p, 230.0, 'F1')
    sel = b.sstep(b.sep(vo['Color'])[0], 0.93, 0.95)
    pn = b.vmath('NORMALIZE', b.vmath('ADD', geo['Normal'], b.vmath('SCALE', b.vmath('SUBTRACT', vo['Color'], (0.5, 0.5, 0.5)), scale=0.9)))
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
    # the flanks melt into the cloud sea
    pz = b.sep(p)[2]
    cl = b.sstep(b.sub(DECK_Z + 45.0, pz), 0.0, 60.0)
    cloud = b.principled(Base_Color=(0.88, 0.89, 0.9), Roughness=1.0)
    cloud.inputs['Specular IOR Level'].default_value = 0.0
    mc = b.N.new('ShaderNodeMixShader')
    b.link(cl, mc.inputs[0])
    b.link(mix.outputs[0], mc.inputs[1])
    b.link(cloud.outputs[0], mc.inputs[2])
    hz = b.group(bpy.data.node_groups['WK_Haze'])
    b.link(mc.outputs[0], hz.inputs['Shader'])
    b.out(hz.outputs['Shader'])
    return m


ROCKS = [  # x, y, size, seed, buried: granite blocks on and around the crest (clear of Rust and the flag)
    (-1.4, 0.9, 0.55, 101, 0.4), (1.7, 0.6, 0.7, 102, 0.45), (-1.1, -1.6, 0.35, 103, 0.4),
    (1.3, -1.2, 0.45, 104, 0.45), (2.4, -0.2, 0.9, 105, 0.4), (-2.3, -0.4, 0.8, 106, 0.45),
    (0.9, 2.0, 0.6, 107, 0.4), (-0.6, 2.4, 0.9, 108, 0.4), (1.1, -4.2, 0.5, 109, 0.45),
    (-2.6, -5.0, 0.7, 110, 0.4), (0.4, -7.4, 0.45, 111, 0.45), (-3.5, -8.6, 1.0, 112, 0.4),
    (-0.5, -10.5, 0.8, 113, 0.4), (-5.8, -12.0, 1.4, 114, 0.4), (-2.5, -14.5, 1.1, 115, 0.4),
    (3.2, 1.8, 1.4, 116, 0.35), (-3.6, 2.6, 1.6, 117, 0.35), (4.5, -3.0, 2.0, 118, 0.35),
    (-6.0, -3.5, 2.4, 119, 0.35), (3.5, -9.0, 2.2, 120, 0.35), (-9.5, -18.0, 2.6, 121, 0.35),
    (2.0, 4.6, 2.0, 122, 0.3), (-2.8, 5.5, 2.8, 123, 0.3),
]


def build_rocks(coll, mat):
    for (x, y, s, seed, bur) in ROCKS:
        rng = np.random.default_rng(seed)
        size = (s * rng.uniform(0.9, 1.4), s * rng.uniform(0.7, 1.1), s * rng.uniform(0.5, 0.85))
        me = W.make_rock(f"Crest_Rock_{seed}", size=size, seed=seed, noise_amp=0.08)
        me.materials.append(mat)
        ob = W.new_object(f"Crest_Rock_{seed}", me, coll)
        z = float(crest_height(np.array([x]), np.array([y]))[0])
        ob.location = (x, y, z - size[2] * bur)
        ob.rotation_euler = (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28))


def build_wisps(coll):
    """Thin cloud volumes clinging to the flanks just above the deck (Cycles volumes, static)."""
    m, b = W.new_mat("WK_CloudWisp")
    tc = b.texcoord()
    p = tc['Object']
    r = b.vmath('LENGTH', p)
    fall = b.sstep(b.sub(1.0, r), 0.0, 0.5)
    n = b.noise(p, 1.6, 6.0, 0.62, distortion=0.5)['Fac']
    d = b.mul(b.mul(b.sstep(n, 0.48, 0.72), fall), 0.05)
    vol = b.N.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.95, 0.96, 0.98, 1.0)
    vol.inputs['Anisotropy'].default_value = 0.5
    b.link(d, vol.inputs['Density'])
    b.out(volume=vol.outputs[0])
    rng = np.random.default_rng(9)
    for k, (x, y, z, r_) in enumerate(((22, 30, DECK_Z + 35, 40), (-35, 20, DECK_Z + 30, 45), (40, -20, DECK_Z + 28, 35),
                                       (-28, -45, DECK_Z + 25, 38), (10, 80, DECK_Z + 20, 55))):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, z))
        ob = bpy.context.active_object
        ob.name = f"CloudWisp_{k}"
        for c in ob.users_collection:
            c.objects.unlink(ob)
        coll.objects.link(ob)
        ob.scale = (r_, r_ * 0.8, r_ * 0.35)
        ob.data.materials.append(m)


CAMS = {
    # shot: (lens, loc, target)
    "CAM_s11": (28.0, (-1.35, -6.6, 0.15), (0.6, 2.0, 0.4)),
    "CAM_s12": (45.0, (-1.55, -1.75, 0.2), (0.45, 0.25, 0.55)),
    "CAM_s13": (24.0, (0.05, -2.6, 0.95), (0.25, 0.0, 0.55)),
    "CAM_s14": (24.0, (-0.2, -8.2, 2.3), (0.25, 4.0, 1.5)),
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
    gmat = crest_material()
    rmat = W.rock_material("WK_CrestRock", "rock_face_03", scale=1.1, snow_cover=0.9, dark=(0.23, 0.21, 0.19))
    build_ground(colls['Crest'], gmat)
    build_rocks(colls['Crest'], rmat)
    deck = W.cloud_deck("CloudDeck", colls['Clouds'], DECK_Z, r0=35.0, r1=60000.0, n_ang=1800, n_rings=270, seed=44)
    deck.data.materials.append(W.cloud_material(haze))
    build_wisps(colls['Clouds'])
    W.set_alt_offset(VANTAGE[2])
    C.world_sky(sun_elev_deg=SUN_ELEV, sun_rot_deg=SUN_ROT, name="WK_CrestSky")
    sun = C.sun_lamp(SUN_ELEV, SUN_ROT, name="Sun_Crest")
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

"""Real Zermatt terrain (swissALTI3D 10 m) + procedural far range -> ~/summit-assets/film/blend/terrain.blend

    film/scripts/bl -b --factory-startup -P film/scripts/assets/terrain.py [-- --preview]

Collection "Terrain":
  Terrain      the 18 x 14 km bbox at 10 m (2.5 M verts). Within 900 m of the bbox edge the real heights
               cross-fade into a blurred, extended version so the far range joins without a wall.
  TerrainFar   ring mesh from the bbox edge to 70 km: blurred real heights carried outward + ridged
               procedural ranges (they sit in haze, beyond the real data).
Coordinates: x = LV95 E - 2614000, y = LV95 N - 1086000, z = altitude (m). Sets place it with
worldkit.terrain_matrix(). Material "WK_Terrain": snow by slope and altitude, rock_face_03 detail on steep
faces, faint SWISSIMAGE tint, soft fade into the cloud deck, aerial perspective (WK_Haze group).
"""
import bpy, math, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldkit as W  # noqa: E402
C = W.C

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(W.BLEND, "terrain.blend")


# --------------------------------------------------------------------------------------------
def blurred_extension(zs):
    """100 m block means, Gaussian-blurred (sigma 600 m); sampled with clamped coordinates."""
    ny, nx = zs.shape
    b = zs[: ny // 10 * 10, : nx // 10 * 10].reshape(ny // 10, 10, nx // 10, 10).mean(axis=(1, 3))
    sig = 6.0
    k = np.exp(-0.5 * (np.arange(-18, 19) / sig) ** 2)
    k /= k.sum()
    pad = 18
    bp = np.pad(b, pad, mode='edge')
    bp = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 1, bp)
    bp = np.apply_along_axis(lambda c: np.convolve(c, k, mode='same'), 0, bp)
    return bp[pad:-pad, pad:-pad]          # cell (i, j) centre at (j*100+50, i*100+50)


def sample_blur(B, x, y):
    ny, nx = B.shape
    fx = np.clip((np.asarray(x) - 50.0) / 100.0, 0, nx - 1.001)
    fy = np.clip((np.asarray(y) - 50.0) / 100.0, 0, ny - 1.001)
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0
    a = B[y0, x0] * (1 - tx) + B[y0, x0 + 1] * tx
    c = B[y0 + 1, x0] * (1 - tx) + B[y0 + 1, x0 + 1] * tx
    return a * (1 - ty) + c * ty


def dist_outside(x, y):
    dx = np.maximum(np.maximum(-x, x - W.BBOX_W), 0.0)
    dy = np.maximum(np.maximum(-y, y - W.BBOX_H), 0.0)
    return np.hypot(dx, dy)


def dist_inside(x, y):
    return np.maximum(np.minimum.reduce([x, W.BBOX_W - x, y, W.BBOX_H - y]), 0.0)


def far_heights(B, x, y):
    """Extended terrain outside the bbox (and inside the edge band)."""
    dout = dist_outside(x, y)
    base = 2450.0
    blur = sample_blur(B, x, y)
    carry = base + (blur - base) * np.exp(-dout / 9000.0)
    ramp = W.smoothstep(0.0, 3500.0, dout)
    r = W.ridged(x / 6500.0, y / 6500.0, octaves=7, seed=11)
    det = W.fbm(x / 1400.0, y / 1400.0, octaves=4, seed=23)
    peaks = 1750.0 * (r - 0.40) + 160.0 * det
    # big massifs here and there (reads as more 4000ers in the haze)
    mass = W.smoothstep(0.15, 0.75, W.fbm(x / 22000.0, y / 22000.0, octaves=2, seed=5) * 0.5 + 0.5)
    peaks *= 0.75 + 0.6 * mass
    return carry + peaks * ramp


# --------------------------------------------------------------------------------------------
def build_meshes():
    t0 = time.time()
    zs = W.load_heights()                       # (1400, 1800), row 0 = south
    ny, nx = zs.shape
    B = blurred_extension(zs)
    X, Y = np.meshgrid(np.arange(nx) * 10.0, np.arange(ny) * 10.0)
    din = dist_inside(X, Y)
    band = W.smoothstep(0.0, 900.0, din)
    edge = band < 1.0
    Z = zs.copy()
    Z[edge] = far_heights(B, X[edge], Y[edge]) * (1 - band[edge]) + zs[edge] * band[edge]
    me, _ = W.grid_mesh("Terrain", X, Y, Z)
    print(f"[terrain] fine mesh {len(me.vertices)} verts {time.time() - t0:.1f}s", flush=True)

    # ring: bbox boundary (20 m samples) -> circle of 70 km around the bbox centre
    s = 20.0
    bx = np.arange(0, W.BBOX_W, s)
    by = np.arange(0, W.BBOX_H, s)
    P = np.concatenate([
        np.stack([bx, np.zeros_like(bx)], 1),
        np.stack([np.full_like(by, W.BBOX_W), by], 1),
        np.stack([W.BBOX_W - bx, np.full_like(bx, W.BBOX_H)], 1),
        np.stack([np.zeros_like(by), W.BBOX_H - by], 1)])
    c = np.array([W.BBOX_W / 2, W.BBOX_H / 2])
    d = P - c
    rr = np.linalg.norm(d, axis=1, keepdims=True)
    R = 70000.0
    Pout = c + d / rr * R
    nr = 120
    q = 1.0435
    f = (q ** np.arange(nr + 1) - 1) / (q ** nr - 1)
    ring = P[None, :, :] + (Pout - P)[None, :, :] * f[:, None, None]      # (nr+1, ns, 2)
    rx, ry = ring[..., 0], ring[..., 1]
    rz = far_heights(B, rx, ry)
    # earth curvature (with refraction) so the far ranges sit low on the horizon
    dist_c = np.hypot(rx - c[0], ry - c[1])
    rz = rz - (dist_c ** 2) / (2 * 6371000.0 / 0.87)
    rz[0] = sample_blur(B, rx[0], ry[0])          # exact join with the fine mesh edge
    ns = P.shape[0]
    co = np.stack([rx.ravel(), ry.ravel(), rz.ravel()], 1)
    idx = np.arange((nr + 1) * ns).reshape(nr + 1, ns)
    nxt = np.roll(idx, -1, axis=1)
    quads = np.stack([idx[:-1], idx[1:], nxt[1:], nxt[:-1]], -1).reshape(-1, 4)
    mef = W.mesh_from_arrays("TerrainFar", co, quads)
    print(f"[terrain] far ring {len(mef.vertices)} verts {time.time() - t0:.1f}s", flush=True)
    return me, mef, zs


# --------------------------------------------------------------------------------------------
def terrain_material(haze):
    m, b = W.new_mat("WK_Terrain")
    tc = b.texcoord()
    obj = tc['Object']
    nrm = tc['Normal']
    px, py, pz = b.sep(obj)
    nz = b.sep(nrm)[2]

    # orthophoto: faint tint + glacier hint, never the snow colour
    uv = b.mapping(obj, scale=(1 / W.BBOX_W, 1 / W.BBOX_H, 0.0))
    ortho = b.image(os.path.join(W.DATA, "texture.jpg"), uv, ext='EXTEND')
    in_bbox = b.mul(b.mul(b.sstep(px, -50, 50), b.sstep(b.sub(W.BBOX_W, px), -50, 50)),
                    b.mul(b.sstep(py, -50, 50), b.sstep(b.sub(W.BBOX_H, py), -50, 50)))
    bad_tile = b.mul(b.sstep(b.sub(5980.0, px), -60, 60), b.sstep(b.sub(4040.0, py), -60, 60))
    ortho_ok = b.mul(in_bbox, b.sub(1.0, bad_tile))

    # rock: two scales of rock_face_03, box-projected in terrain space
    T = W.tex("rock_face_03")
    v1 = b.mapping(obj, scale=(1 / 14.0, 1 / 14.0, 1 / 14.0))
    v2 = b.mapping(obj, loc=(0.37, 0.11, 0.73), scale=(1 / 53.0, 1 / 53.0, 1 / 53.0))
    r1 = b.image(T['diff'], v1, proj='BOX', blend=0.3)
    r2 = b.image(T['diff'], v2, proj='BOX', blend=0.3)
    d1 = b.image(T['disp'], v1, colorspace='Non-Color', proj='BOX', blend=0.3)
    d2 = b.image(T['disp'], v2, colorspace='Non-Color', proj='BOX', blend=0.3)
    big = b.noise(obj, 1 / 400.0, 3.0, 0.55)
    rock = b.mix(b.sstep(big['Fac'], 0.42, 0.58), r1['Color'], r2['Color'])
    rock = b.mix(0.55, rock, (0.16, 0.14, 0.125), blend='MULTIPLY')     # dark gneiss
    rock = b.mix(0.35, rock, (0.20, 0.19, 0.18))
    ortho_rock = b.mix(0.5, ortho['Color'], (0.18, 0.17, 0.16), blend='MULTIPLY')
    rock = b.mix(b.mul(ortho_ok, 0.25), rock, ortho_rock)
    low = b.mix(0.6, ortho['Color'], (0.10, 0.11, 0.08), blend='MULTIPLY')   # valleys (under the deck)

    # snow cover
    n1 = b.noise(obj, 1 / 160.0, 4.0, 0.6)['Fac']
    n2 = b.noise(obj, 1 / 900.0, 2.0, 0.5)['Fac']
    n3 = b.noise(b.mapping(obj, scale=(1.0, 1.0, 0.25)), 1 / 18.0, 3.0, 0.65)['Fac']
    alt = b.add(pz, b.mul(b.sub(n2, 0.5), 500.0))
    alt_snow = b.sstep(alt, 2250.0, 2700.0)
    nzv = b.add(nz, b.mul(b.sub(n1, 0.5), 0.30))
    slope_snow = b.sstep(nzv, 0.70, 0.84)
    steep_snow = b.mul(b.sstep(n3, 0.56, 0.64), b.sstep(nz, 0.30, 0.62))
    snow = b.mul(b.math('MAXIMUM', slope_snow, b.mul(steep_snow, 0.75)), alt_snow)

    # glaciers: flat, bright in the summer photo, 2300-3300 m -> faint blue-grey firn tone in the snow
    lum = b.sep(b.vmath('MULTIPLY', ortho['Color'], (0.3, 0.6, 0.1)))
    lum = b.add(b.add(lum[0], lum[1]), lum[2])
    glac = b.mul(b.mul(b.sstep(lum, 0.42, 0.62), ortho_ok),
                 b.mul(b.sstep(nz, 0.88, 0.96), b.sstep(b.sub(3350.0, pz), 0, 250)))

    snow_col = b.mix(glac, (0.80, 0.83, 0.88), (0.62, 0.70, 0.78))
    snow_col = b.mix(b.mul(b.sub(n1, 0.5), 0.6), snow_col, (0.74, 0.77, 0.83))
    base = b.mix(b.sstep(pz, 2000, 2450), low, rock)
    col = b.mix(snow, base, snow_col)
    rough = b.mixf(snow, 0.88, 0.62)

    hb = b.add(b.mul(d1['Color'], 0.6), b.mul(d2['Color'], 1.4))
    hb = b.add(b.mul(hb, b.sub(1.0, b.mul(snow, 0.8))), b.mul(b.noise(obj, 1 / 6.0, 3.0, 0.5)['Fac'], 0.3))
    nrm_b = b.bump(hb, strength=0.35, distance=4.0)

    bsdf = b.principled(Base_Color=col, Roughness=rough, Normal=nrm_b)
    bsdf.inputs['Specular IOR Level'].default_value = 0.35
    # inside the sea of clouds: fade to cloud white so the intersection is soft
    cl = b.sstep(b.sub(W.DECK_ALT + 70.0, pz), 0.0, 130.0)
    cloud = b.principled(Base_Color=(0.86, 0.87, 0.89), Roughness=1.0)
    cloud.inputs['Specular IOR Level'].default_value = 0.0
    mixc = b.N.new('ShaderNodeMixShader')
    b.link(cl, mixc.inputs[0])
    b.link(bsdf.outputs[0], mixc.inputs[1])
    b.link(cloud.outputs[0], mixc.inputs[2])
    hz = b.group(haze)
    b.link(mixc.outputs[0], hz.inputs['Shader'])
    b.out(hz.outputs['Shader'])
    return m


# --------------------------------------------------------------------------------------------
def main():
    C.reset()
    sc = bpy.context.scene
    me, mef, zs = build_meshes()
    coll = W.collection("Terrain")
    haze = W.haze_group()
    mat = terrain_material(haze)
    me.materials.append(mat)
    mef.materials.append(mat)
    ob = W.new_object("Terrain", me, coll)
    obf = W.new_object("TerrainFar", mef, coll)
    for o in (ob, obf):
        o.visible_shadow = True
    # handy markers (empties) for places, in terrain coords
    import json
    places = json.load(open(os.path.join(W.DATA, "places.json")))
    mk = W.collection("TerrainMarkers", coll)
    for p in places:
        E, N = W.lv95_from_wgs(p['lat'], p['lon'])
        x, y = E - W.E0, N - W.N0
        if 0 <= x <= W.BBOX_W and 0 <= y <= W.BBOX_H:
            e = bpy.data.objects.new("mk_" + p['name'], None)
            e.location = (x, y, float(W.height_at(zs, x, y)))
            e.empty_display_size = 50
            mk.objects.link(e)
    mk.hide_render = True
    C.save(OUT)
    print("[terrain] saved", OUT, flush=True)
    if "--preview" in ARGS:
        preview(zs)


def preview(zs):
    """Quick look from the crest vantage (Gornergrat) toward the Matterhorn, Cycles low spp."""
    sc = C.setup_render(engine="CYCLES", res=(960, 540), samples=16)
    sc.cycles.use_adaptive_sampling = True
    sun_rot = -65.0        # real azimuth 295 deg (terrain coords: +Y = north)
    W.world(13.0, sun_rot)
    C.sun_lamp(13.0, sun_rot)
    W.set_haze_sky(bpy.data.node_groups['WK_Haze'], 13.0, sun_rot)
    gx, gy = 12810.0, 6480.0
    gz = float(W.height_at(zs, gx, gy)) + 25.0
    views = [("gornergrat_az241_24mm", (gx, gy, gz), 241.0, 24.0, 3.0)]
    for name, loc, az, lens, pitch in views:
        a = math.radians(az)
        tgt = (loc[0] + math.sin(a) * 1000, loc[1] + math.cos(a) * 1000, loc[2] + math.tan(math.radians(pitch)) * 1000)
        cam = C.camera("PrevCam", focal=lens, loc=loc, target=tgt, clip=(1.0, 200000.0))
        t0 = time.time()
        W.preview_render(os.path.join(W.PREV, f"terrain_{name}.png"), res=(960, 540), samples=16)
        print(f"[terrain] preview {name} {time.time() - t0:.1f}s", flush=True)


main()

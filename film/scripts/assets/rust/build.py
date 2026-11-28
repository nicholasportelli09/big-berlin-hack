"""Assemble Rust's meshes into the 'Rust' collection (geometry + materials + masks)."""
import math, time
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

from . import sdf as S
from . import blutil as B
from . import head as HD
from . import body as BD
from . import gear as GR
from . import materials as M
from .design import U, u, J, EYE_R

LOG = []
GEAR_BLEND = __import__('os').path.expanduser("~/summit-assets/film/blend/gear.blend")


def gear_available():
    import os
    return os.path.exists(GEAR_BLEND) and "--standin-gear" not in __import__('sys').argv


def log(*a):
    msg = " ".join(str(x) for x in a)
    LOG.append(msg)
    print("[rust]", msg, flush=True)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def to_local(verts, origin, R):
    return (np.asarray(verts) - origin) @ R


def place(ob, origin, R):
    m = Matrix(np.asarray(R).tolist()).to_4x4()
    m.translation = Vector(origin)
    ob.matrix_world = m


def sdf_object(name, part, box, h, coll, mat=None, origin=None, R=None, smooth_iters=0, project=3):
    t0 = time.time()
    v, q = S.mesh_from_sdf(part, box[0], box[1], h, project_iters=project)
    if smooth_iters:
        v = S.laplacian_smooth(v, q, smooth_iters, 0.4)
        v = S.project(part, v, iters=2, max_step=h)
    if origin is not None:
        lv = to_local(v, origin, R)
    else:
        lv = v
    ob = B.mesh_object(name, lv, q, coll, mat=mat)
    if origin is not None:
        place(ob, origin, R)
    log(f"{name}: {len(v)} verts {len(q)} quads in {time.time() - t0:.1f}s")
    return ob, v


def uv_sphere(r, segs=48, rings=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    # pole along -Y (gaze)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'))
    vs = np.array([v.co[:] for v in bm.verts])
    fs = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return vs, fs


# ---------------------------------------------------------------- head group

def build_head(coll, mats):
    objs = {}
    part = HD.head_part()
    ob, wv = sdf_object("Rust_head", part, HD.HEAD_BOX, HD.H_HEAD, coll)
    v = B.verts_np(ob)
    vd = HD.D(v)          # design-space positions for the masks
    nose = smoothstep(0.010 * U, -0.005 * U,
                      S.ellipsoid(u(0, -0.520, 3.560), u(0.088, 0.044, 0.060))(vd))
    phil = (smoothstep(0.008 * U, 0.003 * U, np.abs(vd[:, 0])) * smoothstep(3.455 * U, 3.47 * U, vd[:, 2]) *
            smoothstep(3.51 * U, 3.495 * U, vd[:, 2]) * smoothstep(-0.46 * U, -0.50 * U, vd[:, 1]))
    nose = np.maximum(nose * 0.8, phil * 0.6)
    muz = smoothstep(0.060 * U, -0.035 * U, S.ellipsoid(u(0, -0.440, 3.480), u(0.160, 0.140, 0.128))(vd))
    muz = np.maximum(muz, nose)
    B.set_point_attr(ob, "nose", nose, 'FLOAT')
    B.set_point_attr(ob, "muzzle", muz, 'FLOAT')
    B.store_rest(ob)
    fc = HD.D(B.face_centers(ob))
    hd = HD.H_HEAD / HD.HS
    dm = np.minimum(HD.mouth_slit()(fc), HD.mouth_cavity()(fc))
    B.assign_materials(ob, [mats['fur'], mats['mouth']], (dm < 0.3 * hd).astype(np.int32))
    dmv = np.minimum(HD.mouth_slit()(vd), HD.mouth_cavity()(vd))
    B.set_point_attr(ob, "mouthmask", smoothstep(1.2 * hd, 0.2 * hd, dmv), 'FLOAT')
    objs['head'] = ob

    for side, L in ((1, '.L'), (-1, '.R')):
        c, R = HD.eye_frame(side)
        r = HD.eye_radius()
        vs, fs = uv_sphere(r, 64, 40)
        eye = B.mesh_object("Rust_eye" + L, vs, fs, coll, mat=mats['eye'])
        place(eye, c, R)
        vs2, fs2 = uv_sphere(r * 1.03, 64, 40)
        d = vs2 / np.linalg.norm(vs2, axis=1, keepdims=True)
        front = np.clip((-d[:, 1] - math.cos(math.radians(46))) / (1 - math.cos(math.radians(46))), 0, 1)
        vs2 = vs2 * (1 + 0.075 * front[:, None] ** 1.6)
        cor = B.mesh_object("Rust_cornea" + L, vs2, fs2, coll, mat=mats['cornea'])
        place(cor, c, R)
        objs['eye' + L], objs['cornea' + L] = eye, cor
        for upper, nm in ((True, 'lid_up'), (False, 'lid_lo')):
            lp, box = HD.lid_part(side, upper)
            lid, lv = sdf_object(f"Rust_{nm}{L}", lp, box, 0.00045, coll, mat=mats['lid'], origin=c, R=R)
            q = to_local(lv, c, R)
            ang = math.radians(HD.UP_OPEN if upper else HD.LO_OPEN)
            nrm = np.array([0.0, math.sin(ang), math.cos(ang)])
            s = np.abs(q @ nrm) / np.maximum(np.linalg.norm(q, axis=1), 1e-9)
            edge = smoothstep(0.22 if upper else 0.10, 0.03, s) * (q[:, 1] < 0.2 * r)
            B.set_point_attr(lid, "lidedge", edge * (1.0 if upper else 0.8), 'FLOAT')
            B.set_point_attr(lid, "rest", q)
            objs[nm + L] = lid
        # brow
        bp, box, pts = HD.brow_part(side, part)
        brow, _ = sdf_object("Rust_brow" + L, bp, box, 0.0007, coll, mat=mats['brow'])
        B.store_rest(brow)
        objs['brow' + L] = brow
        # ear
        ep, box = HD.ear_part(side)
        base, ER = HD.ear_frame(side)
        ear, ev = sdf_object("Rust_ear" + L, ep, box, 0.0008, coll, mat=mats['ear'], origin=base, R=ER)
        q = to_local(ev, base, ER)
        me = ear.data
        me.update()
        nl = B.vert_normals(ear)   # local normals
        bowl = HD.ear_bowl_fn()(q)
        inner = smoothstep(0.05, 0.45, nl[:, 2]) * smoothstep(0.008 * U, 0.001 * U, bowl)
        B.set_point_attr(ear, "ear_inner", inner, 'FLOAT')
        B.set_point_attr(ear, "rest", q)
        objs['ear' + L] = ear
        # horn
        pts = HD.horn_path(side)
        n = len(pts)
        rad = HD.horn_radii(n)
        hv, hf = B.tube_mesh(pts, rad, segs=22, cap_end=True, profile=HD.horn_profile_fn(n, 11))
        root = pts[0]
        horn = B.mesh_object("Rust_horn" + L, hv - root, hf, coll, mat=mats['horn'])
        horn.location = Vector(root)
        tt = np.repeat(np.linspace(0, 1, n), 22)
        tt = np.concatenate([tt, [1.0]])
        B.set_point_attr(horn, "horn_t", smoothstep(0.55, 1.0, tt), 'FLOAT')
        B.set_point_attr(horn, "rest", hv - root)
        sub = horn.modifiers.new("Subdiv", 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
        objs['horn' + L] = horn

    for upper in (True, False):
        tp, box = HD.teeth_part(upper)
        t, _ = sdf_object("Rust_teeth_" + ("up" if upper else "lo"), tp, box, 0.0006, coll, mat=mats['teeth'])
        objs['teeth_' + ('up' if upper else 'lo')] = t
    tp, box = HD.tongue_part()
    t, _ = sdf_object("Rust_tongue", tp, box, 0.0007, coll, mat=mats['tongue'])
    objs['tongue'] = t
    return objs, part


# ---------------------------------------------------------------- body group

def build_body(coll, mats):
    objs = {}
    part = BD.suit_part()
    ob, v = sdf_object("Rust_suit", part, BD.SUIT_BOX, BD.H_SUIT, coll, mat=mats['suit'], smooth_iters=1)
    v = B.verts_np(ob)
    B.store_rest(ob)
    # wear: knee fronts + shin fronts, seat
    wear = np.zeros(len(v))
    for s in (1, -1):
        wear = np.maximum(wear, smoothstep(0.24 * U, 0.04 * U, np.linalg.norm(v - u(s * 0.36, -0.30, 1.02), axis=1)))
        wear = np.maximum(wear, 0.6 * smoothstep(0.20 * U, 0.02 * U,
                                                 np.linalg.norm(v - u(s * 0.43, -0.28, 0.74), axis=1)))
        wear = np.maximum(wear, 0.35 * smoothstep(0.18 * U, 0.02 * U,
                                                  np.linalg.norm(v - u(s * 0.75, -0.16, 2.30), axis=1)))
    B.set_point_attr(ob, "wear", wear, 'FLOAT')
    holes = [S.capsule(u(0, 0.04, 2.86), u(0, 0.00, 3.60), 0.195 * U)]
    for s in (1, -1):
        w, e = BD.jm('wrist', s), BD.jm('elbow', s)
        ax = (w - e) / np.linalg.norm(w - e)
        holes.append(S.capsule(w - ax * 0.10 * U, w + ax * 0.30 * U, 0.118 * U))
        holes.append(S.capsule(u(s * 0.44, -0.03, 0.30), u(s * 0.44, -0.03, 0.745), 0.205 * U))
    dh = np.min([hp(v) for hp in holes], axis=0)
    B.set_point_attr(ob, "lining", smoothstep(1.2 * BD.H_SUIT, 0.2 * BD.H_SUIT, dh), 'FLOAT')
    B.set_point_attr(ob, "folds", np.zeros(len(v)), 'FLOAT')
    # construction seams where one panel's shape takes over from the next (raglan, crotch, waist, cuffs)
    td = part.tag_distances(v)
    keys = list(td.keys())
    D2 = np.stack([td[kk] for kk in keys], axis=1)
    D2s = np.sort(D2, axis=1)
    gap = D2s[:, 1] - D2s[:, 0]
    seam = smoothstep(0.0055, 0.0015, gap) * (D2s[:, 0] < 0.02)
    # chest pocket outline (goat's left) + vertical pocket zip handled by the zip strip
    px0, px1, pz0, pz1 = 0.165 * U, 0.335 * U, 2.47 * U, 2.87 * U
    inside = (v[:, 0] > px0) & (v[:, 0] < px1) & (v[:, 2] > pz0) & (v[:, 2] < pz1) & (v[:, 1] < -0.15 * U)
    edge_d = np.minimum.reduce([np.abs(v[:, 0] - px0), np.abs(v[:, 0] - px1), np.abs(v[:, 2] - pz0),
                                np.abs(v[:, 2] - pz1)])
    pocket = inside * smoothstep(0.012 * U, 0.004 * U, edge_d)
    seam = np.maximum(seam, pocket)
    B.set_point_attr(ob, "seam", seam, 'FLOAT')
    objs['suit'] = ob

    for side, L in ((1, '.L'), (-1, '.R')):
        mp, box = BD.mitt_part(side)
        w, R, Lh = BD.hand_frame(side)
        mitt, mv = sdf_object("Rust_mitt" + L, mp, box, BD.H_MITT, coll, mat=mats['mitt'])
        q = to_local(mv, w, R)
        zb = 0.150 * U + 0.30 * q[:, 1]
        hoof = smoothstep(zb - 0.012 * U, zb + 0.020 * U, q[:, 2])
        B.set_point_attr(mitt, "hoof", hoof, 'FLOAT')
        B.store_rest(mitt)
        objs['mitt' + L] = mitt
        if gear_available():
            continue
        bp, box = BD.boot_part(side)
        boot, _ = sdf_object("Rust_boot" + L, bp, box, 0.0025, coll, mat=mats['boot'])
        B.store_rest(boot)
        cp, box = BD.crampon_part(side)
        cr, _ = sdf_object("Rust_crampon" + L, cp, box, 0.0012, coll, mat=mats['steel'])
        objs['boot' + L], objs['crampon' + L] = boot, cr
    return objs, part


def build_gear(coll, mats, suit_fn):
    objs = {}

    def strap_obj(name, path, w, t, closed, matkey, surf):
        vs, fs, uv = GR.strap_mesh(path, w, t, surf, closed=closed)
        ob = B.mesh_object(name, vs, fs, coll, mat=mats[matkey])
        me = ob.data
        uvl = me.uv_layers.new(name="strap")
        li = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get('vertex_index', li)
        uvl.data.foreach_set('uv', uv[li].astype(np.float32).ravel())
        B.store_rest(ob)
        objs[name] = ob
        return ob

    # harness lies on the suit; pack straps lie on suit+belt
    belt_surf = suit_fn
    for name, path, w, t, closed, mk in GR.harness_paths():
        strap_obj(name, path, w, t, closed, mk, belt_surf)
    for name, path, w, t, closed, mk in GR.zip_paths():
        strap_obj(name, path, w, t, closed, mk, suit_fn)
    # buckles on top of straps
    def on_surface(p, lift):
        q = S.project(suit_fn, np.array([p]), iters=6)
        n = S.grad(suit_fn, q)[0]
        n /= np.linalg.norm(n)
        return q[0] + n * lift, n
    specs = [("Buckle_belt", u(0, -0.60, 2.07), 0.040, (0.20, 0.125)),
             ("Buckle_sternum", u(0, -0.50, 2.815), 0.030, (0.10, 0.065))]
    for s, L in ((1, '.L'), (-1, '.R')):
        specs.append(("Buckle_legloop" + L, u(s * 0.40, -0.45, 1.53), 0.036, (0.15, 0.11)))
        specs.append(("Buckle_strap" + L, u(s * 0.33, -0.48, 2.42), 0.040, (0.12, 0.10)))
    for name, p, lift, size in specs:
        c, n = on_surface(p, lift * U)
        bp, box = GR.buckle_part(c, n, [0, 0, 1], size=size)
        ob, _ = sdf_object(name, bp, box, 0.00045, coll, mat=mats['steel'])
        objs[name] = ob
    for s, L in ((1, '.L'), (-1, '.R')):
        c, n = on_surface(u(s * 0.50, -0.30, 1.98), 0.030 * U)
        dp, box = GR.dring_part(c, n, [0, 0, 1])
        ob, _ = sdf_object("Dring" + L, dp, box, 0.0005, coll, mat=mats['steel'])
        objs['Dring' + L] = ob
    if gear_available():
        objs.update(append_gear(coll, suit_fn))
        return objs
    pp, box = GR.pack_part()
    pack, _ = sdf_object("Rust_pack_standin", pp, box, 0.003, coll, mat=mats['pack'])
    B.store_rest(pack)
    objs['pack'] = pack
    rp, box = GR.roll_part()
    roll, rv = sdf_object("Rust_roll_standin", rp, box, 0.0015, coll, mat=mats['roll'])
    pole = smoothstep(0.065 * U, 0.05 * U, np.linalg.norm(rv[:, :2] - u(-0.48, 0.560, 0)[:2], axis=1))
    pole = np.maximum(pole, (rv[:, 2] > 3.29 * U).astype(float))
    pole = np.maximum(pole, (rv[:, 2] < 2.03 * U).astype(float))
    B.set_point_attr(roll, "pole", pole, 'FLOAT')
    B.store_rest(roll)
    objs['roll'] = roll
    return objs


def append_gear(coll, suit_fn):
    """gear-builder's Boots + Pack (with the stowed PennantRoll) from gear.blend, moved into 'Rust'."""
    with bpy.data.libraries.load(GEAR_BLEND, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("Boots", "Pack")]
    for c in dst.collections:
        for ob in list(c.all_objects):
            if ob.name not in coll.objects:
                coll.objects.link(ob)
        bpy.data.collections.remove(c)
    out = {}
    ax = u(J['ankle'])
    for side, L in ((1, '.L'), (-1, '.R')):
        b = bpy.data.objects["Boot" + L]
        b.parent = None
        b.matrix_world = Matrix.Translation((side * ax[0], ax[1] - 0.004, 0.0))
        out['boot' + L] = b
    pk = bpy.data.objects["Pack"]
    q = S.project(suit_fn, np.array([u(0, 0.75, 2.56)]), iters=8)[0]
    pk.parent = None
    pk.matrix_world = Matrix.Translation((0.0, q[1] + 0.006, q[2]))
    out['pack'] = pk
    stub = bpy.data.objects.get("Pack.ShoulderStubs")
    if stub:
        stub.hide_render = True
        stub.hide_viewport = True
    log("gear.blend boots + pack attached (stand-ins skipped)")
    return out


def build_all():
    coll = B.collection("Rust")
    mats = M.all_materials()
    t0 = time.time()
    head_objs, head_fn = build_head(coll, mats)
    body_objs, suit_fn = build_body(coll, mats)
    gear_objs = build_gear(coll, mats, suit_fn)
    log(f"geometry built in {time.time() - t0:.1f}s")
    objs = {}
    objs.update(head_objs); objs.update(body_objs); objs.update(gear_objs)
    return coll, objs, dict(head=head_fn, suit=suit_fn), mats

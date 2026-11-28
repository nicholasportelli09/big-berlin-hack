"""Rust_rig: armature, IK, skin weights (from the same SDF shapes that built the meshes), face shape keys
driven by custom properties on the rig.

Bone axis convention (so poses read the same on every bone): for spine/limb bones the local Z axis points to
the character's front (-Y), so +X rotation = bend forward (spine flex, hip flex, shoulder flex, elbow bend,
chin down, jaw open). Knees bend with -X. Mirror a left pose to the right with rot (x, -y, -z), loc (-x, y, z).
"""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix

from . import sdf as S
from . import blutil as B
from . import head as HD
from . import body as BD
from .design import U, u, J, HEAD_SCALE

FWD = Vector((0, -1, 0))
UPV = Vector((0, 0, 1))

FACE_PROPS = ["smile", "smile_L", "smile_R", "grin", "gasp", "frown", "bleat", "cheek_puff", "sneer"]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def V(p):
    return Vector(tuple(float(x) for x in p))


def jw(name, side=1):
    p = u(J[name]).copy()
    p[0] *= side
    return p


# ---------------------------------------------------------------- armature

def bone_specs():
    """name -> (head, tail, parent, connect, align_z, deform)."""
    sp = {}
    W = HD.W
    sp['root'] = (u(0, 0, 0), u(0, 0.6, 0), None, False, UPV, False)
    sp['hips'] = (jw('hips'), jw('spine'), 'root', False, FWD, True)
    sp['spine'] = (jw('spine'), jw('chest'), 'hips', True, FWD, True)
    sp['chest'] = (jw('chest'), u(0, 0.0, 2.96), 'spine', True, FWD, True)
    piv = u(0, -0.02, 3.42)
    sp['neck'] = (u(0, 0.0, 2.96), piv, 'chest', True, FWD, True)
    sp['head'] = (piv, W(u(0, -0.02, 3.99)), 'neck', True, FWD, True)
    sp['jaw'] = (W(u(0, 0.02, 3.50)), W(u(0, -0.36, 3.34)), 'head', False, Vector((0, 0, -1)), True)
    for s, L in ((1, '.L'), (-1, '.R')):
        c, R = HD.eye_frame(s)
        gaze = R @ np.array([0, -1.0, 0])
        sp['eye' + L] = (c, c + gaze * 0.12 * U, 'head', False, UPV, False)
        sp['lid_up' + L] = (c, c + gaze * 0.10 * U, 'head', False, UPV, False)
        sp['lid_lo' + L] = (c, c + gaze * 0.09 * U, 'head', False, UPV, False)
        bp = HD.brow_points(s)
        sp['brow_in' + L] = (bp[0], bp[0] + np.array([0, -0.06 * U, 0]), 'head', False, UPV, True)
        sp['brow_out' + L] = (bp[-1], bp[-1] + np.array([0, -0.06 * U, 0]), 'head', False, UPV, True)
        eb, ER = HD.ear_frame(s)
        sp['ear' + L] = (eb, eb + ER[:, 0] * HD.EAR_L * U * HEAD_SCALE, 'head', False, UPV, False)
        # arm chain
        sp['shoulder' + L] = (u(s * 0.10, -0.02, 2.86), jw('arm', s), 'chest', False, FWD, True)
        sp['upper_arm' + L] = (jw('arm', s), jw('elbow', s), 'shoulder' + L, True, FWD, True)
        sp['forearm' + L] = (jw('elbow', s), jw('wrist', s), 'upper_arm' + L, True, FWD, True)
        w, R, Lh = BD.hand_frame(s)
        hc = w + R[:, 2] * 0.29 * U
        sp['hand' + L] = (w, hc, 'forearm' + L, True, FWD, True)
        for nm, sx in (('pad_out', 1), ('pad_in', -1)):
            a = w + R @ np.array([sx * 0.062 * U, 0.0, 0.30 * U])
            m = w + R @ np.array([sx * 0.060 * U, -0.004 * U, 0.42 * U])
            t = w + R @ np.array([sx * 0.058 * U, -0.012 * U, Lh - 0.03 * U])
            sp[nm + L] = (a, m, 'hand' + L, False, FWD, True)
            sp[nm + '_tip' + L] = (m, t, nm + L, True, FWD, True)
        # leg chain
        sp['thigh' + L] = (jw('hip', s), jw('knee', s), 'hips', False, FWD, True)
        sp['shin' + L] = (jw('knee', s), jw('ankle', s), 'thigh' + L, True, FWD, True)
        ball = u(s * 0.455, -0.26, 0.12)
        toe = u(s * 0.46, -0.44, 0.10)
        sp['foot' + L] = (jw('ankle', s), ball, 'shin' + L, True, UPV, True)
        sp['toe' + L] = (ball, toe, 'foot' + L, True, UPV, True)
        # IK / reverse foot
        gx = jw('ankle', s)[0]
        sp['foot_ctrl' + L] = (np.array([gx, 0.0, 0.0]), np.array([gx, -0.45 * U, 0.0]), 'root', False, UPV, False)
        sp['heel_pivot' + L] = (np.array([gx, 0.36 * U, 0.0]), np.array([gx, 0.26 * U, 0.0]), 'foot_ctrl' + L,
                                False, UPV, False)
        sp['toe_pivot' + L] = (np.array([gx, -0.47 * U, 0.0]), np.array([gx, -0.37 * U, 0.0]), 'heel_pivot' + L,
                               False, UPV, False)
        sp['foot_ik' + L] = (jw('ankle', s), ball, 'toe_pivot' + L, False, UPV, False)
        sp['knee_pole' + L] = (u(s * 0.40, -1.6, 1.08), u(s * 0.40, -1.8, 1.08), 'foot_ctrl' + L, False, UPV, False)
        sp['hand_ik' + L] = (w, hc, 'root', False, FWD, False)
        sp['elbow_pole' + L] = (u(s * 0.75, 1.4, 2.33), u(s * 0.75, 1.6, 2.33), 'chest', False, UPV, False)
    # phone socket in the left palm: Y along the hand, -Z out of the palm front
    w, R, Lh = BD.hand_frame(1)
    pc = w + R @ np.array([0.0, 0.085 * U, 0.33 * U])      # palm surface (front of the hoof)
    sp['phone_socket'] = (pc, pc + R[:, 2] * 0.12 * U, 'hand.L', False, FWD, False)
    # eye target (in front of the face, child of head)
    ce = HD.eye_frame(1)[0]
    tgt = np.array([0.0, ce[1] - 0.50, ce[2]])
    sp['eye_target'] = (tgt, tgt + np.array([0, 0, 0.04]), 'head', False, FWD, False)
    for s, L in ((1, '.L'), (-1, '.R')):
        c = HD.eye_frame(s)[0]
        t2 = np.array([c[0], tgt[1], tgt[2]])
        sp['eye_target' + L] = (t2, t2 + np.array([0, 0, 0.025]), 'eye_target', False, FWD, False)
    return sp


def make_armature(coll):
    arm = bpy.data.armatures.new("Rust_rig")
    rig = bpy.data.objects.new("Rust_rig", arm)
    coll.objects.link(rig)
    arm.display_type = 'STICK'
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    sp = bone_specs()
    for name, (h, t, par, con, az, de) in sp.items():
        eb = arm.edit_bones.new(name)
        eb.head = V(h)
        eb.tail = V(t)
        eb.use_deform = de
    for name, (h, t, par, con, az, de) in sp.items():
        eb = arm.edit_bones[name]
        if par:
            eb.parent = arm.edit_bones[par]
            if con and (eb.parent.tail - eb.head).length < 1e-4:
                eb.use_connect = True
        try:
            eb.align_roll(az)
        except Exception:
            pass
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
    return rig


def _ik(rig, bone, target, pole, chain=2, influence=1.0):
    pb = rig.pose.bones[bone]
    c = pb.constraints.new('IK')
    c.target = rig
    c.subtarget = target
    if pole:
        c.pole_target = rig
        c.pole_subtarget = pole
    c.chain_count = chain
    c.influence = influence
    return c


def _best_pole_angle(rig, bone, c):
    """Exact pole angle that keeps the rest pose (base bone x-axis vs the projected pole direction)."""
    b = rig.data.bones[bone]
    base = b.parent
    pole = rig.data.bones[c.pole_subtarget].head_local
    root = base.head_local
    chain = b.tail_local - root
    pn = chain.cross(pole - root)
    proj = pn.cross(base.tail_local - root)
    xa = base.matrix_local.col[0].xyz
    nrm = base.tail_local - root
    a = xa.angle(proj)
    if xa.cross(proj).angle(nrm) < 1:
        a = -a
    c.pole_angle = a
    bpy.context.view_layer.update()
    rest = b.matrix_local
    pb = rig.pose.bones[bone]
    err = (pb.matrix.to_translation() - rest.to_translation()).length + (pb.matrix.col[2].xyz -
                                                                         rest.col[2].xyz).length
    return round(math.degrees(a), 2), round(err, 5)


def add_constraints(rig):
    info = {}
    for L in ('.L', '.R'):
        c = _ik(rig, 'shin' + L, 'foot_ik' + L, 'knee_pole' + L)
        info['leg' + L] = _best_pole_angle(rig, 'shin' + L, c)
        cr = rig.pose.bones['foot' + L].constraints.new('COPY_ROTATION')
        cr.target, cr.subtarget = rig, 'foot_ik' + L
        ca = _ik(rig, 'forearm' + L, 'hand_ik' + L, 'elbow_pole' + L, influence=1.0)
        info['arm' + L] = _best_pole_angle(rig, 'forearm' + L, ca)
        ca.influence = 0.0
        hr = rig.pose.bones['hand' + L].constraints.new('COPY_ROTATION')
        hr.target, hr.subtarget = rig, 'hand_ik' + L
        hr.influence = 0.0
        hr.name = 'IK_hand_rot'
        ca.name = 'IK_arm'
        et = rig.pose.bones['eye' + L].constraints.new('DAMPED_TRACK')
        et.target, et.subtarget = rig, 'eye_target' + L
        et.track_axis = 'TRACK_Y'
    # rig-level switches drive the arm IK influences
    for L in ('.L', '.R'):
        key = 'ik_arm' + L
        rig[key] = 0.0
        for bn, cn in (('forearm' + L, 'IK_arm'), ('hand' + L, 'IK_hand_rot')):
            con = rig.pose.bones[bn].constraints[cn]
            fc = con.driver_add('influence')
            d = fc.driver
            d.type = 'AVERAGE'
            var = d.variables.new()
            var.name = 'v'
            var.targets[0].id_type = 'OBJECT'
            var.targets[0].id = rig
            var.targets[0].data_path = f'["{key}"]'
    return info


# ---------------------------------------------------------------- weights

def _neighbors(quads, n):
    q = np.asarray(quads)
    e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    return e


def _faces(ob):
    me = ob.data
    li = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', li)
    tot = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get('loop_total', tot)
    if np.all(tot == 4):
        return li.reshape(-1, 4)
    # generic: build edges from polygons
    st = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get('loop_start', st)
    out = []
    for s0, t0 in zip(st, tot):
        out.append(li[s0:s0 + t0])
    return out


def _edges(ob):
    me = ob.data
    e = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    return np.concatenate([e, e[:, ::-1]])


def smooth_weights(ob, W, iters=3, lam=0.5):
    e = _edges(ob)
    n = W.shape[0]
    deg = np.bincount(e[:, 0], minlength=n).astype(np.float64)
    deg[deg == 0] = 1
    for _ in range(iters):
        acc = np.zeros_like(W)
        np.add.at(acc, e[:, 0], W[e[:, 1]])
        W = W + lam * (acc / deg[:, None] - W)
    return W


def write_weights(ob, names, W):
    W = np.clip(W, 0, None)
    s = W.sum(axis=1, keepdims=True)
    s[s == 0] = 1
    W = W / s
    for i, nm in enumerate(names):
        B.vgroup(ob, nm, W[:, i], thresh=0.002)


def tag_weights(dist, tau):
    names = list(dist.keys())
    D = np.stack([dist[k] for k in names], axis=1)
    dmin = D.min(axis=1, keepdims=True)
    W = np.exp(-(D - dmin) / tau)
    W[(D - dmin) > 5 * tau] = 0
    return names, W


def skin_suit(ob, part):
    v = B.verts_np(ob)
    names, W = tag_weights(part.tag_distances(v), 0.010)
    W = smooth_weights(ob, W, 4, 0.5)
    write_weights(ob, names, W)
    return names, W


def skin_head(ob):
    v = B.verts_np(ob)
    vd = HD.D(v)
    part = HD.head_design()
    dist = part.tag_distances(vd)
    # head vs neck from shapes
    hn = {k: dist[k] for k in ('head', 'neck')}
    names, W = tag_weights(hn, 0.018)
    # jaw: everything below the mouth sheet in the lower-face region, plus the beard; sharp across the slit
    zm = HD.mouth_z(vd[:, 0], vd[:, 1])
    below = smoothstep(0.004 * U, -0.004 * U, vd[:, 2] - zm)
    region = smoothstep(0.03 * U, -0.05 * U,
                        S.ellipsoid(u(0, -0.30, 3.36), u(0.26, 0.30, 0.17))(vd))
    beard = dist.get('jaw', np.full(len(v), 1e9))
    beardish = smoothstep(0.03 * U, 0.0, beard) * smoothstep(3.36 * U, 3.30 * U, vd[:, 2])
    jaw = np.clip(np.maximum(below * region, beardish * smoothstep(-0.20 * U, -0.30 * U, vd[:, 1])), 0, 1)
    # behind the mouth corners the jaw influence fades out toward the hinge
    jaw *= smoothstep(0.02 * U, -0.10 * U, vd[:, 1])
    W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
    W = W * (1 - jaw[:, None])
    names = names + ['jaw']
    W = np.concatenate([W, jaw[:, None]], axis=1)
    write_weights(ob, names, W)


def skin_mitt(ob, side):
    L = '.L' if side > 0 else '.R'
    v = B.verts_np(ob)
    w, R, Lh = BD.hand_frame(side)
    q = (v - w) @ R
    qz, qx = q[:, 2], q[:, 0]
    fore = smoothstep(0.03 * U, -0.07 * U, qz)
    dig = smoothstep(0.27 * U, 0.37 * U, qz)
    tip = smoothstep(0.42 * U, 0.50 * U, qz)
    out_side = smoothstep(-0.012 * U, 0.012 * U, qx)
    hand = (1 - fore) * (1 - dig)
    po = dig * out_side * (1 - tip)
    pot = dig * out_side * tip
    pi = dig * (1 - out_side) * (1 - tip)
    pit = dig * (1 - out_side) * tip
    W = np.stack([fore, hand, po, pot, pi, pit], axis=1)
    write_weights(ob, ['forearm' + L, 'hand' + L, 'pad_out' + L, 'pad_out_tip' + L, 'pad_in' + L, 'pad_in_tip' + L],
                  W)


def transfer_weights(dst, src, k=6):
    """Copy weights from the nearest src verts (inverse-distance average)."""
    from mathutils.kdtree import KDTree
    sv = B.verts_np(src)
    kd = KDTree(len(sv))
    for i, p in enumerate(sv):
        kd.insert(p, i)
    kd.balance()
    names = [g.name for g in src.vertex_groups]
    Ws = np.zeros((len(sv), len(names)))
    me = src.data
    for vi, vert in enumerate(me.vertices):
        for g in vert.groups:
            Ws[vi, g.group] = g.weight
    dv = B.verts_np(dst)
    Wd = np.zeros((len(dv), len(names)))
    for i, p in enumerate(dv):
        hits = kd.find_n(p, k)
        ws = np.array([1.0 / (h[2] + 1e-4) for h in hits])
        idx = [h[1] for h in hits]
        Wd[i] = (Ws[idx] * ws[:, None]).sum(0) / ws.sum()
    keep = Wd.max(axis=0) > 0.01
    write_weights(dst, [n for n, kp in zip(names, keep) if kp], Wd[:, keep])


def skin_brow(ob, side):
    L = '.L' if side > 0 else '.R'
    v = B.verts_np(ob)
    bp = HD.brow_points(side)
    a, b = np.asarray(bp[0]), np.asarray(bp[-1])
    t = np.clip(((v - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    t = smoothstep(0.0, 1.0, t)
    write_weights(ob, ['brow_in' + L, 'brow_out' + L], np.stack([1 - t, t], axis=1))


def add_armature_mod(ob, rig):
    # skinned meshes are children of the rig object so place()/rig moves carry them
    mw = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = 'OBJECT'
    ob.matrix_parent_inverse = rig.matrix_world.inverted()
    ob.matrix_world = mw
    m = ob.modifiers.new("Armature", 'ARMATURE')
    m.object = rig
    m.use_deform_preserve_volume = False
    # armature must run before the fur
    idx = list(ob.modifiers).index(m)
    if idx != 0:
        try:
            ob.modifiers.move(idx, 0)
        except Exception:
            with bpy.context.temp_override(object=ob):
                bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    return m


def bone_parent(ob, rig, bone):
    mw = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = 'BONE'
    ob.parent_bone = bone
    pb = rig.pose.bones[bone]
    bm = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    ob.matrix_parent_inverse = bm.inverted()
    ob.matrix_world = mw


# ---------------------------------------------------------------- face shape keys (design-space fields)

def _gauss(vd, c, r):
    d2 = ((vd - u(c)) ** 2).sum(1)
    return np.exp(-d2 / (2 * (r * U) ** 2))


def face_shape_keys(ob):
    v = B.verts_np(ob)
    vd = HD.D(v)
    if not ob.data.shape_keys:
        ob.shape_key_add(name="Basis")
    zm = HD.mouth_z(vd[:, 0], vd[:, 1])
    above = smoothstep(-0.002 * U, 0.004 * U, vd[:, 2] - zm)     # upper lip side
    below = 1 - above
    front = smoothstep(-0.36 * U, -0.46 * U, vd[:, 1])
    lipzone = np.exp(-((vd[:, 2] - zm) / (0.05 * U)) ** 2) * front
    mw = HD.MOUTH_W
    keys = {}

    def corner(sx):
        return _gauss(vd, (sx * mw, -0.455, HD.MOUTH_Z0 + HD.MOUTH_LIFT), 0.055)

    # smile (per side): corners up/back/out, cheek apples up
    for nm, sx in (("smile_L", 1), ("smile_R", -1)):
        g = corner(sx)
        ch = _gauss(vd, (sx * 0.17, -0.25, 3.58), 0.075)
        d = np.zeros_like(vd)
        d[:, 0] += sx * 0.010 * U * g
        d[:, 1] += 0.016 * U * g
        d[:, 2] += 0.026 * U * g + 0.010 * U * ch
        d[:, 1] += -0.004 * U * ch
        keys[nm] = d
    keys["smile"] = keys["smile_L"] + keys["smile_R"]
    # grin: wider smile + upper lip lifts, lower lip drops a little (teeth show with a little jaw)
    g2 = corner(1) + corner(-1)
    d = keys["smile"] * 1.25
    d[:, 0] += np.sign(vd[:, 0]) * 0.010 * U * g2
    d[:, 2] += 0.014 * U * lipzone * above * np.exp(-(vd[:, 0] / (0.08 * U)) ** 2)
    d[:, 2] -= 0.008 * U * lipzone * below * np.exp(-(vd[:, 0] / (0.08 * U)) ** 2)
    keys["grin"] = d
    # gasp: pucker the corners inward, round the lips
    d = np.zeros_like(vd)
    d[:, 0] -= np.sign(vd[:, 0]) * 0.022 * U * g2
    d[:, 2] -= 0.010 * U * g2
    d[:, 2] += 0.006 * U * lipzone * above
    keys["gasp"] = d
    # frown: corners down
    d = np.zeros_like(vd)
    d[:, 2] -= 0.022 * U * g2
    d[:, 1] += 0.004 * U * g2
    keys["frown"] = d
    # bleat: upper lip up, corners back (works with the jaw bone ~40 deg)
    d = np.zeros_like(vd)
    d[:, 2] += 0.020 * U * lipzone * above
    d[:, 1] += 0.020 * U * g2
    d[:, 2] -= 0.008 * U * g2
    keys["bleat"] = d
    # cheek puff (sigh): cheeks out
    d = np.zeros_like(vd)
    for sx in (1, -1):
        g = _gauss(vd, (sx * 0.20, -0.30, 3.50), 0.07)
        d[:, 0] += sx * 0.018 * U * g
    keys["cheek_puff"] = d
    # sneer (one-sided lip lift for the 'one bar?' look): left upper lip up
    d = np.zeros_like(vd)
    g = _gauss(vd, (0.06, -0.48, 3.49), 0.045)
    d[:, 2] += 0.014 * U * g * above
    keys["sneer"] = d
    for nm, dd in keys.items():
        sk = ob.shape_key_add(name=nm, from_mix=False)
        co = (v + dd * HEAD_SCALE).astype(np.float32).ravel()
        sk.data.foreach_set('co', co)
    return list(keys.keys())


def drive_shape_keys(ob, rig, names):
    for nm in names:
        if nm not in rig.keys():
            rig[nm] = 0.0
        kb = ob.data.shape_keys.key_blocks[nm]
        kb.slider_min, kb.slider_max = -0.5, 1.5
        fc = kb.driver_add('value')
        d = fc.driver
        d.type = 'AVERAGE'
        var = d.variables.new()
        var.name = 'v'
        var.targets[0].id_type = 'OBJECT'
        var.targets[0].id = rig
        var.targets[0].data_path = f'["{nm}"]'


# ---------------------------------------------------------------- main

def build_rig(coll, objs, fns):
    rig = make_armature(coll)
    info = add_constraints(rig)
    print("[rust] IK pole angles (deg, err):", info, flush=True)
    # skinned meshes
    skin_suit(objs['suit'], fns['suit'])
    add_armature_mod(objs['suit'], rig)
    skin_head(objs['head'])
    names = face_shape_keys(objs['head'])
    add_armature_mod(objs['head'], rig)
    drive_shape_keys(objs['head'], rig, names)
    for s, L in ((1, '.L'), (-1, '.R')):
        skin_mitt(objs['mitt' + L], s)
        add_armature_mod(objs['mitt' + L], rig)
        skin_brow(objs['brow' + L], s)
        add_armature_mod(objs['brow' + L], rig)
    # straps and zips follow the suit
    for name, ob in objs.items():
        if name.startswith(('Harness_', 'Pack_strap', 'Pack_sternum', 'Zip_')):
            transfer_weights(ob, objs['suit'])
            add_armature_mod(ob, rig)
    # rigid parts
    rigid = {'teeth_up': 'head', 'teeth_lo': 'jaw', 'tongue': 'jaw', 'pack': 'chest', 'roll': 'chest',
             'Buckle_sternum': 'chest', 'Buckle_belt': 'spine', 'Buckle_strap.L': 'chest', 'Buckle_strap.R': 'chest',
             'Buckle_legloop.L': 'thigh.L', 'Buckle_legloop.R': 'thigh.R', 'Dring.L': 'spine', 'Dring.R': 'spine'}
    for L in ('.L', '.R'):
        rigid.update({'horn' + L: 'head', 'ear' + L: 'ear' + L, 'eye' + L: 'eye' + L, 'cornea' + L: 'eye' + L,
                      'lid_up' + L: 'lid_up' + L, 'lid_lo' + L: 'lid_lo' + L, 'boot' + L: 'foot' + L,
                      'crampon' + L: 'foot' + L})
    for k, bone in rigid.items():
        if k in objs:
            bone_parent(objs[k], rig, bone)
    # every object in the collection must hang under the rig (append + place() moves everything)
    for ob in coll.all_objects:
        if ob is rig or ob.parent is not None:
            continue
        mw = ob.matrix_world.copy()
        ob.parent = rig
        ob.matrix_parent_inverse = rig.matrix_world.inverted()
        ob.matrix_world = mw
        print("[rust] parented loose object to rig:", ob.name)
    rig['rust_version'] = 1
    print("[rust] rig built", flush=True)
    return rig

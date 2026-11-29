"""rust_pose: put Rust (the SUMMIT goat) into a shot, pose him and animate him.

    import sys, os
    sys.path.insert(0, os.path.join(<repo>, "film", "scripts", "lib"))
    import rust_pose as RP
    rig = RP.append_rust()                         # appends collection 'Rust' from rust.blend -> 'Rust_rig'
    RP.place(rig, (1.2, -1.0, 0.0), heading=180)  # heading 0 = facing -Y (rig rest), 180 = facing +Y
    RP.pose(rig, "step_hover"); RP.expression(rig, "focused"); RP.look_at(rig, (1.2, -0.75, 0.0))
    RP.key(rig, 1)
    RP.pose(rig, "stand"); RP.key(rig, 24)        # eased (Bezier) in between
    RP.blink(rig, 12)

Everything is keyed on the rig object only (pose bones + custom properties that drive the face shape keys
and the arm IK switches), so shots stay self-contained after append. See film/scripts/assets/RUST.md.
"""
import math, os
import bpy
from mathutils import Vector, Matrix, Euler, Quaternion

ASSET = os.path.expanduser("~/summit-assets/film/blend/rust.blend")
PHONE = os.path.expanduser("~/summit-assets/film/blend/phone.blend")
U = 0.21
FACE_PROPS = ["smile", "smile_L", "smile_R", "grin", "gasp", "frown", "bleat", "cheek_puff", "sneer"]
SWITCH_PROPS = ["ik_arm.L", "ik_arm.R"]


# ---------------------------------------------------------------- loading / placing

def append_rust(path=ASSET, collection="Rust", scene=None):
    """Append (not link) the Rust collection; returns the armature object."""
    scene = scene or bpy.context.scene
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == collection]
    coll = dst.collections[0]
    scene.collection.children.link(coll)
    rig = next(o for o in coll.all_objects if o.type == 'ARMATURE')
    return rig


def place(rig, loc=(0, 0, 0), heading=0.0):
    """World placement of the whole character (heading in degrees about Z; 0 = facing -Y)."""
    rig.location = Vector(loc)
    rig.rotation_mode = 'XYZ'
    rig.rotation_euler = (0, 0, math.radians(heading))


def rig_space(rig, p):
    return rig.matrix_world.inverted() @ Vector(p)


# ---------------------------------------------------------------- pose data

def _mir_name(n):
    return n[:-2] + ('.R' if n.endswith('.L') else '.L') if n.endswith(('.L', '.R')) else n


def sym(d):
    """Mirror a {bone.L: (rot), ...} dict onto .R (rot x,-y,-z; loc -x,y,z). Center bones are kept."""
    out = dict(d)
    for k, v in d.items():
        if k.endswith('.L'):
            out[_mir_name(k)] = _mir_val(v)
    return out


def _mir_val(v):
    if isinstance(v, dict):
        o = {}
        if 'rot' in v:
            x, y, z = v['rot']; o['rot'] = (x, -y, -z)
        if 'loc' in v:
            x, y, z = v['loc']; o['loc'] = (-x, y, z)
        return o
    x, y, z = v
    return (x, -y, -z)


# Rotations in degrees (local XYZ euler), locations in metres (local). Convention (see rig.py): +X bends
# forward (spine/neck/head flex, shoulder/hip flex, elbow bend, jaw open); knees bend with IK (move feet);
# +Y on spine/neck/head turns the head to his left; +Z on the left arm raises it sideways.
# Foot controls ('foot_ctrl.L'): loc (x, y, z) = (toward his right, forward, up) for the left foot.
# Heel up (roll onto the toes) = +X on 'toe_pivot.*'; toes up (rock on the heel) = +X on 'heel_pivot.*'.
# World-space helpers read rig.matrix_world: on an animated rig call scene.frame_set(f) first.
RELAX = sym({'upper_arm.L': (6, 0, -6), 'forearm.L': (14, 0, 0), 'hand.L': (6, 0, 0),
             'pad_out.L': (8, 0, 0), 'pad_in.L': (8, 0, 0), 'pad_out_tip.L': (10, 0, 0), 'pad_in_tip.L': (10, 0, 0)})

POSES = {
    'rest': {},
    'stand': dict(RELAX, **{'hips': {'loc': (0, -0.006, 0)}}),
    # shot 01: front (left) crampon arrested in the air, rear planted, weight forward, looking down at it
    'step_hover': {
        'hips': {'loc': (0, -0.012, 0.05), 'rot': (4, 4, 0)}, 'spine': (6, -3, 0), 'chest': (4, -4, 0),
        'neck': (12, 0, 0), 'head': (14, 4, 0),
        'foot_ctrl.L': {'loc': (0, 0.17, 0.055), 'rot': (8, 0, 0)},
        'foot_ctrl.R': {'loc': (0, -0.11, 0.0)}, 'toe_pivot.R': (18, 0, 0),
        'upper_arm.L': (-18, 0, -4), 'forearm.L': (18, 0, 0), 'upper_arm.R': (24, 0, 8), 'forearm.R': (26, 0, 0),
        'hand.L': (6, 0, 0), 'hand.R': (6, 0, 0)},
    # shot 02: checks the dip, knees soft, leaning to look down at the snow ahead
    'look_down_dip': dict(sym({'upper_arm.L': (8, 0, 6), 'forearm.L': (22, 0, 0)}), **{
        'hips': {'loc': (0, -0.025, -0.01)}, 'spine': (10, 0, 0), 'chest': (8, 0, 0), 'neck': (16, 0, 0),
        'head': (20, -6, 0), 'foot_ctrl.L': {'loc': (0, 0.06, 0)}, 'foot_ctrl.R': {'loc': (0, -0.05, 0)}}),
    # shot 02 end: right hoof crosses to the chest pocket on his left, head turns to look
    'reach_phone': dict(RELAX, **{'spine': (4, 6, 0), 'chest': (3, 8, 0), 'neck': (10, 6, 0), 'head': (16, 10, 0),
                                  '_ik': {'R': {'pos': (0.20, -0.58, 2.75), 'pole': (-0.9, 0.6, 2.2)}}}),
    # shots 03-04/06: phone in the left hoof, screen toward the face, right pad ready to tap
    'phone_hold': {'spine': (2, 0, 0), 'chest': (2, 0, 0), 'neck': (7, 0, 0), 'head': (11, 0, 0),
                   '_phone': {'center': (0.02, -0.98, 3.20)},
                   'upper_arm.R': (30, 0, -6), 'forearm.R': (62, 0, 0), 'hand.R': (10, 0, 0),
                   'pad_out.L': (20, 0, 0), 'pad_in.L': (34, 0, 0), 'pad_out_tip.L': (22, 0, 0),
                   'pad_in_tip.L': (30, 0, 0), 'pad_out.R': (-6, 0, 0), 'pad_out_tip.R': (-4, 0, 0),
                   'pad_in.R': (48, 0, 0), 'pad_in_tip.R': (40, 0, 0)},
    # shot 06/07: right outer pad taps the lower third of the screen (use after hold_phone)
    'phone_tap': {'spine': (2, 0, 0), 'chest': (2, 0, 0), 'neck': (7, 0, 0), 'head': (12, -2, 0),
                  '_phone': {'center': (0.02, -0.98, 3.20)},
                  '_tap': {'on_phone': (0.010, -0.042), 'from': (-0.30, -0.45, -0.85)},
                  'pad_out.L': (20, 0, 0), 'pad_in.L': (34, 0, 0), 'pad_out_tip.L': (22, 0, 0),
                  'pad_in_tip.L': (30, 0, 0), 'pad_out.R': (-14, 0, 6), 'pad_out_tip.R': (-8, 0, 0),
                  'pad_in.R': (60, 0, 0), 'pad_in_tip.R': (50, 0, 0), 'hand.R': (-20, 0, 0)},
    # shot 05: phone stretched up above the horns, looking up at it
    'phone_raise': dict(sym({'pad_out.L': (20, 0, 0), 'pad_in.L': (30, 0, 0)}), **{
        'hips': {'loc': (0, 0.005, 0)}, 'spine': (-4, 0, 0), 'chest': (-6, 0, 0), 'neck': (-12, 0, 0),
        'head': (-18, 4, 4),
        'shoulder.L': (0, 0, 24), '_phone': {'center': (0.10, -0.40, 4.30), 'face': (0.0, -0.30, 3.75),
                                             'tilt': 8},
        'upper_arm.R': (8, 0, 4), 'forearm.R': (16, 0, 0)}),
    # shot 09: steps back off the patch, weight shifting onto the rear (right) foot
    'step_back': dict(RELAX, **{'hips': {'loc': (0, -0.015, -0.05), 'rot': (-3, -4, 0)}, 'spine': (-4, 0, 0),
                                'neck': (6, 0, 0), 'head': (10, 0, 0),
                                'foot_ctrl.L': {'loc': (0, -0.20, 0.0)}, 'toe_pivot.L': (14, 0, 0),
                                'foot_ctrl.R': {'loc': (-0.02, -0.04, 0.0)}}),
    # shot 10: walking away mid-stride (use with heading); glance_back adds the look over the shoulder
    'walk_away': {'hips': {'loc': (0, -0.015, 0), 'rot': (0, 5, 0)}, 'spine': (5, -3, 0), 'chest': (2, -5, 0),
                  'foot_ctrl.L': {'loc': (0, 0.13, 0.0)}, 'heel_pivot.L': (6, 0, 0),
                  'foot_ctrl.R': {'loc': (0, -0.12, 0.0)}, 'toe_pivot.R': (20, 0, 0),
                  'upper_arm.L': (-20, 0, -4), 'forearm.L': (20, 0, 0), 'upper_arm.R': (26, 0, 6),
                  'forearm.R': (28, 0, 0), 'neck': (4, 0, 0), 'head': (4, 0, 0)},
    'glance_back': {'spine': (2, -10, 0), 'chest': (0, -16, 0), 'neck': (0, -22, 0), 'head': (-4, -30, -6)},
    # shot 11: high lead knee onto the crest, deep forward lean, free arm out for balance
    'climb_step': {'hips': {'loc': (0, -0.02, 0.06), 'rot': (8, 0, 0)}, 'spine': (12, 0, 0), 'chest': (8, 0, 0),
                   'neck': (-12, 0, 0), 'head': (-14, 0, 0),
                   'foot_ctrl.L': {'loc': (0, 0.24, 0.17), 'rot': (14, 0, 0)},
                   'foot_ctrl.R': {'loc': (0, -0.10, 0.0)}, 'toe_pivot.R': (24, 0, 0),
                   'upper_arm.R': (-10, 0, 42), 'forearm.R': (24, 0, 0), 'hand.R': (10, 0, 0),
                   'upper_arm.L': (38, 0, 6), 'forearm.L': (30, 0, 0)},
    # shot 12: staggered stance, both hoofs stacked on the pole (pole at POLE_XY in rig space)
    'flag_plant': {'hips': {'loc': (0, -0.06, 0.02), 'rot': (10, 8, 0)}, 'spine': (10, 6, 0), 'chest': (6, 8, 0),
                   'neck': (6, 0, 0), 'head': (8, 10, 0),
                   'foot_ctrl.L': {'loc': (-0.01, 0.16, 0.0)}, 'foot_ctrl.R': {'loc': (0.0, -0.14, 0.0)},
                   'toe_pivot.R': (16, 0, 0),
                   '_ik': {'L': {'pos': (0.26, -0.82, 2.95), 'pole': (1.3, 0.4, 2.4), 'lock': True},
                           'R': {'pos': (0.20, -0.80, 2.45), 'pole': (-1.2, 0.2, 2.1), 'lock': True}},
                   'pad_out.L': (55, 0, 0), 'pad_in.L': (55, 0, 0), 'pad_out_tip.L': (45, 0, 0),
                   'pad_in_tip.L': (45, 0, 0), 'pad_out.R': (55, 0, 0), 'pad_in.R': (55, 0, 0),
                   'pad_out_tip.R': (45, 0, 0), 'pad_in_tip.R': (45, 0, 0)},
    # shot 13: chin up, head back ~25 deg, elbows out, hoofs on the hips
    'bleat': {'hips': {'loc': (0, 0.0, -0.01)}, 'spine': (-5, 0, 0), 'chest': (-8, 0, 0), 'neck': (-10, 0, 0),
              'head': (-16, 0, 0),
              '_ik': {'L': {'pos': (0.56, -0.12, 2.02), 'pole': (1.8, 0.6, 2.5)},
                      'R': {'pos': (-0.56, -0.12, 2.02), 'pole': (-1.8, 0.6, 2.5)}},
              'pad_out.L': (30, 0, 0), 'pad_in.L': (30, 0, 0), 'pad_out.R': (30, 0, 0), 'pad_in.R': (30, 0, 0)},
}

EXPRESSIONS = {
    'neutral': {},
    'focused': {'brow_in.L': {'loc': (0.0012, 0, -0.0035)}, 'brow_out.L': {'loc': (0, 0, -0.0008)},
                'lid_up.L': (-4, 0, 0), 'lid_lo.L': (3, 0, 0), '_props': {'frown': 0.15}},
    'alarmed': {'brow_in.L': {'loc': (0, 0, 0.008)}, 'brow_out.L': {'loc': (0, 0, 0.007)}, 'lid_up.L': (12, 0, 0),
                'lid_lo.L': (-6, 0, 0), 'jaw': (9, 0, 0), 'ear.L': (0, 0, -14), '_props': {'gasp': 1.0}},
    'relieved': {'lid_up.L': (-66, 0, 0), 'lid_lo.L': (30, 0, 0), 'brow_in.L': {'loc': (0, 0, 0.004)},
                 '_props': {'smile': 0.9, 'cheek_puff': 0.15}},
    'triumphant': {'brow_in.L': {'loc': (0, 0, 0.004)}, 'brow_out.L': {'loc': (0, 0, 0.003)}, 'jaw': (6, 0, 0),
                   'lid_lo.L': (6, 0, 0), '_props': {'grin': 1.0}},
    'smile': {'lid_lo.L': (6, 0, 0), '_props': {'smile': 1.0}},
    'bleat': {'jaw': (40, 0, 0), 'brow_in.L': {'loc': (0, 0, 0.006)}, 'brow_out.L': {'loc': (0, 0, 0.004)},
              'lid_up.L': (-14, 0, 0), 'lid_lo.L': (10, 0, 0), '_props': {'bleat': 1.0}},
    'one_brow_up': {'brow_in.L': {'loc': (0, 0, 0.010)}, 'brow_out.L': {'loc': (0, 0, 0.012)},
                    'brow_in.R': {'loc': (0, 0, -0.003)}, 'brow_out.R': {'loc': (0, 0, -0.001)},
                    'lid_up.R': (-6, 0, 0), '_props': {'sneer': 0.4, 'smile_R': 0.25}, '_nosym': True},
    'sigh': {'lid_up.L': (-24, 0, 0), 'brow_in.L': {'loc': (0, 0, 0.004)}, '_props': {'cheek_puff': 0.6,
                                                                                         'frown': 0.3}},
    'blink': {'lid_up.L': (-62, 0, 0), 'lid_lo.L': (34, 0, 0)},
}
FACE_BONES = ['jaw', 'brow_in.L', 'brow_out.L', 'brow_in.R', 'brow_out.R', 'lid_up.L', 'lid_lo.L', 'lid_up.R',
              'lid_lo.R', 'ear.L', 'ear.R']


# ---------------------------------------------------------------- applying

def _set_bone(pb, val, w=1.0):
    if isinstance(val, dict):
        if 'rot' in val:
            _lerp_rot(pb, val['rot'], w)
        if 'loc' in val:
            pb.location = pb.location.lerp(Vector(val['loc']), w)
    else:
        _lerp_rot(pb, val, w)


def _lerp_rot(pb, rot, w):
    pb.rotation_mode = 'XYZ'
    tgt = Vector([math.radians(a) for a in rot])
    cur = Vector(pb.rotation_euler)
    pb.rotation_euler = cur.lerp(tgt, w)


def reset(rig, face=True):
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
    for k in SWITCH_PROPS:
        rig[k] = 0.0
    if face:
        for k in FACE_PROPS:
            rig[k] = 0.0


def pose(rig, name, weight=1.0, reset_body=True):
    """Apply a named body pose (blended by weight toward it). Face bones are left alone."""
    spec = POSES[name] if isinstance(name, str) else name
    if reset_body and weight >= 1.0:
        for pb in rig.pose.bones:
            if pb.name in FACE_BONES or pb.name.startswith('eye'):
                continue
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
        for k in SWITCH_PROPS:
            rig[k] = 0.0
    for bn, val in spec.items():
        if bn.startswith('_'):
            continue
        if bn in rig.pose.bones:
            _set_bone(rig.pose.bones[bn], val, weight)
    bpy.context.view_layer.update()
    for side, t in spec.get('_ik', {}).items():
        solve_arm(rig, side, t['pos'], t.get('pole'), lock=t.get('lock', False), weight=weight)
    Mp = None
    if '_phone' in spec:
        ph = spec['_phone']
        Mp = phone_to(rig, ph['center'], ph.get('face'), tilt=ph.get('tilt', 0.0))
        # eyes on the upper third of the screen (head stays up so the face reads; a small down-gaze keeps the
        # whole iris visible instead of a sleepy look)
        look_at(rig, rig.matrix_world @ (Mp @ Vector((0.0, 0.045, 0.0))))
    if '_tap' in spec:
        tp = spec['_tap']
        if 'on_phone' in tp and Mp is not None:
            pt = Mp @ Vector((tp['on_phone'][0], tp['on_phone'][1], 0.004))
            tap_to(rig, pt / U, tp.get('from', (-0.35, -0.25, -1.0)))
        else:
            tap_to(rig, tp['point'], tp.get('from', (-0.35, -0.25, -1.0)))
    bpy.context.view_layer.update()


def expression(rig, name, weight=1.0):
    spec = EXPRESSIONS[name]
    if weight >= 1.0:
        for bn in FACE_BONES:
            if bn in rig.pose.bones:
                pb = rig.pose.bones[bn]
                pb.location = (0, 0, 0)
                pb.rotation_euler = (0, 0, 0)
        for k in FACE_PROPS:
            rig[k] = 0.0
    vals = dict(spec) if spec.get('_nosym') else sym(spec)
    for bn, val in vals.items():
        if bn.startswith('_'):
            continue
        if bn in rig.pose.bones:
            _set_bone(rig.pose.bones[bn], val, weight)
    for k, v in spec.get('_props', {}).items():
        rig[k] = float(rig.get(k, 0.0)) * (1 - weight) + v * weight
    rig.update_tag()
    bpy.context.view_layer.update()


def jaw(rig, degrees):
    rig.pose.bones['jaw'].rotation_euler = (math.radians(degrees), 0, 0)


def look_at(rig, point_world):
    """Aim both eyes at a world point (moves the eye_target bone)."""
    pb = rig.pose.bones['eye_target']
    p = rig_space(rig, point_world)
    m = pb.matrix.copy()
    m.translation = p
    pb.matrix = m
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- IK helpers

def solve_arm(rig, side, pos_U, pole_U=None, lock=False, weight=1.0):
    """Put the hand (wrist) at pos_U (rig space, in U units) with the elbow toward pole_U.
    lock=False bakes the IK result into FK (hand follows the body); lock=True keeps the IK on
    (hand stays fixed in rig space while the body moves - use for the flag pole)."""
    L = '.' + side
    ik = rig.pose.bones['hand_ik' + L]
    tgt = Vector(pos_U) * U
    m = ik.bone.matrix_local.copy()
    m.translation = tgt
    ik.matrix = m
    if pole_U is not None:
        pole = rig.pose.bones['elbow_pole' + L]
        pm = pole.matrix.copy()
        pm.translation = Vector(pole_U) * U
        pole.matrix = pm
    rig['ik_arm' + L] = 1.0
    bpy.context.view_layer.update()
    if lock:
        rig['ik_arm' + L] = weight
        return
    chain = ['upper_arm' + L, 'forearm' + L, 'hand' + L]
    mats = {b: rig.pose.bones[b].matrix.copy() for b in chain}
    rig['ik_arm' + L] = 0.0
    bpy.context.view_layer.update()
    for b in chain:
        rig.pose.bones[b].matrix = mats[b]
        bpy.context.view_layer.update()


def hand_target(rig, side, world_point, world_rot=None):
    """Live IK: pin the wrist to a world point (e.g. on a flag pole); keyable via key()."""
    L = '.' + side
    ik = rig.pose.bones['hand_ik' + L]
    m = ik.bone.matrix_local.copy() if world_rot is None else (rig.matrix_world.inverted().to_3x3() @
                                                               world_rot.to_3x3()).to_4x4()
    m.translation = rig_space(rig, world_point)
    ik.matrix = m
    rig['ik_arm' + L] = 1.0
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- feet / ground

def foot_to_surface(rig, side, surface, xy_world=None, heading=None, lift=0.0, align=True):
    """Drop the foot control onto `surface` by ray cast (world). Keeps the current xy if xy_world is None."""
    L = '.' + side
    pb = rig.pose.bones['foot_ctrl' + L]
    cur = rig.matrix_world @ pb.matrix.to_translation()
    x, y = (xy_world if xy_world is not None else (cur.x, cur.y))
    inv = surface.matrix_world.inverted()
    o = inv @ Vector((x, y, cur.z + 2.0))
    d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
    hit, loc, nrm, _ = surface.ray_cast(o, d)
    if not hit:
        return False
    wl = surface.matrix_world @ loc
    wn = (surface.matrix_world.to_3x3().inverted().transposed() @ nrm).normalized()
    hd = heading if heading is not None else math.degrees(rig.matrix_world.to_euler().z)
    fwd = Vector((math.sin(math.radians(hd)), -math.cos(math.radians(hd)), 0))
    if not align:
        wn = Vector((0, 0, 1))
    fwd = (fwd - wn * fwd.dot(wn)).normalized()
    xax = fwd.cross(wn)          # bone x = y cross z (y = forward, z = up)
    mw = Matrix((xax, fwd, wn)).transposed().to_4x4()
    mw.translation = wl + wn * lift
    pb.matrix = rig.matrix_world.inverted() @ mw
    bpy.context.view_layer.update()
    return True


def plant_feet(rig, surface, lift=0.0):
    ok = [foot_to_surface(rig, s, surface, lift=lift) for s in ('L', 'R')]
    return all(ok)


# ---------------------------------------------------------------- keys / animation

KEY_BONE_PATHS = ('location', 'rotation_euler')


def key(rig, frame, bones=None, interp='BEZIER'):
    """Key every pose bone (or the listed ones) + face/IK custom properties at `frame`."""
    for pb in rig.pose.bones:
        if bones and pb.name not in bones:
            continue
        for path in KEY_BONE_PATHS:
            pb.keyframe_insert(path, frame=frame)
    for k in FACE_PROPS + SWITCH_PROPS:
        if k in rig.keys():
            rig.keyframe_insert(f'["{k}"]', frame=frame)
    ad = rig.animation_data
    if ad and ad.action:
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                if kp.co.x == frame:
                    kp.interpolation = interp
                    kp.easing = 'AUTO'
    return frame


def _fcurves(action):
    try:
        return list(action.fcurves)
    except AttributeError:      # Blender 5 layered actions
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out


def blink(rig, frame, close=3, hold=1, opening=4):
    """Key a blink centred on `frame` (lids return to whatever they were before)."""
    sides = ('.L', '.R')
    saved = {s: (Vector(rig.pose.bones['lid_up' + s].rotation_euler),
                 Vector(rig.pose.bones['lid_lo' + s].rotation_euler)) for s in sides}
    for s in sides:
        for b in ('lid_up', 'lid_lo'):
            rig.pose.bones[b + s].keyframe_insert('rotation_euler', frame=frame - close)
    for s in sides:
        rig.pose.bones['lid_up' + s].rotation_euler = (math.radians(-62), 0, 0)
        rig.pose.bones['lid_lo' + s].rotation_euler = (math.radians(34), 0, 0)
        for b in ('lid_up', 'lid_lo'):
            rig.pose.bones[b + s].keyframe_insert('rotation_euler', frame=frame)
            rig.pose.bones[b + s].keyframe_insert('rotation_euler', frame=frame + hold)
    for s in sides:
        rig.pose.bones['lid_up' + s].rotation_euler = saved[s][0]
        rig.pose.bones['lid_lo' + s].rotation_euler = saved[s][1]
        for b in ('lid_up', 'lid_lo'):
            rig.pose.bones[b + s].keyframe_insert('rotation_euler', frame=frame + hold + opening)


def step_cycle(rig, start, path_world, step_frames=12, stride=0.30, surface=None, arm_swing=18, bob=0.012,
               heading_from_path=True):
    """Simple walk: alternate foot plants along a polyline (world xy), hips follow with a bob, arms
    counter-swing. Keys every half step. Returns the last frame. Good for wides (shot 10, 14)."""
    import numpy as np
    pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else 0.0)) for p in path_world]
    seg = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    total = sum(seg)
    n_steps = max(2, int(total / stride))

    def at(s):
        s = max(0.0, min(total, s))
        for i, L in enumerate(seg):
            if s <= L or i == len(seg) - 1:
                t = s / L if L else 0.0
                p = pts[i].lerp(pts[i + 1], t)
                d = (pts[i + 1] - pts[i]).normalized()
                return p, d
            s -= L
    f = start
    for k in range(n_steps + 1):
        s = k * stride
        p, d = at(s)
        hd = math.degrees(math.atan2(d.x, -d.y))
        place(rig, (p.x, p.y, p.z), hd if heading_from_path else math.degrees(rig.rotation_euler.z))
        rig.keyframe_insert('location', frame=f)
        rig.keyframe_insert('rotation_euler', frame=f)
        lead = 'L' if k % 2 == 0 else 'R'
        trail = 'R' if lead == 'L' else 'L'
        pose(rig, 'stand')
        rig.pose.bones['foot_ctrl.' + lead].location = (0, stride * 0.5, 0)
        rig.pose.bones['foot_ctrl.' + trail].location = (0, -stride * 0.5, 0)
        rig.pose.bones['toe_pivot.' + trail].rotation_euler = (math.radians(12), 0, 0)
        rig.pose.bones['hips'].location = (0, -bob, 0)
        sw = arm_swing if lead == 'L' else -arm_swing
        rig.pose.bones['upper_arm.L'].rotation_euler.x = math.radians(-sw)
        rig.pose.bones['upper_arm.R'].rotation_euler.x = math.radians(sw)
        key(rig, f)
        # passing position half a step later: trailing foot lifted and passing
        pose(rig, 'stand')
        rig.pose.bones['foot_ctrl.' + trail].location = (0, 0.0, 0.035)
        rig.pose.bones['hips'].location = (0, bob * 0.6, 0)
        key(rig, f + step_frames // 2)
        f += step_frames
    return f


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def walk(rig, start_frame, end_frame, start_xy, heading, stride=0.17, step_frames=12, ground_z=0.0, surface=None,
         lift=0.040, bob=0.008, sway=0.008, arm_swing=22, twist=5, duty=0.62, key_every=1, expr=None, crouch=0.022):
    """Walk in a straight line from start_xy along heading (deg, 0 = -Y). Feet stay planted in world space
    during stance, swing with lift + heel-toe roll; hips bob/sway/twist; arms counter-swing.
    Keys every `key_every` frames on the rig object (location) and the pose bones. Optional `surface`: feet
    and body follow its height (ray cast). Returns the end world position (x, y, z).
    Rust's legs are short (hip-ankle 0.214 m): keep stride <= ~0.18 m (with crouch ~0.02 m) or the IK foot
    cannot reach the ground."""
    h = math.radians(heading)
    fwd = Vector((math.sin(h), -math.cos(h), 0.0))
    lat = Vector((math.cos(h), math.sin(h), 0.0))      # character's left (+X at heading 0)
    T = 2 * step_frames
    v = stride / step_frames
    st = Vector((start_xy[0], start_xy[1], ground_z))
    hx = abs(rig.data.bones['foot_ctrl.L'].head_local.x)

    def ground(p):
        if surface is None:
            return ground_z
        inv = surface.matrix_world.inverted()
        ok, loc, n, _ = surface.ray_cast(inv @ Vector((p.x, p.y, p.z + 3.0)), (inv.to_3x3() @ Vector((0, 0, -1))))
        return (surface.matrix_world @ loc).z if ok else ground_z

    def body(t):
        return st + fwd * (v * t)

    def foot_world(t, phase, side):
        # landing times: phase + k*T ; foot lands at body(t_land) + fwd*stride/2
        tt = t - phase
        k = math.floor(tt / T)
        u_ = (tt - k * T) / T                       # 0..1 within the cycle, 0 = landing
        land_t = phase + k * T
        p0 = body(land_t) + fwd * (stride * 0.5) + lat * (side * hx)
        roll_toe = roll_heel = 0.0
        if u_ < duty:                               # stance
            p = p0
            if u_ > duty - 0.28:
                roll_toe = 24.0 * _ease((u_ - (duty - 0.28)) / 0.28)
        else:                                       # swing to the next landing
            s_ = (u_ - duty) / (1 - duty)
            p1 = p0 + fwd * (2 * stride)
            p = p0.lerp(p1, _ease(s_))
            p = p + Vector((0, 0, lift * math.sin(math.pi * s_) ** 1.2))
            roll_toe = 24.0 * (1 - _ease(s_ / 0.35)) if s_ < 0.35 else 0.0
            roll_heel = 12.0 * _ease((s_ - 0.6) / 0.4) if s_ > 0.6 else 0.0
        p.z += ground(p)
        return p, roll_toe, roll_heel

    pose(rig, 'stand')
    if expr:
        expression(rig, expr)
    f = start_frame
    while f <= end_frame:
        t = f - start_frame
        bp = body(t)
        bp.z = ground(bp)
        place(rig, bp, heading)
        rig.keyframe_insert('location', frame=f)
        rig.keyframe_insert('rotation_euler', frame=f)
        # rig matrix computed here: rig.matrix_world would still hold the keyed value of the current scene frame
        Mr = Matrix.Translation(bp) @ Matrix.Rotation(h, 4, 'Z')
        Mri = Mr.inverted()
        th = 2 * math.pi * t / T                    # left foot lands at t = 0
        for side, L, ph in ((1, 'L', 0.0), (-1, 'R', T / 2)):
            p, rt, rh = foot_world(t, ph, side)
            pb = rig.pose.bones['foot_ctrl.' + L]
            mw = Matrix.Translation(p) @ Mr.to_3x3().to_4x4() @ pb.bone.matrix_local.to_3x3().to_4x4()
            pb.matrix = Mri @ mw
            rig.pose.bones['toe_pivot.' + L].rotation_euler = (math.radians(rt), 0, 0)
            rig.pose.bones['heel_pivot.' + L].rotation_euler = (math.radians(rh), 0, 0)
        hp = rig.pose.bones['hips']
        hp.location = (sway * math.sin(th), -bob * math.cos(2 * th) - crouch, 0.0)
        hp.rotation_euler = (math.radians(3), math.radians(twist * math.sin(th)), 0)
        rig.pose.bones['chest'].rotation_euler = (math.radians(2), math.radians(-twist * 1.2 * math.sin(th)), 0)
        rig.pose.bones['neck'].rotation_euler = (math.radians(2 + 1.5 * math.cos(2 * th)),
                                                 math.radians(twist * 0.3 * math.sin(th)), 0)
        a = math.radians(arm_swing) * math.cos(th)
        rig.pose.bones['upper_arm.L'].rotation_euler = (-a + math.radians(4), 0, math.radians(-6))
        rig.pose.bones['upper_arm.R'].rotation_euler = (a + math.radians(4), 0, math.radians(6))
        rig.pose.bones['forearm.L'].rotation_euler = (math.radians(16 + 10 * max(0, -math.cos(th))), 0, 0)
        rig.pose.bones['forearm.R'].rotation_euler = (math.radians(16 + 10 * max(0, math.cos(th))), 0, 0)
        key(rig, f)
        f += key_every
    end = body(end_frame - start_frame)
    return (end.x, end.y, ground(end))


# ---------------------------------------------------------------- fur level

def set_fur(rig, mode='preview'):
    """mode: 'none' (fur off: fastest blocking), 'preview' (~1/3 children), 'final' (full counts)."""
    colls = rig.users_collection
    obs = set()
    for c in colls:
        obs.update(c.all_objects)
    for ob in obs:
        for m in ob.modifiers:
            if m.type != 'PARTICLE_SYSTEM':
                continue
            on = mode != 'none'
            m.show_viewport = on
            m.show_render = on
            st = m.particle_system.settings
            full = int(st.get('rust_children', st.rendered_child_count))
            st['rust_children'] = full
            st.rendered_child_count = full if mode == 'final' else max(2, full // 3)
            st.child_percent = max(1, (full if mode == 'final' else full // 3) // 4)


# ---------------------------------------------------------------- props

def attach(obj, rig, bone, local=Matrix.Identity(4)):
    """Parent obj to a bone with a local offset (relative to the bone's head frame)."""
    pb = rig.pose.bones[bone]
    obj.parent = rig
    obj.parent_type = 'BONE'
    obj.parent_bone = bone
    obj.matrix_parent_inverse = Matrix.Translation((0, -pb.bone.length, 0))
    obj.matrix_basis = local


def append_phone(path=PHONE, collection="Phone", scene=None):
    scene = scene or bpy.context.scene
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == collection]
    coll = dst.collections[0]
    scene.collection.children.link(coll)
    root = bpy.data.objects.get("Phone_Root") or next(o for o in coll.objects if o.parent is None)
    return root


# Phone_Root (display centre, +Y up the screen, +Z out of the screen) in the phone_socket frame (palm surface of
# the left hoof; socket Y = toward the pad tips, Z = out of the palm). The hoof cradles the phone's lower-left
# edge: the display centre sits 26 mm to the right and 45 mm up from the palm, screen facing away from the hoof.
PHONE_IN_SOCKET = Matrix.Translation((0.026, 0.045, 0.012))


def hold_phone(rig, phone_root, local=None):
    """Phone in the left hoof (Phone_Root: origin on the glass, +Y up the screen, +Z out of the screen)."""
    attach(phone_root, rig, 'phone_socket', local or PHONE_IN_SOCKET)
    return phone_root


def _frame(z_dir, up):
    z = Vector(z_dir).normalized()
    y = Vector(up) - z * Vector(up).dot(z)
    y.normalize()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed().to_4x4()


def phone_to(rig, center_U, face_U=None, up=(0.0, 0.25, 1.0), tilt=0.0, bake=True, local=None):
    """Solve the LEFT arm so the held phone's display centre sits at center_U (rig space, U units) with the
    screen facing face_U (default: between the eyes). Works with or without the phone attached."""
    bpy.context.view_layer.update()
    c = Vector(center_U) * U
    if face_U is None:
        eL, eR = rig.pose.bones['eye.L'].head, rig.pose.bones['eye.R'].head
        f = (eL + eR) * 0.5
    else:
        f = Vector(face_U) * U
    Mp = _frame(f - c, up)
    if tilt:
        Mp = Mp @ Matrix.Rotation(math.radians(tilt), 4, 'X')
    Mp.translation = c
    loc = local or PHONE_IN_SOCKET
    hand = rig.pose.bones['hand.L']
    sock = rig.pose.bones['phone_socket']
    # attach(): phone = socket.matrix (head frame) @ local
    Ms = Mp @ loc.inverted()
    rel = hand.bone.matrix_local.inverted() @ sock.bone.matrix_local
    Mh = Ms @ rel.inverted()
    ik = rig.pose.bones['hand_ik.L']
    ik.matrix = Mh
    pole = rig.pose.bones['elbow_pole.L']
    pm = pole.matrix.copy()
    pm.translation = Vector((0.9, 0.5, 2.2)) * U
    pole.matrix = pm
    rig['ik_arm.L'] = 1.0
    bpy.context.view_layer.update()
    if bake:
        chain = ['upper_arm.L', 'forearm.L', 'hand.L']
        mats = {b: rig.pose.bones[b].matrix.copy() for b in chain}
        rig['ik_arm.L'] = 0.0
        bpy.context.view_layer.update()
        for b in chain:
            rig.pose.bones[b].matrix = mats[b]
            bpy.context.view_layer.update()
    return Mp


def tap_to(rig, point_U, from_dir=(-0.35, -0.25, -1.0), bake=True):
    """Solve the RIGHT arm so the outer pad tip reaches point_U (rig space, U), approaching from from_dir."""
    bpy.context.view_layer.update()
    p = Vector(point_U) * U
    hand = rig.pose.bones['hand.R']
    tipb = rig.pose.bones['pad_out_tip.R'].bone
    reach = (tipb.tail_local - hand.bone.head_local).length
    d = (-Vector(from_dir)).normalized()          # hand axis points from the wrist toward the screen
    wrist = p - d * reach
    rest = hand.bone.matrix_local
    yv = d
    zv = rest.col[2].xyz - yv * rest.col[2].xyz.dot(yv)
    zv.normalize()
    xv = yv.cross(zv)
    Mh = Matrix((xv, yv, zv)).transposed().to_4x4()
    Mh.translation = wrist
    ik = rig.pose.bones['hand_ik.R']
    ik.matrix = Mh
    pole = rig.pose.bones['elbow_pole.R']
    pm = pole.matrix.copy()
    pm.translation = Vector((-1.0, 0.6, 2.2)) * U
    pole.matrix = pm
    rig['ik_arm.R'] = 1.0
    bpy.context.view_layer.update()
    if bake:
        chain = ['upper_arm.R', 'forearm.R', 'hand.R']
        mats = {b: rig.pose.bones[b].matrix.copy() for b in chain}
        rig['ik_arm.R'] = 0.0
        bpy.context.view_layer.update()
        for b in chain:
            rig.pose.bones[b].matrix = mats[b]
            bpy.context.view_layer.update()


def face_phone_to(rig, phone_root, world_point):
    """Turn the hand so the phone screen faces a world point (e.g. the eyes) - small FK correction."""
    bpy.context.view_layer.update()
    pm = phone_root.matrix_world
    n = (pm.to_3x3() @ Vector((0, 0, 1))).normalized()
    want = (Vector(world_point) - pm.translation).normalized()
    q = n.rotation_difference(want)
    hb = rig.pose.bones['hand.L']
    hw = rig.matrix_world @ hb.matrix
    r = (q.to_matrix().to_4x4() @ Matrix.Translation(-hw.translation))
    new = Matrix.Translation(hw.translation) @ r @ hw
    hb.matrix = rig.matrix_world.inverted() @ new
    bpy.context.view_layer.update()


def eyes_world(rig):
    bpy.context.view_layer.update()
    a = rig.matrix_world @ rig.pose.bones['eye.L'].head
    b = rig.matrix_world @ rig.pose.bones['eye.R'].head
    return (a + b) * 0.5

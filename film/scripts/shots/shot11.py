"""Shot 11 - The step that holds (72 frames, 3.0 s, 24 fps). layout-crest lane.

Storyboard v5: 28 mm rear three-quarter. Start on the crampon, carry the rightward bend into the ridge and rise
with him. Rust transfers his weight through a firm step and reaches the crest just above dense clouds (higher
lead knee, deeper forward lean, free arm out for balance). One solid crunch when the crampon plants.

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot11.py -- --blocking
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot11.py -- --stills 1,15,30,50,72
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot11.py -- --package

Action (frames): the left crampon is already swinging up when the shot opens and PLANTS ON FRAME 15 (the
crunch, 0.62 s), the body drops into it (16-18) and rises over it (18-30), the right foot peels and steps
through (plant 39, softer), the left steps onto the summit pad edge (plant 59), he straightens and looks out
over the clouds (60-72). Feet are placed in world space on the crest surface (no sliding); the pelvis is
solved so both legs stay within reach.
"""
import bpy, os, sys, math, time
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crest_common as K  # noqa: E402

C, W, RP = K.C, K.W, K.RP
SHOT = "11"
N = K.FRAMES[SHOT]
PLANT = 15                 # the crunch (0.62 s): the RIGHT crampon, nearest the behind-right camera
PLANT2, PLANT3 = 37, 57

# foot plants: (s_back = horizontal metres below the summit along the crest line, lateral d (+ = right))
# Rust's legs reach 0.25 m (hip joint -> ankle), so steps are 0.20 m on the ~23 deg crest.
L0 = (1.12, -0.085)        # left boot planted when the shot opens
R1 = (0.92, 0.085)         # the step that holds (frame 15)
L1 = (0.72, -0.085)
R2 = (0.52, 0.080)
L2 = (0.505, -0.085)       # closing step: he stands on the crest with his feet together
TOE_OUT = 7.0


def path_heading(s_back):
    return K.spine_at(-s_back)[1]


def foot_xy(s_back, d):
    p = K.path_point(s_back, d)
    return (p.x, p.y)


# ---------------------------------------------------------------- foot timelines
# (frame, s_back, d, lift, pitch (+ toe up), heel (toe_pivot X deg, + = heel up), sink)
R_KEYS = [
    (1, 1.10, 0.088, 0.105, -4.0, 0.0, 0.0),         # mid-swing past the planted left boot, high knee
    (6, 1.02, 0.088, 0.100, 6.0, 0.0, 0.0),
    (10, 0.965, 0.087, 0.055, 12.0, 0.0, 0.0),       # reaching up the slope, toe up
    (13, 0.935, 0.086, 0.018, 6.0, 0.0, 0.0),
    (14, 0.925, 0.085, 0.006, 2.0, 0.0, 0.0),        # (linear into the contact: a firm plant)
    (PLANT, R1[0], R1[1], 0.0, 0.0, 0.0, 0.014),
    (40, R1[0], R1[1], 0.0, 0.0, 0.0, 0.014),
    (42, R1[0], R1[1], 0.0, 0.0, 16.0, 0.014),
    (44, R1[0], R1[1], 0.0, 0.0, 38.0, 0.014),
    (46, 0.89, 0.087, 0.050, -22.0, 0.0, 0.0),
    (49, 0.78, 0.088, 0.105, -6.0, 0.0, 0.0),        # passing the left boot
    (53, 0.62, 0.086, 0.070, 10.0, 0.0, 0.0),
    (56, 0.535, 0.081, 0.012, 4.0, 0.0, 0.0),
    (PLANT3, R2[0], R2[1], 0.0, 0.0, 0.0, 0.010),
    (N, R2[0], R2[1], 0.0, 0.0, 0.0, 0.010),
]
L_KEYS = [
    (1, L0[0], L0[1], 0.0, 0.0, 0.0, 0.012),
    (16, L0[0], L0[1], 0.0, 0.0, 0.0, 0.012),
    (19, L0[0], L0[1], 0.0, 0.0, 14.0, 0.012),
    (21, L0[0], L0[1], 0.0, 0.0, 38.0, 0.012),
    (23, 1.09, -0.087, 0.050, -24.0, 0.0, 0.0),      # lifts off
    (27, 0.98, -0.088, 0.105, -6.0, 0.0, 0.0),
    (31, 0.86, -0.087, 0.090, 8.0, 0.0, 0.0),
    (34, 0.755, -0.086, 0.035, 10.0, 0.0, 0.0),
    (36, 0.727, -0.085, 0.010, 3.0, 0.0, 0.0),
    (PLANT2, L1[0], L1[1], 0.0, 0.0, 0.0, 0.012),
    (58, L1[0], L1[1], 0.0, 0.0, 0.0, 0.012),
    (60, L1[0], L1[1], 0.0, 0.0, 20.0, 0.012),       # closing step up to the right boot
    (61, 0.70, -0.087, 0.035, -12.0, 0.0, 0.0),
    (63, 0.62, -0.088, 0.070, 0.0, 0.0, 0.0),
    (65, 0.535, -0.086, 0.025, 6.0, 0.0, 0.0),
    (66, 0.515, -0.085, 0.006, 2.0, 0.0, 0.0),
    (67, L2[0], L2[1], 0.0, 0.0, 0.0, 0.008),
    (N, L2[0], L2[1], 0.0, 0.0, 0.0, 0.008),
]
# pelvis: (frame, s_back, d, stretch (leg extension limit: lower = more bent knees), lean, roll (+ drops the
# left hip, i.e. weight on the right foot), twist (+ = right hip forward)). Height = as high as both legs allow
# (capped at HIP_CAP above the crest line).
HIP_KEYS = [
    (1, 1.08, -0.030, 0.93, 14.0, -3.0, 2.0),
    (6, 1.05, -0.020, 0.93, 14.0, -2.0, 3.0),
    (10, 1.02, -0.005, 0.94, 15.0, 0.0, 3.0),
    (PLANT, 1.00, 0.010, 0.95, 16.0, 1.0, 3.0),
    (17, 0.985, 0.020, 0.87, 18.0, 2.5, 2.0),        # the weight lands: knees give
    (20, 0.965, 0.025, 0.90, 17.0, 3.0, 1.0),
    (24, 0.935, 0.025, 0.95, 15.0, 3.0, -1.0),       # rises over the planted crampon
    (28, 0.905, 0.020, 0.96, 13.0, 2.5, -2.0),
    (32, 0.875, 0.010, 0.95, 13.0, 1.0, -3.0),
    (PLANT2, 0.82, -0.010, 0.95, 14.0, -1.0, -3.0),
    (39, 0.805, -0.020, 0.89, 15.0, -2.5, -2.0),     # softer dip
    (43, 0.775, -0.025, 0.93, 13.0, -3.0, -1.0),
    (47, 0.735, -0.025, 0.955, 11.0, -3.0, 1.0),
    (51, 0.690, -0.015, 0.95, 10.0, -2.0, 2.0),
    (PLANT3, 0.625, 0.010, 0.95, 9.0, 0.0, 3.0),
    (59, 0.610, 0.025, 0.90, 8.0, 2.0, 2.0),
    (62, 0.585, 0.030, 0.94, 6.0, 3.0, 1.0),         # on the right boot while the left closes up
    (67, 0.545, 0.0, 0.95, 4.0, 0.0, 0.0),
    (69, 0.535, 0.0, 0.93, 3.0, 0.0, 0.0),
    (N, 0.525, 0.0, 0.975, 2.0, 0.0, 0.0),           # stands tall on the crest
]
HIP_CAP = 0.36
TURN_F0, TURN_END = 58, 18.0     # on the crest he turns his body right toward the light (deg, from frame 58)

# upper body poses (rust_pose local rotations; right arm raises sideways with -Z, left with +Z; +X = flex;
# +Y on spine/neck/head turns toward his left). The right arm is the free balance arm, out on the plant.
UP_SWING_R = {'spine': (11, -2, 0), 'chest': (6, -3, 0), 'neck': (-7, 0, 0), 'head': (-9, 2, 0),
              'upper_arm.L': (30, 0, 12), 'forearm.L': (28, 0, 0), 'hand.L': (8, 0, 0),
              'upper_arm.R': (-12, 0, -34), 'forearm.R': (24, 0, 0), 'hand.R': (8, 0, 0)}
UP_PLANT = {'spine': (14, 0, 0), 'chest': (9, 0, 0), 'neck': (-10, 0, 0), 'head': (-11, 0, 0),
            'upper_arm.R': (14, 0, -55), 'forearm.R': (20, 0, 0), 'hand.R': (14, 0, 0),
            'upper_arm.L': (18, 0, 14), 'forearm.L': (32, 0, 0), 'hand.L': (8, 0, 0)}
UP_RISE = {'spine': (12, 1, 0), 'chest': (7, 2, 0), 'neck': (-9, 0, 0), 'head': (-10, -2, 0),
           'upper_arm.R': (8, 0, -44), 'forearm.R': (24, 0, 0), 'hand.R': (10, 0, 0),
           'upper_arm.L': (4, 0, 12), 'forearm.L': (26, 0, 0), 'hand.L': (6, 0, 0)}
UP_SWING_L = {'spine': (11, 2, 0), 'chest': (6, 3, 0), 'neck': (-7, 0, 0), 'head': (-9, -2, 0),
              'upper_arm.L': (-16, 0, 10), 'forearm.L': (22, 0, 0), 'hand.L': (6, 0, 0),
              'upper_arm.R': (30, 0, -38), 'forearm.R': (28, 0, 0), 'hand.R': (8, 0, 0)}
UP_ARRIVE = {'spine': (6, 0, 0), 'chest': (3, -2, 0), 'neck': (-6, -6, 0), 'head': (-10, -8, -2),
             'upper_arm.R': (8, 0, -16), 'forearm.R': (18, 0, 0), 'hand.R': (6, 0, 0),
             'upper_arm.L': (6, 0, 8), 'forearm.L': (16, 0, 0), 'hand.L': (6, 0, 0)}
UP_SETTLE = {'spine': (3, 0, 0), 'chest': (0, -3, 0), 'neck': (-8, -10, 0), 'head': (-12, -12, -3),
             'upper_arm.R': (5, 0, 6), 'forearm.R': (14, 0, 0), 'hand.R': (6, 0, 0),
             'upper_arm.L': (5, 0, -6), 'forearm.L': (14, 0, 0), 'hand.L': (6, 0, 0)}
# (frame, [(pose, weight), ...]): weighted average of the poses (weights sum to 1, missing bones = rest)
UPPER_KEYS = [
    (1, [(UP_SWING_R, 1.0)]),
    (11, [(UP_SWING_R, 0.6), (UP_PLANT, 0.4)]),
    (PLANT, [(UP_PLANT, 1.0)]),
    (19, [(UP_PLANT, 0.65), (UP_RISE, 0.35)]),
    (25, [(UP_RISE, 1.0)]),
    (30, [(UP_SWING_L, 1.0)]),
    (PLANT2, [(UP_SWING_L, 0.5), (UP_PLANT, 0.5)]),
    (42, [(UP_RISE, 1.0)]),
    (51, [(UP_SWING_R, 0.7), (UP_RISE, 0.3)]),
    (PLANT3, [(UP_ARRIVE, 1.0)]),
    (64, [(UP_ARRIVE, 0.4), (UP_SETTLE, 0.6)]),
    (N, [(UP_SETTLE, 1.0)]),
]
# face: (frame, [(expression, weight)])
FACE_KEYS = [
    (1, [('focused', 0.8)]), (PLANT, [('focused', 1.0)]), (40, [('focused', 0.8)]), (58, [('focused', 0.5)]),
    (64, [('smile', 0.45)]), (N, [('smile', 0.6)]),
]


def blend_face(rig, items):
    RP.expression(rig, 'neutral')
    for name, w in items:
        RP.expression(rig, name, weight=w)


def animate_rust(rig, ground):
    """Key Rust on the union of all key frames: feet in world space, pelvis solved, upper body + face."""
    frames = sorted(set([k[0] for k in L_KEYS] + [k[0] for k in R_KEYS] + [k[0] for k in HIP_KEYS] +
                        [k[0] for k in UPPER_KEYS] + [k[0] for k in FACE_KEYS]))

    def foot_state(keys, f):
        # exact key if present, else linear interpolation of the table (only used on frames between keys)
        for k in keys:
            if k[0] == f:
                return k[1:]
        for a, b in zip(keys, keys[1:]):
            if a[0] < f < b[0]:
                t = (f - a[0]) / (b[0] - a[0])
                return tuple(x * (1 - t) + y * t for x, y in zip(a[1:], b[1:]))
        return keys[-1][1:]

    def upper_state(f):
        for a, b in zip(UPPER_KEYS, UPPER_KEYS[1:]):
            if a[0] <= f <= b[0]:
                t = (f - a[0]) / (b[0] - a[0])
                return [(p, w * (1 - t)) for p, w in a[1]] + [(p, w * t) for p, w in b[1]]
        return UPPER_KEYS[-1][1]

    def face_state(f):
        for a, b in zip(FACE_KEYS, FACE_KEYS[1:]):
            if a[0] <= f <= b[0]:
                t = (f - a[0]) / (b[0] - a[0])
                return [(n, w * (1 - t)) for n, w in a[1]] + [(n, w * t) for n, w in b[1]]
        return FACE_KEYS[-1][1]

    hip_log = []
    for f in frames:
        # upper body (also resets the body, so it goes first)
        RP.pose(rig, {}, reset_body=True)
        acc = {}
        for spec, w in upper_state(f):
            for bn, val in spec.items():
                v = val if not isinstance(val, dict) else val.get('rot', (0, 0, 0))
                a = acc.get(bn, (0.0, 0.0, 0.0))
                acc[bn] = tuple(a[i] + v[i] * w for i in range(3))
        RP.pose(rig, acc, weight=1.0, reset_body=False)
        # feet
        for side, keys in (('L', L_KEYS), ('R', R_KEYS)):
            s, d, lift, pitch, peel, sink = foot_state(keys, f)
            hd = path_heading(s) + (TOE_OUT if side == 'L' else -TOE_OUT)     # + turns toward his left
            if side == 'L' and f >= 63:
                hd -= TURN_END * 0.8                                            # closing step points right
            M = K.foot_matrix(ground, foot_xy(s, d), hd, lift=lift, pitch=pitch, align=0.75, sink=sink)
            K.set_bone_world(rig, 'foot_ctrl.' + side, M)
            tp = rig.pose.bones['toe_pivot.' + side]
            tp.rotation_euler = (math.radians(peel), 0, 0)
        bpy.context.view_layer.update()
        # pelvis
        hk = None
        for a, b in zip(HIP_KEYS, HIP_KEYS[1:]):
            if a[0] <= f <= b[0]:
                t = (f - a[0]) / (b[0] - a[0])
                hk = tuple(x * (1 - t) + y * t for x, y in zip(a[1:], b[1:]))
                break
        if hk is None:
            hk = HIP_KEYS[-1][1:]
        s, d, stretch, lean, roll, twist = hk
        base = K.path_point(s, d)
        P = Vector((base.x, base.y, K.spine_at(-s)[0].z + HIP_CAP))
        turn = TURN_END * K.ease_io((f - TURN_F0) / (N - TURN_F0)) if f > TURN_F0 else 0.0
        Pn = K.set_hips(rig, P, path_heading(s) - turn, lean=lean, roll=roll, twist=twist, stretch=stretch)
        hip_log.append((f, round(Pn.z - K.spine_at(-s)[0].z, 3)))
        blend_face(rig, face_state(f))
        RP.key(rig, f)
    K.log("pelvis height above the crest line:", hip_log)
    # firm plants: the foot arrives at speed (linear into the contact key), then holds
    act = rig.animation_data.action
    for fc in RP._fcurves(act):
        dp = fc.data_path
        for side, plant_f, pre_f in (('R', PLANT, 14), ('L', PLANT2, PLANT2 - 1), ('R', PLANT3, PLANT3 - 1),
                                     ('L', 67, 66)):
            if f'"foot_ctrl.{side}"' in dp:
                for kp in fc.keyframe_points:
                    if int(round(kp.co.x)) == pre_f:
                        kp.interpolation = 'LINEAR'
        fc.update()
    # ears: overlap after the plant (ears dip with the impact and spring back)
    for side, sgn in (('L', 1), ('R', -1)):
        pb = rig.pose.bones['ear.' + side]
        for f, ang in ((PLANT, 0.0), (PLANT + 3, -10.0), (PLANT + 7, 5.0), (PLANT + 11, 0.0),
                       (PLANT2 + 2, -5.0), (PLANT2 + 6, 0.0)):
            pb.rotation_euler = (0, 0, math.radians(ang * sgn))
            pb.keyframe_insert('rotation_euler', frame=f)
    RP.blink(rig, 66)
    return frames


def camera(rig, ground):
    cam = K.make_camera("CAM_shot11", 28.0)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 5.6

    def S(s_back, d, h):          # point h above the crest line (not the local ground)
        q = K.path_point(s_back, d)
        return Vector((q.x, q.y, K.spine_at(-s_back)[0].z + h))

    def from_target(tgt, view_az, dist, dz):
        d = Vector((math.sin(math.radians(view_az)), math.cos(math.radians(view_az)), 0.0))
        return tgt - d * dist + Vector((0, 0, dz))

    # Camera: opens ~0.65 m behind-right of the swinging right crampon (low on the rock flank); as the crampon
    # plants it cranes up and right into a true rear three-quarter from his right (~45 deg: right side, back,
    # face/horn profile), looking down across the crest so the sea of clouds falls away below on the left;
    # the last second pans right so the frame opens onto the clouds and the Matterhorn while he turns to the
    # light. View azimuths: -15 deg mid-shot -> +6 deg at the end (Matterhorn 17 deg right of centre).
    # hold on the planted crampon while the weight goes onto it (15-20), then crane up and out to his right
    T28 = S(0.90, 0.0, 0.44)
    T40 = S(0.80, 0.0, 0.50)
    T55 = S(0.64, 0.0, 0.54)
    T72 = S(0.52, 0.0, 0.56) + Vector((0.20, 0.08, 0.0))     # Rust left of centre, ridge + Matterhorn right
    # camera only slightly above the aim point: horizon ~1/3 from the top, clouds below, sky + peaks above
    loc_keys = [(1, S(1.50, 0.34, 0.16)), (15, S(1.52, 0.46, 0.27)), (20, S(1.42, 0.74, 0.30)),
                (28, from_target(T28, -28.0, 1.08, 0.04)), (40, from_target(T40, -14.0, 1.25, 0.12)),
                (55, from_target(T55, -8.0, 1.40, 0.16)), (N, from_target(T72, 6.0, 1.55, 0.18))]
    tgt_keys = [(1, S(0.97, 0.08, 0.10)), (15, S(0.92, 0.08, 0.13)), (20, S(0.92, 0.085, 0.16)), (28, T28),
                (40, T40), (55, T55), (N, T72)]
    focus_keys = [(1, S(1.05, 0.088, 0.10)), (15, S(0.92, 0.085, 0.05)), (20, S(0.92, 0.085, 0.08)),
                  (28, S(0.90, 0.0, 0.34)), (N, S(0.52, 0.0, 0.40))]

    def shake(f):
        if f < PLANT or f > PLANT + 10:
            return Vector((0, 0, 0))
        k = (f - PLANT) / 10.0
        a = 0.004 * math.exp(-4.0 * k)
        return Vector((math.sin(f * 2.7) * a * 0.5, 0.0, -abs(math.sin(f * 1.9 + 0.4)) * a))

    def fn(f):
        loc = Vector(K.hermite(loc_keys, f)) + shake(f)
        tgt = Vector(K.hermite(tgt_keys, f))
        return loc, tgt, 0.0, None
    K.key_camera(cam, 1, N, fn)
    foc = bpy.data.objects.new("CAM_shot11_focus", None)
    bpy.context.scene.collection.objects.link(foc)
    for f in range(1, N + 1, 2):
        foc.location = Vector(K.hermite(focus_keys, f))
        foc.keyframe_insert('location', frame=f)
    cam.data.dof.focus_object = foc
    return cam


def main():
    o = K.parse_args(SHOT)
    t0 = time.time()
    sc = K.scene_base(SHOT)
    set_info = K.build_set(o)
    ground = K.Ground(set_info["ground"])
    rig = K.load_rust(o["fur"])
    s0 = 0.86
    p0 = K.path_point(s0, 0.0, ground=ground)
    RP.place(rig, (p0.x, p0.y, p0.z), path_heading(s0))
    bpy.context.view_layer.update()
    animate_rust(rig, ground)
    snow = K.spray_material()
    K.snow_spray("Spray_plant1", K.path_point(R1[0], R1[1], ground=ground), PLANT, ground, snow, count=80,
                 speed=(0.5, 1.4), up=(0.5, 1.3), spread_dir=(0, 0, 0), size=(0.004, 0.011), seed=11,
                 frames_total=N)
    K.snow_spray("Spray_plant2", K.path_point(L1[0], L1[1], ground=ground), PLANT2, ground, snow, count=16,
                 speed=(0.3, 0.8), up=(0.3, 0.7), size=(0.005, 0.012), seed=12, frames_total=N)  # noqa
    K.snow_spray("Spray_plant3", K.path_point(R2[0], R2[1], ground=ground), PLANT3, ground, snow, count=12,
                 speed=(0.3, 0.7), up=(0.3, 0.6), size=(0.005, 0.011), seed=13, frames_total=N)
    if o["prints"]:
        pr = K.trail(1.32, 7.5, first='R')                       # the climb so far, below the shot
        for (sb, d), f_show, side in ((L0, 23, 'L'), (R1, 46, 'R'), (L1, 61, 'L')):
            p = K.path_point(sb, d)
            pr.append((p.x, p.y, path_heading(sb) + (TOE_OUT if side == 'L' else -TOE_OUT), f_show))
        K.footprints(ground, pr)
    cam = camera(rig, ground)
    K.log(f"scene built in {time.time() - t0:.1f}s")
    if o["stills"] or o["blocking"] or o["overview"]:
        K.setup_preview_render(o)
    if o["overview"]:
        K.overview(SHOT, frame=40)
    if o["stills"]:
        K.stills(o, SHOT, o["stills"])
    if o["blocking"]:
        K.playblast(o, SHOT)
    if o["save_wip"]:
        C.save(os.path.join(C.BLEND, f"shot{SHOT}_crest_wip.blend"))
    if o["package"]:
        K.package(SHOT, cam, final_spp=256, est_s_per_frame=60,
                  notes=f"crest shot 11 on {set_info.get('source')}: Rust (fur final) + gear, pennant roll on the "
                        "pack, crampon footprint trail (decals), keyed snow spray (hide_render), sea of clouds = SSS "
                        "surface + wisps, terrain. Persistent data OFF (shape keys). Mac Cycles CPU 960x540 32 spp: "
                        "71 s/frame.")
    K.log(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

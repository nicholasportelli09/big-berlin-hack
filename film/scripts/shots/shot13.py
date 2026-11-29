"""Shot 13 - A small sound in a big valley (84 frames, 3.5 s, 24 fps). layout-crest lane.

Storyboard v5: 24 mm dolly back with a gentle rise. Separate the near crest from the layers of cloud and rock.
He draws a breath and lets out a short bleat. He relaxes as it comes back across the valley. Sound: duck the
score under the dry call; two softer, wider echoes roll out with a little wind between them.

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot13.py -- --blocking
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot13.py -- --stills 1,12,15,22,34,50,66,84
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot13.py -- --package

Action (frames): Rust on the summit pad facing the camera, turned a little to frame right, the pennant flying
at his left (FLAG_XY, frame right). Breath in 3-13 (hooves to the hips, elbows out, chest up), BLEAT FROM
FRAME 15 (0.58 s): head back ~26 deg and turned toward the flag, jaw ~40 deg with a goat vibrato until ~29,
mouth closes 29-33, he relaxes; ear flicks on the echoes (~47 and ~65), a listening head tilt, smile.
Camera: 24 mm, starts ~2 m in front of him at chest height, dollies back along -Y and rises, accelerating into
shot 14: frame 84 lands on world-builder's shot-14 frame-1 camera with the same velocity (see camera()).
"""
import bpy, os, sys, math, time, json
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crest_common as K  # noqa: E402

C, W, RP = K.C, K.W, K.RP
SHOT = "13"
N = K.FRAMES[SHOT]
BLEAT = 15
ECHO1, ECHO2 = 47, 65
FACING_AZ = 160.0                       # faces the camera (-Y), turned a little toward frame right
HEADING = 180.0 - FACING_AZ
FWD = Vector((math.sin(math.radians(FACING_AZ)), math.cos(math.radians(FACING_AZ)), 0.0))
LEFT = Vector((-FWD.y, FWD.x, 0.0))
# shot 14 (world-builder, film/scripts/shots/shot14.py) frame 1: camera -> target, 24 mm
HANDOFF_LOC = Vector((-0.15, -6.2, 1.75))
HANDOFF_TGT = Vector((0.25, 6.0, 0.95))

# upper-body poses (rust_pose local rotations; +X flex, +Y on spine/neck/head turns toward his left)
P_STAND = {'spine': (2, 0, 0), 'chest': (0, 0, 0), 'neck': (2, 0, 0), 'head': (3, 2, 0)}
P_INHALE = {'spine': (-3, 0, 0), 'chest': (-7, 0, 0), 'neck': (-4, 2, 0), 'head': (-6, 3, 0)}
P_ANTIC = {'spine': (-2, 0, 0), 'chest': (-6, 0, 0), 'neck': (-1, 3, 0), 'head': (-2, 4, 0)}
P_BLEAT = {'spine': (-5, 0, 0), 'chest': (-10, 3, 0), 'neck': (-14, 8, 0), 'head': (-19, 11, -4)}
P_RELEASE = {'spine': (0, 0, 0), 'chest': (-3, 1, 0), 'neck': (-3, 3, 0), 'head': (-2, 4, 0)}
P_LISTEN = {'spine': (2, 0, 0), 'chest': (-1, 2, 0), 'neck': (2, 5, 0), 'head': (3, 8, 7)}
P_PROUD = {'spine': (1, 0, 0), 'chest': (-3, 0, 0), 'neck': (0, -2, 0), 'head': (1, -3, 2)}
# (frame, [(pose, w)], stretch, hands-on-hips weight, eye target key)
BODY_KEYS = [
    (1, [(P_STAND, 1.0)], 0.965, 0.0, 'out'),
    (4, [(P_STAND, 0.7), (P_INHALE, 0.3)], 0.965, 0.35, 'out'),
    (9, [(P_INHALE, 1.0)], 0.985, 1.0, 'up'),
    (12, [(P_INHALE, 0.4), (P_ANTIC, 0.6)], 0.975, 1.0, 'up'),
    (14, [(P_ANTIC, 1.0)], 0.965, 1.0, 'up'),
    (BLEAT, [(P_BLEAT, 0.8), (P_ANTIC, 0.2)], 0.975, 1.0, 'up'),
    (17, [(P_BLEAT, 1.0)], 0.985, 1.0, 'up'),
    (26, [(P_BLEAT, 1.0)], 0.985, 1.0, 'up'),
    (30, [(P_BLEAT, 0.6), (P_RELEASE, 0.4)], 0.975, 1.0, 'up'),
    (35, [(P_RELEASE, 1.0)], 0.955, 1.0, 'out'),
    (42, [(P_RELEASE, 0.5), (P_STAND, 0.5)], 0.96, 1.0, 'out'),
    (ECHO1 + 3, [(P_LISTEN, 1.0)], 0.965, 1.0, 'echo'),
    (58, [(P_LISTEN, 0.8), (P_STAND, 0.2)], 0.965, 1.0, 'echo'),
    (ECHO2 + 3, [(P_LISTEN, 1.0)], 0.965, 1.0, 'echo'),
    (76, [(P_LISTEN, 0.4), (P_PROUD, 0.6)], 0.97, 1.0, 'out'),
    (N, [(P_PROUD, 1.0)], 0.97, 1.0, 'out'),
]
FACE_KEYS = [
    (1, [('smile', 0.6)]), (8, [('smile', 0.2)]), (13, [('neutral', 1.0)]),
    (BLEAT, [('bleat', 0.85)]), (17, [('bleat', 1.0)]), (28, [('bleat', 1.0)]), (32, [('smile', 0.4)]),
    (38, [('smile', 0.7), ('relieved', 0.3)]), (ECHO1, [('smile', 0.6), ('relieved', 0.2)]),
    (70, [('smile', 0.8), ('relieved', 0.2)]), (N, [('smile', 0.9), ('triumphant', 0.15)]),
]
# goat vibrato on the jaw during the call (degrees added to the bleat expression's 40 deg)
JAW_VIBRATO = [(17, 0.0), (19, -6.0), (21, 1.0), (23, -5.0), (25, 1.5), (27, -4.0), (29, -12.0), (31, -30.0),
               (33, -38.0)]


def eye_point(kind):
    if kind == 'up':
        return Vector((1.2, -2.5, 3.0))              # up and toward frame right (the flag, the light)
    if kind == 'echo':
        return Vector((-6.0, -14.0, 1.0))            # out across the valley, frame left
    return Vector((-1.5, -12.0, 0.4))                # out over the clouds, past the camera


def interp_keys(keys, f):
    for a, b in zip(keys, keys[1:]):
        if a[0] <= f <= b[0]:
            return a, b, (f - a[0]) / (b[0] - a[0])
    return keys[-1], keys[-1], 0.0


def animate(rig, ground):
    root = Vector((0.0, 0.0, 0.0))
    feet = {'L': root + LEFT * 0.095 + FWD * 0.01, 'R': root - LEFT * 0.095 - FWD * 0.02}
    for k in BODY_KEYS:
        f, poses, stretch, hands, look = k
        RP.pose(rig, {}, reset_body=True)
        acc = {}
        for spec, w in poses:
            for bn, val in spec.items():
                a = acc.get(bn, (0.0, 0.0, 0.0))
                acc[bn] = tuple(a[i] + val[i] * w for i in range(3))
        RP.pose(rig, acc, weight=1.0, reset_body=False)
        for side in ('L', 'R'):
            xy = feet[side]
            hd = HEADING + (9.0 if side == 'L' else -9.0)
            K.set_bone_world(rig, 'foot_ctrl.' + side,
                             K.foot_matrix(ground, (xy.x, xy.y), hd, align=0.6, sink=0.012))
        gz = ground.z(root.x, root.y)
        K.set_hips(rig, Vector((root.x, root.y, gz + 0.37)) + FWD * 0.005, HEADING, lean=0.0, roll=0.0,
                   twist=0.0, stretch=stretch)
        # hooves on the hips (wrists at the belt), elbows flared out: the elbow poles go out to the sides
        hips_w = rig.matrix_world @ rig.pose.bones['hips'].matrix
        hp = hips_w.translation
        for side, sgn in (('L', 1.0), ('R', -1.0)):
            ep = rig.pose.bones['elbow_pole.' + side]
            em = ep.bone.matrix_local.copy()
            em.translation = Vector((sgn * 0.55, 0.06, 0.52))          # armature space: well out, a bit back
            ep.matrix = em
            bpy.context.view_layer.update()
            pb = rig.pose.bones['hand_ik.' + side]
            rest = pb.bone.matrix_local.to_3x3()
            Rarm = Matrix.Rotation(math.radians(sgn * -18.0), 3, 'Y') @ Matrix.Rotation(math.radians(-25.0), 3, 'X') @ rest
            wrist = hp + LEFT * (sgn * 0.120) - FWD * 0.004 + Vector((0, 0, 0.118))   # on the belt line
            RP.hand_target(rig, side, wrist, (rig.matrix_world.to_3x3() @ Rarm).to_4x4())
            rig['ik_arm.' + side] = hands
        RP.look_at(rig, eye_point(look))
        fa, fb, t = interp_keys(FACE_KEYS, f)
        RP.expression(rig, 'neutral')
        for n, w in fa[1]:
            RP.expression(rig, n, weight=w * (1 - t))
        for n, w in fb[1]:
            RP.expression(rig, n, weight=w * t)
        RP.key(rig, f)
    # jaw vibrato on top of the bleat (keys only on the jaw bone)
    jaw = rig.pose.bones['jaw']
    for f, d in JAW_VIBRATO:
        jaw.rotation_euler = (math.radians(max(0.0, 40.0 + d)), 0, 0)
        jaw.keyframe_insert('rotation_euler', frame=f)
    # head tremble with the call
    head = rig.pose.bones['head']
    for f in range(18, 29, 2):
        bpy.context.scene.frame_set(f)
        e = head.rotation_euler.copy()
        e.z += math.radians(1.4 * (1 if (f // 2) % 2 else -1))
        head.rotation_euler = e
        head.keyframe_insert('rotation_euler', frame=f)
    # ears: up with the call, flick on each echo
    for side, sgn in (('L', 1), ('R', -1)):
        pb = rig.pose.bones['ear.' + side]
        for f, ang in ((1, 0.0), (BLEAT - 1, 0.0), (BLEAT + 3, 10.0), (30, 6.0), (36, 0.0),
                       (ECHO1, 0.0), (ECHO1 + 2, 14.0), (ECHO1 + 5, -4.0), (ECHO1 + 9, 2.0), (ECHO1 + 13, 0.0),
                       (ECHO2, 0.0), (ECHO2 + 2, 10.0), (ECHO2 + 5, -3.0), (ECHO2 + 9, 0.0)):
            pb.rotation_euler = (0, 0, math.radians(ang * sgn))
            pb.keyframe_insert('rotation_euler', frame=f)
    RP.blink(rig, 6)
    RP.blink(rig, 40)
    RP.blink(rig, 72)


def handoff_velocity():
    """Shot 14's first-frame camera velocity (m/frame) from its CAM_KEYS + ease_out(t)=1-(1-t)^2.2."""
    try:
        src = open(os.path.join(HERE, "shot14.py")).read()
        i = src.index("CAM_KEYS = [")
        j = src.index("]", src.index("(60,", i)) + 1
        ns = {}
        exec(src[i:j], ns)
        (fa, la, ta), (fb, lb, tb) = ns["CAM_KEYS"]
        return (Vector(lb) - Vector(la)) * (2.2 / (fb - fa)), Vector(la), Vector(ta)
    except Exception as e:
        K.log("shot14 keys not readable, using defaults:", e)
        return Vector((-0.10, -3.2, 0.8)) * (2.2 / 59.0), HANDOFF_LOC, HANDOFF_TGT


def camera():
    """24 mm dolly back + rise. Position x(t) = A + (B-A)*(a t + (1-a) t^q): starts drifting (still moving at
    the 12->13 cut), accelerates, and leaves frame 84 at shot 14's start position with shot 14's velocity."""
    cam = K.make_camera("CAM_shot13", 24.0)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 8.0
    v14, loc_end, tgt14 = handoff_velocity()
    loc0 = Vector((-0.04, -1.95, 0.56))
    tgt0 = Vector((0.16, 0.0, 0.50))
    dvec = (tgt14 - loc_end).normalized()
    tgt_end = loc_end + dvec * (loc_end.y * -1.0)            # aim point above the summit, same direction
    delta = loc_end - loc0
    a = 0.15
    # end speed along -Y must equal shot 14's: (a + (1-a) q) * |dy| / (N-1) = |v14.y|
    q = max(1.5, ((abs(v14.y) * (N - 1) / abs(delta.y)) - a) / (1 - a))
    K.log(f"shot 13 camera: q={q:.2f}, end velocity matches shot 14 {tuple(round(v, 4) for v in v14)} m/frame")

    def ease(t):
        return a * t + (1 - a) * t ** q

    def fn(f):
        t = (f - 1) / (N - 1)
        e = ease(t)
        loc = loc0 + delta * e
        tgt = tgt0.lerp(tgt_end, e)
        return loc, tgt, 0.0, None
    K.key_camera(cam, 1, N, fn)
    foc = bpy.data.objects.new("CAM_shot13_focus", None)
    bpy.context.scene.collection.objects.link(foc)
    foc.location = (0.0, 0.0, 0.5)
    cam.data.dof.focus_object = foc
    return cam, q


def main():
    o = K.parse_args(SHOT)
    t0 = time.time()
    sc = K.scene_base(SHOT)
    info = K.build_set(o)
    ground = K.Ground(info["ground"])
    rig = K.load_rust(o["fur"])
    K.hide_stowed_pennant(rig)
    RP.place(rig, (0.0, 0.0, ground.z(0.0, 0.0)), HEADING)
    bpy.context.view_layer.update()
    pole, flag = K.load_pennant()
    pole.animation_data_clear()
    base = K.flag_base(ground)
    pole.location = (base.x, base.y, base.z - K.FLAG_DEPTH)
    pole.rotation_euler = (0, 0, 0)
    K.pennant_wind(flag, [(1, 105), (N, 105 + N - 1)])
    animate(rig, ground)
    if o["prints"]:
        K.footprints(ground, K.trail(0.72, 9.0, first='L'))      # his trail up the ridge (seen as we pull back)
    cam, q = camera()
    info84 = K.camera_info(cam, N)
    info83 = K.camera_info(cam, N - 1)
    vel = [round(info84["loc"][i] - info83["loc"][i], 4) for i in range(3)]
    K.log(f"scene built in {time.time() - t0:.1f}s (set: {info.get('source')})")
    K.log("frame-84 camera:", info84, "velocity m/frame:", vel)
    os.makedirs(K.PREV_DIR, exist_ok=True)
    json.dump(dict(frame84=info84, frame83=info83, velocity_m_per_frame=vel, lens=24.0,
                   note="shot 13 end = shot 14 start"), open(os.path.join(K.PREV_DIR, "shot13_handoff.json"), "w"),
              indent=2)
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
                  notes=f"crest shot 13 on {info.get('source')}: Rust (fur final), pennant flying (baked shape-key "
                        "wind), crampon footprint trail up the ridge (decals), sea of clouds SSS + wisps, terrain. "
                        "Camera ends exactly on shot 14's first camera. Persistent data OFF (shape keys).")
    K.log(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

"""Shot 12 - Flag in (48 frames, 2.0 s, 24 fps). layout-crest lane.

Storyboard v5: 45 mm low three-quarter. Keep the hoof grip and pole contact readable. He plants the pennant
and smiles as the wind opens it. Sound: packed snow thump, cloth snap, then one open chord.

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot12.py -- --blocking
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot12.py -- --stills 1,6,13,18,30,48
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot12.py -- --package

Action (frames): staggered stance on the summit pad, both hooves stacked on the raised pole; wind-up 1-6,
drive 7-12, POLE IMPACT ON FRAME 13 (thump, snow spray, the body drops into it, the pole shivers), he
straightens 15-24 and looks up as the wind catches the flag (opens from frame 18, flying by the cut), smile
from ~24. The pole foot lands exactly on FLAG_XY and stays there for 13 and 14. The hands are IK-pinned to
the pole every frame (stacked grip). Camera: world-builder's CAM_s12 line (looking toward the low sun).
"""
import bpy, os, sys, math, time
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crest_common as K  # noqa: E402

C, W, RP = K.C, K.W, K.RP
SHOT = "12"
N = K.FRAMES[SHOT]
IMPACT = 13
FLAG_OPEN = 18
FACING_AZ = 155.0                  # Rust faces the pole: screen right, a little toward the camera
HEADING = 180.0 - FACING_AZ        # rust_pose.place() convention
VIEW_AZ = (40.0, 42.0)             # camera looks toward the low sun (set sun 13/62, LAYOUT.md 2): Matterhorn
                                   # left of centre, sun glow upper right, Rust and the flag rim-lit (still 12)
GRIP_UP, GRIP_LO = 0.62, 0.45      # stacked grip heights on the pole (m above the ferrule tip)
POLE_R = 0.008

FWD = Vector((math.sin(math.radians(FACING_AZ)), math.cos(math.radians(FACING_AZ)), 0.0))
LEFT = Vector((-FWD.y, FWD.x, 0.0))

# pole: (frame, ferrule height above the snow at FLAG_XY, offset toward Rust (m), tilt of the top toward him deg)
POLE_KEYS = [(1, 0.16, 0.035, 8.0), (4, 0.20, 0.035, 7.5), (6, 0.22, 0.032, 7.0), (8, 0.19, 0.026, 5.5),
             (10, 0.10, 0.016, 3.5), (11, 0.03, 0.010, 2.0), (12, -0.05, 0.004, 0.8), (IMPACT, -K.FLAG_DEPTH, 0.0, 0.0)]


def pole_matrix(f, base):
    """World matrix of the pennant pole (origin = ferrule tip, +Z up the pole, flag toward local +X)."""
    if f >= IMPACT:
        h, off, tilt = -K.FLAG_DEPTH, 0.0, 0.0
        k = f - IMPACT
        tilt = 2.4 * math.exp(-k / 4.5) * math.sin(k * 1.15)          # the pole shivers after the impact
    else:
        h, off, tilt = (float(v) for v in K.hermite([(k[0], k[1:]) for k in POLE_KEYS], f))
    p = Vector((base.x, base.y, base.z + h)) - FWD * off
    R = Matrix.Rotation(math.radians(-tilt), 4, LEFT)                 # - tilt: the top leans toward Rust
    return Matrix.Translation(p) @ R


def grip_targets(rig, Mp, side):
    """(wrist position, hand_ik world rotation) for a hoof wrapped around the pole at the side's grip height."""
    h = GRIP_UP if side == 'L' else GRIP_LO
    axis_pt = Mp @ Vector((0, 0, h))
    pb = rig.pose.bones['hand_ik.' + side]
    rest = pb.bone.matrix_local.to_3x3()
    yaw = 14.0 if side == 'L' else -14.0
    Rarm = (Matrix.Rotation(math.radians(yaw), 3, 'Z') @ Matrix.Rotation(math.radians(-78.0), 3, 'X') @ rest)
    Rw = rig.matrix_world.to_3x3() @ Rarm
    yax = (Rw @ Vector((0, 1, 0))).normalized()                       # wrist -> palm direction
    wrist = axis_pt - FWD * (POLE_R + 0.012) - yax * 0.058
    return wrist, Rw


PADS = {'pad_out.L': (55, 0, 0), 'pad_in.L': (55, 0, 0), 'pad_out_tip.L': (45, 0, 0), 'pad_in_tip.L': (45, 0, 0),
        'pad_out.R': (55, 0, 0), 'pad_in.R': (55, 0, 0), 'pad_out_tip.R': (45, 0, 0), 'pad_in_tip.R': (45, 0, 0)}
UP_LIFT = dict(PADS, **{'spine': (-3, 0, 0), 'chest': (-5, 0, 0), 'neck': (6, 0, 0), 'head': (14, 2, 0)})
UP_DRIVE = dict(PADS, **{'spine': (15, 0, 0), 'chest': (9, 0, 0), 'neck': (4, 0, 0), 'head': (9, 0, 0)})
UP_FOLLOW = dict(PADS, **{'spine': (18, 0, 0), 'chest': (11, 0, 0), 'neck': (3, 0, 0), 'head': (6, 0, 0)})
UP_LOOK = dict(PADS, **{'spine': (6, 0, 0), 'chest': (-2, 2, 0), 'neck': (-12, 5, 0), 'head': (-16, 7, 2)})
UP_PROUD = dict(PADS, **{'spine': (2, 0, 0), 'chest': (-5, 2, 0), 'neck': (-9, 4, 0), 'head': (-11, 5, 1)})
# (frame, [(pose, w)], pelvis fwd offset, stretch, lean, heel peel both feet (+ = heels up), look-at key)
BODY_KEYS = [
    (1, [(UP_LIFT, 1.0)], -0.01, 0.96, 0.0, 6.0, 'spot'),
    (6, [(UP_LIFT, 1.0)], -0.025, 0.985, -2.0, 14.0, 'spot'),
    (10, [(UP_LIFT, 0.3), (UP_DRIVE, 0.7)], 0.02, 0.93, 8.0, 4.0, 'spot'),
    (IMPACT, [(UP_DRIVE, 1.0)], 0.045, 0.88, 13.0, 0.0, 'spot'),
    (16, [(UP_FOLLOW, 1.0)], 0.05, 0.84, 15.0, 0.0, 'spot'),
    (20, [(UP_FOLLOW, 0.4), (UP_LOOK, 0.6)], 0.035, 0.91, 9.0, 0.0, 'flag'),
    (25, [(UP_LOOK, 1.0)], 0.02, 0.95, 5.0, 0.0, 'flag'),
    (32, [(UP_LOOK, 0.6), (UP_PROUD, 0.4)], 0.015, 0.96, 3.0, 0.0, 'flag'),
    (40, [(UP_PROUD, 1.0)], 0.012, 0.965, 2.0, 0.0, 'flag'),
    (N, [(UP_PROUD, 1.0)], 0.015, 0.96, 2.0, 0.0, 'flag'),
]
FACE_KEYS = [(1, [('focused', 0.9)]), (IMPACT, [('focused', 1.0)]), (19, [('focused', 0.3)]),
             (24, [('smile', 0.5)]), (32, [('smile', 1.0)]), (N, [('smile', 1.0), ('triumphant', 0.25)])]


def rust_root():
    """Rust's ground point (between the feet), so that the gripped pole lands on FLAG_XY."""
    return Vector((K.FLAG_XY[0], K.FLAG_XY[1], 0.0)) - FWD * 0.235 + LEFT * 0.02


def animate(rig, pole, ground):
    base = K.flag_base(ground)
    root = rust_root()
    feet = {'L': root + FWD * 0.085 + LEFT * 0.075, 'R': root - FWD * 0.115 - LEFT * 0.085}
    spot = base + Vector((0, 0, 0.02))
    flag_pt = base + Vector((0.18, 0.0, 0.78))

    def blend(keys, f, idx):
        for a, b in zip(keys, keys[1:]):
            if a[0] <= f <= b[0]:
                t = (f - a[0]) / (b[0] - a[0])
                return a, b, t
        return keys[-1], keys[-1], 0.0

    # body keys
    for k in BODY_KEYS:
        f, poses, fwd_off, stretch, lean, peel, look = k
        bpy.context.scene.frame_set(f)
        RP.pose(rig, {}, reset_body=True)
        acc = {}
        for spec, w in poses:
            for bn, val in spec.items():
                a = acc.get(bn, (0.0, 0.0, 0.0))
                acc[bn] = tuple(a[i] + val[i] * w for i in range(3))
        RP.pose(rig, acc, weight=1.0, reset_body=False)
        for side in ('L', 'R'):
            xy = feet[side]
            hd = HEADING + (8.0 if side == 'L' else -10.0)
            M = K.foot_matrix(ground, (xy.x, xy.y), hd, align=0.7, sink=0.012)
            K.set_bone_world(rig, 'foot_ctrl.' + side, M)
            rig.pose.bones['toe_pivot.' + side].rotation_euler = (math.radians(peel), 0, 0)
        Mp = pole_matrix(f, base)
        for side in ('L', 'R'):
            wrist, Rw = grip_targets(rig, Mp, side)
            RP.hand_target(rig, side, wrist, Rw.to_4x4())
        mid = root + FWD * (fwd_off - 0.012)
        gz = ground.z(root.x, root.y)
        P = Vector((mid.x, mid.y, gz + 0.36))
        K.set_hips(rig, P, HEADING, lean=lean, roll=1.5, twist=-4.0, stretch=stretch)
        RP.look_at(rig, spot if look == 'spot' else flag_pt)
        fa, fb, t = blend(FACE_KEYS, f, 1)
        RP.expression(rig, 'neutral')
        for n, w in fa[1]:
            RP.expression(rig, n, weight=w * (1 - t))
        for n, w in fb[1]:
            RP.expression(rig, n, weight=w * t)
        rig['ik_arm.L'] = rig['ik_arm.R'] = 1.0
        RP.key(rig, f)
    # pole + hands every frame (linear): the hooves stay on the pole through the drive and the shiver
    for f in range(1, N + 1):
        Mp = pole_matrix(f, base)
        pole.matrix_world = Mp
        pole.keyframe_insert('location', frame=f)
        pole.keyframe_insert('rotation_euler', frame=f)
        for side in ('L', 'R'):
            wrist, Rw = grip_targets(rig, Mp, side)
            RP.hand_target(rig, side, wrist, Rw.to_4x4())
            pb = rig.pose.bones['hand_ik.' + side]
            pb.keyframe_insert('location', frame=f)
            pb.keyframe_insert('rotation_euler', frame=f)
    K.set_interp(pole, 'LINEAR')
    for fc in RP._fcurves(rig.animation_data.action):
        if '"hand_ik.' in fc.data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
    # ears: a flick at the impact, then up with the wind
    for side, sgn in (('L', 1), ('R', -1)):
        pb = rig.pose.bones['ear.' + side]
        for f, ang in ((IMPACT, 0.0), (IMPACT + 3, -12.0), (IMPACT + 7, 6.0), (IMPACT + 11, 0.0),
                       (FLAG_OPEN + 6, 0.0), (FLAG_OPEN + 10, 8.0), (FLAG_OPEN + 16, 3.0)):
            pb.rotation_euler = (0, 0, math.radians(ang * sgn))
            pb.keyframe_insert('rotation_euler', frame=f)
    RP.blink(rig, 38)
    return base


def camera(base, ground):
    """45 mm, low, pushing in along world-builder's CAM_s12 line toward the hooves on the pole and his face."""
    cam = K.make_camera("CAM_shot12", 45.0)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 4.0
    gz = base.z
    tgt0 = Vector((0.45, 0.21, gz + 0.58))         # opens a little higher: the raised pole top stays in frame
    tgt1 = Vector((0.47, 0.19, gz + 0.53))

    def cam_at(tgt, az, dist, pitch_up):
        d = Vector((math.sin(math.radians(az)), math.cos(math.radians(az)), 0.0))
        return tgt - d * dist - Vector((0, 0, dist * math.tan(math.radians(pitch_up))))
    loc0, loc1 = cam_at(tgt0, VIEW_AZ[0], 2.20, 4.5), cam_at(tgt1, VIEW_AZ[1], 1.78, 5.0)

    def shake(f):
        if f < IMPACT or f > IMPACT + 8:
            return Vector((0, 0, 0))
        a = 0.003 * math.exp(-4.0 * (f - IMPACT) / 8.0)
        return Vector((0.0, 0.0, -abs(math.sin(f * 2.1)) * a))

    def fn(f):
        u = (f - 1) / (N - 1)
        e = 0.35 * u + 0.65 * (1 - (1 - u) ** 2)       # gentle ease-out, still moving at the cut
        return loc0.lerp(loc1, e) + shake(f), tgt0.lerp(tgt1, e), 0.0, None
    K.key_camera(cam, 1, N, fn)
    foc = bpy.data.objects.new("CAM_shot12_focus", None)
    bpy.context.scene.collection.objects.link(foc)
    foc.location = base + Vector((0, 0, 0.45)) - FWD * 0.05
    cam.data.dof.focus_object = foc
    return cam


def main():
    o = K.parse_args(SHOT)
    t0 = time.time()
    sc = K.scene_base(SHOT)
    info = K.build_set(o)
    ground = K.Ground(info["ground"])
    rig = K.load_rust(o["fur"])
    K.hide_stowed_pennant(rig)
    root = rust_root()
    RP.place(rig, (root.x, root.y, ground.z(root.x, root.y)), HEADING)
    bpy.context.view_layer.update()
    pole, flag = K.load_pennant()
    pole.animation_data_clear()
    base = animate(rig, pole, ground)
    K.pennant_wind(flag, [(1, 46), (FLAG_OPEN, 64), (N, 104)])
    K.snow_spray("Spray_pole", base, IMPACT, ground, K.spray_material(), count=60, speed=(0.4, 1.0),
                 up=(0.4, 1.0), size=(0.004, 0.010), seed=21, frames_total=N, life=12)
    cam = camera(base, ground)
    K.log(f"scene built in {time.time() - t0:.1f}s (set: {info.get('source')})")
    if o["stills"] or o["blocking"] or o["overview"]:
        K.setup_preview_render(o)
    if o["overview"]:
        K.overview(SHOT, frame=30)
    if o["stills"]:
        K.stills(o, SHOT, o["stills"])
    if o["blocking"]:
        K.playblast(o, SHOT)
    if o["save_wip"]:
        C.save(os.path.join(C.BLEND, f"shot{SHOT}_crest_wip.blend"))
    if o["package"]:
        K.package(SHOT, cam, final_spp=256, est_s_per_frame=70,
                  notes=f"crest shot 12 on {info.get('source')}: 45 mm close on Rust (fur final) + pennant (baked "
                        "shape-key wind, opens from f18), pole impact f13 with keyed snow spray (hide_render), "
                        "backlit by the low sun. Persistent data OFF (shape keys).")
    K.log(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

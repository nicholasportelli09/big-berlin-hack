"""Shot 05 - One bar? (36 frames, 1.5 s, 24 fps). Owner: layout-glacier.

Storyboard v5: 45 mm three-quarter medium. He stretches the handset up above his horns in one hoof (plain back of
the phone toward camera), tilts it a few degrees looking for one bar, then drops his shoulders. One raised eyebrow
sells the joke. Dry and short (jacket stretch, one exasperated sigh).

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot05.py -- --still 1,12,20,30,36 --res 480x270
    FILM_BL_HEAVY=1 film/scripts/bl -b --factory-startup -P film/scripts/shots/shot05.py -- --blocking
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot05.py -- --package

Same spot as 02 (feet: left (1.125, -1.215), right (1.272, -0.985), facing +Y). Camera at his front-left (as in
the v5 still: he faces screen-left, the raised left hoof on screen right), low, looking slightly up so the raised
phone and the space above the horns have headroom; slow tilt up after the phone. Looking downhill puts the real
sun camera-left, so the sun is cheated to camera right (set_sun), slightly behind him (warm rim + side key).
Beats: 1-4 dip (anticipation) - 5-12 up onto his toes, arm shoots up, hopeful brows - 12-22 holds it up, two
small tilts hunting for a bar - 23-30 heels drop, shoulders drop, sigh - 27-36 deadpan, one brow up (his left,
camera side), the phone still up but sagging (06 lowers it into the insert).
"""
import bpy, sys, os, math, time
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glacier_common as G  # noqa: E402
from glacier_common import C, RP  # noqa: E402

SHOT, FRAMES = "05", 36
HD = G.HEAD_UP
LEFT_FOOT = (1.125, -1.215)
RIGHT_FOOT = (1.272, -0.985)
RUST = Vector((1.2, -1.10, 0.0))
CAM0 = Vector((0.56, 0.66, 0.50))      # front-left of Rust (~20 deg), ~1.85 m
SUN_CHEAT = (12.0, -128.0)             # camera right, a little behind Rust

ARMS = {'upper_arm.R': (6, 0, -8), 'forearm.R': (18, 0, 0), 'hand.R': (8, 0, 0),
        'pad_out.R': (12, 0, 0), 'pad_in.R': (12, 0, 0), 'pad_out.L': (20, 0, 0), 'pad_in.L': (30, 0, 0),
        'pad_out_tip.L': (20, 0, 0), 'pad_in_tip.L': (26, 0, 0)}


def phone_face_U(rig, center_U, cam_world, w_eye=0.55):
    """Screen normal between 'toward his eyes' and 'away from the camera' -> the plain back reads to camera."""
    bpy.context.view_layer.update()
    eL, eR = rig.pose.bones['eye.L'].head, rig.pose.bones['eye.R'].head
    eyes = (eL + eR) * 0.5
    c = Vector(center_U) * RP.U
    cam = rig.matrix_world.inverted() @ cam_world
    n = (eyes - c).normalized() * w_eye + (c - cam).normalized() * (1 - w_eye)
    return tuple((c + n.normalized() * 0.3) / RP.U)


def animate(rig, phone, ground):
    sc = bpy.context.scene
    RP.place(rig, (RUST.x, RUST.y, 0.0), HD)
    bpy.context.view_layer.update()
    # (frame, body, phone centre (U, rig space), tilt deg, expression, weight, look offset from phone or point)
    keys = [
        (1, dict(ARMS, **{'hips': {'loc': (0, -0.004, 0.0)}, 'spine': (4, 0, 0), 'chest': (4, 2, 0),
                          'neck': (12, 2, 0), 'head': (16, 2, 0)}),
         (0.18, -1.05, 3.0), 0.0, 'focused', 0.6, 'phone'),
        (4, dict(ARMS, **{'hips': {'loc': (0, -0.014, 0.004), 'rot': (4, 0, 0)}, 'spine': (6, 0, 0),
                          'chest': (6, 2, 0), 'neck': (10, 0, 0), 'head': (8, 0, 0),
                          'upper_arm.R': (10, 0, -12), 'forearm.R': (24, 0, 0)}),
         (0.20, -0.98, 2.90), 0.0, 'focused', 0.8, 'phone'),
        (10, dict(ARMS, **{'hips': {'loc': (0, 0.010, -0.004), 'rot': (-4, -3, 0)}, 'spine': (-6, -2, 4),
                           'chest': (-10, -3, 6), 'neck': (-10, 8, 0), 'head': (-16, 14, 6),
                           'shoulder.L': (0, 0, 14), 'upper_arm.R': (-4, 0, -14), 'forearm.R': (14, 0, 0)}),
         (0.82, -0.30, 4.30), -3.0, 'neutral', 1.0, 'phone'),
        (13, dict(ARMS, **{'hips': {'loc': (0, 0.012, -0.004), 'rot': (-5, -3, 0)}, 'spine': (-7, -2, 5),
                           'chest': (-11, -3, 7), 'neck': (-12, 9, 0), 'head': (-20, 16, 7),
                           'shoulder.L': (0, 0, 16), 'upper_arm.R': (-6, 0, -16), 'forearm.R': (14, 0, 0)}),
         (0.86, -0.26, 4.42), 4.0, 'neutral', 1.0, 'phone'),
        (17, dict(ARMS, **{'hips': {'loc': (0, 0.011, -0.004), 'rot': (-5, -2, 0)}, 'spine': (-7, -1, 5),
                           'chest': (-11, -2, 6), 'neck': (-12, 8, 0), 'head': (-19, 14, 5),
                           'shoulder.L': (0, 0, 16), 'upper_arm.R': (-6, 0, -16), 'forearm.R': (14, 0, 0)}),
         (0.80, -0.34, 4.38), -5.0, 'neutral', 1.0, 'phone'),
        (21, dict(ARMS, **{'hips': {'loc': (0, 0.011, -0.004), 'rot': (-5, -3, 0)}, 'spine': (-7, -2, 5),
                           'chest': (-11, -3, 7), 'neck': (-12, 9, 0), 'head': (-20, 16, 7),
                           'shoulder.L': (0, 0, 16), 'upper_arm.R': (-6, 0, -16), 'forearm.R': (14, 0, 0)}),
         (0.88, -0.24, 4.40), 3.0, 'neutral', 1.0, 'phone'),
        (26, dict(ARMS, **{'hips': {'loc': (0, -0.004, 0.0), 'rot': (2, -2, 0)}, 'spine': (4, -2, 2),
                           'chest': (6, -2, 3), 'neck': (-6, 8, 0), 'head': (-12, 12, 8),
                           'shoulder.L': (0, 0, 4), 'shoulder.R': (0, 0, 4),
                           'upper_arm.R': (4, 0, -4), 'forearm.R': (12, 0, 0)}),
         (0.92, -0.36, 4.05), 0.0, 'sigh', 1.0, 'camera'),
        (31, dict(ARMS, **{'hips': {'loc': (0, -0.006, 0.0), 'rot': (3, -2, 0)}, 'spine': (5, -2, 2),
                           'chest': (7, -2, 3), 'neck': (-5, 7, 0), 'head': (-10, 10, 9),
                           'shoulder.L': (0, 0, 2), 'shoulder.R': (0, 0, 6),
                           'upper_arm.R': (4, 0, -2), 'forearm.R': (12, 0, 0)}),
         (0.95, -0.40, 3.95), 0.0, 'one_brow_up', 1.0, 'camera'),
        (36, dict(ARMS, **{'hips': {'loc': (0, -0.006, 0.0), 'rot': (3, -2, 0)}, 'spine': (5, -2, 2),
                           'chest': (7, -2, 3), 'neck': (-4, 7, 0), 'head': (-9, 10, 10),
                           'shoulder.L': (0, 0, 2), 'shoulder.R': (0, 0, 6),
                           'upper_arm.R': (4, 0, -2), 'forearm.R': (12, 0, 0)}),
         (0.97, -0.42, 3.88), 0.0, 'one_brow_up', 1.0, 'camera'),
    ]
    for f, body, pc, tilt, expr, ew, look in keys:
        with G.Unkeyed(rig):
            RP.pose(rig, body)
            face = phone_face_U(rig, pc, CAM0) if pc[2] > 3.5 else None
            RP.phone_to(rig, pc, face, tilt=tilt)
            RP.expression(rig, expr, ew)
            if f in (10, 13, 17, 21):          # hopeful: both brows up, eyes wide
                for s in ('.L', '.R'):
                    rig.pose.bones['brow_in' + s].location = (0, 0, 0.007)
                    rig.pose.bones['brow_out' + s].location = (0, 0, 0.006)
                    rig.pose.bones['lid_up' + s].rotation_euler = (math.radians(8), 0, 0)
            if expr == 'sigh':
                rig['cheek_puff'] = 0.8
                RP.jaw(rig, 3)
            bpy.context.view_layer.update()
            pm = phone.matrix_world.translation.copy()
            # gauntlet r1: once the head comes down he glances to camera (deadpan); aiming at the raised phone
            # rolled the irises up behind the lids and left blank white eyes.
            RP.look_at(rig, pm if look == 'phone' else (tuple(CAM0) if look == 'camera' else look))
        G.key_body(rig, f)
    G.key_blink(rig, (7,))
    G.key_blink(rig, (28, 29), amount=0.8)
    G.key_ears(rig, [(1, 0, 0), (4, -4, -2), (9, 10, 8), (13, 6, 4), (20, 8, 6), (25, -6, -6), (30, -10, -8),
                     (36, -9, -7)])

    root = G.RootTrack([(1, RUST.x, RUST.y, 0.0, HD), (4, RUST.x, RUST.y - 0.004, -0.012, HD),
                        (11, RUST.x - 0.004, RUST.y + 0.004, 0.030, HD - 2), (21, RUST.x - 0.004, RUST.y + 0.004,
                                                                            0.028, HD - 2),
                        (27, RUST.x, RUST.y, -0.006, HD - 1), (36, RUST.x, RUST.y, -0.008, HD - 1)])
    heel = [(1, 0), (5, 0), (10, 22), (13, 26), (21, 24), (26, 0), (36, 0)]
    lf = G.FootTrack('L').hold(1, FRAMES, *LEFT_FOOT, HD + 4.0, heel_curve=heel)
    rf = G.FootTrack('R').hold(1, FRAMES, *RIGHT_FOOT, HD - 3.0, heel_curve=heel)
    G.bake_root_and_feet(rig, sc, ground, root, {'L': lf, 'R': rf}, 1, FRAMES)


def camera(rig):
    k0 = (0.0, tuple(CAM0), (1.16, -1.12, 0.60))
    k1 = (1.0, tuple(CAM0 + Vector((0.03, -0.07, 0.02))), (1.14, -1.12, 0.68))
    foc = G.focus_empty(rig, 'head', (0, 0.04, 0))
    return G.camera_track("CAM_shot05", 45.0, [k0, k1], 1, FRAMES, v0=0.7, v1=0.9, fstop=2.8, focus=foc)


def main():
    a = G.args()
    t0 = time.time()
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, FRAMES
    G.load_set(detour_prints=False)
    G.set_sun(*SUN_CHEAT)
    ground = G.Ground()
    G.log(SHOT, f"set {time.time() - t0:.1f}s")
    rig = G.add_rust(a["fur"] or ('final' if a["package"] else 'none'))
    phone = G.add_phone(rig)
    animate(rig, phone, ground)
    camera(rig)
    sc.frame_set(1)
    G.log(SHOT, f"built {time.time() - t0:.1f}s")
    if a["package"]:
        G.save_package(SHOT, sc, FRAMES, "One bar?", "CAM_shot05",
                       "Glacier set + Rust + phone raised in the left hoof (plain back to camera). Sun cheated "
                       f"to camera right (elev {SUN_CHEAT[0]}, rot {SUN_CHEAT[1]}).", est_s=60.0)
    G.run_outputs(SHOT, sc, FRAMES, a)
    G.log(SHOT, f"done {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

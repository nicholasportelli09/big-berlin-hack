"""Shot 09 - The step back (48 frames, 2.0 s, 24 fps). Owner: layout-glacier.

Storyboard v5: 50 mm at knee height. Rust and the small grey stone in the same frame. He steps back, stows the
phone, and clears the patch to the right. The snow stays intact through the cut. Sound: a short exhale and the
back-step crunches at ~0.5 s and ~1.0 s (foot contacts on frames 12 and 24).

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot09.py -- --still 1,12,24,36,48 --res 480x270
    FILM_BL_HEAVY=1 film/scripts/bl -b --factory-startup -P film/scripts/shots/shot09.py -- --blocking
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot09.py -- --package

Continuity: he stands where shots 01/02 left him (left boot (1.125, -1.215), right boot (1.272, -0.985), facing
+Y), the phone in his left hoof after the result in 08. Right foot back (contact f12), left foot back (contact
f24) to about (1.25, -1.5); the phone goes into the chest pocket on his left (hidden from f22); a short exhale;
he turns right (+X) and walks off along the detour (1.75, -1.52) -> (2.5, -1.35), still moving at the cut.
Camera: the shot-10 axis (LAYOUT CAM_s09 family): knee height, behind-left of Rust looking up the glacier to the
Matterhorn (upper centre-left); stone left, dip centre-left, Rust right; slow pan right with him.
"""
import bpy, sys, os, math, time
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glacier_common as G  # noqa: E402
from glacier_common import C, RP  # noqa: E402

SHOT, FRAMES = "09", 48
HD = G.HEAD_UP
DIP = Vector((1.25, -0.25, 0.0))
DETOUR = Vector((2.6, -1.30, 0.15))
PHONE_HIDE = 22

ARMS = {'upper_arm.L': (4, 0, 6), 'forearm.L': (16, 0, 0), 'hand.L': (6, 0, 0),
        'upper_arm.R': (4, 0, -6), 'forearm.R': (16, 0, 0), 'hand.R': (6, 0, 0),
        'pad_out.L': (10, 0, 0), 'pad_in.L': (10, 0, 0), 'pad_out.R': (10, 0, 0), 'pad_in.R': (10, 0, 0)}


def phone_pose(rig, center, face=None, tilt=0.0):
    RP.phone_to(rig, center, face, tilt=tilt)


def animate(rig, phone, ground):
    sc = bpy.context.scene
    RP.place(rig, (1.2, -1.10, 0.0), HD)
    bpy.context.view_layer.update()
    pocket_world = rig.matrix_world @ (Vector((0.25, -0.42, 2.70)) * RP.U)

    # (frame, body, phone (center_U, face_U or None) or None, expression, weight, look target)
    keys = [
        (1, dict(ARMS, **{'hips': {'loc': (0, -0.002, 0.004), 'rot': (3, 0, 0)}, 'spine': (4, 0, 0),
                          'chest': (3, 2, 0), 'neck': (10, 2, 0), 'head': (14, -2, 0)}),
         ((0.16, -1.02, 2.98), None), 'focused', 1.0, DIP),
        (5, dict(ARMS, **{'hips': {'loc': (0.003, 0.0, -0.010), 'rot': (-2, 2, 0)}, 'spine': (-3, 0, 0),
                          'chest': (-6, 2, 0), 'neck': (2, 0, 0), 'head': (4, -2, 0),
                          'upper_arm.R': (-6, 0, -10), 'forearm.R': (22, 0, 0)}),
         ((0.14, -0.92, 2.96), None), 'alarmed', 0.45, DIP + Vector((0.1, 0.2, 0))),
        (10, dict(ARMS, **{'hips': {'loc': (0.006, 0.004, -0.018), 'rot': (-5, 3, 0)}, 'spine': (-5, 0, 0),
                           'chest': (-5, 2, 0), 'neck': (4, 0, 0), 'head': (6, -2, 0),
                           'upper_arm.R': (-14, 0, -16), 'forearm.R': (18, 0, 0), 'upper_arm.L': (6, 0, 12)}),
         ((0.13, -0.90, 2.92), None), 'focused', 0.8, DIP + Vector((0.05, 0.1, 0))),
        (13, dict(ARMS, **{'hips': {'loc': (0.0, -0.006, -0.008), 'rot': (-1, 0, 0)}, 'spine': (0, 0, 0),
                           'chest': (-2, 0, 0), 'neck': (6, 0, 0), 'head': (9, 0, 0),
                           'upper_arm.R': (-6, 0, -10), 'forearm.R': (16, 0, 0)}),
         ((0.15, -0.86, 2.90), None), 'focused', 0.8, DIP),
        (17, dict(ARMS, **{'hips': {'loc': (-0.006, 0.0, -0.012), 'rot': (-3, -3, 0)}, 'spine': (-2, 4, 0),
                           'chest': (0, 8, 0), 'neck': (14, 8, 0), 'head': (18, 10, 0),
                           'upper_arm.R': (-10, 0, -14)}),
         ((0.30, -0.62, 2.95), (0.30, 0.6, 2.95)), 'focused', 0.6, pocket_world),
        (21, dict(ARMS, **{'hips': {'loc': (-0.004, 0.0, -0.016), 'rot': (-4, -2, 0)}, 'spine': (-3, 3, 0),
                           'chest': (-1, 6, 0), 'neck': (10, 4, 0), 'head': (12, 4, 0),
                           'upper_arm.R': (-14, 0, -16), 'forearm.R': (20, 0, 0)}),
         ((0.28, -0.50, 2.74), (0.28, 0.6, 2.74)), 'focused', 0.6, DIP + Vector((-0.2, 0.0, 0))),
        (24, dict(ARMS, **{'hips': {'loc': (0.0, -0.008, -0.006), 'rot': (-1, 0, 0)}, 'spine': (0, 0, 0),
                           'chest': (0, 2, 0), 'neck': (6, 0, 0), 'head': (8, 0, 0),
                           'upper_arm.L': (-4, 0, 14), 'forearm.L': (62, 0, 0), 'hand.L': (10, 0, 0)}),
         None, 'focused', 0.5, DIP),
        (28, dict(ARMS, **{'hips': {'loc': (0.0, 0.006, 0.0), 'rot': (0, 0, 0)}, 'spine': (-3, 0, 0),
                           'chest': (-7, 0, 0), 'neck': (-4, 0, 0), 'head': (-6, 0, 0),
                           'shoulder.L': (0, 0, 6), 'shoulder.R': (0, 0, -6),
                           'upper_arm.L': (2, 0, 10), 'forearm.L': (30, 0, 0)}),
         None, 'sigh', 1.0, DIP + Vector((0, 0.8, 0.3))),
        (33, dict(ARMS, **{'hips': {'loc': (0.0, -0.006, 0.0), 'rot': (2, -2, 0)}, 'spine': (4, -2, 0),
                           'chest': (6, -4, 0), 'neck': (6, -10, 0), 'head': (6, -14, 0),
                           'shoulder.L': (0, 0, -4), 'shoulder.R': (0, 0, 4),
                           'upper_arm.L': (2, 0, 2), 'upper_arm.R': (2, 0, -2)}),
         None, 'relieved', 0.35, DETOUR + Vector((-0.6, 0.2, 0))),
        (38, dict(ARMS, **{'hips': {'loc': (0.0, -0.004, 0.008), 'rot': (3, -6, 0)}, 'spine': (4, -6, 0),
                           'chest': (2, -8, 0), 'neck': (0, -8, 0), 'head': (0, -8, 0),
                           'upper_arm.L': (22, 0, 4), 'forearm.L': (26, 0, 0),
                           'upper_arm.R': (-18, 0, -6), 'forearm.R': (18, 0, 0)}),
         None, 'focused', 0.4, DETOUR),
        (44, dict(ARMS, **{'hips': {'loc': (0.0, -0.002, 0.006), 'rot': (3, 4, 0)}, 'spine': (4, 2, 0),
                           'chest': (2, 3, 0), 'neck': (0, 0, 0), 'head': (2, 0, 0),
                           'upper_arm.L': (-18, 0, 6), 'forearm.L': (18, 0, 0),
                           'upper_arm.R': (22, 0, -4), 'forearm.R': (26, 0, 0)}),
         None, 'focused', 0.4, DETOUR + Vector((1.0, 0.2, 0))),
        (48, dict(ARMS, **{'hips': {'loc': (0.0, -0.004, 0.006), 'rot': (3, -3, 0)}, 'spine': (4, -2, 0),
                           'chest': (2, -4, 0), 'neck': (0, -2, 0), 'head': (2, -2, 0),
                           'upper_arm.L': (10, 0, 4), 'forearm.L': (22, 0, 0),
                           'upper_arm.R': (-6, 0, -4), 'forearm.R': (20, 0, 0)}),
         None, 'focused', 0.4, DETOUR + Vector((1.4, 0.3, 0))),
    ]
    for f, body, ph, expr, ew, look in keys:
        with G.Unkeyed(rig):
            RP.pose(rig, body)
            if ph is not None:
                phone_pose(rig, ph[0], ph[1])
            RP.expression(rig, expr, ew)
            RP.look_at(rig, look)
        G.key_body(rig, f)
    G.key_blink(rig, (6,))
    G.key_blink(rig, (29, 30, 31), amount=0.85)      # the exhale: eyes close
    G.key_blink(rig, (35,), amount=0.9)               # blink into the turn
    G.key_ears(rig, [(1, 0, 0), (5, -6, -6), (9, 4, 2), (13, -3, 0), (18, 6, 4), (24, -4, -2), (28, -8, -6),
                     (33, 8, 6), (38, -4, 0), (44, 3, 2), (48, -2, 0)])
    G.key_visible(G.phone_objects(phone), 1, True)
    G.key_visible(G.phone_objects(phone), PHONE_HIDE, False)

    # ---- root + feet: two short back-steps (contacts f12, f24), exhale, pivot right and walk off (+X)
    root = G.RootTrack([
        (1, 1.20, -1.10, 0.0, HD), (5, 1.19, -1.115, 0.0, HD + 1), (12, 1.205, -1.21, -0.004, HD),
        (17, 1.215, -1.235, 0.0, HD), (24, 1.20, -1.32, -0.006, HD - 1), (30, 1.205, -1.32, 0.0, HD - 3),
        (35, 1.25, -1.345, -0.003, 152.0), (41, 1.37, -1.37, 0.0, 118.0), (47, 1.52, -1.37, -0.003, 104.0),
        (48, 1.545, -1.368, 0.0, 103.0), (53, 1.67, -1.36, 0.0, 102.0)])
    fb = lambda f, side, ahead: G.foot_on_body(root, f, side, ahead)          # noqa: E731
    r1, r2, r3, r4 = fb(12, 'R', -0.04), fb(35, 'R', 0.07), fb(47, 'R', 0.07), None
    l1, l2, l3 = fb(24, 'L', -0.08), fb(41, 'L', 0.07), fb(53, 'L', 0.07)
    rf = (G.FootTrack('R')
          .hold(1, 2, 1.272, -0.985, HD - 3, peel=(2, 12.0))
          .hold(12, 30, *r1, lift=0.05, apex=0.4, land_toe=(3, 12.0), peel=(4, 14.0))
          .hold(35, 41, *r2, lift=0.04, apex=0.45, land_heel=(3, 8.0), peel=(3, 14.0))
          .hold(47, 60, *r3, lift=0.04, apex=0.45, land_heel=(3, 8.0)))
    lf = (G.FootTrack('L')
          .hold(1, 13, 1.125, -1.215, HD + 4, peel=(3, 12.0))
          .hold(24, 35, *l1, lift=0.05, apex=0.4, land_toe=(3, 12.0), peel=(3, 14.0))
          .hold(41, 47, *l2, lift=0.04, apex=0.45, land_heel=(3, 8.0), peel=(3, 14.0))
          .hold(53, 60, *l3, lift=0.04, apex=0.45, land_heel=(3, 8.0)))
    G.bake_root_and_feet(rig, sc, ground, root, {'L': lf, 'R': rf}, 1, FRAMES)


def camera(rig):
    k0 = (0.0, (-1.0, -4.2, 0.26), (0.80, -0.55, 0.30))
    k1 = (1.0, (-0.86, -4.25, 0.27), (1.08, -0.70, 0.33))
    foc = G.focus_empty(rig, 'head', (0, 0.04, 0))
    return G.camera_track("CAM_shot09", 50.0, [k0, k1], 1, FRAMES, v0=0.6, v1=0.9, fstop=4.0, focus=foc)


def main():
    a = G.args()
    t0 = time.time()
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, FRAMES
    G.load_set(detour_prints=False)
    G.set_sun()
    G.graze_light(float(os.environ.get("SHOT09_GRAZE", "7.0")))   # dip readable at knee height (snow-only sun)
    ground = G.Ground()
    G.log(SHOT, f"set {time.time() - t0:.1f}s")
    rig = G.add_rust(a["fur"] or ('final' if a["package"] else 'none'))
    phone = G.add_phone(rig)
    animate(rig, phone, ground)
    camera(rig)
    sc.frame_set(1)
    G.log(SHOT, f"built {time.time() - t0:.1f}s")
    if a["package"]:
        G.save_package(SHOT, sc, FRAMES, "The step back", "CAM_shot09",
                       "Glacier set (intact bridge, no detour prints) + Rust (rust.blend) + phone (phone.blend, "
                       "hidden from frame 22: in the pocket). Feet baked per frame in world space.", est_s=60.0)
    G.run_outputs(SHOT, sc, FRAMES, a)
    G.log(SHOT, f"done {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

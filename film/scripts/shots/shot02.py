"""Shot 02 - Looks like snow (24 frames, 1.0 s, 24 fps). Owner: layout-glacier.

Storyboard v5: 28 mm rear three-quarter. The intact patch (the faint dip by the stone), the rolled flag on his
pack and the lit crest uphill in one frame. He checks the dip, looks uphill and reaches for the phone.

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot02.py -- --still 1,8,14,24 --res 480x270
    FILM_BL_HEAVY=1 film/scripts/bl -b --factory-startup -P film/scripts/shots/shot02.py -- --blocking
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot02.py -- --package

Continuity: shot 01 leaves Rust at (1.2, -1.0) facing +Y, rear (left) boot planted at (1.125, -1.22), the front
(right) crampon hovering over the near edge of the dip. Here the right foot comes down just behind where it
hovered (front foot pulled back from the patch), he leans in to read the snow, looks uphill, decides, and his
right hoof crosses to the chest pocket on his left (shot 03 follows the phone up out of that pocket).
Camera: on the same side as shot 01 (behind-right of Rust, the sun from camera right): Rust in the left third,
the stone centre, the dip right of the stone, the lit range uphill-left behind. Slow drift right + push in,
still moving at the cut.
"""
import bpy, sys, os, math, time
import numpy as np
from mathutils import Vector, Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glacier_common as G  # noqa: E402
from glacier_common import C, RP  # noqa: E402

SHOT, FRAMES = "02", 24
HD = G.HEAD_UP                     # facing +Y
LEFT_FOOT = (1.125, -1.215)        # planted (shot 01's rear boot)
RIGHT_HOVER = (1.275, -0.90)       # where the front foot is at the cut from 01 (pulled back a little)
RIGHT_LAND = (1.272, -0.985)
DIP = Vector((1.25, -0.30, 0.0))   # the faint sag he reads (near half of the bridge)
UPHILL = Vector((9.0, 3.5, 2.0))   # uphill-right: the lit slope toward the low sun


def mirror(d):
    return RP.sym(d)


# ----------------------------------------------------------------------------------------------------------
# poses (rig space: +X rot = bend forward; +Y on spine/neck/head turns to his left; hips loc = (left, up, fwd))
# ----------------------------------------------------------------------------------------------------------

ARMS_BAL = {'upper_arm.L': (-4, 0, 10), 'forearm.L': (18, 0, 0), 'hand.L': (8, 0, 0),
            'upper_arm.R': (14, 0, -10), 'forearm.R': (30, 0, 0), 'hand.R': (10, 0, 0),
            'pad_out.L': (8, 0, 0), 'pad_in.L': (8, 0, 0), 'pad_out.R': (12, 0, 0), 'pad_in.R': (12, 0, 0)}

P_SETTLE = dict(ARMS_BAL, **{      # f1: foot coming down behind the edge, weight still back, eyes on the edge
    'hips': {'loc': (0.006, 0.0, -0.016), 'rot': (2, 4, 0)}, 'spine': (5, -2, 0), 'chest': (6, -4, 0),
    'neck': (18, -4, 0), 'head': (24, -8, -3)})
P_BACK = dict(ARMS_BAL, **{        # f4: weight settles back onto the left foot, head still down
    'hips': {'loc': (0.008, -0.004, -0.020), 'rot': (1, 5, 0)}, 'spine': (4, -2, 0), 'chest': (4, -4, 0),
    'neck': (16, -5, 0), 'head': (22, -9, -3)})
P_CHECK = dict(ARMS_BAL, **{       # f8: leans in over the front foot, head forward/down, reading the dip (right half)
    'hips': {'loc': (-0.004, -0.006, 0.014), 'rot': (9, -3, 0)}, 'spine': (12, -2, 0), 'chest': (10, -3, 0),
    'neck': (18, -8, 0), 'head': (26, -16, 4),
    'upper_arm.R': (26, 0, -14), 'forearm.R': (40, 0, 0), 'upper_arm.L': (-8, 0, 12)})
P_CHECK2 = dict(P_CHECK, **{'neck': (16, -12, 0), 'head': (22, -24, 5), 'chest': (10, -6, 0)})
P_UP = dict(ARMS_BAL, **{          # f14: straightens, chin up, turns to look uphill-right toward the low sun
    'hips': {'loc': (0.0, 0.002, -0.004), 'rot': (0, -6, 0)}, 'spine': (-2, -8, 0), 'chest': (-6, -14, 0),
    'neck': (-8, -24, 0), 'head': (-12, -30, -5),
    'upper_arm.L': (0, 0, 7), 'forearm.L': (16, 0, 0), 'upper_arm.R': (6, 0, -7), 'forearm.R': (22, 0, 0)})
P_DECIDE = dict(P_UP, **{'head': (-8, -26, -2), 'neck': (-6, -22, 0), 'chest': (-3, -12, 0)})
P_REACH = {                         # f22: right hoof across to the chest pocket on his left, eyes still uphill
    'hips': {'loc': (0.003, 0.0, 0.0), 'rot': (2, 0, 0)}, 'spine': (4, -2, 0), 'chest': (4, 0, 0),
    'neck': (0, -18, 0), 'head': (-2, -22, -2),
    'upper_arm.L': (-2, 0, 8), 'forearm.L': (20, 0, 0), 'hand.L': (6, 0, 0),
    '_ik': {'R': {'pos': (0.22, -0.60, 2.78), 'pole': (-0.9, 0.6, 2.2)}},
    'pad_out.R': (24, 0, 0), 'pad_in.R': (30, 0, 0), 'pad_out_tip.R': (20, 0, 0), 'pad_in_tip.R': (24, 0, 0)}
P_REACH_GLANCE = dict(P_REACH, **{'neck': (8, -4, 0), 'head': (12, -2, 0), 'chest': (5, 4, 0)})


def animate(rig, ground):
    sc = bpy.context.scene
    # ---- body pose keys (Bezier), face, eyes
    keys = [
        (1, P_SETTLE, 'focused', 0.6, Vector((1.30, -0.72, 0.0))),
        (4, P_BACK, 'focused', 0.8, Vector((1.32, -0.55, 0.0))),
        (8, P_CHECK, 'focused', 1.0, DIP + Vector((0.25, 0.10, 0))),
        (11, P_CHECK2, 'focused', 1.0, DIP + Vector((0.85, 0.55, 0))),
        (14, P_UP, 'neutral', 1.0, UPHILL),
        (17, P_DECIDE, 'focused', 0.5, UPHILL + Vector((0.6, 0, -0.3))),
        (22, P_REACH, 'focused', 0.8, UPHILL + Vector((0.8, 0, -0.5))),
        (24, P_REACH_GLANCE, 'focused', 0.8, Vector((1.10, -0.95, 0.55))),
    ]
    RP.place(rig, (1.2, -1.09, 0.0), HD)
    for f, body, expr, ew, look in keys:
        with G.Unkeyed(rig):
            RP.pose(rig, body)
            RP.expression(rig, expr, ew)
            RP.look_at(rig, look)
            if f == 14:            # brows lift as he looks up the slope
                for s in ('.L', '.R'):
                    rig.pose.bones['brow_in' + s].location = (0, 0, 0.004)
                    rig.pose.bones['brow_out' + s].location = (0, 0, 0.003)
        G.key_body(rig, f)
    # quick blink on the big head move (lids close as the head comes up)
    G.key_blink(rig, (12, 13))
    # ears drag a couple of frames behind the head (overlap)
    G.key_ears(rig, [(1, -4, 0), (6, 4, 3), (10, 8, 5), (13, -8, -4), (16, 3, 1), (20, -2, 0), (24, 2, 1)])

    # ---- root + feet (world space, every frame)
    root = G.RootTrack([(1, 1.2, -1.095, 0.0, HD), (24, 1.2, -1.09, 0.0, HD)])
    lf = G.FootTrack('L').hold(1, FRAMES, *LEFT_FOOT, HD + 4.0)
    rf = (G.FootTrack('R')
          .hold(-2, -1, RIGHT_HOVER[0], RIGHT_HOVER[1] + 0.06, HD - 2.0)   # (virtual) where it hovered in 01
          .hold(4, FRAMES, *RIGHT_LAND, HD - 3.0, lift=0.05, apex=0.05, land_toe=(3, 8.0)))
    # frame 1 of the shot is 3/5 of the way down the swing that started in shot 01
    G.bake_root_and_feet(rig, sc, ground, root, {'L': lf, 'R': rf}, 1, FRAMES)


CAM_VARIANTS = {
    'v1': ((2.25, -2.35, 0.62), (0.55, 0.65, 0.35)),
    'v2': ((2.45, -2.0, 0.55), (0.45, 0.6, 0.30)),
    'v3': ((2.0, -2.4, 0.78), (0.6, 0.6, 0.18)),
    'v4': ((2.6, -1.9, 0.45), (0.5, 0.6, 0.35)),
    'f': ((2.62, -1.52, 0.52), (0.36, 0.52, 0.26)),
}


def camera(rig):
    """Rear 3/4 from his right (shot 01's side). Slow orbit toward his right side + push in, Rust held in the
    left third (aim rotated right of him), still moving at the cut."""
    lens = 28.0
    rust = Vector((1.2, -1.09, 0.42))
    off = Vector((1.40, -0.81, 0.03))
    keys = []
    for t, ang, dist, alpha in ((0.0, -3.0, 1.00, 15.5), (1.0, 4.0, 0.94, 14.0)):
        o = off.copy()
        o.rotate(Euler((0, 0, math.radians(ang))))
        cam = rust + Vector((o.x * dist, o.y * dist, o.z))
        f0 = Vector((rust.x - cam.x, rust.y - cam.y, 0)).normalized()
        f0.rotate(Euler((0, 0, -math.radians(alpha))))
        tgt = cam + f0 * 3.2 + Vector((0, 0, -0.13))
        keys.append((t, tuple(cam), tuple(tgt)))
    foc = G.focus_empty(rig, 'head', (0, 0.04, 0))
    return G.camera_track("CAM_shot02", lens, keys, 1, FRAMES, v0=0.8, v1=0.9, fstop=5.6, focus=foc)


def main():
    a = G.args()
    t0 = time.time()
    C.reset()
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, FRAMES
    G.load_set(detour_prints=False)
    G.set_sun()
    G.graze_light(6.0)              # the dip reads (snow-only grazing sun, see glacier_common.graze_light)
    ground = G.Ground()
    G.log(SHOT, f"set {time.time() - t0:.1f}s")
    rig = G.add_rust(a["fur"] or ('final' if a["package"] else 'none'))
    animate(rig, ground)
    camera(rig)
    sc.frame_set(1)
    G.log(SHOT, f"built {time.time() - t0:.1f}s")
    if a["package"]:
        G.save_package(SHOT, sc, FRAMES, "Looks like snow", "CAM_shot02",
                       "Glacier set (intact bridge) + Rust (rust.blend, appended) + phone in the pocket (not shown). "
                       "Rust animated on the rig (pose keys) + world-space feet baked per frame.",
                       est_s=60.0)
    G.run_outputs(SHOT, sc, FRAMES, a)
    G.log(SHOT, f"done {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

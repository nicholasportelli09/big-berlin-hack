"""Shot 08 · Possible snow bridge (hero insert): 96 frames, 65 mm, locked near-perpendicular, barely moving push.

The left hoof holds the phone from the left edge (front pad on the glass edge, rear pad behind). Screen
(Liquid Glass app, timing = the lead's animatic, film/scripts/shots/screen_tl.py tl_08): "Checking on this
phone..." (1-10), the red AVOID result card rises (11-16), result (17-34), "Show on map" pressed (35-38),
the camera sheet drops onto the map (39-53), the map with the numbered lines around the red "Possible
crevasse" marker holds to the end (54-96).

Build the cloud package (and optionally previews):
    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot08.py -- [--preview 1,32,44,96] [--pct 50]
Output: ~/summit-assets/film/remote/shot-08/{shot-08.blend, shot.json, seq/####.exr}
Screen timing: edit tl_08 in film/scripts/shots/screen_tl.py (one place).
"""
import bpy, math, os, sys, time
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402
import phone_screen as PS  # noqa: E402
import inserts as I  # noqa: E402

SHOT, FRAMES, SAMPLES = "08", 96, 512
SUN_ELEV = 16.0               # low raking sun (contract 12-16): relief, sparkle, blue shadows
SUN_AZ = (0.95, 0.30)          # toward the sun: camera right, a little behind the phone (screen stays shaded)
TILT = 35.0                    # camera looks down at the phone (deg below horizontal)
DIST0, DIST1 = 0.566, 0.553    # barely moving push (m)
EST_S = float(os.environ.get("SHOT08_EST_S", "45"))   # est. s/frame on one RTX 6000 Ada (OptiX, 512 spp)


def place_phone_and_camera(root):
    root.location = (0.0, 0.0, 0.80)
    root.rotation_euler = (math.radians(90 - TILT), 0.0, 0.0)
    bpy.context.view_layer.update()
    mw = root.matrix_world.copy()
    R = mw.to_3x3()
    xp, yp, zp = (R @ Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    centre = mw.translation
    look = centre - xp * 0.019 + yp * 0.002              # phone sits right of frame centre
    yaw = Matrix.Rotation(math.radians(2.5), 3, yp)       # near-perpendicular (a hair to the left)
    cam = C.camera("Cam08", focal=65.0, loc=look + yaw @ (zp * DIST0), target=look, fstop=6.3)
    cam.data.dof.focus_object = root
    cam.data.dof.aperture_blades = 7
    cam.data.dof.aperture_rotation = math.radians(12)
    # push: keyed along the view axis, eased
    for f, d in ((1, DIST0), (FRAMES, DIST1)):
        cam.location = look + yaw @ (zp * d)
        cam.keyframe_insert("location", frame=f)
    for fc in PS._fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.easing = 'AUTO'
    return cam


def build_env(cam):
    sun_rot = C.sun_rot_for_azimuth(*SUN_AZ)
    # near slope just behind the phone (rises away, falls toward the sun on the right): 1 cm grid, lumps
    g = I.snow_ground(center=(0.05, 1.05, 0.28), size=2.6, size_y=2.2, res=300, grad=(0.30, -0.46), seed=4,
                      amp=0.035, lumps=0.016, mid=0.032, name="SnowNear")
    I.snow_ground(center=(0.1, 4.0, 1.60), size=12.0, res=200, grad=(0.30, -0.46), seed=5, amp=0.12,
                  name="SnowFar")
    bpy.context.view_layer.update()
    rm = I.rock_material()
    rocks = [("RockA", (-0.40, 1.02, 0.0), (0.16, 0.12, 0.11), 11),     # top-left cluster (as the still)
             ("RockB", (-0.58, 1.14, 0.0), (0.22, 0.16, 0.15), 12),
             ("RockC", (-0.24, 1.10, 0.0), (0.07, 0.06, 0.05), 13),
             ("RockD", (-0.46, 0.76, 0.0), (0.04, 0.035, 0.03), 14),
             ("RockE", (-0.33, 0.69, 0.0), (0.025, 0.02, 0.018), 15),
             ("RockF", (0.36, 1.13, 0.0), (0.13, 0.10, 0.09), 16)]    # warm-lit corner rock, top right
    for name, loc, size, seed in rocks:
        I.rock(name, loc, size, seed, rm, ground=g)
    I.reflection_proxy(cam)
    return sun_rot


def build():
    t0 = time.time()
    sc = C.reset()
    I.final_cycles(sc, FRAMES, SAMPLES)
    sun_rot = C.sun_rot_for_azimuth(*SUN_AZ)
    C.world_sky(SUN_ELEV, sun_rot)
    C.sun_lamp(SUN_ELEV, sun_rot, strength=45.0)
    root = I.append_phone(("HoofL",))
    cam = place_phone_and_camera(root)
    build_env(cam)
    # screen: graded, timed sequence next to the package (//seq/)
    pkg = os.path.join(I.REMOTE, f"shot-{SHOT}")
    seq = os.path.join(pkg, "seq")
    man = os.path.join(seq, "manifest.json")
    if "--keep-seq" not in sys.argv or not os.path.exists(man):
        man = I.build_screen(SHOT, FRAMES, I.tl_08, pkg)
    PS.set_manifest(man)
    sc.frame_set(1)
    notes = ("Hero phone insert. Locked 65 mm near-perpendicular, 1.3 cm push. Screen = graded real-app "
             "sequence //seq (scene-linear EXR, already compensated for AgX MHC at exposure -3; do not "
             "re-grade). UI motion blur is baked into the sequence (180-degree shutter).")
    path = I.save_package(SHOT, FRAMES, SAMPLES, notes, vram_gb=2.5, est_s=EST_S)
    print(f"TIME build {time.time() - t0:.1f}s")
    return path


def previews(frames, pct=50, samples=32, tag="v1", crop=None):
    sc = bpy.context.scene
    I.preview_cycles(sc, res=(int(1920 * pct / 100), int(1080 * pct / 100)), samples=samples)
    if crop:                               # (x0, y0, x1, y1) fractions, y bottom-up; full-res detail check
        sc.render.resolution_percentage = 100
        sc.render.use_border = True
        sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_min_y, sc.render.border_max_x, sc.render.border_max_y = crop
    out = []
    for f in frames:
        sc.frame_set(f)
        p = os.path.join(C.PREVIEWS, "phone", f"shot08_{tag}_f{f:04d}.png")
        t0 = time.time()
        C.render_still(p)
        print(f"TIME frame {f}: {time.time() - t0:.1f}s -> {p}")
        out.append(p)
    return out


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build()
    if "--preview" in argv:
        fr = [int(x) for x in argv[argv.index("--preview") + 1].split(",")]
        pct = int(argv[argv.index("--pct") + 1]) if "--pct" in argv else 50
        tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "v1"
        crop = [float(x) for x in argv[argv.index("--crop") + 1].split(",")] if "--crop" in argv else None
        spp = int(argv[argv.index("--spp") + 1]) if "--spp" in argv else 32
        previews(fr, pct=pct, tag=tag, crop=crop, samples=spp)

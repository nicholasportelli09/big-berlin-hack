"""Shot 10 - the bridge gives way (60 frames, 40 mm). World-builder lane.

Build the self-contained cloud package (appends the glacier set, bakes nothing new: the collapse is already
keyframed in glacier.blend), then optionally render a low-res blocking playblast from that package:

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot10.py            # -> remote/shot-10/
    film/scripts/bl -b ~/summit-assets/film/remote/shot-10/shot-10.blend -P film/scripts/shots/shot10.py \
        -- --blocking [--spp 10] [--res 960]                                       # -> renders/blocking/shot-10/

Rust: a 0.84 m orange capsule placeholder (walks away uphill, stops). Swap for the real Rust when
film/scripts/lib/rust_pose.py exists (see LAYOUT.md, marks for shot 10).
"""
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, os.path.join(HERE, "..", "assets"))
import common as C  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FRAMES = 60
PKG_DIR = os.path.join(C.ASSETS, "remote", "shot-10")
PKG = os.path.join(PKG_DIR, "shot-10.blend")
BLOCK_DIR = os.path.join(C.ASSETS, "renders", "blocking", "shot-10")
GLACIER = os.path.join(C.BLEND, "glacier.blend")

# camera: low (1.2 m), across the patch; slow push-in + drift right, rumble when the lip drops
CAM_KEYS = [  # frame, location, target
    (1, (-0.36, -3.78, 1.24), (1.80, 0.78, 0.36)),
    (60, (-0.12, -3.22, 1.18), (1.86, 0.82, 0.28)),
]
RUST_PATH = [(1, (3.92, 0.92)), (36, (3.99, 1.78))]       # walks uphill, stops ~2.5 m clear of the hole


def arg(name, default):
    if name in ARGS:
        return type(default)(ARGS[ARGS.index(name) + 1])
    return default


def ease(t):
    return t * t * (3 - 2 * t)


def ground_z(x, y):
    import glacier as G
    z = G.ground_height(np.array(x), np.array(y)) + G.prints_dz(np.array([x]), np.array([y]), G._steps(G.DETOUR, 0.29, 0.08))
    return float(np.ravel(z)[0])


def build():
    C.reset()
    sc = bpy.context.scene
    with bpy.data.libraries.load(GLACIER, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("Glacier", "Crevasse", "Bridge", "GlacierBG")]
        dst.worlds = [w for w in src.worlds if w == "WK_GlacierSky"]
    for c in dst.collections:
        sc.collection.children.link(c)
    sc.world = dst.worlds[0]
    # the detour has happened: show the footprint variant
    bpy.data.objects["Snow_DetourPrints"].hide_render = False
    bpy.data.objects["Snow_DetourPrints"].hide_viewport = False
    bpy.data.objects["Snow_DetourClean"].hide_render = True
    bpy.data.objects["Snow_DetourClean"].hide_viewport = True
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.fps = 24

    # Rust placeholder (capsule, origin on the crampon plane)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.17)
    for v in bm.verts:
        v.co.z = v.co.z + (0.67 if v.co.z > 0 else 0.17)
    me = bpy.data.meshes.new("RustPlaceholder")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(C.new_material("RustPlaceholderMat", "#A75434", rough=0.7))
    rust = bpy.data.objects.new("RustPlaceholder", me)
    coll = bpy.data.collections.new("Shot10Rust")
    sc.collection.children.link(coll)
    coll.objects.link(rust)
    (f0, p0), (f1, p1) = RUST_PATH
    for f in range(f0, FRAMES + 1, 3):
        t = ease(min(1.0, (f - f0) / (f1 - f0)))
        x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
        rust.location = (x, y, ground_z(x, y))
        rust.keyframe_insert('location', frame=f)

    # camera with a gentle push and a decaying rumble from the collapse
    cd = bpy.data.cameras.new("CAM_shot10")
    cd.lens = 40.0
    cd.sensor_width = 36.0
    cd.clip_start, cd.clip_end = 0.05, 120000.0
    cam = bpy.data.objects.new("CAM_shot10", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    (fa, la, ta), (fb, lb, tb) = CAM_KEYS
    rng = np.random.default_rng(10)
    ph = rng.uniform(0, 6.28, 6)
    for f in range(1, FRAMES + 1):
        t = ease((f - fa) / (fb - fa))
        loc = Vector(la).lerp(Vector(lb), t)
        tgt = Vector(ta).lerp(Vector(tb), t)
        a = 0.0 if f < 8 else 0.012 * math.exp(-(f - 8) / 9.0)
        sec = f / 24.0
        loc += Vector((a * math.sin(sec * 21 + ph[0]), a * 0.6 * math.sin(sec * 17 + ph[1]),
                       a * 0.8 * math.sin(sec * 25 + ph[2])))
        cam.location = loc
        C.look_at(cam, tgt, roll_deg=a * 25 * math.sin(sec * 19 + ph[3]))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)

    # final render settings (cloud: Cycles + OptiX)
    C.setup_render(engine="CYCLES", res=(1920, 1080), samples=256)
    cy = sc.cycles
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.max_bounces = 10
    cy.diffuse_bounces = 4
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.volume_bounces = 2
    cy.transparent_max_bounces = 16
    cy.volume_step_rate = 1.0
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.filepath = "//frames/####"
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    sc.frame_set(1)

    os.makedirs(PKG_DIR, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=PKG, compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=PKG, compress=True)
    info = {
        "shot": "10", "frames": FRAMES, "fps": 24, "resolution": [1920, 1080], "engine": "CYCLES",
        "samples": 256, "adaptive_threshold": 0.01, "denoise": "OIDN or OptiX", "motion_blur": 0.5,
        "est_vram_gb": 4.5, "output": "//frames/####.png",
        "notes": "Glacier set appended (no libraries), collapse baked to keyframes (50 slabs), powder = 13 "
                 "small Cycles volumes, falling grains = geometry nodes driven by the frame (no cache). "
                 "Terrain 2.9 M verts + ground 0.64 M + cloud deck 0.35 M. Rust is a placeholder capsule.",
    }
    json.dump(info, open(os.path.join(PKG_DIR, "shot.json"), "w"), indent=2)
    print("[shot10] package", PKG, flush=True)


def blocking():
    sc = bpy.context.scene
    spp = arg("--spp", 10)
    res = arg("--res", 960)
    sc.render.resolution_x, sc.render.resolution_y = res, res * 9 // 16
    sc.render.resolution_percentage = 100
    cy = sc.cycles
    cy.samples = spp
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.05
    cy.max_bounces = 6
    cy.volume_bounces = 1
    cy.volume_step_rate = 2.0
    sc.render.use_motion_blur = False
    os.makedirs(BLOCK_DIR, exist_ok=True)
    f0 = arg("--from", 1)
    f1 = arg("--to", FRAMES)
    for f in range(f0, f1 + 1):
        t0 = time.time()
        sc.frame_set(f)
        sc.render.filepath = os.path.join(BLOCK_DIR, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[shot10] blocking frame {f} {time.time() - t0:.1f}s", flush=True)


if "--blocking" in ARGS:
    blocking()
else:
    build()

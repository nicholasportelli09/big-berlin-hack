"""Shot 14 - SUMMIT (60 frames, 24 mm): continue the pullback from 13 and settle; tiny crest, Rust and the
flag at the bottom, the Matterhorn right, clean sky in the upper half for the end card. World-builder lane.

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot14.py            # -> remote/shot-14/
    film/scripts/bl -b ~/summit-assets/film/remote/shot-14/shot-14.blend -P film/scripts/shots/shot14.py \
        -- --blocking [--spp 10] [--res 960]                                       # -> renders/blocking/shot-14/

Rust: the real rig if film/scripts/lib/rust_pose.py + rust.blend load, else a 0.84 m capsule. Flag: the
gear.blend Pennant (baked wind shape keys) if present, else a simple pole + swallowtail.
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
PKG_DIR = os.path.join(C.ASSETS, "remote", "shot-14")
PKG = os.path.join(PKG_DIR, "shot-14.blend")
BLOCK_DIR = os.path.join(C.ASSETS, "renders", "blocking", "shot-14")
CREST = os.path.join(C.BLEND, "crest.blend")
GEAR = os.path.join(C.BLEND, "gear.blend")
FLAG = (0.50, 0.06)                 # crest.FLAG_XY (layout-crest)

# camera: back and up along -Y, easing out (it still drifts at the last frame)
CAM_KEYS = [(1, (-0.15, -6.2, 1.75), (0.25, 6.0, 0.95)),
            (60, (-0.25, -9.4, 2.55), (0.25, 6.0, 1.55))]


def arg(name, default):
    if name in ARGS:
        return type(default)(ARGS[ARGS.index(name) + 1])
    return default


def ease_out(t):
    return 1 - (1 - t) ** 2.2


def ground_obj():
    return bpy.data.objects["Crest_Snow"]


def surface_z(x, y):
    g = ground_obj()
    inv = g.matrix_world.inverted()
    ok, loc, n, _ = g.ray_cast(inv @ Vector((x, y, 50.0)), inv.to_3x3() @ Vector((0, 0, -1)))
    return (g.matrix_world @ loc).z if ok else 0.0


def add_rust(sc):
    """Real Rust (rust_pose): standing on the summit pad facing the camera, relaxed after the bleat."""
    try:
        import rust_pose as RP
        rig = RP.append_rust()
        RP.set_fur(rig, 'final')
        g = ground_obj()
        RP.place(rig, (0.0, 0.0, surface_z(0.0, 0.0)), heading=0)      # facing -Y (the camera)
        RP.pose(rig, 'stand')
        RP.expression(rig, 'smile')
        RP.look_at(rig, (0.0, -8.0, 1.6))
        RP.plant_feet(rig, g)
        RP.key(rig, 1)
        RP.blink(rig, 26)
        RP.look_at(rig, (0.6, -9.0, 2.2))
        RP.expression(rig, 'relieved', weight=0.5)
        RP.plant_feet(rig, g)
        RP.key(rig, 60)
        print("[shot14] real Rust in", flush=True)
        return rig
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("[shot14] Rust rig not used:", e, flush=True)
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
    ob = bpy.data.objects.new("RustPlaceholder", me)
    sc.collection.objects.link(ob)
    ob.location = (0.0, 0.0, surface_z(0.0, 0.0))
    return ob


def add_flag(sc):
    z = surface_z(*FLAG)
    if os.path.exists(GEAR):
        try:
            with bpy.data.libraries.load(GEAR, link=False) as (src, dst):
                dst.collections = [c for c in src.collections if c == "Pennant"]
            coll = dst.collections[0]
            sc.collection.children.link(coll)
            pole = bpy.data.objects["Pennant"]
            pole.location = (FLAG[0], FLAG[1], z - 0.11)
            pole.rotation_euler = (0.0, 0.0, math.radians(-8))        # flies toward +X (camera right)
            flag = bpy.data.objects.get("Pennant.Flag")
            if flag is not None:
                import gear as G
                G.pennant_wind_keys(flag, [(1, 130), (FRAMES, 130 + FRAMES - 1)])
            print("[shot14] pennant in", flush=True)
            return pole
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("[shot14] gear pennant not used:", e)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.009, radius2=0.008, depth=0.9)
    me = bpy.data.meshes.new("FlagPole")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(C.new_material("PoleMat", "#3A3028", rough=0.6))
    pole = bpy.data.objects.new("FlagPole", me)
    sc.collection.objects.link(pole)
    pole.location = (FLAG[0], FLAG[1], z + 0.34)
    return pole


def build():
    C.reset()
    sc = bpy.context.scene
    with bpy.data.libraries.load(CREST, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("Crest", "Clouds", "CrestBG")]
        dst.worlds = [w for w in src.worlds if w == "WK_CrestSky"]
    for c in dst.collections:
        sc.collection.children.link(c)
    sc.world = dst.worlds[0]
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.render.fps = 24
    add_rust(sc)
    add_flag(sc)
    cd = bpy.data.cameras.new("CAM_shot14")
    cd.lens = 24.0
    cd.sensor_width = 36.0
    cd.clip_start, cd.clip_end = 0.05, 150000.0
    cam = bpy.data.objects.new("CAM_shot14", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    (fa, la, ta), (fb, lb, tb) = CAM_KEYS
    for f in range(1, FRAMES + 1):
        t = ease_out((f - fa) / (fb - fa))
        cam.location = Vector(la).lerp(Vector(lb), t)
        C.look_at(cam, Vector(ta).lerp(Vector(tb), t))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    C.setup_render(engine="CYCLES", res=(1920, 1080), samples=256)
    cy = sc.cycles
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.max_bounces = 10
    cy.volume_bounces = 2
    cy.transparent_max_bounces = 16
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_persistent_data = False
    sc.render.filepath = "//frames/####"
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.frame_set(1)
    os.makedirs(PKG_DIR, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=PKG, compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=PKG, compress=True)
    json.dump({"shot": "14", "frames": FRAMES, "fps": 24, "resolution": [1920, 1080], "engine": "CYCLES",
               "samples": 256, "adaptive_threshold": 0.01, "motion_blur": 0.5, "est_vram_gb": 5.0,
               "output": "//frames/####.png",
               "notes": "Crest set + sea of clouds (random-walk SSS deck) + real Zermatt terrain appended (no "
                        "libraries). End card text is added in the cut (keep the upper half clean)."},
              open(os.path.join(PKG_DIR, "shot.json"), "w"), indent=2)
    print("[shot14] package", PKG, flush=True)


def blocking():
    sc = bpy.context.scene
    rig = bpy.data.objects.get("Rust_rig")
    if rig is not None:
        try:
            import rust_pose as RP
            RP.set_fur(rig, arg("--fur", "preview"))
        except Exception as e:
            print("[shot14] fur", e)
    spp = arg("--spp", 10)
    res = arg("--res", 960)
    sc.render.resolution_x, sc.render.resolution_y = res, res * 9 // 16
    sc.render.resolution_percentage = 100
    cy = sc.cycles
    cy.samples = spp
    cy.adaptive_threshold = 0.05
    cy.max_bounces = 6
    cy.volume_bounces = 1
    sc.render.use_motion_blur = False
    os.makedirs(BLOCK_DIR, exist_ok=True)
    for f in range(arg("--from", 1), arg("--to", FRAMES) + 1, arg("--step", 1)):
        t0 = time.time()
        sc.frame_set(f)
        sc.render.filepath = os.path.join(BLOCK_DIR, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[shot14] blocking frame {f} {time.time() - t0:.1f}s", flush=True)


if "--blocking" in ARGS:
    blocking()
else:
    build()

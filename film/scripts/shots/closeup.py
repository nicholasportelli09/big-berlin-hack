"""Phone close-ups with Rust's face (shots 03, 04, 06): 65 mm near-frontal, phone frame-right with the screen to
camera, Rust frame-left looking at it, left hoof holding the phone's left edge, right pad pressing the shot's
button on its contact frames (03 send 15-16, 04 Try again 18-19, 06 camera button 27-28). Screens are the lead's
per-frame sequences (~/summit-assets/film/ui-cloud/<shot>), graded through phone_screen.

    film/scripts/bl -b --factory-startup -P film/scripts/shots/closeup.py -- 06 [--keep-seq] [--preview 1,27 --pct 50]
Output: ~/summit-assets/film/remote/shot-XX/{shot-XX.blend, shot.json, seq/}
"""
import bpy, math, os, sys, time
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402
import phone_screen as PS  # noqa: E402
import inserts as I  # noqa: E402
import screen_tl as T  # noqa: E402

SAMPLES = 512
RUST_POS = Vector((1.2, -1.0, 0.0))
FACING = Vector((-0.30, 0.95, 0.0)).normalized()        # uphill, a little toward the stone
SHOTS = {
    # frames, camera push (fraction of distance) + vertical drift (m), expression, mood notes
    "03": dict(frames=36, push=0.05, drift=0.010, expr="focused", note="Cloud Assistant: typing, send 15, spinner"),
    "04": dict(frames=48, push=0.06, drift=0.000, expr="focused", note="error, Try again 18-19, spinner, same error"),
    "06": dict(frames=36, push=-0.04, drift=-0.020, expr="smile", note="app switch, SUMMIT home, camera tap 27"),
}
SHUTTER_PX = (603, 2362)                    # where HoofR was built in phone.blend (shot 07 shutter)


def px_to_mm(px):
    return Vector(((px[0] / 1206 - 0.5) * 73.25, (0.5 - px[1] / 2622) * 159.25, 0.0))


def layout():
    f = FACING
    left = Vector((-f.y, f.x, 0.0))
    up = Vector((0, 0, 1))
    eyes = RUST_POS + f * 0.10 + up * 0.72
    phone = eyes + f * 0.17 + left * 0.20 + up * (-0.025)
    n = (f + left * 0.22).normalized()
    cam = phone + n * 0.63 + up * 0.03 + left * (-0.045)
    return f, left, eyes, phone, n, cam


def place_phone(root, phone, n):
    up = Vector((0, 0, 1))
    x = up.cross(n).normalized()
    y = n.cross(x)
    root.location = phone
    root.rotation_mode = 'QUATERNION'
    root.rotation_quaternion = Matrix((x, y, n)).transposed().to_quaternion()
    bpy.context.view_layer.update()


def retarget_tap(sid, frames):
    """Move HoofR so its built contact (shot-07 shutter) lands on this shot's button, then key the reach:
    hover/typing before, press on the contact frames (root pushed 1.6 mm + shape key), lift after."""
    tap = T.TAPS[sid]
    root = bpy.data.objects["HoofR_Root"]
    mitt = bpy.data.objects["HoofR_Mitt"]
    delta = (px_to_mm(tap["px"]) - px_to_mm(SHUTTER_PX)) * 0.001
    rest = root.location + delta
    away = Vector((0.012, -0.026, 0.034))
    push = Vector((0, 0, -0.0016))
    c0, c1 = tap["frames"]
    keys = [(1, away * 0.55), (c0 - 6, away * 0.40), (c0 - 2, away * 0.08), (c0 - 1, away * 0.02),
            (c0, push), (c1, push), (c1 + 2, away * 0.12), (c1 + 7, away * 0.45), (frames, away * 0.6)]
    if sid == "03":           # little typing pecks before the send
        keys = [(1, away * 0.10), (3, away * 0.02), (5, away * 0.12), (7, away * 0.03), (9, away * 0.14),
                (11, away * 0.04), (13, away * 0.10)] + keys[3:]
    for fr, off in keys:
        root.location = rest + off
        root.keyframe_insert("location", frame=fr)
    sk = mitt.data.shape_keys.key_blocks["press"]
    for fr, v in ((c0 - 1, 0.0), (c0, 1.0), (c1, 1.0), (c1 + 1, 0.0)):
        sk.value = v
        sk.keyframe_insert("value", frame=fr)
    for ob in (root, mitt.data.shape_keys):
        for fc in PS._fcurves(ob.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


def add_rust(eyes, phone, expr, frames):
    try:
        import rust_pose as RP
        rig = RP.append_rust()
        heading = math.degrees(math.atan2(FACING.x, -FACING.y))
        RP.place(rig, RUST_POS, heading=heading)
        try:
            RP.pose(rig, "phone_hold")
        except Exception as e:
            print("RUST pose fallback:", e)
        for nm, fr in ((expr, 1), (expr, frames)):
            try:
                RP.expression(rig, nm)
            except Exception as e:
                print("RUST expression fallback:", e)
        try:
            RP.look_at(rig, phone)
        except Exception as e:
            print("RUST look fallback:", e)
        for o in bpy.data.objects:            # Rust's own mitts: the insert hooves carry the contact
            if o.name.lower().startswith("rust_mitt"):
                o.hide_render = True
                o.hide_viewport = True
        try:
            RP.set_fur(rig, 'preview')
        except Exception:
            pass
        RP.key(rig, 1)
        try:
            RP.blink(rig, max(6, frames // 2))
        except Exception:
            pass
        print("RUST appended", rig.name)
        return rig
    except Exception as e:
        print("RUST placeholder:", e)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.10, location=eyes - FACING * 0.05)
        h = bpy.context.object
        h.name = "RustHeadPlaceholder"
        h.data.materials.append(C.new_material("PlaceholderFur", "#E8DCC8", rough=0.7))
        bpy.ops.object.shade_smooth()
        return None


def camera_rig(cam_pos, phone, eyes, frames, push, drift):
    # frame: phone right of centre, Rust's face left -> aim between them, biased to the phone; the whole
    # handset stays in frame (03's typing field and send button sit at the very bottom of the screen)
    target = phone.lerp(eyes, 0.36)
    target.z = phone.z + 0.004
    cam = C.camera("CamCU", focal=65.0, loc=cam_pos, target=target, fstop=4.5)
    cam.data.dof.focus_object = bpy.data.objects["Phone_Root"]
    cam.data.dof.aperture_blades = 7
    d = target - cam_pos
    for fr, k, dz in ((1, 0.0, 0.0), (frames, push, drift)):
        cam.location = cam_pos + d * k + Vector((0, 0, dz))
        cam.keyframe_insert("location", frame=fr)
    for fc in PS._fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
    return cam


def build(sid):
    cfg = SHOTS[sid]
    frames = cfg["frames"]
    t0 = time.time()
    sc = C.reset()
    I.final_cycles(sc, frames, SAMPLES)
    f, left, eyes, phone, n, cam_pos = layout()
    sun_h = (left * 0.95 + f * 0.30).normalized()          # camera right, low, warm
    sun_rot = C.sun_rot_for_azimuth(sun_h.x, sun_h.y)
    C.world_sky(14.0, sun_rot)
    C.sun_lamp(14.0, sun_rot, strength=45.0)
    root = I.append_phone(("HoofL", "HoofR"))
    place_phone(root, phone, n)
    retarget_tap(sid, frames)
    camera_rig(cam_pos, phone, eyes, frames, cfg["push"], cfg["drift"])
    g = I.snow_ground(center=(1.2, -2.5, 0.0), size=14.0, res=280, tilt_to=(0.0, 1.0), tilt_deg=6.0, seed=13,
                      amp=0.08)
    bpy.context.view_layer.update()
    rm = I.rock_material()
    back = -f
    side = Vector((back.y, -back.x, 0))
    for k, (a, b, size) in enumerate(((2.2, -1.3, 0.35), (3.4, 1.5, 0.5), (5.0, -2.6, 0.7), (1.6, 0.9, 0.18))):
        p = RUST_POS + back * a + side * b
        I.rock(f"RockCU{k}", (p.x, p.y, 0.0), (size, size * 0.75, size * 0.7), 40 + k, rm, ground=g)
    import shot07
    shot07.mountains(back.normalized(), dist=1100.0)
    add_rust(eyes, phone, cfg["expr"], frames)
    pkg = os.path.join(I.REMOTE, f"shot-{sid}")
    man = os.path.join(pkg, "seq", "manifest.json")
    if "--keep-seq" not in sys.argv or not os.path.exists(man):
        man = T.build_screen_files(sid, frames, pkg)
    PS.set_manifest(man)
    sc.frame_set(1)
    path = I.save_package(sid, frames, SAMPLES, "Phone close-up with Rust: " + cfg["note"] +
                          ". Screen = graded //seq (do not re-grade).", vram_gb=3.5, est_s=45.0)
    print(f"TIME build {time.time() - t0:.1f}s")
    return path


def previews(sid, frames, pct=50, samples=24, tag="v1"):
    sc = bpy.context.scene
    I.preview_cycles(sc, res=(int(1920 * pct / 100), int(1080 * pct / 100)), samples=samples)
    for fr in frames:
        sc.frame_set(fr)
        p = os.path.join(C.PREVIEWS, "phone", f"shot{sid}_{tag}_f{fr:04d}.png")
        t0 = time.time()
        C.render_still(p)
        print(f"TIME frame {fr}: {time.time() - t0:.1f}s -> {p}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sid = argv[0]
    build(sid)
    if "--preview" in argv:
        fr = [int(x) for x in argv[argv.index("--preview") + 1].split(",")]
        pct = int(argv[argv.index("--pct") + 1]) if "--pct" in argv else 50
        tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "v1"
        previews(sid, fr, pct=pct, tag=tag)

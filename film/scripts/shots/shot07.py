"""Shot 07 · Photograph the dip: 36 frames, 65 mm over the hoof, slow push, cut on the offline check.

Rust (head soft on the left) holds the phone up toward the patch by the stone; the right pad presses the round
shutter on frames 13-14 (2-frame contact, tip squash), the screen blinks (x0.62, x0.86), the captured frame holds
with the pressed shutter, then "Checking on this phone..." (frames 29-36). Screen timing = the lead's animatic
(film/scripts/shots/screen_tl.py tl_07).

    film/scripts/bl -b --factory-startup -P film/scripts/shots/shot07.py -- [--keep-seq] [--preview 1,13,30 --pct 50]
Output: ~/summit-assets/film/remote/shot-07/{shot-07.blend, shot.json, seq/}
"""
import bpy, math, os, sys, time
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402
import phone_screen as PS  # noqa: E402
import inserts as I  # noqa: E402

SHOT, FRAMES, SAMPLES = "07", 36, 512
SUN_ELEV = 14.0
SUN_AZ = (0.94, 0.33)
RUST_POS = Vector((1.2, -1.0, 0.0))          # glacier layout: Rust stops short of the bridge
STONE = Vector((0.0, 0.0, 0.0))
CONTACT = (13, 14)                           # pad on the shutter (scene frames)


def facing_heading(d):
    """rust_pose heading (deg) so that Rust faces horizontal direction d (0 = facing -Y)."""
    return math.degrees(math.atan2(d.x, -d.y))


def layout(eyes, f):
    """From Rust's real eye position: phone ~15 cm ahead and 8 cm below the eyes; camera over his right
    shoulder so his head sits ~13 cm left of the line of sight (soft, frame-left), 0.48 m from the phone."""
    up = Vector((0, 0, 1))
    left = Vector((-f.y, f.x, 0))
    phone = eyes + f * 0.155 + left * 0.01 - up * 0.075
    head = eyes - f * 0.07 - up * 0.01
    w = phone - head
    w.z = 0
    a = (Matrix.Rotation(math.radians(63.0), 3, 'Z') @ w.normalized())
    cam = phone - a * 0.76 + up * 0.075
    return phone, cam, head


def place_phone(root, eyes, phone, cam):
    """Screen between his eyes and the lens (a gentle cheat so the UI reads in the insert)."""
    n = ((eyes - phone).normalized() * 0.3 + (cam - phone).normalized() * 0.7).normalized()
    up = Vector((0, 0, 1))
    x = up.cross(n).normalized()
    y = n.cross(x)
    root.location = phone
    root.rotation_mode = 'QUATERNION'
    root.rotation_quaternion = Matrix((x, y, n)).transposed().to_quaternion()
    bpy.context.view_layer.update()


def camera_rig(cam_pos, phone, f, head=None):
    look = phone + Vector((0, 0, -0.004))
    if head is not None:                       # phone right of centre, Rust's head soft on the left
        look = look.lerp(head, 0.34)
        look.z = phone.z - 0.004
    cam = C.camera("Cam07", focal=65.0, loc=cam_pos, target=look, fstop=4.0)
    cam.data.dof.focus_object = bpy.data.objects["Phone_Root"]
    cam.data.dof.aperture_blades = 7
    # slow push toward the viewfinder, still moving at the cut
    d = (look - cam_pos)
    for fr, k in ((1, 0.0), (FRAMES, 0.06)):
        cam.location = cam_pos + d * k
        cam.keyframe_insert("location", frame=fr)
    for fc in PS._fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
    return cam


def animate_tap():
    """HoofR_Root rests AT contact. Approach from below-right/front, press 13-14, lift and drift back."""
    root = bpy.data.objects["HoofR_Root"]
    mitt = bpy.data.objects["HoofR_Mitt"]
    rest = root.location.copy()               # phone space (m)
    away = Vector((0.010, -0.022, 0.030))     # 3 cm off the glass, a bit lower-right
    push = Vector((0, 0, -0.0016))
    keys = [(1, away * 1.0), (6, away * 0.75), (11, away * 0.18), (12, away * 0.05), (13, push), (14, push),
            (16, away * 0.10), (21, away * 0.45), (FRAMES, away * 0.65)]
    for fr, off in keys:
        root.location = rest + off
        root.keyframe_insert("location", frame=fr)
    sk = mitt.data.shape_keys.key_blocks["press"]
    for fr, v in ((12, 0.0), (13, 1.0), (14, 1.0), (15, 0.0)):
        sk.value = v
        sk.keyframe_insert("value", frame=fr)
    for ob in (root, mitt.data.shape_keys):
        for fc in PS._fcurves(ob.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


def add_rust(f):
    """Rust from rust.blend in his phone_tap pose, facing the patch; his own mitts hidden (the insert hooves
    carry the contact). Returns (rig or None, eyes world)."""
    try:
        import rust_pose as RP
        rig = RP.append_rust()
        RP.place(rig, RUST_POS, heading=facing_heading(f))
        try:
            RP.pose(rig, "phone_tap")
        except Exception as e:
            print("RUST pose fallback:", e)
        try:
            RP.expression(rig, "focused")
        except Exception as e:
            print("RUST expression fallback:", e)
        for o in bpy.data.objects:            # Rust's own mitts: the insert hooves carry the contact
            if o.name.lower().startswith("rust_mitt"):
                o.hide_render = True
                o.hide_viewport = True
        try:
            RP.set_fur(rig, 'preview')
        except Exception:
            pass
        bpy.context.view_layer.update()
        eyes = RP.eyes_world(rig)
        print("RUST appended", rig.name, "eyes", tuple(round(v, 3) for v in eyes))
        return rig, eyes
    except Exception as e:
        print("RUST placeholder:", e)
        eyes = RUST_POS + f * 0.12 + Vector((0, 0, 0.75))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.11, location=eyes - f * 0.07)
        h = bpy.context.object
        h.name = "RustHeadPlaceholder"
        h.data.materials.append(C.new_material("PlaceholderFur", "#E8DCC8", rough=0.7))
        bpy.ops.object.shade_smooth()
        return None, eyes


def mountains(center_dir, dist=1600.0):
    """Soft distant ridge (only ever seen through heavy defocus): displaced strip with snow above ~40 %."""
    import numpy as np
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=220, y_subdivisions=40, size=1.0)
    m = bpy.context.object
    m.name = "FarRidge"
    me = m.data
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    u, v = co[:, 0] + 0.5, co[:, 1] + 0.5
    rng = np.random.default_rng(5)
    h = np.zeros_like(u)
    for k in range(6):
        fr = (2 + k * 3) * rng.uniform(0.7, 1.3)
        h += np.abs(np.sin(u * fr * math.pi + rng.uniform(0, 6))) ** 1.5 / (1.6 ** k)
    h = 0.35 + 0.65 * h / h.max()
    width, height, depth = 2400.0, 420.0, 300.0
    side = Vector((center_dir.y, -center_dir.x, 0))
    base = RUST_POS + center_dir * dist
    pts = []
    for i in range(len(u)):
        p = base + side * ((u[i] - 0.5) * width) + center_dir * (v[i] * depth) + Vector((0, 0, h[i] * height * (1 - 0.7 * v[i]) - 60))
        pts.append(p)
    co = np.array([p[:] for p in pts])
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    mat = bpy.data.materials.new("FarRidge")
    mat.use_nodes = True
    nt = mat.node_tree
    p = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")              # snow on everything but the steepest faces
    mr.inputs["From Min"].default_value = 0.05
    mr.inputs["From Max"].default_value = 0.30
    nt.links.new(sep.outputs[2], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs["A"].default_value = C.rgba("#8A93A3")
    mix.inputs["B"].default_value = C.rgba("#F3F6FA")
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.8
    # aerial perspective: add a pale blue haze glow (km away, seen only through heavy defocus)
    em = nt.nodes.new("ShaderNodeMix")
    em.data_type = 'RGBA'
    em.inputs["Factor"].default_value = 1.0
    em.inputs["A"].default_value = C.rgba("#9FB6D6")
    em.inputs["B"].default_value = C.rgba("#9FB6D6")
    nt.links.new(em.outputs["Result"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 3.2
    m.data.materials.append(mat)
    return m


def far_snow(size=4000.0):
    """Big low-res snowfield under the detailed ground so the horizon band is snow, not sky-texture ground."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, -0.06))
    p = bpy.context.object
    p.name = "FarSnow"
    p.data.materials.append(bpy.data.materials.get("Snow") or I.snow_material())
    return p


def stone(loc):
    rm = I.rock_material()
    ob = I.rock("Stone", (loc.x, loc.y, 0.0), (0.16, 0.13, 0.14), 21, rm, bury=0.35)
    return ob


def build():
    t0 = time.time()
    sc = C.reset()
    I.final_cycles(sc, FRAMES, SAMPLES)
    sun_rot = C.sun_rot_for_azimuth(*SUN_AZ)
    C.world_sky(SUN_ELEV, sun_rot)
    C.sun_lamp(SUN_ELEV, sun_rot, strength=45.0)
    root = I.append_phone(("HoofL", "HoofR"))
    f = (STONE - RUST_POS)
    f.z = 0
    f.normalize()
    rig, eyes = add_rust(f)
    phone, cam_pos, head = layout(eyes, f)
    place_phone(root, eyes, phone, cam_pos)
    if rig is not None:
        import rust_pose as RP
        RP.look_at(rig, phone + Vector((0, 0, -0.03)))
        RP.key(rig, 1)
        RP.key(rig, FRAMES)
        try:
            RP.blink(rig, 24)
        except Exception:
            pass
    animate_tap()
    cam = camera_rig(cam_pos, phone, f, head)
    g = I.snow_ground(center=(0.6, 0.6, 0.0), size=12.0, res=300, tilt_to=(0.0, -1.0), tilt_deg=7.0, seed=9,
                      amp=0.06)
    bpy.context.view_layer.update()
    st = stone(STONE)
    st.location.z = I.ground_z(g, STONE.x, STONE.y) - 0.04
    rm = bpy.data.materials["Rock"]
    for name, xy, size, seed in (("RockG", (-0.9, 1.6), (0.35, 0.25, 0.22), 31),
                                 ("RockH", (-2.2, 2.9), (0.6, 0.4, 0.4), 32),
                                 ("RockI", (0.9, 3.4), (0.45, 0.32, 0.3), 33)):
        I.rock(name, (xy[0], xy[1], 0.0), size, seed, rm, ground=g)
    far_snow()
    vd = (phone - cam_pos)
    vd.z = 0
    I.mid_terrain(RUST_POS, vd.normalized(), near=3.0, far=80.0, amp=1.8)
    for k, (dd, ss, size) in enumerate(((7.0, -1.8, 0.6), (11.0, 2.5, 0.9), (16.0, -4.0, 1.2), (5.0, 1.2, 0.3))):
        p_ = RUST_POS + vd.normalized() * dd + Vector((vd.y, -vd.x, 0)).normalized() * ss
        r_ = I.rock(f"RockMid{k}", (p_.x, p_.y, 0.0), (size, size * 0.7, size * 0.6), 60 + k, rm)
        r_.location.z += 0.04 * dd - 0.1
    mountains(vd.normalized(), dist=1300.0)
    pkg = os.path.join(I.REMOTE, f"shot-{SHOT}")
    seq = os.path.join(pkg, "seq")
    man = os.path.join(seq, "manifest.json")
    if "--keep-seq" not in sys.argv or not os.path.exists(man):
        man = I.build_screen(SHOT, FRAMES, I.tl_07, pkg)
    PS.set_manifest(man)
    sc.frame_set(1)
    notes = ("Phone insert over the hoof: right pad presses the shutter on 13-14 (shape key 'press'), screen "
             "blink baked into the sequence. Rust's head appended from rust.blend (arms/mitts hidden; the insert "
             "hooves carry the contact). Screen = graded //seq (do not re-grade).")
    path = I.save_package(SHOT, FRAMES, SAMPLES, notes, vram_gb=3.5, est_s=45.0)
    print(f"TIME build {time.time() - t0:.1f}s")
    return path


def previews(frames, pct=50, samples=24, tag="v1", crop=None):
    sc = bpy.context.scene
    I.preview_cycles(sc, res=(int(1920 * pct / 100), int(1080 * pct / 100)), samples=samples)
    for fr in frames:
        sc.frame_set(fr)
        p = os.path.join(C.PREVIEWS, "phone", f"shot07_{tag}_f{fr:04d}.png")
        t0 = time.time()
        C.render_still(p)
        print(f"TIME frame {fr}: {time.time() - t0:.1f}s -> {p}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build()
    if "--preview" in argv:
        fr = [int(x) for x in argv[argv.index("--preview") + 1].split(",")]
        pct = int(argv[argv.index("--pct") + 1]) if "--pct" in argv else 50
        tag = argv[argv.index("--tag") + 1] if "--tag" in argv else "v1"
        previews(fr, pct=pct, tag=tag)

"""Review renders for Rust (run on rust.blend):

    film/scripts/bl -b ~/summit-assets/film/blend/rust.blend -P film/scripts/assets/rust/review.py -- \
        --turnaround [--eevee] [--spp 32] [--tag cp1]
    ... -- --face | --outdoor | --poses | --frames

Studio views are rendered with a transparent film and laid over the character sheet's blue-grey.
Outputs go to ~/summit-assets/film/previews/rust/.
"""
import os, sys, math, time, subprocess
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.dirname(HERE), os.path.join(HERE, "..", "..", "lib")):
    p = os.path.abspath(p)
    if p not in sys.path:
        sys.path.insert(0, p)
import common as C

PREV = os.path.join(C.PREVIEWS, "rust")
REF = os.path.expanduser("~/summit-assets/film/ref/character-sheet")
BG = (176, 190, 208)
PX_M = 0.84 / 780.0          # reference turnaround scale (m per px)
REF_CENTERS = (213, 590, 973, 1347)
os.makedirs(PREV, exist_ok=True)


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(name, default=None, cast=str):
    a = args()
    if name in a:
        i = a.index(name)
        if i + 1 < len(a) and not a[i + 1].startswith("--"):
            return cast(a[i + 1])
        return True
    return default


# ---------------------------------------------------------------- scene setup

def clear_lights_cams():
    for ob in list(bpy.data.objects):
        if ob.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(ob)


def studio(fill=0.42):
    sc = bpy.context.scene
    w = bpy.data.worlds.get("Studio") or bpy.data.worlds.new("Studio")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = C.rgba("#B4C2D6")
    bg.inputs[1].default_value = fill
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(bg.outputs[0], out.inputs[0])
    sc.world = w

    def area(name, loc, target, energy, size, color="#FFFFFF"):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        ld.color = C.srgb_to_linear(color)
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        ob.location = loc
        C.look_at(ob, target)
        return ob
    area("Key", (-1.6, -2.2, 2.4), (0, 0, 0.55), 150, 1.6, "#FFF6EA")
    area("Fill", (2.2, -1.6, 1.0), (0, 0, 0.5), 45, 2.0, "#E6EEFF")
    area("Rim", (1.2, 2.2, 1.9), (0, 0, 0.6), 110, 1.2, "#FFFFFF")
    area("Rim2", (-1.8, 1.8, 1.4), (0, 0, 0.6), 80, 1.2, "#EAF0FF")


def engine(eevee=False, spp=32, res=(960, 540), transparent=True):
    sc = C.setup_render(engine="EEVEE" if eevee else "CYCLES", res=res, samples=spp, transparent=transparent)
    if not eevee:
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = 0.03
        sc.cycles.max_bounces = 6
        sc.cycles.diffuse_bounces = 3
        sc.cycles.glossy_bounces = 3
        sc.cycles.transmission_bounces = 6
        sc.cycles.transparent_max_bounces = 24
        sc.render.use_persistent_data = True
    sc.view_settings.exposure = -0.35
    return sc


def ortho_cam(azim, center_z=0.434, center_x=0.0, scale=1024 * PX_M, name="Ortho"):
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.type = 'ORTHO'
    cd.ortho_scale = scale
    cd.clip_start, cd.clip_end = 0.1, 20
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, cd)
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    a = math.radians(azim)
    d = Vector((-math.sin(a), -math.cos(a), 0))
    right = Vector((math.cos(a), -math.sin(a), 0))
    tgt = Vector((0, 0, center_z)) + right * center_x
    ob.location = tgt + d * 6.0
    C.look_at(ob, tgt)
    bpy.context.scene.camera = ob
    return ob


def over_bg(src, dst):
    import OpenImageIO as oiio
    buf = oiio.ImageBuf(src)
    a = buf.get_pixels(oiio.FLOAT)
    rgb, al = a[..., :3], a[..., 3:4]
    bg = np.array(BG, dtype=np.float32) / 255.0
    out = rgb * al + bg * (1 - al) if a.shape[2] == 4 else rgb
    o = oiio.ImageBuf(oiio.ImageSpec(out.shape[1], out.shape[0], 3, oiio.UINT8))
    o.set_pixels(oiio.ROI(), out.astype(np.float32))
    o.write(dst)


def label(src, dst, text, size=15):
    import OpenImageIO as oiio
    buf = oiio.ImageBuf(src)
    try:
        ok = oiio.ImageBufAlgo.render_text(buf, 8, 8 + size, text, size, "/System/Library/Fonts/Helvetica.ttc",
                                           [0.12, 0.15, 0.19])
    except Exception:
        ok = False
    buf.write(dst)
    return ok


def render(path):
    t = time.time()
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    print(f"[review] {os.path.basename(path)} {dt:.1f}s", flush=True)
    return dt


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


# ---------------------------------------------------------------- turnaround vs reference

def turnaround(tag="cp1", eevee=False, spp=32, scale=0.75, parts=("turn", "head")):
    clear_lights_cams()
    studio()
    w, h = int(384 * scale), int(1024 * scale)
    engine(eevee, spp, (w, h))
    tmp = os.path.join(PREV, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    times = []
    paths = []
    out = outh = None
    for i, az in (enumerate((0, 40, 90, 180)) if "turn" in parts else []):
        ortho_cam(az)
        p = os.path.join(tmp, f"view{i}.png")
        times.append(render(p))
        over_bg(p, p)
        paths.append(p)
    ref = os.path.join(REF, "turnaround.png")
    if "turn" in parts:
        mine = os.path.join(tmp, "mine.png")
        ff(*sum([["-i", p] for p in paths], []), "-filter_complex", "hstack=4", mine)
        # reference panels centred on each character
        crops = ";".join(f"[0]crop=384:1024:{c - 192}:0,scale={w}:{h}[r{i}]" for i, c in enumerate(REF_CENTERS))
        refrow = os.path.join(tmp, "ref.png")
        ff("-i", ref, "-filter_complex", crops + ";" + "".join(f"[r{i}]" for i in range(4)) + "hstack=4", refrow)
        out = os.path.join(PREV, f"{tag}_turnaround_vs_sheet.png")
        ff("-i", refrow, "-i", mine, "-filter_complex", "vstack=2", out)
    if "head" not in parts:
        return out, outh, times
    # head close comparison (front, 3/4, side)
    hs = 3.0
    engine(eevee, spp, (int(300 * hs * 0.6), int(280 * hs * 0.6)))
    hp = []
    for i, az in enumerate((0, 40, 90)):
        ortho_cam(az, center_z=(915 - 225) * PX_M, scale=300 * PX_M, name="HeadCam")
        p = os.path.join(tmp, f"head{i}.png")
        times.append(render(p))
        over_bg(p, p)
        hp.append(p)
    hw, hh = int(300 * hs * 0.6), int(280 * hs * 0.6)
    crops = ";".join(f"[0]crop=300:280:{c - 150}:{225 - 140},scale={hw}:{hh}[r{i}]"
                     for i, c in enumerate(REF_CENTERS[:3]))
    refh = os.path.join(tmp, "refhead.png")
    ff("-i", ref, "-filter_complex", crops + ";[r0][r1][r2]hstack=3", refh)
    mineh = os.path.join(tmp, "minehead.png")
    ff(*sum([["-i", p] for p in hp], []), "-filter_complex", "hstack=3", mineh)
    outh = os.path.join(PREV, f"{tag}_head_vs_sheet.png")
    ff("-i", refh, "-i", mineh, "-filter_complex", "vstack=2", outh)
    print(f"[review] turnaround -> {out}\n[review] head -> {outh}\n[review] times {['%.1f' % t for t in times]}")
    return out, outh, times


def main(argv=None):
    tag = opt("--tag", "cp1")
    eevee = bool(opt("--eevee", False))
    spp = int(opt("--spp", 32))
    parts = tuple(str(opt("--parts", "turn,head")).split(","))
    if opt("--turnaround"):
        turnaround(tag, eevee, spp, parts=parts)


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- pose sheet

POSE_LIST = [("rest", "neutral"), ("stand", "neutral"), ("step_hover", "focused"), ("look_down_dip", "focused"),
             ("reach_phone", "focused"), ("phone_hold", "focused"), ("phone_tap", "smile"),
             ("phone_raise", "one_brow_up"), ("step_back", "relieved"), ("walk_away", "neutral"),
             ("glance_back", "alarmed"), ("climb_step", "focused"), ("flag_plant", "smile"),
             ("bleat", "bleat"), ("stand", "triumphant"), ("stand", "blink")]


def _persp_cam(name, loc, target, lens=50):
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.02
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, cd)
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    C.look_at(ob, target)
    bpy.context.scene.camera = ob
    return ob


def pose_sheet(tag="cp3", eevee=True, spp=16, fur="none", poses=POSE_LIST, size=(320, 400)):
    import rust_pose as RP
    clear_lights_cams()
    studio()
    engine(eevee, spp, size)
    rig = bpy.data.objects["Rust_rig"]
    RP.set_fur(rig, fur)
    _persp_cam("PoseCam", (-0.80, -1.32, 0.70), (0, -0.02, 0.47), 50)
    tmp = os.path.join(PREV, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    paths, times = [], []
    for i, (pn, ex) in enumerate(poses):
        RP.reset(rig)
        if pn == "glance_back":
            RP.pose(rig, "walk_away")
            RP.pose(rig, "glance_back", reset_body=False)
        else:
            RP.pose(rig, pn)
        RP.expression(rig, ex)
        p = os.path.join(tmp, f"pose{i:02d}.png")
        times.append(render(p))
        over_bg(p, p)
        label(p, p + ".lab.png", f"{pn} / {ex}")
        paths.append(p + ".lab.png")
    n = len(paths)
    cols = 4
    rows = (n + cols - 1) // cols
    ins = sum([["-i", p] for p in paths], [])
    lay = "|".join(f"{(i % cols) * size[0]}_{(i // cols) * size[1]}" for i in range(n))
    out = os.path.join(PREV, f"{tag}_pose_sheet.png")
    ff(*ins, "-filter_complex", f"xstack=inputs={n}:layout={lay}", out)
    RP.reset(rig)
    print(f"[review] pose sheet -> {out}  times {['%.1f' % t for t in times]}")
    return out


def _main2():
    tag = opt("--tag", "cp3")
    if opt("--poses"):
        pose_sheet(tag, str(opt("--engine", "eevee")) != "cycles", int(opt("--spp", 16)), str(opt("--fur", "none")))


if __name__ == "__main__":
    _main2()


# ---------------------------------------------------------------- outdoor turntable (owner preview)

def snow_ground(size=60.0):
    import bmesh
    me = bpy.data.meshes.new("Snow")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=64, y_segments=64, size=size * 0.5)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Snow", me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("SnowMat")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = C.rgba("#F2F5FA")
    p.inputs['Roughness'].default_value = 0.55
    p.inputs['Subsurface Weight'].default_value = 0.25
    p.inputs['Subsurface Radius'].default_value = (0.6, 0.8, 1.0)
    p.inputs['Subsurface Scale'].default_value = 0.02
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 9.0
    nz.inputs['Detail'].default_value = 8.0
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = 0.12
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    me.materials.append(m)
    return ob


def turntable(out_dir, frames=72, res=(640, 360), fur="preview", eevee=True, spp=16, pose="stand",
              expr="smile", single=False):
    import rust_pose as RP
    clear_lights_cams()
    sc = C.setup_render("EEVEE" if eevee else "CYCLES", res, samples=spp)
    sr = C.sun_rot_for_azimuth(0.8, -0.6)
    C.world_sky(14, sr)
    C.sun_lamp(14, sr, strength=45)
    snow_ground()
    rig = bpy.data.objects["Rust_rig"]
    RP.set_fur(rig, fur)
    RP.reset(rig)
    RP.pose(rig, pose)
    RP.expression(rig, expr)
    RP.key(rig, 1)
    # a little life: head follows the camera a bit, one blink
    rig.pose.bones['head'].rotation_euler.y = math.radians(-14)
    RP.key(rig, 30)
    rig.pose.bones['head'].rotation_euler.y = math.radians(12)
    RP.key(rig, 60)
    RP.blink(rig, 40)
    pivot = bpy.data.objects.new("TT_pivot", None)
    sc.collection.objects.link(pivot)
    pivot.location = (0, 0, 0)
    cd = bpy.data.cameras.new("TTcam")
    cd.lens = 40
    cam = bpy.data.objects.new("TTcam", cd)
    sc.collection.objects.link(cam)
    cam.parent = pivot
    cam.location = (0, -2.35, 0.80)
    C.look_at(cam, (0, 0, 0.47))
    sc.camera = cam
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert('rotation_euler', frame=1)
    pivot.rotation_euler = (0, 0, math.radians(360 * (frames) / (frames)))
    pivot.keyframe_insert('rotation_euler', frame=frames + 1)
    for fc in (pivot.animation_data.action.fcurves if hasattr(pivot.animation_data.action, 'fcurves') else []):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    try:
        from rust_pose import _fcurves
        for fc in _fcurves(pivot.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    except Exception:
        pass
    sc.frame_start, sc.frame_end = 1, (1 if single else frames)
    os.makedirs(out_dir, exist_ok=True)
    sc.render.filepath = os.path.join(out_dir, "####")
    t = time.time()
    bpy.ops.render.render(animation=True)
    dt = time.time() - t
    print(f"[review] turntable {sc.frame_end} frames in {dt:.1f}s ({dt / sc.frame_end:.2f} s/frame)", flush=True)
    return dt


def _main3():
    if opt("--turntable"):
        out = os.path.join(PREV, "_tt")
        turntable(out, int(opt("--frames", 72)), fur=str(opt("--fur", "preview")), single=bool(opt("--single")),
                  eevee=(str(opt("--engine", "eevee")) != "cycles"), spp=int(opt("--spp", 16)))


if __name__ == "__main__":
    _main3()


# ---------------------------------------------------------------- walk preview (owner)

def walk_preview(out_dir, frames=72, res=(960, 540), fur="final", spp=24, single=None):
    import rust_pose as RP
    clear_lights_cams()
    sc = C.setup_render("CYCLES", res, samples=spp)
    sc.render.use_persistent_data = False
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sr = C.sun_rot_for_azimuth(1.0, -0.15)
    C.world_sky(12, sr)
    C.sun_lamp(12, sr, strength=45)
    snow_ground()
    rig = bpy.data.objects["Rust_rig"]
    RP.set_fur(rig, fur)
    RP.reset(rig)
    x0 = -0.60
    RP.walk(rig, 1, frames, (x0, 0.0), 90.0, stride=0.17, step_frames=12, expr="smile")
    RP.blink(rig, 40)
    v = 0.17 / 12
    cd = bpy.data.cameras.new("WalkCam")
    cd.lens = 50
    cam = bpy.data.objects.new("WalkCam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    for f in (1, frames):
        bx = x0 + v * (f - 1)
        cam.location = (bx + 2.05, -3.05, 0.80)
        C.look_at(cam, (bx + 0.10, 0.0, 0.44))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    try:
        from rust_pose import _fcurves
        for fc in _fcurves(cam.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    except Exception as e:
        print("[review] cam interp", e)
    sc.frame_start = single or 1
    sc.frame_end = single or frames
    os.makedirs(out_dir, exist_ok=True)
    sc.render.filepath = os.path.join(out_dir, "####")
    t = time.time()
    bpy.ops.render.render(animation=True)
    n = sc.frame_end - sc.frame_start + 1
    dt = time.time() - t
    print(f"[review] walk {n} frames in {dt:.1f}s ({dt / n:.2f} s/frame) fur={fur} spp={spp} res={res}", flush=True)


def _main4():
    if opt("--walk"):
        out = os.path.join(PREV, "_walk")
        s = opt("--single", None, int)
        walk_preview(out, int(opt("--frames", 72)), fur=str(opt("--fur", "final")), spp=int(opt("--spp", 24)),
                     single=s if isinstance(s, int) else None)


if __name__ == "__main__":
    _main4()


# ---------------------------------------------------------------- face sheet vs expressions.png

FACE_SET = [("neutral", "stand", 0, 0), ("focused", "stand", 20, -8), ("alarmed", "stand", 0, 0),
            ("relieved", "stand", 0, 0), ("triumphant", "stand", 22, 6), ("bleat", "bleat", 28, 0)]
PHONE_SET = ["alarmed", "focused", "smile", "triumphant"]


def face_sheet(tag="face_v2", spp=20, fur="final", size=512):
    import rust_pose as RP
    clear_lights_cams()
    studio()
    sc = engine(False, spp, (size, size))
    sc.render.use_persistent_data = False
    rig = bpy.data.objects["Rust_rig"]
    RP.set_fur(rig, fur)
    tmp = os.path.join(PREV, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    row2, row3 = [], []
    for i, (ex, body, cam_az, head_turn) in enumerate(FACE_SET):
        RP.reset(rig)
        RP.pose(rig, body)
        RP.expression(rig, ex)
        if head_turn:
            rig.pose.bones['head'].rotation_euler.y += math.radians(head_turn)
        bpy.context.view_layer.update()
        e = RP.eyes_world(rig)
        a = math.radians(cam_az)
        d = 0.80
        cam = _persp_cam("FaceCam", (e.x - math.sin(a) * d, e.y - math.cos(a) * d, e.z - 0.02),
                         (e.x, e.y + 0.02, e.z - 0.055), 85)
        p = os.path.join(tmp, f"face_{i}.png")
        render(p)
        over_bg(p, p)
        row2.append(p)
    # 65 mm close-ups next to the phone (shots 03/04/06/07 framing), plus a bleat 3/4 medium
    phone = bpy.data.objects.get("Phone_Root") or RP.append_phone()
    RP.hold_phone(rig, phone)
    for j, ex in enumerate(PHONE_SET):
        RP.reset(rig)
        RP.pose(rig, "phone_hold")
        RP.expression(rig, ex)
        bpy.context.view_layer.update()
        e = RP.eyes_world(rig)
        ph = phone.matrix_world.translation
        fwd = (rig.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()   # the way he faces
        latv = (rig.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()   # his left
        mid = e * 0.5 + ph * 0.5
        cpos = mid + fwd * 0.80 + latv * 0.30 + Vector((0, 0, 0.03))
        cam = _persp_cam("PhoneCam", tuple(cpos), tuple(mid), 65)
        p = os.path.join(tmp, f"phoneface_{j}.png")
        render(p)
        over_bg(p, p)
        row3.append(p)
    kids = [phone] + list(phone.children_recursive)
    for o in kids:
        o.hide_render = True
    RP.reset(rig)
    RP.pose(rig, "bleat")
    RP.expression(rig, "bleat")
    bpy.context.view_layer.update()
    e = RP.eyes_world(rig)
    _persp_cam("BleatCam", (e.x - 0.55, e.y - 1.15, e.z - 0.10), (e.x, e.y, e.z - 0.16), 50)
    p = os.path.join(tmp, "bleat_med.png")
    render(p)
    over_bg(p, p)
    row3.append(p)
    for o in kids:
        o.hide_render = False
    ref = os.path.join(REF, "expressions.png")
    crops = ";".join(f"[0]crop=512:512:{(i % 3) * 512}:{(i // 3) * 512},scale={size}:{size}[r{i}]"
                     for i in range(6))
    refrow = os.path.join(tmp, "ref_expr.png")
    ff("-i", ref, "-filter_complex", crops + ";" + "".join(f"[r{i}]" for i in range(6)) + "hstack=6", refrow)
    r2 = os.path.join(tmp, "face_row2.png")
    ff(*sum([["-i", q] for q in row2], []), "-filter_complex", "hstack=6", r2)
    r3 = os.path.join(tmp, "face_row3.png")
    ff(*sum([["-i", q] for q in row3], []), "-filter_complex", f"hstack={len(row3)},pad={size * 6}:{size}:0:0:color=0xB0BED0", r3)
    out = os.path.join(PREV, f"{tag}_sheet.png")
    ff("-i", refrow, "-i", r2, "-i", r3, "-filter_complex", "vstack=3", out)
    small = os.path.join(PREV, f"{tag}_sheet_small.jpg")
    ff("-i", out, "-vf", "scale=1536:-1", "-q:v", "3", small)
    print(f"[review] face sheet -> {out}", flush=True)


def _main5():
    if opt("--face"):
        face_sheet(str(opt("--tag", "face_v2")), int(opt("--spp", 20)), str(opt("--fur", "final")))


if __name__ == "__main__":
    _main5()

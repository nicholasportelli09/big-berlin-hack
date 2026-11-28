"""Shared helpers for the phone inserts (shots 07, 08): append the phone rig, build the out-of-focus snow
set, screen timelines (source-agnostic), and the self-contained render package for the cloud GPUs.

Screen timelines (what the phone shows on every frame) live in screen_tl.py (no bpy, runnable alone).
"""
import bpy, json, math, os, random, shutil, sys
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402
import phone_screen as PS  # noqa: E402

A = os.path.expanduser("~/summit-assets/film")
REMOTE = os.path.join(A, "remote")
UI_CACHE = os.path.join(A, "cache", "ui")

from screen_tl import *  # noqa: E402,F401  (UI timelines, no bpy)


# ------------------------------------------------------------------------------------------------
# scene
# ------------------------------------------------------------------------------------------------
def append_collection(blend, name):
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == name]
    coll = dst.collections[0]
    bpy.context.scene.collection.children.link(coll)
    return coll


def append_phone(hoofs=("HoofL",)):
    blend = os.path.join(C.BLEND, "phone.blend")
    append_collection(blend, "Phone")
    for h in hoofs:
        append_collection(blend, h)
    for lib in list(bpy.data.libraries):       # appended data is local; drop library refs
        bpy.data.libraries.remove(lib)
    root = bpy.data.objects["Phone_Root"]
    # The hoof roots are children of Phone_Root in phone.blend; appending their collection on its own drags
    # in an orphan copy of the parent (Phone_Root.001). Re-parent to the real root and drop the copies
    # (local transforms are relative to the phone, parent inverse = identity).
    for o in list(bpy.data.objects):
        if o.name.startswith("Hoof") and (o.name.endswith("_Root") or o.name.endswith("_Target")) \
                and (o.parent is None or o.parent != root):
            o.parent = root
            o.matrix_parent_inverse = Matrix.Identity(4)
    for o in list(bpy.data.objects):
        if o.name.startswith("Phone_Root.") and not o.users_collection:
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    return root


def snow_material(name="Snow"):
    """Wind-packed snow: subsurface white, fine grain bump, sparse mirror facets (sun glints)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = lambda t, x, y: _node(nt, t, x, y)
    out = N("ShaderNodeOutputMaterial", 900, 0)
    p = N("ShaderNodeBsdfPrincipled", 300, 100)
    p.inputs["Base Color"].default_value = C.rgba("#F3F5F8")
    p.inputs["Roughness"].default_value = 0.62
    p.inputs["Subsurface Weight"].default_value = 0.35
    p.inputs["Subsurface Radius"].default_value = (0.6, 0.75, 1.0)
    p.inputs["Subsurface Scale"].default_value = 0.025
    tc = N("ShaderNodeTexCoord", -1200, 0)
    n1 = N("ShaderNodeTexNoise", -900, -200)
    n1.inputs["Scale"].default_value = 180.0
    n1.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    bump = N("ShaderNodeBump", -600, -200)
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    # glints: tiny facets with random normals, ~2.5 % of cells are mirrors
    vor = N("ShaderNodeTexVoronoi", -900, 300)
    vor.inputs["Scale"].default_value = 1400.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    rnd = N("ShaderNodeVectorMath", -650, 380)
    rnd.operation = 'SUBTRACT'
    rnd.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(vor.outputs["Color"], rnd.inputs[0])
    sc = N("ShaderNodeVectorMath", -500, 380)
    sc.operation = 'SCALE'
    sc.inputs["Scale"].default_value = 1.6
    nt.links.new(rnd.outputs[0], sc.inputs[0])
    geo = N("ShaderNodeNewGeometry", -650, 600)
    add = N("ShaderNodeVectorMath", -350, 420)
    add.operation = 'ADD'
    nt.links.new(geo.outputs["Normal"], add.inputs[0])
    nt.links.new(sc.outputs[0], add.inputs[1])
    nrm = N("ShaderNodeVectorMath", -200, 420)
    nrm.operation = 'NORMALIZE'
    nt.links.new(add.outputs[0], nrm.inputs[0])
    gl = N("ShaderNodeBsdfGlossy", 300, 400)
    gl.inputs["Roughness"].default_value = 0.03
    gl.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(nrm.outputs[0], gl.inputs["Normal"])
    sep = N("ShaderNodeSeparateColor", -650, 200)
    nt.links.new(vor.outputs["Color"], sep.inputs[0])
    thr = N("ShaderNodeMath", -450, 200)
    thr.operation = 'GREATER_THAN'
    thr.inputs[1].default_value = 0.975
    nt.links.new(sep.outputs["Red"], thr.inputs[0])
    w = N("ShaderNodeMath", -250, 200)
    w.operation = 'MULTIPLY'
    w.inputs[1].default_value = 0.55
    nt.links.new(thr.outputs[0], w.inputs[0])
    mix = N("ShaderNodeMixShader", 650, 100)
    nt.links.new(w.outputs[0], mix.inputs[0])
    nt.links.new(p.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _node(nt, typ, x, y):
    n = nt.nodes.new(typ)
    n.location = (x, y)
    return n


def snow_ground(center, size=9.0, res=220, tilt_to=None, tilt_deg=0.0, seed=4, amp=0.05, grad=None,
                lumps=0.0, size_y=None, name="SnowGround", mid=0.0):
    """Undulating snow ground (displaced grid, baked into the mesh). grad=(a, b): z -= a*x + b*y (world
    slope); lumps: amplitude (m) of 3-6 cm wind-crust lumps (needs ~1 cm grid resolution to show)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=res, y_subdivisions=int(res * (size_y or size) / size),
                                    size=1.0, location=center)
    g = bpy.context.object
    g.name = name
    g.scale = (size, size_y or size, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    me = g.data
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y = co[:, 0], co[:, 1]
    z = np.zeros_like(x)
    for k in range(7):
        fx, fy = rng.uniform(0.6, 1.8, 2) * (1.75 ** k)
        ph = rng.uniform(0, 6.3, 2)
        z += amp / (1.7 ** k) * np.sin(fx * x + ph[0] + 0.6 * np.sin(fy * y * 0.7)) * np.cos(fy * y + ph[1])
    # sastrugi: wind-cut ridges across the slope (sharp crest, gentle back)
    ridge = np.sin(x * 7.0 + 1.7 * np.sin(y * 2.3) + 0.8 * np.sin(x * 2.1 + y))
    z += 0.035 * np.clip(ridge, 0, 1) ** 3 - 0.012 * ridge
    # wind ripples
    z += 0.004 * np.sin(x * 22 + 3 * np.sin(y * 4)) * (0.5 + 0.5 * np.sin(y * 1.3))
    if tilt_to is not None:
        d = np.array(tilt_to[:2], float)
        d /= np.linalg.norm(d)
        z -= np.tan(math.radians(tilt_deg)) * (x * d[0] + y * d[1])
    if grad is not None:
        z -= grad[0] * x + grad[1] * y
    if mid > 0:                       # drifts 15-40 cm: what survives the defocus as light/shadow pattern
        for k in range(5):
            fx, fy = rng.uniform(14, 26, 2) * (1.35 ** k)
            ph = rng.uniform(0, 6.3, 3)
            z += mid / (1.5 ** k) * np.sin(fx * x + ph[0] + 1.6 * np.sin(fy * 0.5 * y + ph[2])) * \
                np.cos(fy * y + ph[1] + 0.9 * np.sin(fx * 0.6 * x))
    if lumps > 0:
        for k in range(4):
            fx, fy = rng.uniform(80, 140, 2) * (1.6 ** k)
            ph = rng.uniform(0, 6.3, 3)
            z += lumps / (1.9 ** k) * np.sin(fx * x + ph[0] + 1.3 * np.sin(fy * 0.4 * y + ph[2])) * \
                np.sin(fy * y + ph[1] + 1.1 * np.sin(fx * 0.37 * x))
    co[:, 2] = z
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    g.data.materials.append(snow_material())
    return g


def mid_terrain(origin, view_dir, near=4.0, far=70.0, width=90.0, res=(160, 120), amp=1.6, seed=21,
                name="MidTerrain"):
    """Rolling snow terrain between `near` and `far` metres along view_dir (seen soft through the DOF): big
    sunlit faces and shaded hollows so a background reads as alpine snow, not flat haze."""
    import numpy as np
    rng = np.random.default_rng(seed)
    v = Vector((view_dir[0], view_dir[1], 0)).normalized()
    side = Vector((v.y, -v.x, 0))
    nx, ny = res
    verts, faces = [], []
    for j in range(ny + 1):
        t = j / ny
        dist = near + (far - near) * t ** 1.4
        for i in range(nx + 1):
            u = (i / nx - 0.5) * width * (0.4 + 0.6 * t)
            p = Vector(origin) + v * dist + side * u
            h = 0.0
            for k in range(5):
                fx, fy = rng.uniform(0.04, 0.09) * (1.9 ** k), rng.uniform(0.03, 0.07) * (1.9 ** k)
                ph = rng.uniform(0, 6.3)
                h += amp / (2.0 ** k) * math.sin(fx * p.x + ph + math.sin(fy * p.y)) * math.cos(fy * p.y - ph)
            h *= min(1.0, (dist - near) / 6.0)            # flat under the actors, hills further out
            h += 0.04 * dist                                # gently rising away from camera
            verts.append((p.x, p.y, h - 0.08))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(bpy.data.materials.get("Snow") or snow_material())
    return ob


def rock_material():
    m = bpy.data.materials.new("Rock")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    base = os.path.join(C.TEX, "rock_boulder_cracked")
    tc = _node(nt, "ShaderNodeTexCoord", -1100, 0)
    mp = _node(nt, "ShaderNodeMapping", -900, 0)
    mp.inputs["Scale"].default_value = (2.2, 2.2, 2.2)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def tex(fname, cs, x, y):
        t = _node(nt, "ShaderNodeTexImage", x, y)
        t.image = bpy.data.images.load(os.path.join(base, fname), check_existing=True)
        t.image.colorspace_settings.name = cs
        t.projection = 'BOX'
        t.projection_blend = 0.25
        nt.links.new(mp.outputs[0], t.inputs["Vector"])
        return t

    d = tex("rock_boulder_cracked_diff_2k.jpg", "sRGB", -600, 300)
    r = tex("rock_boulder_cracked_rough_2k.jpg", "Non-Color", -600, 0)
    n = tex("rock_boulder_cracked_nor_gl_2k.jpg", "Non-Color", -600, -300)
    nm = _node(nt, "ShaderNodeNormalMap", -300, -300)
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], p.inputs["Normal"])
    nt.links.new(r.outputs["Color"], p.inputs["Roughness"])
    # darker alpine rock + snow on top-facing parts
    dk = _node(nt, "ShaderNodeMix", -300, 300)
    dk.data_type = 'RGBA'
    dk.blend_type = 'MULTIPLY'
    dk.inputs["Factor"].default_value = 1.0
    dk.inputs["B"].default_value = (0.55, 0.55, 0.58, 1)
    nt.links.new(d.outputs["Color"], dk.inputs["A"])
    geo = _node(nt, "ShaderNodeNewGeometry", -600, 600)
    sp = _node(nt, "ShaderNodeSeparateXYZ", -400, 600)
    nt.links.new(geo.outputs["Normal"], sp.inputs[0])
    mr = _node(nt, "ShaderNodeMapRange", -200, 600)
    mr.inputs["From Min"].default_value = 0.72
    mr.inputs["From Max"].default_value = 0.86
    nt.links.new(sp.outputs[2], mr.inputs["Value"])
    sn = _node(nt, "ShaderNodeMix", -50, 400)
    sn.data_type = 'RGBA'
    sn.inputs["B"].default_value = C.rgba("#F1F3F6")
    nt.links.new(mr.outputs["Result"], sn.inputs["Factor"])
    nt.links.new(dk.outputs["Result"], sn.inputs["A"])
    nt.links.new(sn.outputs["Result"], p.inputs["Base Color"])
    return m


def ground_z(ground, x, y):
    """Height of the ground mesh under (x, y) (world), by ray cast."""
    mw = ground.matrix_world
    inv = mw.inverted()
    o = inv @ Vector((x, y, 50.0))
    d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
    ok, loc, nrm, idx = ground.ray_cast(o, d)
    return (mw @ loc).z if ok else 0.0


def rock(name, loc, size, seed, mat, bury=0.45, ground=None):
    """Displaced icosphere rock (geometry baked), partially buried."""
    import numpy as np
    rng = np.random.default_rng(seed)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
    ob = bpy.context.object
    ob.name = name
    me = ob.data
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    r = np.ones(len(co))
    for k in range(5):
        dirs = rng.normal(size=(6, 3))
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        for dv in dirs:
            r += 0.10 / (1.7 ** k) * np.sin((co @ dv) * (2.2 * 1.9 ** k) + rng.uniform(0, 6.3))
    # flat facets: clamp against a few random planes (angular alpine rock)
    for _ in range(7):
        dv = rng.normal(size=3)
        dv /= np.linalg.norm(dv)
        lim = rng.uniform(0.62, 0.85)
        proj = co @ dv
        r = np.where(proj * r > lim, lim / np.maximum(proj, 1e-6), r)
    co = co * r[:, None] * np.array(size)[None, :]
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    gz = ground_z(ground, loc[0], loc[1]) if ground is not None else 0.0
    ob.location = Vector((loc[0], loc[1], gz + loc[2])) - Vector((0, 0, size[2] * bury))
    ob.rotation_euler = Euler(rng.uniform(-0.3, 0.3, 3).tolist())
    ob.data.materials.append(mat)
    return ob


def reflection_proxy(cam, offset=(0.0, 0.05, 0.18), name="RustReflectProxy"):
    """Rust's head/body behind the camera, seen only in glossy reflections (the phone glass)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0)
    ob = bpy.context.object
    ob.name = name
    ob.scale = (0.13, 0.11, 0.16)
    ob.parent = cam
    ob.location = offset
    m = C.new_material("ProxyIvory", "#CFC3AF", rough=0.8)
    ob.data.materials.append(m)
    ob.visible_camera = False
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_transmission = False
    ob.visible_volume_scatter = False
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0)
    body = bpy.context.object
    body.name = name + "_body"
    body.scale = (0.26, 0.16, 0.22)
    body.parent = cam
    body.location = (offset[0], offset[1] - 0.26, offset[2] + 0.12)
    body.data.materials.append(C.new_material("ProxyRust", "#A75434", rough=0.6))
    for o in (body,):
        o.visible_camera = False
        o.visible_shadow = False
        o.visible_diffuse = False
        o.visible_transmission = False
        o.visible_volume_scatter = False
    return ob


# ------------------------------------------------------------------------------------------------
# render settings + package
# ------------------------------------------------------------------------------------------------
def final_cycles(sc, frames, samples=512):
    C.setup_render("CYCLES", res=(1920, 1080), samples=samples)
    cy = sc.cycles
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    try:
        cy.denoising_prefilter = 'ACCURATE'
        cy.denoising_use_gpu = True
    except Exception:
        pass
    cy.max_bounces = 10
    cy.diffuse_bounces = 4
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 8.0
    cy.blur_glossy = 0.3
    try:
        cy.use_light_tree = True
    except Exception:
        pass
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.fps = 24
    sc.render.resolution_percentage = 100
    sc.render.filepath = "//frames/"
    sc.render.use_file_extension = True
    sc.render.image_settings.media_type = 'IMAGE'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'


def preview_cycles(sc, res=(960, 540), samples=32, device=None):
    """Small Mac preview. CPU by default: the model lane (MLX / llama.cpp) owns the GPU."""
    device = device or os.environ.get("FILM_PREVIEW_DEVICE", "CPU")
    sc.cycles.device = device
    if device == "CPU":
        sc.render.threads_mode = 'FIXED'
        sc.render.threads = int(os.environ.get("FILM_PREVIEW_THREADS", "10"))
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = int(round(100 * res[0] / 1920))
    sc.cycles.samples = samples
    sc.cycles.adaptive_threshold = 0.03
    try:
        sc.cycles.denoising_prefilter = 'FAST'
    except Exception:
        pass


def save_package(shot, frames, samples, notes, vram_gb=2.0, est_s=None):
    """Pack images, make paths relative, save remote/shot-XX/shot-XX.blend + shot.json."""
    pkg = os.path.join(REMOTE, f"shot-{shot}")
    os.makedirs(pkg, exist_ok=True)
    path = os.path.join(pkg, f"shot-{shot}.blend")
    for img in bpy.data.images:
        if img.source == 'FILE' and not img.packed_file and img.filepath:
            img.pack()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    seq = os.path.join(pkg, "seq")
    info = dict(shot=shot, file=f"shot-{shot}.blend", frames=[1, frames], fps=24, resolution=[1920, 1080],
                engine="CYCLES", samples=samples, adaptive_threshold=0.01, denoiser="OPENIMAGEDENOISE",
                motion_blur=True, output="//frames/####.png", view="AgX / AgX - Medium High Contrast / -3.0",
                screen=("phone display = hold stills (packed in the .blend) + short image sequences "
                        "//seq/runNNNN_####.exr (not packable: ship the seq/ folder), switched per frame by a "
                        "keyframed slot value; see seq/manifest.json"),
                seq_files=len([f for f in os.listdir(seq) if f.endswith(".exr")]) if os.path.isdir(seq) else 0,
                est_vram_gb=vram_gb, est_s_per_frame=est_s, ui_set=UI_SET, notes=notes,
                device_note="set Cycles device GPU + OptiX in the runner (preferences are not stored in .blend)")
    with open(os.path.join(pkg, "shot.json"), "w") as f:
        json.dump(info, f, indent=2)
    print("PACKAGE", path)
    return path

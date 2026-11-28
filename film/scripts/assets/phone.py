"""SUMMIT phone + insert hooves -> ~/summit-assets/film/blend/phone.blend

Run (headless, rebuilds from scratch in ~5 s):
    film/scripts/bl -b --factory-startup -P film/scripts/assets/phone.py
    film/scripts/bl -b --factory-startup -P film/scripts/assets/phone.py -- --preview --grip08 --tag=vN

Collections in phone.blend
  Phone  Phone_Root (empty; origin = display centre on the cover-glass surface, +X right, +Y up the screen,
         +Z out of the screen toward the viewer). Children: Phone_Case (slim graphite case 80 x 166 x 10 mm,
         side buttons, plain back with camera plateau, no marks), Phone_Glass (black cover-glass border),
         Phone_Display (emissive display + cover-glass reflection in one surface, material 'PhoneScreen':
         drive it with film/scripts/lib/phone_screen.py set_source / set_manifest; contact AO darkens the UI
         where a pad touches the glass).
  HoofL  HoofL_Root (parent Phone_Root; in phone space): left support hoof gripping the phone's left edge
         (MITT_LAYOUTS['L_support']: one charcoal mitten body ending in two fused ~35 mm lobes with a carved
         cleft, pressed onto the edge by a phone-SDF contact projection), ivory cuff fur (70k strands), rust
         ripstop sleeve.
  HoofR  HoofR_Root (parent Phone_Root): right tapping hoof built AT contact on the shot-07 shutter
         (plate px 603, 2362). Shape key 'press' on HoofR_Mitt squashes the pad tip when the root is pushed
         1.6 mm toward the glass (-Z phone). To tap another button, move HoofR_Root by (target - shutter) in
         phone mm, see film/scripts/shots/closeup.py retarget_tap.

Using it in a shot: film/scripts/shots/inserts.py append_phone(("HoofL", "HoofR")) appends (no links) and
re-parents the hoof roots to Phone_Root (appending a hoof collection alone drags in an orphan Phone_Root copy).

Units: metres. Display 73.25 x 159.25 mm (exact 1206:2622 plate aspect), uniform 3.38 mm border, continuous
(squircle n=3.26) display corners of an iPhone-16-Pro-class panel (62 pt = 11.3 mm). The Dynamic Island is
part of the plates.
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix, Euler, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402

MM = 0.001
# ---- phone dimensions (mm) --------------------------------------------------------------------
W, H = 80.0, 166.0                      # case outline
R_OUT = 14.7                            # case corner radius (concentric with display corners)
CX, CY = W / 2 - R_OUT, H / 2 - R_OUT   # sharp core rectangle half extents (25.3, 68.3)
DISP_W, DISP_H = 73.25, 159.25          # active display (1206 x 2622 aspect 0.45995)
DISP_R = 11.3                           # nominal display corner radius (62 pt @ 3x on 1206 px)
D_DISP_MESH = 12.0                      # display mesh offset (covers the squircle corners)
D_GLASS_FLAT = 12.6
D_LIP = 13.2
BACK_Z = -9.5
LIP_Z = 0.5


def mm(v):
    return Vector(v) * MM


# ---------------------------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------------------------
def ring(d, seg=24, z=0.0, cx=CX, cy=CY):
    """Rounded rectangle at offset d around the sharp core rectangle (corner radius = d).
    Returns [(Vector(x, y, z) mm, Vector(nx, ny, 0))] with 4*(seg+1) points, CCW from +X."""
    pts = []
    centers = [(cx, cy), (-cx, cy), (-cx, -cy), (cx, -cy)]
    for k, (ccx, ccy) in enumerate(centers):
        for i in range(seg + 1):
            t = math.radians(90 * k + 90 * i / seg)
            n = Vector((math.cos(t), math.sin(t), 0))
            pts.append((Vector((ccx + d * n.x, ccy + d * n.y, z)), n))
    return pts


def sweep_mesh(name, profile, seg=24, cap_last=False, cap_first=False, smooth=True):
    """profile: [(d, z)] mm. Sweeps the profile around the rounded rectangle path."""
    bm = bmesh.new()
    rings = []
    for d, z in profile:
        rings.append([bm.verts.new(p * MM) for p, n in ring(d, seg, z)])
    n = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
            f.smooth = smooth
    if cap_last:
        f = bm.faces.new(list(reversed(rings[-1])))
        f.smooth = False
    if cap_first:
        f = bm.faces.new(rings[0])
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def smooth_profile(ctrl, n=6):
    """Chaikin-smooth a polyline of control points (keeps the end points)."""
    pts = [Vector(p) for p in ctrl]
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            out.append(a.lerp(b, 0.25))
            out.append(a.lerp(b, 0.75))
        out.append(pts[-1])
        pts = out
    return [(p.x, p.y) for p in pts]


def obj(name, data, coll, parent=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    if parent:
        ob.parent = parent
    ob.location = loc
    return ob


def rounded_box(name, size, radius, seg=4):
    """Box (mm) with all edges rounded, via bmesh cube + bevel."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) * MM
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=radius * MM, segments=seg, profile=0.5,
                    affect='EDGES', clamp_overlap=True)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def cylinder(name, r, depth, seg=48, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r * MM,
                          radius2=r * MM, depth=depth * MM)
    if bevel > 0:
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and
                 abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel * MM, segments=3, profile=0.5, affect='EDGES')
    for f in bm.faces:
        f.smooth = abs(f.normal.z) < 0.9
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


# ---------------------------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------------------------
def _n(nt, typ, loc, **kw):
    n = nt.nodes.new(typ)
    n.location = loc
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def mat_case():
    m = bpy.data.materials.new("PhoneCase")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = C.rgba("#30343C")
    p.inputs["Metallic"].default_value = 0.55
    p.inputs["Roughness"].default_value = 0.36
    # bead-blasted micro texture: tiny pits in the highlights
    tc = _n(nt, "ShaderNodeTexCoord", (-900, -300))
    nz = _n(nt, "ShaderNodeTexNoise", (-700, -300))
    nz.inputs["Scale"].default_value = 2500.0
    nz.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bump = _n(nt, "ShaderNodeBump", (-450, -300))
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.00005
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    rr = _n(nt, "ShaderNodeMapRange", (-450, 0))
    rr.inputs["To Min"].default_value = 0.32
    rr.inputs["To Max"].default_value = 0.42
    nt.links.new(nz.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], p.inputs["Roughness"])
    return m


def _smudge(nt, x=-1300, y=300):
    """Returns a socket 0..1: soft smudges and pad marks on the cover glass (object space)."""
    tc = _n(nt, "ShaderNodeTexCoord", (x, y))
    n1 = _n(nt, "ShaderNodeTexNoise", (x + 200, y))
    n1.inputs["Scale"].default_value = 28.0
    n1.inputs["Detail"].default_value = 6.0
    n1.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    cr = _n(nt, "ShaderNodeValToRGB", (x + 400, y))
    cr.color_ramp.elements[0].position = 0.50
    cr.color_ramp.elements[1].position = 0.78
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    # fine wipe streaks
    n2 = _n(nt, "ShaderNodeTexWave", (x + 200, y - 260))
    n2.wave_type = 'BANDS'
    n2.inputs["Scale"].default_value = 90.0
    n2.inputs["Distortion"].default_value = 9.0
    n2.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mul = _n(nt, "ShaderNodeMath", (x + 650, y - 100), operation='MULTIPLY')
    mul.inputs[1].default_value = 1.0
    mx = _n(nt, "ShaderNodeMix", (x + 650, y - 300))
    mx.data_type = 'FLOAT'
    mx.inputs["Factor"].default_value = 0.35
    nt.links.new(cr.outputs["Color"], mx.inputs["A"])
    nt.links.new(n2.outputs["Fac"], mx.inputs["B"])
    nt.links.new(mx.outputs["Result"], mul.inputs[0])
    return mul.outputs[0], cr.outputs["Color"]


def _glass_surface(nt, p):
    """Cover glass on the Principled node p: black base, clean glass with smudges, faint AR tint."""
    p.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    p.inputs["Metallic"].default_value = 0.0
    p.inputs["IOR"].default_value = 1.50
    p.inputs["Specular IOR Level"].default_value = 0.5
    try:
        p.inputs["Thin Film Thickness"].default_value = 120.0
        p.inputs["Thin Film IOR"].default_value = 1.38
    except KeyError:
        pass
    sm, smc = _smudge(nt)
    rough = _n(nt, "ShaderNodeMapRange", (-500, 200))
    rough.inputs["To Min"].default_value = 0.012
    rough.inputs["To Max"].default_value = 0.16
    nt.links.new(sm, rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], p.inputs["Roughness"])
    haze = _n(nt, "ShaderNodeMapRange", (-500, 420))
    haze.inputs["To Min"].default_value = 0.0
    haze.inputs["To Max"].default_value = 0.012
    nt.links.new(sm, haze.inputs["Value"])
    hz = _n(nt, "ShaderNodeCombineColor", (-300, 420))
    for s in ("Red", "Green", "Blue"):
        nt.links.new(haze.outputs["Result"], hz.inputs[s])
    nt.links.new(hz.outputs["Color"], p.inputs["Base Color"])


def mat_glass_border():
    m = bpy.data.materials.new("PhoneGlassBorder")
    m.use_nodes = True
    nt = m.node_tree
    _glass_surface(nt, nt.nodes["Principled BSDF"])
    return m


def _screen_mask(nt, uv_socket, x=-1500, y=-500):
    """Anti-aliased continuous-corner (superellipse n=3.26, extent 1.529 r) display mask from UV."""
    rs = 1.529 * DISP_R
    n = 3.26
    sep = _n(nt, "ShaderNodeSeparateXYZ", (x, y))
    nt.links.new(uv_socket, sep.inputs[0])

    def axis(sock, size, yy):
        a = _n(nt, "ShaderNodeMath", (x + 200, yy), operation='SUBTRACT')
        a.inputs[1].default_value = 0.5
        nt.links.new(sock, a.inputs[0])
        b = _n(nt, "ShaderNodeMath", (x + 380, yy), operation='MULTIPLY')
        b.inputs[1].default_value = size
        nt.links.new(a.outputs[0], b.inputs[0])
        c = _n(nt, "ShaderNodeMath", (x + 560, yy), operation='ABSOLUTE')
        nt.links.new(b.outputs[0], c.inputs[0])
        d = _n(nt, "ShaderNodeMath", (x + 740, yy), operation='SUBTRACT')
        d.inputs[1].default_value = size / 2 - rs
        nt.links.new(c.outputs[0], d.inputs[0])
        e = _n(nt, "ShaderNodeMath", (x + 920, yy), operation='MAXIMUM')
        e.inputs[1].default_value = 0.0
        nt.links.new(d.outputs[0], e.inputs[0])
        f = _n(nt, "ShaderNodeMath", (x + 1100, yy), operation='POWER')
        f.inputs[1].default_value = n
        nt.links.new(e.outputs[0], f.inputs[0])
        return f.outputs[0]

    px = axis(sep.outputs[0], DISP_W, y)
    py = axis(sep.outputs[1], DISP_H, y - 200)
    s = _n(nt, "ShaderNodeMath", (x + 1280, y - 100), operation='ADD')
    nt.links.new(px, s.inputs[0])
    nt.links.new(py, s.inputs[1])
    r = _n(nt, "ShaderNodeMath", (x + 1460, y - 100), operation='POWER')
    r.inputs[1].default_value = 1.0 / n
    nt.links.new(s.outputs[0], r.inputs[0])
    # mask = clamp((rs - dist) / aa + 0.5); aa = 0.06 mm (well under a pixel at 1080p)
    sub = _n(nt, "ShaderNodeMath", (x + 1640, y - 100), operation='SUBTRACT')
    sub.inputs[0].default_value = rs
    nt.links.new(r.outputs[0], sub.inputs[1])
    div = _n(nt, "ShaderNodeMath", (x + 1820, y - 100), operation='MULTIPLY_ADD')
    div.inputs[1].default_value = 1.0 / 0.06
    div.inputs[2].default_value = 0.5
    div.use_clamp = True
    nt.links.new(sub.outputs[0], div.inputs[0])
    return div.outputs[0]


def mat_screen():
    """Emissive display + cover glass in one surface: the UI is seen noise-free by every camera sample,
    the glass reflection adds on top (it sits on the glass, never tints the pixels)."""
    m = bpy.data.materials.new("PhoneScreen")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    _glass_surface(nt, p)
    uv = _n(nt, "ShaderNodeUVMap", (-1900, -200))
    img = _n(nt, "ShaderNodeTexImage", (-1300, -150))
    img.name = img.label = "ScreenImage"
    img.interpolation = 'Linear'
    img.extension = 'EXTEND'
    nt.links.new(uv.outputs["UV"], img.inputs["Vector"])
    mask = _screen_mask(nt, uv.outputs["UV"], x=-2000, y=-700)
    gain = _n(nt, "ShaderNodeValue", (-900, -450))
    gain.name = gain.label = "ScreenGain"        # 1.0 for graded EXRs, ~16 for raw sRGB plates
    gain.outputs[0].default_value = 1.0
    bright = _n(nt, "ShaderNodeValue", (-900, -600))
    bright.name = bright.label = "ScreenBrightness"   # keyframe for blinks / fades; 1.0 = graded level
    bright.outputs[0].default_value = 1.0
    m1 = _n(nt, "ShaderNodeMath", (-700, -500), operation='MULTIPLY')
    nt.links.new(gain.outputs[0], m1.inputs[0])
    nt.links.new(bright.outputs[0], m1.inputs[1])
    # contact shadow: a hoof pad touching the glass darkens the UI under/around it (AO within 4 mm)
    ao = _n(nt, "ShaderNodeAmbientOcclusion", (-1100, -800))
    ao.samples = 8
    ao.only_local = False
    ao.inputs["Distance"].default_value = 0.004
    aok = _n(nt, "ShaderNodeMath", (-900, -800), operation='MULTIPLY_ADD')
    aok.inputs[1].default_value = 0.55
    aok.inputs[2].default_value = 0.45
    nt.links.new(ao.outputs["AO"], aok.inputs[0])
    mk = _n(nt, "ShaderNodeMath", (-700, -700), operation='MULTIPLY')
    nt.links.new(mask, mk.inputs[0])
    nt.links.new(aok.outputs[0], mk.inputs[1])
    m2 = _n(nt, "ShaderNodeMath", (-520, -560), operation='MULTIPLY')
    nt.links.new(m1.outputs[0], m2.inputs[0])
    nt.links.new(mk.outputs[0], m2.inputs[1])
    em = _n(nt, "ShaderNodeMix", (-350, -250))
    em.data_type = 'RGBA'
    em.blend_type = 'MULTIPLY'
    em.inputs["Factor"].default_value = 1.0
    nt.links.new(img.outputs["Color"], em.inputs["A"])
    sc = _n(nt, "ShaderNodeCombineColor", (-520, -380))
    for s in ("Red", "Green", "Blue"):
        nt.links.new(m2.outputs[0], sc.inputs[s])
    nt.links.new(sc.outputs["Color"], em.inputs["B"])
    nt.links.new(em.outputs["Result"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 1.0
    # AOV so a compositor can protect the UI from the denoiser if ever needed
    aov = _n(nt, "ShaderNodeOutputAOV", (200, -500))
    aov.aov_name = "screen"
    nt.links.new(m2.outputs[0], aov.inputs["Value"])
    return m


def mat_simple(name, color, rough, metal=0.0, **kw):
    m = C.new_material(name, color, rough=rough, metal=metal)
    p = m.node_tree.nodes["Principled BSDF"]
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return m


def mat_lens():
    m = mat_simple("PhoneLens", "#050608", 0.03, 0.0)
    p = m.node_tree.nodes["Principled BSDF"]
    try:
        p.inputs["Thin Film Thickness"].default_value = 300.0
        p.inputs["Thin Film IOR"].default_value = 1.38
    except KeyError:
        pass
    return m


# ---------------------------------------------------------------------------------------------
# phone build
# ---------------------------------------------------------------------------------------------
def build_phone(coll):
    root = bpy.data.objects.new("Phone_Root", None)
    root.empty_display_type = 'ARROWS'
    root.empty_display_size = 0.05
    coll.objects.link(root)

    # case: lip around the cover glass -> rounded side -> back
    ctrl = [(D_LIP, -0.25), (D_LIP + 0.02, 0.25), (D_LIP + 0.25, LIP_Z), (13.9, LIP_Z + 0.06),
            (14.45, 0.2), (14.66, -0.6), (14.74, -3.0), (14.72, -6.2), (14.55, -8.2), (14.05, -9.25),
            (13.2, BACK_Z), (12.4, BACK_Z)]
    prof = smooth_profile(ctrl, 4)
    case = obj("Phone_Case", sweep_mesh("Phone_Case", prof, seg=28, cap_last=True), coll, root)
    case.data.materials.append(mat_case())

    # cover-glass border: flat from the display mesh edge, then a short roll-off under the lip
    gprof = [(D_DISP_MESH, 0.0), (D_GLASS_FLAT, 0.0)]
    for i in range(1, 7):
        t = i / 6
        d = D_GLASS_FLAT + (D_LIP + 0.15 - D_GLASS_FLAT) * t
        gprof.append((d, -0.32 * t * t))
    glass = obj("Phone_Glass", sweep_mesh("Phone_Glass", gprof, seg=28), coll, root)
    glass.data.materials.append(mat_glass_border())

    # display: rounded rect (flat n-gon) with planar UVs = plate coordinates
    bm = bmesh.new()
    vs = [bm.verts.new(p * MM) for p, n in ring(D_DISP_MESH, 28)]
    f = bm.faces.new(vs)
    f.smooth = False
    uvl = bm.loops.layers.uv.new("UVMap")
    for loop in f.loops:
        co = loop.vert.co / MM
        loop[uvl].uv = (co.x / DISP_W + 0.5, co.y / DISP_H + 0.5)
    me = bpy.data.meshes.new("Phone_Display")
    bm.to_mesh(me)
    bm.free()
    disp = obj("Phone_Display", me, coll, root)
    disp.data.materials.append(mat_screen())

    # side buttons (case button covers), camera-control window on the right
    case_mat = case.data.materials[0]
    xs = 25.3 + 14.74
    btns = [("Btn_Action", -1, 55.0, 7.0), ("Btn_VolUp", -1, 39.0, 11.0), ("Btn_VolDn", -1, 24.0, 11.0),
            ("Btn_Side", 1, 37.0, 17.0)]
    for name, side, yc, ln in btns:
        b = obj(name, rounded_box(name, (1.6, ln, 3.2), 0.75), coll, root,
                loc=mm((side * (xs + 0.25), yc, -3.6)))
        b.data.materials.append(case_mat)
    cc = obj("Btn_CamControl", rounded_box("Btn_CamControl", (1.2, 16.0, 3.4), 0.55), coll, root,
             loc=mm((xs + 0.05, -24.0, -3.6)))
    cc.data.materials.append(mat_simple("PhoneCamCtrl", "#16181C", 0.12, 0.0))

    # back camera plateau (plain, no marks) behind the top right (seen from the front)
    bump = obj("Phone_CamBump", rounded_box("Phone_CamBump", (34.0, 34.0, 2.2), 8.5, seg=6), coll, root,
               loc=mm((14.5, 61.0, BACK_Z - 0.6)))
    bump.data.materials.append(mat_simple("PhoneBackGlass", "#3A3E46", 0.45, 0.0))
    lens_m, ring_m = mat_lens(), mat_simple("PhoneLensRing", "#8A8F96", 0.28, 1.0)
    for i, (lx, ly) in enumerate([(7.5, 68.5), (7.5, 53.5), (21.5, 61.0)]):
        rg = obj(f"Phone_LensRing{i}", cylinder(f"lr{i}", 6.2, 2.2, bevel=0.5), coll, root,
                 loc=mm((lx, ly, BACK_Z - 2.4)))
        rg.data.materials.append(ring_m)
        ln = obj(f"Phone_Lens{i}", cylinder(f"ln{i}", 4.9, 0.6), coll, root, loc=mm((lx, ly, BACK_Z - 3.25)))
        ln.data.materials.append(lens_m)
    fl = obj("Phone_Flash", cylinder("fl", 2.2, 0.4), coll, root, loc=mm((21.5, 72.0, BACK_Z - 1.85)))
    fl.data.materials.append(mat_simple("PhoneFlash", "#D8D2C2", 0.25, 0.0))
    for o in coll.objects:
        if o.type == 'MESH':
            o.visible_shadow = True
    return root


# ---------------------------------------------------------------------------------------------
# insert hooves: split-hoof mitt (two pads + cleft), ivory fur cuff (real strands), rust sleeve
# ---------------------------------------------------------------------------------------------
def frame_from(axis, side_hint):
    """Right-handed frame as a 3x3 matrix (columns = local X, Y, Z in parent coords).
    Y = hoof axis (wrist -> pad tips), X = toward pad A (pad B -> pad A), Z = X x Y = dorsal side."""
    y = Vector(axis).normalized()
    x = Vector(side_hint) - Vector(side_hint).dot(y) * y
    x.normalize()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


def phone_sdf(p):
    """Signed distance (mm) to the phone body in Phone_Root space (mm). Negative inside."""
    qx, qy = abs(p.x) - CX, abs(p.y) - CY
    ox, oy = max(qx, 0.0), max(qy, 0.0)
    d2 = math.hypot(ox, oy) + min(max(qx, qy), 0.0) - R_OUT
    re, zc, hz = 2.2, (LIP_Z + BACK_Z) / 2, (LIP_Z - BACK_Z) / 2
    wx, wz = d2 + re, abs(p.z - zc) - hz + re
    return math.hypot(max(wx, 0.0), max(wz, 0.0)) + min(max(wx, wz), 0.0) - re


def project_out(p, margin=0.12):
    """Push a point (mm, phone space) out of the phone body; returns (point, moved?)."""
    d = phone_sdf(p)
    if d >= margin:
        return p, False
    e = 0.01
    g = Vector((phone_sdf(p + Vector((e, 0, 0))) - phone_sdf(p - Vector((e, 0, 0))),
                phone_sdf(p + Vector((0, e, 0))) - phone_sdf(p - Vector((0, e, 0))),
                phone_sdf(p + Vector((0, 0, e))) - phone_sdf(p - Vector((0, 0, e)))))
    if g.length < 1e-9:
        g = Vector((0, 0, 1))
    g.normalize()
    return p + g * (margin - d), True


def _capsule_bm(bm, a, b, rx, rz, taper=1.0, segs=24, rings=16):
    """Elliptic capsule from a to b (mm, local), cross-section radii rx (local X) and rz (local Z).
    taper scales the cross-section linearly toward b."""
    a, b = Vector(a), Vector(b)
    ax = b - a
    L = ax.length
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    vs = ret["verts"]
    rot = Vector((0, 1, 0)).rotation_difference(ax.normalized()).to_matrix()
    for v in vs:
        c = v.co.copy()       # unit sphere, pole along Z -> remap: sphere Y axis is the capsule axis
        c = Vector((c.x, c.z, c.y))
        t = 1.0 if c.y > 0 else 0.0
        s = 1.0 + (taper - 1.0) * t
        loc = Vector((c.x * rx * s, c.y * min(rx, rz) * s + t * L, c.z * rz * s))
        v.co = a + rot @ loc
    return vs


def _ellipsoid_bm(bm, c, r, segs=24, rings=16):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in ret["verts"]:
        v.co = Vector(c) + Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
    return ret["verts"]


def _bend(verts, y0, length, angle_deg, x_sel):
    """Curl pad verts (x_sel(x) True) toward the palmar side (-Z) progressively beyond y0."""
    for v in verts:
        p = v.co
        if not x_sel(p.x) or p.y <= y0:
            continue
        s = min((p.y - y0) / length, 1.4)
        th = math.radians(angle_deg) * s * s
        dy, dz = p.y - y0, p.z
        v.co = Vector((p.x, y0 + dy * math.cos(th) + dz * math.sin(th) * 0.3,
                       dz * math.cos(th) - dy * math.sin(th)))


MITT_POSES = {
    # pad half-separation, pad radii, lengths, curls (deg); local mm, hoof axis = +Y, dorsal = +Z
    "support": dict(sep=11.0, rx=12.0, rz=12.6, lenA=26.0, lenB=23.0, curlA=8.0, curlB=18.0),
    "tap": dict(sep=11.0, rx=12.0, rz=12.6, lenA=28.0, lenB=12.0, curlA=6.0, curlB=80.0),
}


def mitt_mesh(name, pose="support", voxel=0.42):
    """Mitt surface in the hoof's local frame (mm -> m), as a remeshed, smoothed single surface."""
    P = MITT_POSES[pose]
    bm = bmesh.new()
    _ellipsoid_bm(bm, (0, 3.0, 0.5), (19.0, 12.0, 15.5))                 # wrist
    _ellipsoid_bm(bm, (0, 19.0, 0.8), (24.5, 16.0, 15.0))                # palm / heel
    va = _capsule_bm(bm, (P["sep"], 22.0, 0.0), (P["sep"], 22.0 + P["lenA"], -1.5), P["rx"], P["rz"], 1.04)
    vb = _capsule_bm(bm, (-P["sep"], 22.0, 0.0), (-P["sep"], 22.0 + P["lenB"], -1.5), P["rx"], P["rz"], 1.04)
    _bend(va, 30.0, max(P["lenA"], 16.0), P["curlA"], lambda x: x > 0.5)
    _bend(vb, 30.0, max(P["lenB"], 16.0), P["curlB"], lambda x: x < -0.5)
    for v in bm.verts:
        v.co *= MM
    me = bpy.data.meshes.new(name + "_parts")
    bm.to_mesh(me)
    bm.free()
    tmp = bpy.data.objects.new(name + "_tmp", me)
    bpy.context.scene.collection.objects.link(tmp)
    rm = tmp.modifiers.new("Remesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = voxel * MM
    rm.adaptivity = 0.0
    sm = tmp.modifiers.new("Smooth", 'SMOOTH')
    sm.factor = 0.6
    sm.iterations = 6
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    out.name = name
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(me)
    # carve the cleft: a soft groove between the two pads on the dorsal and palmar sides
    y0 = 27.0
    for v in out.vertices:
        x, y, z = v.co / MM
        if y > y0 - 6.0 and abs(x) < 4.2:
            k = min((y - (y0 - 6.0)) / 8.0, 1.0) * (1.0 - (abs(x) / 4.2) ** 2) ** 2
            z -= math.copysign(3.6 * k, z)
            v.co = Vector((x, y, z)) * MM
    for poly in out.polygons:
        poly.use_smooth = True
    return out


def contact_project(me, local_to_phone, push=Vector((0, 0, 0)), relax=4):
    """Make the mitt touch the phone: verts that end up inside the phone body (after an optional push,
    mm in phone space) are projected onto its surface, then the neighbourhood is relaxed so the pad
    flattens and bulges softly. Returns new local coords (mm-scaled metres) list."""
    inv = local_to_phone.inverted()
    co = [local_to_phone @ (v.co / MM) + push for v in me.vertices]
    moved = [False] * len(co)
    for i, p in enumerate(co):
        co[i], moved[i] = project_out(p)
    # neighbourhood relax (soft bulge around the contact patch)
    nb = [[] for _ in co]
    for e in me.edges:
        a, b = e.vertices
        nb[a].append(b)
        nb[b].append(a)
    ring1 = set(i for i, m in enumerate(moved) if m)
    zone = set(ring1)
    for _ in range(3):
        zone |= set(j for i in list(zone) for j in nb[i])
    for _ in range(relax):
        new = {}
        for i in zone:
            if i in ring1 or not nb[i]:
                continue
            avg = sum((co[j] for j in nb[i]), Vector()) / len(nb[i])
            new[i] = co[i].lerp(avg, 0.5)
        for i, p in new.items():
            co[i] = project_out(p)[0]
    return [(inv @ (p - push)) * MM for p in co]


def mat_mitt():
    """Dark charcoal split-hoof mitt: fine pebbled rubber/leather, soft broad sheen, frost on top."""
    m = bpy.data.materials.new("MittRubber")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.56
    p.inputs["Specular IOR Level"].default_value = 0.42
    p.inputs["Sheen Weight"].default_value = 0.22
    p.inputs["Sheen Roughness"].default_value = 0.55
    p.inputs["Sheen Tint"].default_value = (0.95, 0.92, 0.88, 1)
    p.inputs["Coat Weight"].default_value = 0.0
    tc = _n(nt, "ShaderNodeTexCoord", (-1100, -200))
    vor = _n(nt, "ShaderNodeTexVoronoi", (-850, -200))
    vor.feature = 'SMOOTH_F1'
    vor.inputs["Scale"].default_value = 900.0          # ~1.1 mm pebbles
    vor.inputs["Randomness"].default_value = 0.95
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nz = _n(nt, "ShaderNodeTexNoise", (-850, -450))
    nz.inputs["Scale"].default_value = 3200.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mx = _n(nt, "ShaderNodeMath", (-650, -300), operation='MULTIPLY_ADD')
    mx.inputs[1].default_value = 0.3
    nt.links.new(nz.outputs["Fac"], mx.inputs[0])
    nt.links.new(vor.outputs["Distance"], mx.inputs[2])
    bump = _n(nt, "ShaderNodeBump", (-450, -300))
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.0003
    nt.links.new(mx.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    n2 = _n(nt, "ShaderNodeTexNoise", (-850, 200))
    n2.inputs["Scale"].default_value = 55.0
    n2.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    rr = _n(nt, "ShaderNodeMapRange", (-600, 150))
    rr.inputs["To Min"].default_value = 0.48
    rr.inputs["To Max"].default_value = 0.66
    nt.links.new(n2.outputs["Fac"], rr.inputs["Value"])
    cr = _n(nt, "ShaderNodeMix", (-450, 350))
    cr.data_type = 'RGBA'
    cr.inputs["A"].default_value = C.rgba("#2C2B2C")
    cr.inputs["B"].default_value = C.rgba("#3A393A")
    nt.links.new(n2.outputs["Fac"], cr.inputs["Factor"])
    # frost: fine white crystals on upward-facing (world) surfaces, sparse
    geo = _n(nt, "ShaderNodeNewGeometry", (-1100, 700))
    sp = _n(nt, "ShaderNodeSeparateXYZ", (-900, 700))
    nt.links.new(geo.outputs["Normal"], sp.inputs[0])
    up = _n(nt, "ShaderNodeMapRange", (-700, 700))
    up.inputs["From Min"].default_value = 0.25
    up.inputs["From Max"].default_value = 0.85
    nt.links.new(sp.outputs[2], up.inputs["Value"])
    fn = _n(nt, "ShaderNodeTexNoise", (-900, 900))
    fn.inputs["Scale"].default_value = 1500.0
    fn.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], fn.inputs["Vector"])
    fr = _n(nt, "ShaderNodeMapRange", (-700, 900))
    fr.inputs["From Min"].default_value = 0.70
    fr.inputs["From Max"].default_value = 0.80
    nt.links.new(fn.outputs["Fac"], fr.inputs["Value"])
    frost = _n(nt, "ShaderNodeMath", (-500, 800), operation='MULTIPLY')
    frost.inputs[1].default_value = 0.55
    fm = _n(nt, "ShaderNodeMath", (-600, 800), operation='MULTIPLY')
    nt.links.new(up.outputs["Result"], fm.inputs[0])
    nt.links.new(fr.outputs["Result"], fm.inputs[1])
    nt.links.new(fm.outputs[0], frost.inputs[0])
    cf = _n(nt, "ShaderNodeMix", (-250, 450))
    cf.data_type = 'RGBA'
    cf.inputs["B"].default_value = C.rgba("#E9EDF2")
    nt.links.new(frost.outputs[0], cf.inputs["Factor"])
    nt.links.new(cr.outputs["Result"], cf.inputs["A"])
    nt.links.new(cf.outputs["Result"], p.inputs["Base Color"])
    rf = _n(nt, "ShaderNodeMix", (-250, 150))
    rf.data_type = 'FLOAT'
    rf.inputs["B"].default_value = 0.35
    nt.links.new(frost.outputs[0], rf.inputs["Factor"])
    nt.links.new(rr.outputs["Result"], rf.inputs["A"])
    nt.links.new(rf.outputs["Result"], p.inputs["Roughness"])
    return m


def mat_fur():
    """Ivory goat fur #E8DCC8 with slightly darker roots (Principled Hair, melanin model)."""
    m = bpy.data.materials.new("FurIvory")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = _n(nt, "ShaderNodeOutputMaterial", (400, 0))
    h = _n(nt, "ShaderNodeBsdfHairPrincipled", (100, 0))
    h.parametrization = 'MELANIN'
    hi = _n(nt, "ShaderNodeHairInfo", (-600, 0))
    mel = _n(nt, "ShaderNodeMapRange", (-350, 100))
    mel.inputs["From Min"].default_value = 0.0
    mel.inputs["From Max"].default_value = 0.55
    mel.inputs["To Min"].default_value = 0.30          # roots
    mel.inputs["To Max"].default_value = 0.085         # body / tips
    nt.links.new(hi.outputs["Intercept"], mel.inputs["Value"])
    nt.links.new(mel.outputs["Result"], h.inputs["Melanin"])
    h.inputs["Melanin Redness"].default_value = 0.48
    h.inputs["Tint"].default_value = (0.97, 0.97, 0.98, 1.0)
    h.inputs["Random Color"].default_value = 0.12
    h.inputs["Roughness"].default_value = 0.36
    h.inputs["Radial Roughness"].default_value = 0.6
    h.inputs["Coat"].default_value = 0.12
    h.inputs["Random Roughness"].default_value = 0.2
    nt.links.new(h.outputs[0], out.inputs["Surface"])
    return m


def mat_sleeve():
    """Burnt-orange coated ripstop: 6 mm grid, top-stitched seams (UV V in mm from the cuff edge),
    light snow dusting on upward-facing folds."""
    m = bpy.data.materials.new("SleeveRipstop")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.74
    p.inputs["Sheen Weight"].default_value = 0.0
    p.inputs["Coat Weight"].default_value = 0.0
    uv = _n(nt, "ShaderNodeUVMap", (-1500, 0))
    sep = _n(nt, "ShaderNodeSeparateXYZ", (-1300, 0))
    nt.links.new(uv.outputs["UV"], sep.inputs[0])            # U, V in metres (arc length, length)

    def grid(axis_sock, pitch_mm, y):
        w = _n(nt, "ShaderNodeMath", (-1100, y), operation='MULTIPLY')
        w.inputs[1].default_value = 1000.0 / pitch_mm
        nt.links.new(axis_sock, w.inputs[0])
        f = _n(nt, "ShaderNodeMath", (-950, y), operation='PINGPONG')
        f.inputs[1].default_value = 0.5
        nt.links.new(w.outputs[0], f.inputs[0])
        g = _n(nt, "ShaderNodeMath", (-800, y), operation='LESS_THAN')
        g.inputs[1].default_value = 0.06
        nt.links.new(f.outputs[0], g.inputs[0])
        return g.outputs[0]

    gu = grid(sep.outputs[0], 6.0, -200)
    gv = grid(sep.outputs[1], 6.0, -350)
    rip = _n(nt, "ShaderNodeMath", (-650, -280), operation='MAXIMUM')
    nt.links.new(gu, rip.inputs[0])
    nt.links.new(gv, rip.inputs[1])
    # weave noise
    tc = _n(nt, "ShaderNodeTexCoord", (-1500, -600))
    wn = _n(nt, "ShaderNodeTexNoise", (-1100, -600))
    wn.inputs["Scale"].default_value = 2400.0
    nt.links.new(tc.outputs["Object"], wn.inputs["Vector"])
    # top-stitching: two dashed rows at 4.5 and 8 mm from the cuff edge (V), dash 2.6 mm
    vmm = _n(nt, "ShaderNodeMath", (-1100, -800), operation='MULTIPLY')
    vmm.inputs[1].default_value = 1000.0
    nt.links.new(sep.outputs[1], vmm.inputs[0])
    rows = []
    for k, v0 in enumerate((4.5, 8.0)):
        d = _n(nt, "ShaderNodeMath", (-950, -800 - 120 * k), operation='SUBTRACT')
        d.inputs[1].default_value = v0
        nt.links.new(vmm.outputs[0], d.inputs[0])
        a = _n(nt, "ShaderNodeMath", (-800, -800 - 120 * k), operation='ABSOLUTE')
        nt.links.new(d.outputs[0], a.inputs[0])
        lt = _n(nt, "ShaderNodeMath", (-650, -800 - 120 * k), operation='LESS_THAN')
        lt.inputs[1].default_value = 0.38
        nt.links.new(a.outputs[0], lt.inputs[0])
        rows.append(lt.outputs[0])
    rowmax = _n(nt, "ShaderNodeMath", (-500, -850), operation='MAXIMUM')
    nt.links.new(rows[0], rowmax.inputs[0])
    nt.links.new(rows[1], rowmax.inputs[1])
    umm = _n(nt, "ShaderNodeMath", (-950, -1100), operation='MULTIPLY')
    umm.inputs[1].default_value = 1000.0 / 3.6
    nt.links.new(sep.outputs[0], umm.inputs[0])
    fr = _n(nt, "ShaderNodeMath", (-800, -1100), operation='FRACT')
    nt.links.new(umm.outputs[0], fr.inputs[0])
    dash = _n(nt, "ShaderNodeMath", (-650, -1100), operation='LESS_THAN')
    dash.inputs[1].default_value = 0.72
    nt.links.new(fr.outputs[0], dash.inputs[0])
    stitch = _n(nt, "ShaderNodeMath", (-350, -950), operation='MULTIPLY')
    nt.links.new(rowmax.outputs[0], stitch.inputs[0])
    nt.links.new(dash.outputs[0], stitch.inputs[1])
    # height = ripstop ribs + weave + stitches
    h1 = _n(nt, "ShaderNodeMath", (-450, -450), operation='MULTIPLY_ADD')
    h1.inputs[1].default_value = 0.6
    nt.links.new(rip.outputs[0], h1.inputs[0])
    nt.links.new(wn.outputs["Fac"], h1.inputs[2])
    h2 = _n(nt, "ShaderNodeMath", (-300, -600), operation='MULTIPLY_ADD')
    h2.inputs[1].default_value = 1.6
    nt.links.new(stitch.outputs[0], h2.inputs[0])
    nt.links.new(h1.outputs[0], h2.inputs[2])
    bump = _n(nt, "ShaderNodeBump", (-150, -500))
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.0003
    nt.links.new(h2.outputs[0], bump.inputs["Height"])
    # colour: rust ripstop, stitches pale, snow dust on top-facing areas
    col = _n(nt, "ShaderNodeMix", (-300, 250))
    col.data_type = 'RGBA'
    col.inputs["A"].default_value = C.rgba("#93492D")
    col.inputs["B"].default_value = C.rgba("#B8724F")
    nt.links.new(stitch.outputs[0], col.inputs["Factor"])
    col0 = _n(nt, "ShaderNodeMix", (-480, 250))
    col0.data_type = 'RGBA'
    col0.inputs["A"].default_value = C.rgba("#8A4429")
    col0.inputs["B"].default_value = C.rgba("#9A4D30")
    nt.links.new(wn.outputs["Fac"], col0.inputs["Factor"])
    nt.links.new(col0.outputs["Result"], col.inputs["A"])
    geo = _n(nt, "ShaderNodeNewGeometry", (-1100, 500))
    sepn = _n(nt, "ShaderNodeSeparateXYZ", (-900, 500))
    nt.links.new(geo.outputs["Normal"], sepn.inputs[0])
    up = _n(nt, "ShaderNodeMapRange", (-750, 500))
    up.inputs["From Min"].default_value = 0.35
    up.inputs["From Max"].default_value = 0.8
    nt.links.new(sepn.outputs[2], up.inputs["Value"])
    sn = _n(nt, "ShaderNodeTexNoise", (-900, 700))
    sn.inputs["Scale"].default_value = 420.0
    sn.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], sn.inputs["Vector"])
    sr = _n(nt, "ShaderNodeMapRange", (-750, 700))
    sr.inputs["From Min"].default_value = 0.70
    sr.inputs["From Max"].default_value = 0.76
    nt.links.new(sn.outputs["Fac"], sr.inputs["Value"])
    snow = _n(nt, "ShaderNodeMath", (-550, 600), operation='MULTIPLY')
    nt.links.new(up.outputs["Result"], snow.inputs[0])
    nt.links.new(sr.outputs["Result"], snow.inputs[1])
    cs = _n(nt, "ShaderNodeMix", (-100, 300))
    cs.data_type = 'RGBA'
    cs.inputs["B"].default_value = C.rgba("#F4F6FA")
    nt.links.new(snow.outputs[0], cs.inputs["Factor"])
    nt.links.new(col.outputs["Result"], cs.inputs["A"])
    nt.links.new(cs.outputs["Result"], p.inputs["Base Color"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    rs = _n(nt, "ShaderNodeMath", (-100, 0), operation='MULTIPLY_ADD')
    rs.inputs[1].default_value = 0.1
    rs.inputs[2].default_value = 0.72
    nt.links.new(snow.outputs[0], rs.inputs[0])
    nt.links.new(rs.outputs[0], p.inputs["Roughness"])
    return m


def sleeve_mesh(name, c0, f, length=260.0, r_cuff=30.0, r_far=38.0, seed=3):
    """Tube (local mm) from the cuff c0 back along f. UV: U = arc length (m), V = distance from the
    cuff edge (m). Cuff band 34 mm with a rolled edge; soft compression folds; open far end."""
    rnd = random.Random(seed)
    f = Vector(f).normalized()
    e1 = f.orthogonal().normalized()
    e2 = f.cross(e1)
    nu, nv = 96, 90
    phases = [(rnd.uniform(0, 6.28), rnd.uniform(0.6, 1.4)) for _ in range(6)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows = []
    vlist = []
    for j in range(nv + 1):
        t = j / nv
        s = -3.0 + (length + 3.0) * (t ** 1.6)            # dense near the cuff
        if s < 0:                                          # rolled-in lip at the very edge
            r = r_cuff - 1.6
        elif s < 34.0:
            r = r_cuff + 1.2 * math.sin(min(s / 4.0, 1.0) * math.pi / 2)
        else:
            k = min((s - 34.0) / 90.0, 1.0)
            r = r_cuff + 1.2 + (r_far - r_cuff - 1.2) * (3 * k * k - 2 * k * k * k)
        row = []
        for i in range(nu):
            a = 2 * math.pi * i / nu
            fold = 0.0
            if s > 30:
                for ph, fr in phases:
                    fold += math.sin(s / (14.0 * fr) + ph + 2 * math.sin(a * 2 + ph)) * 0.55
                fold *= min((s - 30) / 30.0, 1.0)
            if 0 <= s < 34:                                  # elastic cuff puckers
                fold += 0.35 * math.sin(a * 18 + s * 0.2)
            rr = r + fold
            p = c0 + f * s + (e1 * math.cos(a) + e2 * math.sin(a)) * rr
            row.append(bm.verts.new(p * MM))
        rows.append(row)
        vlist.append((s, r))
    circ = 2 * math.pi * r_cuff
    for j in range(nv):
        for i in range(nu):
            i2 = (i + 1) % nu
            fc = bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))
            fc.smooth = True
            for loop, (jj, ii) in zip(fc.loops, ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))):
                loop[uvl].uv = (ii / nu * circ * MM, max(vlist[jj][0], 0.0) * MM)
    # inner wall of the rolled lip (so the opening has thickness)
    inner = []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        p = c0 + f * 4.0 + (e1 * math.cos(a) + e2 * math.sin(a)) * (r_cuff - 3.2)
        inner.append(bm.verts.new(p * MM))
    for i in range(nu):
        i2 = (i + 1) % nu
        fc = bm.faces.new((inner[i2], inner[i], rows[0][i], rows[0][i2]))
        fc.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def fur_curves(name, c0, f, n=70000, r0=19.0, band=18.0, seed=7, tip_bias=None):
    """Real strands (hair curves, local mm -> m): roots on a band around the wrist (c0, back along f),
    growing out of the sleeve toward the hoof (-f) and outward, clumped, with soft curl."""
    import numpy as np
    rng = np.random.default_rng(seed)
    f = Vector(f).normalized()
    e1 = f.orthogonal().normalized()
    e2 = f.cross(e1)
    F, E1, E2 = (np.array(v[:]) for v in (f, e1, e2))
    c0 = np.array(Vector(c0)[:])
    th = rng.uniform(0, 2 * np.pi, n)
    t = rng.uniform(-2.0, band, n)
    radial = np.cos(th)[:, None] * E1 + np.sin(th)[:, None] * E2
    rr = r0 + 2.5 * rng.random(n)
    root = c0 + t[:, None] * F + rr[:, None] * radial
    L = rng.uniform(10.0, 17.0, n) * (1.0 + 0.25 * np.clip(t / band, 0, 1))
    L *= np.where(rng.random(n) < 0.08, rng.uniform(1.15, 1.45, n), 1.0)       # ragged strays
    # clumps
    nc = 420
    cth = rng.uniform(0, 2 * np.pi, nc)
    ct = rng.uniform(-2.0, band, nc)
    cpos = np.stack([np.cos(cth), np.sin(cth), ct / 20.0], 1)
    ppos = np.stack([np.cos(th), np.sin(th), t / 20.0], 1)
    # nearest clump (chunked to keep memory low)
    idx = np.empty(n, np.int64)
    for s in range(0, n, 4000):
        d = ((ppos[s:s + 4000, None, :] - cpos[None, :, :]) ** 2).sum(-1)
        idx[s:s + 4000] = d.argmin(1)
    cdir = (-F[None, :] * 0.85 + (np.cos(cth)[:, None] * E1 + np.sin(cth)[:, None] * E2) * 0.50
            + rng.normal(0, 0.22, (nc, 3)))
    cdir /= np.linalg.norm(cdir, axis=1, keepdims=True)
    own = -F[None, :] * 0.85 + radial * 0.45 + rng.normal(0, 0.25, (n, 3))
    own /= np.linalg.norm(own, axis=1, keepdims=True)
    k = 6
    pts = np.zeros((n, k, 3))
    curl_ax = np.cross(own, F[None, :])
    for j in range(k):
        s = j / (k - 1)
        w = 0.45 * s * s                                  # loose clumping toward the tip
        d = own * (1 - w) + cdir[idx] * w
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        droop = (-F[None, :] * 0.25 + radial * 0.05) * (s ** 2)
        wav = curl_ax * (np.sin(s * 3.0 + th[:, None].squeeze() * 7)[:, None] * 0.06 * s)
        pts[:, j, :] = root + (d * s + droop + wav) * L[:, None]
    curves = bpy.data.hair_curves.new(name)
    curves.add_curves([k] * n)
    curves.position_data.foreach_set("vector", (pts.reshape(-1, 3) * MM).astype(np.float32).ravel())
    rad = curves.attributes.new("radius", 'FLOAT', 'POINT')
    prof = np.linspace(1.0, 0.18, k)
    rr_ = (0.07 * prof[None, :] * rng.uniform(0.8, 1.2, (n, 1))).ravel() * MM
    rad.data.foreach_set("value", rr_.astype(np.float32))
    return curves


# ---- explicit mitt layouts in Phone_Root space (mm): ellipsoids (centre, radii along u/v/w, u axis)
MITT_LAYOUTS = {
    # Left support grip (shots 07/08): a fat split-hoof mitten whose two rounded lobes come from the lower
    # left, stacked diagonally, and press onto the phone's left edge from the front-left. The upper lobe
    # overlaps the glass edge by ~8-9 mm (x up to -31.5: never over UI text), the lower lobe meets the edge.
    "L_support": dict(
        parts=[((-52.0, 13.5, 9.5), (22.0, 17.5, 16.5), (0.90, 0.24, -0.36)),     # upper lobe
               ((-55.5, -21.5, 7.0), (21.0, 17.0, 16.5), (0.93, 0.10, -0.36)),    # lower lobe
               ((-76.0, -6.0, 6.0), (24.0, 30.0, 19.5), (0.90, 0.30, -0.30)),     # mitten body
               ((-91.0, -27.0, 9.0), (18.0, 18.0, 17.5), (0.62, 0.70, -0.30))],   # wrist
        cleft=dict(a=(-70.0, -6.5, 9.0), b=(-36.0, -3.0, 2.0), w=6.0, depth=6.5),
        wrist=(-93.0, -31.0, 10.0), fore=(-0.60, -0.70, 0.36)),
    # Right tapping hoof (shots 06/07): from the lower right, one lobe extended so its tip rests on the
    # shutter / a button at `tap` (phone mm), the other lobe folded back. Built AT contact; shape key
    # 'press' squashes the tip when HoofR_Root is pushed 1.6 mm toward the glass (key it on the contact frames).
    "R_tap": dict(
        parts=[((8.5, -76.0, 13.0), (19.0, 15.0, 13.0), (-0.36, 0.72, -0.59)),     # extended lobe
               ((24.0, -90.0, 19.0), (15.5, 14.0, 13.0), (-0.20, 0.35, -0.91)),    # folded lobe
               ((30.0, -101.0, 23.0), (23.0, 25.0, 17.5), (-0.45, 0.85, -0.28)),   # mitten body
               ((46.0, -121.0, 30.0), (17.0, 17.0, 16.0), (-0.50, 0.75, -0.40))],  # wrist
        cleft=dict(a=(30.0, -97.0, 24.0), b=(12.0, -80.0, 17.0), w=5.0, depth=5.0),
        wrist=(48.0, -125.0, 32.0), fore=(0.55, -0.75, 0.36), press=1.6),
}


def _ellipsoid_axes(bm, c, r, u, segs=32, rings=20):
    u = Vector(u).normalized()
    v = Vector((0, 0, 1)).cross(u)
    if v.length < 1e-6:
        v = Vector((0, 1, 0)).cross(u)
    v.normalize()
    w = u.cross(v)
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for vert in ret["verts"]:
        x, y, z = vert.co
        vert.co = Vector(c) + u * (x * r[0]) + v * (y * r[1]) + w * (z * r[2])


def mitt_mesh_layout(name, layout, voxel=0.5):
    """Mitt surface in Phone_Root space (mm-scaled metres): smooth union of ellipsoids (metaballs: one
    mitten body that ends in two fused lobes), cleft carved as a soft groove, then pressed onto the phone."""
    L = MITT_LAYOUTS[layout]
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = 1.2 * MM
    mb.render_resolution = 0.55 * MM
    mb.threshold = 0.6
    VIS = 0.62                                  # visible radius / field radius for stiffness 3, thr 0.6
    for c, r, u in L["parts"]:
        u = Vector(u).normalized()
        v = Vector((0, 0, 1)).cross(u)
        v.normalize()
        w = u.cross(v)
        rot = Matrix((u, v, w)).transposed().to_quaternion()
        e = mb.elements.new(type='ELLIPSOID')
        e.co = Vector(c) * MM
        rmax = max(r)
        e.radius = rmax / VIS * MM
        e.size_x, e.size_y, e.size_z = (r[0] / rmax, r[1] / rmax, r[2] / rmax)
        e.rotation = rot
        e.stiffness = 3.4
    tmp = bpy.data.objects.new(name + "_mbobj", mb)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    out.name = name
    bpy.data.objects.remove(tmp)
    bpy.data.metaballs.remove(mb)
    # cleft groove: pull verts near the cleft line toward it (soft, deepest mid-way, fading at the fork)
    cl = L["cleft"]
    a, b = Vector(cl["a"]), Vector(cl["b"])
    t_ax = (b - a)
    ln = t_ax.length
    t_ax.normalize()
    cu = Vector(L["parts"][0][0]) - Vector(L["parts"][1][0])
    n_pl = (cu - cu.dot(t_ax) * t_ax).normalized()          # plane between the lobes
    for vt in out.vertices:
        p = vt.co / MM
        s_ = (p - a).dot(t_ax)
        if s_ < 0 or s_ > ln * 1.25:
            continue
        dpl = (p - a).dot(n_pl)
        if abs(dpl) > cl["w"]:
            continue
        fade = min(s_ / 9.0, 1.0) * min(max((ln * 1.25 - s_) / (ln * 0.45), 0.0), 1.0)
        k = fade * (1.0 - (dpl / cl["w"]) ** 2) ** 2
        axis_pt = a + t_ax * s_
        radial = p - axis_pt - n_pl * dpl
        if radial.length > 1e-6:
            p = p - radial.normalized() * cl["depth"] * k
        vt.co = p * MM
    newco = contact_project(out, Matrix.Identity(4), relax=6)
    for vt, c in zip(out.vertices, newco):
        vt.co = c
    for poly in out.polygons:
        poly.use_smooth = True
    return out


def build_hoof_layout(coll, phone_root, layout, side_name):
    """Left hoof from an explicit layout: mitt in phone space, re-expressed under HoofX_Root at the wrist."""
    L = MITT_LAYOUTS[layout]
    fore = Vector(L["fore"]).normalized()
    y_l = -fore                                              # root +Y points from the elbow to the hoof
    x_l = Vector((0, 0, 1)).cross(y_l).normalized()
    z_l = x_l.cross(y_l)
    M3 = Matrix((x_l, y_l, z_l)).transposed()
    loc = Vector(L["wrist"])
    l2p = Matrix.Translation(loc) @ M3.to_4x4()
    p2l = l2p.inverted()
    root = bpy.data.objects.new(f"Hoof{side_name}_Root", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.03
    coll.objects.link(root)
    root.parent = phone_root
    root.matrix_parent_inverse = Matrix.Identity(4)
    root.location = loc * MM
    root.rotation_mode = 'QUATERNION'
    root.rotation_quaternion = M3.to_quaternion()
    me = mitt_mesh_layout(f"Hoof{side_name}_Mitt", layout)
    press_co = None
    if L.get("press"):
        # pressed state: everything 1.6 mm deeper (toward -Z of the phone), projected back onto the glass
        push = Vector((0, 0, -L["press"]))
        press_co = contact_project(me, Matrix.Identity(4), push=push, relax=6)
    for vt in me.vertices:
        vt.co = (p2l @ (vt.co / MM)) * MM
    mitt = obj(f"Hoof{side_name}_Mitt", me, coll, root)
    mitt.data.materials.append(mat_mitt())
    if press_co is not None:
        mitt.shape_key_add(name="Basis", from_mix=False)
        sk = mitt.shape_key_add(name="press", from_mix=False)
        for d, c in zip(sk.data, press_co):
            d.co = (p2l @ (c / MM)) * MM
    f_l = Vector((0, -1, 0))
    c0 = Vector((0, 4.0, 0))
    fur = obj(f"Hoof{side_name}_Fur", fur_curves(f"Hoof{side_name}_Fur", c0 + f_l * 4.0, f_l,
                                                  seed=7 if side_name == "L" else 11), coll, root)
    fur.data.materials.append(mat_fur())
    sl = obj(f"Hoof{side_name}_Sleeve", sleeve_mesh(f"Hoof{side_name}_Sleeve", c0 + f_l * 19.0, f_l,
                                                     seed=3 if side_name == "L" else 5), coll, root)
    sl.data.materials.append(mat_sleeve())
    return root


HOOF_POSES = {
    # Phone_Root space (mm). axis: wrist -> pad tips; side: pad B -> pad A; at: where the local point
    # `anchor` (mm, hoof local) goes; fore: wrist -> elbow (sleeve direction).
    # thumb-like front pad A on the glass edge (tip stops at the black border), rear pad B wraps behind
    # the left edge, lower, so the cleft reads from the front; palm and wrist left of the phone.
    "L_support": dict(pose="support", axis=(0.42, 0.905, -0.05), side=(1.0, -0.42, 0.12),
                      anchor=(11.0, 22.0 + 23.0, -1.0), at=(-45.6, 20.0, 11.4),
                      fore=(-0.62, -0.68, 0.30)),
    "R_tap": dict(pose="tap", axis=(-0.30, 0.70, -0.65), side=(1.0, 0.25, 0.0),
                  anchor=(12.2, 24.0 + 28.0 + 10.0, -6.0), at=(0.0, -63.8, 0.0), fore=(0.45, -0.55, 0.70)),
}


def build_hoof(coll, phone_root, key, side_name):
    H_ = HOOF_POSES[key]
    M3 = frame_from(H_["axis"], H_["side"])
    anchor = Vector(H_["anchor"])
    loc = Vector(H_["at"]) - M3 @ anchor
    l2p = Matrix.Translation(loc) @ M3.to_4x4()           # hoof local (mm) -> phone (mm)
    root = bpy.data.objects.new(f"Hoof{side_name}_Root", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.03
    coll.objects.link(root)
    root.parent = phone_root
    root.matrix_parent_inverse = Matrix.Identity(4)
    root.location = loc * MM
    root.rotation_mode = 'QUATERNION'
    root.rotation_quaternion = M3.to_quaternion()
    me = mitt_mesh(f"Hoof{side_name}_Mitt", H_["pose"])
    newco = contact_project(me, l2p)
    for v, c in zip(me.vertices, newco):
        v.co = c
    mitt = obj(f"Hoof{side_name}_Mitt", me, coll, root)
    mitt.data.materials.append(mat_mitt())
    if H_["pose"] == "tap":
        # 'press': pad tip squashed on the glass when the root is pushed 1.6 mm toward it
        mitt.shape_key_add(name="Basis", from_mix=False)
        sk = mitt.shape_key_add(name="press", from_mix=False)
        push = Vector((0, 0, -1.6))
        pco = contact_project(me, l2p, push=push, relax=6)
        for d, c in zip(sk.data, pco):
            d.co = c
    fore_l = (M3.inverted() @ Vector(H_["fore"])).normalized()
    c0 = Vector((0, -2.0, 0.5))
    fur = obj(f"Hoof{side_name}_Fur", fur_curves(f"Hoof{side_name}_Fur", c0 + fore_l * 6.0, fore_l,
                                                  seed=7 if side_name == "L" else 11), coll, root)
    fur.data.materials.append(mat_fur())
    sl = obj(f"Hoof{side_name}_Sleeve", sleeve_mesh(f"Hoof{side_name}_Sleeve", c0 + fore_l * 22.0, fore_l,
                                                     seed=3 if side_name == "L" else 5), coll, root)
    sl.data.materials.append(mat_sleeve())
    tgt = bpy.data.objects.new(f"Hoof{side_name}_Target", None)
    tgt.empty_display_size = 0.01
    coll.objects.link(tgt)
    tgt.parent = phone_root
    tgt.location = Vector(H_["at"]) * MM
    return root


# ---------------------------------------------------------------------------------------------
# look-dev
# ---------------------------------------------------------------------------------------------
def lookdev_phone(out, still_exr):
    import phone_screen as PS
    sc = bpy.context.scene
    C.setup_render("CYCLES", res=(960, 540), samples=48)
    sc.cycles.use_denoising = True
    C.world_sky(14.0, 71.0)
    C.sun_lamp(14.0, 71.0, strength=45.0)
    PS.set_source(still_exr)
    root = bpy.data.objects["Phone_Root"]
    root.location = (0, 0, 0.12)
    root.rotation_euler = (math.radians(78), 0, math.radians(-18))
    bpy.ops.mesh.primitive_plane_add(size=30)
    bpy.context.object.data.materials.append(C.new_material("snow", "#F2F4F7", rough=0.55))
    cam = C.camera("Cam", focal=65, loc=(0.18, -0.62, 0.22), target=(0.0, 0.0, 0.125), fstop=4.0)
    C.render_still(out)
    print("WROTE", out)


def snow_ground(size=40.0):
    bpy.ops.mesh.primitive_plane_add(size=size)
    g = bpy.context.object
    g.name = "LookdevSnow"
    m = C.new_material("LookdevSnow", "#F3F5F8", rough=0.6)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Subsurface Weight"].default_value = 0.25
    p.inputs["Subsurface Radius"].default_value = (0.5, 0.6, 0.8)
    p.inputs["Subsurface Scale"].default_value = 0.02
    g.data.materials.append(m)
    return g


def place_shot08_rig(cam_dist=0.553, tilt_deg=35.0, phone_h=0.78, yaw_deg=2.5, fstop=3.2):
    """Phone facing a camera that looks down tilt_deg; returns the camera."""
    root = bpy.data.objects["Phone_Root"]
    root.location = (0, 0, phone_h)
    root.rotation_euler = (math.radians(90 - tilt_deg), 0, 0)
    bpy.context.view_layer.update()
    mw = root.matrix_world
    zp = (mw.to_3x3() @ Vector((0, 0, 1))).normalized()
    yp = (mw.to_3x3() @ Vector((0, 1, 0))).normalized()
    xp = (mw.to_3x3() @ Vector((1, 0, 0))).normalized()
    centre = mw.translation
    camloc = centre + zp * cam_dist - xp * 0.019 + yp * 0.002
    camloc = centre + (Matrix.Rotation(math.radians(yaw_deg), 3, yp) @ (camloc - centre))
    cam = C.camera("Cam", focal=65, loc=camloc, target=centre - xp * 0.019 + yp * 0.002, fstop=fstop)
    cam.data.dof.focus_distance = (camloc - centre).length
    # roll so the phone's up stays up
    bpy.context.view_layer.update()
    return cam


def lookdev_grip08(out, still_exr, hide=("HoofR",)):
    import phone_screen as PS
    sc = bpy.context.scene
    C.setup_render("CYCLES", res=(960, 540), samples=40)
    sc.cycles.use_denoising = True
    rot = C.sun_rot_for_azimuth(0.8, 0.6)
    C.world_sky(14.0, rot)
    C.sun_lamp(14.0, rot, strength=45.0)
    PS.set_source(still_exr)
    for cname in hide:
        c = bpy.data.collections.get(cname)
        if c:
            for o in c.objects:
                o.hide_render = True
    snow_ground()
    place_shot08_rig(fstop=5.6)
    import time
    t0 = time.time()
    C.render_still(out)
    print(f"TIME render: {time.time() - t0:.1f}s")
    print("WROTE", out)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    C.reset()
    sc = bpy.context.scene
    coll = bpy.data.collections.new("Phone")
    sc.collection.children.link(coll)
    root = build_phone(coll)
    import time
    for key, side in (("L_support", "L"), ("R_tap", "R")):
        t0 = time.time()
        hc = bpy.data.collections.new(f"Hoof{side}")
        sc.collection.children.link(hc)
        if key in MITT_LAYOUTS:
            build_hoof_layout(hc, root, key, side)
        else:
            build_hoof(hc, root, key, side)
        print(f"TIME hoof {side}: {time.time() - t0:.1f}s")
    path = C.save(os.path.join(C.BLEND, "phone.blend"))
    print("SAVED", path)
    exr = os.path.expanduser("~/summit-assets/film/cache/ui/graded/d-result.exr")
    tag = next((a.split("=", 1)[1] for a in argv if a.startswith("--tag=")), "v1")
    if "--preview" in argv:
        lookdev_phone(os.path.join(C.PREVIEWS, "phone", f"lookdev_phone_{tag}.png"), exr)
    if "--grip08" in argv:
        lookdev_grip08(os.path.join(C.PREVIEWS, "phone", f"lookdev_grip08_{tag}.png"), exr)


if __name__ == "__main__":
    main()

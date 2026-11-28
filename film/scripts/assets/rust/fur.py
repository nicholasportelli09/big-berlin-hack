"""Fur for Rust: legacy particle hair (type HAIR) with interpolated children, lengths and densities from
vertex groups computed from the same shapes that built the head. Renders in Cycles (Principled Hair BSDF)
and Eevee; no caches, follows the armature (particle modifier sits after the armature modifier).

Systems:  head fur (face/cranium/neck/cheek tufts), beard, brows (dark), mitt wrists.
Counts are set per system; `quality` scales children for previews vs finals.
"""
import math
import bpy
import numpy as np

from . import sdf as S
from . import blutil as B
from . import head as HD
from .design import U, u, COL
from .materials import lin, NB


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def hair_mat(name, tip, root, rough=0.38, melanin=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = NB(m)
    hi = b.n('ShaderNodeHairInfo')
    col = b.ramp(hi.outputs['Intercept'], [(0.0, lin(root)), (0.55, lin(tip)), (1.0, lin(tip))])
    nz = b.n('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 3.0
    b.link(hi.outputs['Random'], nz.inputs['Vector'])
    col = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.25), col, lin(root))
    h = b.n('ShaderNodeBsdfHairPrincipled')
    try:
        h.parametrization = 'COLOR'
    except Exception:
        pass
    b.link(col, h.inputs['Color'])
    h.inputs['Roughness'].default_value = rough
    h.inputs['Radial Roughness'].default_value = 0.35
    h.inputs['Coat'].default_value = 0.08
    h.inputs['IOR'].default_value = 1.55
    b.out(h.outputs[0])
    return m


def _system(ob, name, mat, count, length, children, density_group=None, length_group=None, normal=1.0,
            align=(0, 0, 0), clump=0.35, clump_shape=0.0, rough1=0.0015, rough_end=0.002, rough2=0.0,
            root_r=0.00022, tip_r=0.00002, steps=4, seed=1, twist=0.0, kink=None, child_radius=0.006):
    if mat.name not in [m.name for m in ob.data.materials if m]:
        ob.data.materials.append(mat)
    slot = [m.name for m in ob.data.materials].index(mat.name) + 1
    mod = ob.modifiers.new(name, 'PARTICLE_SYSTEM')
    ps = mod.particle_system
    st = ps.settings
    st.name = name
    st.type = 'HAIR'
    st.use_advanced_hair = True
    st.count = count
    st.emit_from = 'FACE'
    st.distribution = 'JIT'
    st.use_emit_random = True
    st.use_even_distribution = True
    # hair vector = 4 * (normal_factor * n + object_align_factor): scale both to the wanted length
    nrm = math.sqrt(normal * normal + sum(a * a for a in align)) or 1.0
    sc = length / (4.0 * nrm)
    st.normal_factor = normal * sc
    st.object_align_factor = tuple(a * sc for a in align)
    st.factor_random = 0.08 * sc
    st.hair_step = steps
    st.display_step = 3
    st.render_step = 3
    st.material = slot
    st.child_type = 'INTERPOLATED'
    st.child_percent = max(1, children // 4)
    st.rendered_child_count = children
    st.child_radius = child_radius
    st.clump_factor = clump
    st.clump_shape = clump_shape
    st.roughness_1 = rough1
    st.roughness_1_size = 1.0
    st.roughness_endpoint = rough_end
    st.roughness_end_shape = 1.0
    st.roughness_2 = rough2
    st.roughness_2_size = 1.0
    st.twist = twist
    if kink:
        st.kink = kink
    st.root_radius = 1.0
    st.tip_radius = tip_r / root_r
    st.radius_scale = root_r
    st.use_close_tip = True
    ps.seed = seed
    if density_group:
        ps.vertex_group_density = density_group
    if length_group:
        ps.vertex_group_length = length_group
    return ps


def head_masks(ob):
    """Density / length weights for the head fur (world verts -> design space for the shapes)."""
    v = B.verts_np(ob)
    vd = HD.D(v)
    part = HD.head_design()
    n = len(v)
    # mouth verts (material slot 1) -> no hair
    me = ob.data
    mi = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get('material_index', mi)
    loops_tot = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get('loop_total', loops_tot)
    lv = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', lv)
    mouth_v = np.zeros(n, dtype=bool)
    mouth_v[lv[np.repeat(mi, loops_tot) == 1]] = True
    at = me.attributes['muzzle'].data
    muz = np.empty(n, dtype=np.float32)
    at.foreach_get('value', muz)
    # eyes: keep hair out of the opening
    eye_d = np.full(n, 1e9)
    for s in (1, -1):
        c, R = HD.eye_frame(s)
        eye_d = np.minimum(eye_d, np.linalg.norm(v - c, axis=1))
    r = HD.eye_radius()
    near_eye = smoothstep(r * 1.22, r * 1.45, eye_d)
    # region distances
    tuft = np.full(n, 1e9)
    beard = np.full(n, 1e9)
    for op, prim, k in part.ops:
        if op != 'add':
            continue
        if prim.name.startswith('tuft'):
            tuft = np.minimum(tuft, prim(vd))
        elif prim.name == 'beard':
            beard = np.minimum(beard, prim(vd))
    tuftness = smoothstep(0.035 * U, 0.0, tuft)
    beardness = smoothstep(0.030 * U, 0.0, beard) * smoothstep(3.36 * U, 3.30 * U, vd[:, 2])
    z = vd[:, 2]
    y = vd[:, 1]
    back = smoothstep(-0.10 * U, 0.25 * U, y)         # back of head / nape
    top = smoothstep(3.80 * U, 3.98 * U, z)
    neck = smoothstep(3.30 * U, 3.05 * U, z)
    dens = (1.0 - smoothstep(0.25, 0.75, muz)) * near_eye * (~mouth_v)
    dens = np.clip(dens, 0, 1)
    L = 0.20 + 0.16 * top + 0.12 * back + 0.06 * neck + 0.02 * tuftness
    L = L * (0.45 + 0.55 * near_eye) * (1.0 - 0.6 * smoothstep(0.2, 0.7, muz))
    L = np.clip(L, 0.08, 1.0)
    head_dens = dens * (1.0 - beardness)
    tuft_core = smoothstep(0.012 * U, 0.0, tuft)
    return dict(head_density=head_dens, head_length=L, beard_density=beardness * (~mouth_v),
                beard_length=0.55 + 0.45 * beardness, tuft_density=tuft_core * near_eye,
                tuft_length=0.5 + 0.5 * tuft_core)


def add_fur(objs, mats, quality=1.0):
    fur_tip, fur_root = "#D6C9B2", "#94856F"
    m_fur = hair_mat("Rust_hair_fur", fur_tip, fur_root, 0.42)
    m_beard = hair_mat("Rust_hair_beard", "#E6DCCB", "#B4A48C", 0.40)
    m_brow = hair_mat("Rust_hair_brow", "#4A433E", "#2E2926", 0.48)
    head = objs['head']
    mk = head_masks(head)
    for k_, w in mk.items():
        B.vgroup(head, k_, w)
    ch = lambda n: max(2, int(n * quality))
    _system(head, "Fur_head", m_fur, count=10000, length=0.015, children=ch(24),
            density_group="head_density", length_group="head_length", normal=0.28, align=(0.0, 0.55, -0.55),
            clump=0.6, clump_shape=0.3, rough1=0.0006, rough_end=0.0008, root_r=0.00015, tip_r=0.00001, seed=3,
            child_radius=0.0035)
    _system(head, "Fur_beard", m_beard, count=700, length=0.019, children=ch(30),
            density_group="beard_density", length_group="beard_length", normal=0.2, align=(0.0, -0.10, -1.0),
            clump=0.92, clump_shape=0.5, rough1=0.0006, rough_end=0.0006, root_r=0.00018, tip_r=0.00001, seed=5,
            child_radius=0.006)
    _system(head, "Fur_tufts", m_fur, count=900, length=0.011, children=ch(30),
            density_group="tuft_density", length_group="tuft_length", normal=0.30, align=(0.0, 0.62, -0.35),
            clump=0.85, clump_shape=0.5, rough1=0.0002, rough_end=0.0002, root_r=0.00016, tip_r=0.00001, seed=9,
            child_radius=0.004)
    for side, L in ((1, '.L'), (-1, '.R')):
        er = objs['ear' + L]
        ei = np.empty(len(er.data.vertices), dtype=np.float32)
        er.data.attributes['ear_inner'].data.foreach_get('value', ei)
        B.vgroup(er, "fur_density", 1.0 - smoothstep(0.0, 0.3, ei))
        _system(er, "Fur_ear" + L, m_fur, count=700, length=0.0035, children=ch(10), density_group="fur_density",
                normal=0.6, align=(0.0, 0.2, -0.2), clump=0.2, rough1=0.0003, rough_end=0.0004, root_r=0.00012,
                tip_r=0.00001, seed=21 + side, child_radius=0.002)
        br = objs['brow' + L]
        bv = B.verts_np(br)
        B.vgroup(br, "brow_density", np.ones(len(bv)))
        _system(br, "Fur_brow" + L, m_brow, count=500, length=0.0042, children=ch(12), normal=0.5,
                align=(side * 0.5, 0.0, 0.2), clump=0.25, rough1=0.0004, rough_end=0.0005, root_r=0.00018,
                tip_r=0.00002, seed=7 + side, child_radius=0.002)
        mt = objs['mitt' + L]
        hv = np.empty(len(mt.data.vertices), dtype=np.float32)
        mt.data.attributes['hoof'].data.foreach_get('value', hv)
        B.vgroup(mt, "fur_density", 1.0 - smoothstep(0.05, 0.6, hv))
        B.vgroup(mt, "fur_length", 0.6 + 0.4 * (1.0 - smoothstep(0.0, 0.7, hv)))
        _system(mt, "Fur_mitt" + L, m_fur, count=1500, length=0.009, children=ch(20),
                density_group="fur_density", length_group="fur_length", normal=0.5, align=(0.0, 0.0, -0.9),
                clump=0.4, rough1=0.0008, rough_end=0.0012, root_r=0.00016, tip_r=0.00001, seed=11 + side,
                child_radius=0.004)
    sc = bpy.context.scene
    try:
        sc.cycles_curves.shape = 'THICK'
        sc.cycles_curves.subdivisions = 2
    except Exception:
        pass
    print("[rust] fur systems added")

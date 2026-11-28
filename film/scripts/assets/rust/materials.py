"""Materials for Rust (Cycles look-dev; all procedural, nothing to pack).

Skinned meshes carry a 'rest' point attribute (rest-pose object coords) so procedural textures stick to the
cloth/fur when the rig moves. Soft region masks (muzzle, nose, hoof, ear_inner, wear) are point attributes
written by the build.
"""
import bpy
from .design import COL


def lin(hex_):
    h = hex_.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


class NB:
    """Tiny node-graph builder."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def n(self, kind, **kw):
        node = self.nt.nodes.new(kind)
        for k, v in kw.items():
            if k == 'inputs':
                for ik, iv in v.items():
                    node.inputs[ik].default_value = iv
            else:
                setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        m = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.link(v, m.inputs[i])
        return m.outputs[0]

    def vmath(self, op, a, b=None):
        m = self.n('ShaderNodeVectorMath', operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, list)):
                m.inputs[i].default_value = v
            else:
                self.link(v, m.inputs[i])
        return m.outputs[0] if op not in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else m.outputs['Value']

    def mix(self, fac, a, b, blend='MIX'):
        m = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = v
            else:
                self.link(v, sock)
        return m.outputs[2]

    def mixf(self, fac, a, b):
        m = self.n('ShaderNodeMix', data_type='FLOAT')
        for sock, v in ((m.inputs[0], fac), (m.inputs[2], a), (m.inputs[3], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            else:
                self.link(v, sock)
        return m.outputs[0]

    def attr(self, name, kind='GEOMETRY'):
        a = self.n('ShaderNodeAttribute', attribute_name=name, attribute_type=kind)
        return a

    def ramp(self, fac, stops):
        r = self.n('ShaderNodeValToRGB')
        cr = r.color_ramp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = stops[0][1]
        for pos, col in stops[1:]:
            e = cr.elements.new(pos)
            e.color = col
        self.link(fac, r.inputs[0])
        return r.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dims='3D'):
        t = self.n('ShaderNodeTexNoise', noise_dimensions=dims)
        t.inputs['Scale'].default_value = scale
        t.inputs['Detail'].default_value = detail
        t.inputs['Roughness'].default_value = rough
        if vec is not None:
            self.link(vec, t.inputs['Vector'])
        return t

    def out(self, shader, disp=None):
        o = self.n('ShaderNodeOutputMaterial')
        self.link(shader, o.inputs['Surface'])
        if disp is not None:
            self.link(disp, o.inputs['Displacement'])
        return o


def _mat(name):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    return bpy.data.materials.new(name)


def rest_vec(b):
    return b.attr('rest').outputs['Vector']


def bump(b, height, strength=0.3, dist=0.001, normal=None):
    n = b.n('ShaderNodeBump')
    n.inputs['Strength'].default_value = strength
    n.inputs['Distance'].default_value = dist
    b.link(height, n.inputs['Height'])
    if normal is not None:
        b.link(normal, n.inputs['Normal'])
    return n.outputs['Normal']


# ---------------------------------------------------------------- fur skin (head, mitt fur, lids)

def fur_skin(name="Rust_fur"):
    m = _mat(name)
    b = NB(m)
    p = b.n('ShaderNodeBsdfPrincipled')
    v = rest_vec(b)
    nz = b.noise(v, 90.0, 6.0, 0.6)
    nz2 = b.noise(v, 14.0, 3.0, 0.5)
    base = b.mix(b.math('MULTIPLY', nz2.outputs['Fac'], 0.6), lin("#D8CAB2"), lin("#C9B9A0"))
    base = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.35), base, lin("#B5A58C"))
    # muzzle skin / nose blend
    mz = b.attr('muzzle').outputs['Fac']
    ns = b.attr('nose').outputs['Fac']
    skin = b.mix(b.math('MULTIPLY', nz2.outputs['Fac'], 0.5), lin("#8E7F77"), lin(COL['muzzle']))
    base = b.mix(mz, base, skin)
    base = b.mix(ns, base, lin(COL['nose']))
    base = b.mix(b.attr('mouthmask').outputs['Fac'], base, lin("#2A1414"))
    b.link(base, p.inputs['Base Color'])
    rough = b.mixf(ns, 0.78, 0.38)
    b.link(rough, p.inputs['Roughness'])
    sheen = b.mixf(mz, 0.55, 0.0)
    b.link(sheen, p.inputs['Sheen Weight'])
    p.inputs['Sheen Roughness'].default_value = 0.45
    p.inputs['Sheen Tint'].default_value = lin("#FFF4E0")
    p.inputs['Subsurface Weight'].default_value = 0.12
    p.inputs['Subsurface Radius'].default_value = (0.9, 0.55, 0.4)
    p.inputs['Subsurface Scale'].default_value = 0.004
    # fine fur-direction bump (noise stretched) + pebbled nose
    fb = b.noise(v, 420.0, 2.0, 0.5)
    hn = b.mixf(ns, 0.0, 1.0)
    vor = b.n('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 900.0
    b.link(v, vor.inputs['Vector'])
    h = b.mixf(hn, fb.outputs['Fac'], vor.outputs['Distance'])
    b.link(bump(b, h, 0.12, 0.0006), p.inputs['Normal'])
    # mouth interior uses slot 1
    b.out(p.outputs[0])
    return m


def mouth_mat():
    m = _mat("Rust_mouth")
    b = NB(m)
    p = b.n('ShaderNodeBsdfPrincipled', inputs={'Base Color': lin(COL['mouth']), 'Roughness': 0.45,
                                                 'Subsurface Weight': 0.2})
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.3, 0.25)
    p.inputs['Subsurface Scale'].default_value = 0.003
    b.out(p.outputs[0])
    return m


def simple(name, col, rough=0.5, metal=0.0, **kw):
    m = _mat(name)
    b = NB(m)
    p = b.n('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = lin(col)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for k, v in kw.items():
        p.inputs[k.replace('_', ' ')].default_value = v
    b.out(p.outputs[0])
    return m


# ---------------------------------------------------------------- eyes

def eye_mat():
    """Eyeball in its own object space: gaze = local -Y. Iris amber with limbal ring, horizontal bar pupil."""
    from .design import EYE_R, U, HEAD_SCALE
    r = EYE_R * U * HEAD_SCALE
    m = _mat("Rust_eye")
    b = NB(m)
    tc = b.n('ShaderNodeTexCoord')
    sep = b.n('ShaderNodeSeparateXYZ')
    b.link(tc.outputs['Object'], sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    # radial distance in the iris plane (normalised by eyeball radius)
    rr = b.math('DIVIDE', b.math('SQRT', b.math('ADD', b.math('MULTIPLY', x, x), b.math('MULTIPLY', z, z))), r)
    front = b.math('LESS_THAN', y, 0.0)
    R_IRIS = 0.77    # sin of iris half-angle (~50 deg): whole round iris visible, lid rests on its top
    iris = b.math('MULTIPLY', b.math('LESS_THAN', rr, R_IRIS), front)
    # pupil: horizontal capsule in (x, z)
    pw, ph = 0.45 * r, 0.19 * r
    ax = b.math('MAXIMUM', b.math('SUBTRACT', b.math('ABSOLUTE', x), pw - ph), 0.0)
    pd = b.math('SUBTRACT', b.math('SQRT', b.math('ADD', b.math('MULTIPLY', ax, ax), b.math('MULTIPLY', z, z))), ph)
    pupil = b.math('MULTIPLY', b.math('LESS_THAN', pd, 0.0), front)
    # iris colour: radial ramp + angular streaks
    t = b.math('DIVIDE', rr, R_IRIS)
    col = b.ramp(t, [(0.0, lin("#7A4A14")), (0.30, lin("#C88A2C")), (0.52, lin("#D9A040")),
                     (0.74, lin("#B47628")), (0.88, lin(COL['iris'])), (0.95, lin("#4A2C0E")), (1.0, lin("#2A1A0C"))])
    ang = b.math('ARCTAN2', z, x)
    st = b.n('ShaderNodeTexNoise', noise_dimensions='2D')
    st.inputs['Scale'].default_value = 3.0
    st.inputs['Detail'].default_value = 8.0
    cmb = b.n('ShaderNodeCombineXYZ')
    b.link(b.math('MULTIPLY', ang, 6.0), cmb.inputs[0])
    b.link(b.math('MULTIPLY', t, 1.2), cmb.inputs[1])
    b.link(cmb.outputs[0], st.inputs['Vector'])
    streak = b.math('MULTIPLY', b.math('SUBTRACT', st.outputs['Fac'], 0.5), 0.7)
    col = b.mix(b.math('ADD', 0.5, streak), b.mix(0.35, col, lin("#5A3410"), 'MULTIPLY'), col)
    sclera = lin(COL['sclera'])
    c = b.mix(iris, sclera, col)
    c = b.mix(pupil, c, lin(COL['pupil']))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.35
    p.inputs['Subsurface Weight'].default_value = 0.0
    b.out(p.outputs[0])
    return m


def cornea_mat():
    m = _mat("Rust_cornea")
    b = NB(m)
    tr = b.n('ShaderNodeBsdfTransparent')
    gl = b.n('ShaderNodeBsdfGlossy', inputs={'Roughness': 0.03})
    gl.inputs['Color'].default_value = (1, 1, 1, 1)
    fr = b.n('ShaderNodeFresnel', inputs={'IOR': 1.45})
    mx = b.n('ShaderNodeMixShader')
    b.link(fr.outputs[0], mx.inputs[0])
    b.link(tr.outputs[0], mx.inputs[1])
    b.link(gl.outputs[0], mx.inputs[2])
    lp = b.n('ShaderNodeLightPath')
    mx2 = b.n('ShaderNodeMixShader')
    b.link(lp.outputs['Is Shadow Ray'], mx2.inputs[0])
    b.link(mx.outputs[0], mx2.inputs[1])
    tr2 = b.n('ShaderNodeBsdfTransparent')
    b.link(tr2.outputs[0], mx2.inputs[2])
    b.out(mx2.outputs[0])
    m.surface_render_method = 'DITHERED'
    return m


def lid_mat():
    """Fur-coloured lid with a darker lash line along the edge (edge plane stored as 'lidedge' attr)."""
    m = _mat("Rust_lid")
    b = NB(m)
    e = b.attr('lidedge').outputs['Fac']
    v = rest_vec(b)
    nz = b.noise(v, 120.0, 4.0, 0.5)
    base = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.4), lin("#C9BBA3"), lin("#B3A38B"))
    c = b.mix(e, base, lin("#2E2826"))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.7
    p.inputs['Sheen Weight'].default_value = 0.4
    b.out(p.outputs[0])
    return m


# ---------------------------------------------------------------- horn, brows, ears

def horn_mat():
    m = _mat("Rust_horn")
    b = NB(m)
    v = rest_vec(b)
    tip = b.attr('horn_t').outputs['Fac']
    nz = b.noise(v, 60.0, 6.0, 0.6)
    c = b.mix(tip, lin("#3A322D"), lin(COL['horn_tip']))
    c = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.3), c, lin("#4E443D"))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.5
    p.inputs['Specular IOR Level'].default_value = 0.35
    p.inputs['Coat Weight'].default_value = 0.08
    p.inputs['Coat Roughness'].default_value = 0.35
    fine = b.n('ShaderNodeTexWave', wave_type='RINGS', rings_direction='SPHERICAL')
    b.link(v, fine.inputs['Vector'])
    fine.inputs['Scale'].default_value = 300.0
    fine.inputs['Distortion'].default_value = 6.0
    b.link(bump(b, b.math('ADD', fine.outputs['Fac'], nz.outputs['Fac']), 0.15, 0.0008), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def brow_mat():
    m = _mat("Rust_brow")
    b = NB(m)
    v = rest_vec(b)
    nz = b.noise(v, 260.0, 4.0, 0.6)
    c = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.5), lin(COL['brow']), lin("#6A615A"))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.8
    p.inputs['Sheen Weight'].default_value = 0.6
    b.link(bump(b, nz.outputs['Fac'], 0.4, 0.001), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def ear_mat():
    m = _mat("Rust_ear")
    b = NB(m)
    v = rest_vec(b)
    inner = b.attr('ear_inner').outputs['Fac']
    nz = b.noise(v, 90.0, 4.0, 0.5)
    fur = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.4), lin(COL['fur']), lin("#D6C7AE"))
    pink = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.5), lin(COL['ear']), lin("#C99083"))
    c = b.mix(inner, fur, pink)
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    b.link(b.mixf(inner, 0.75, 0.5), p.inputs['Roughness'])
    b.link(b.mixf(inner, 0.1, 0.35), p.inputs['Subsurface Weight'])
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.25)
    p.inputs['Subsurface Scale'].default_value = 0.006
    b.link(b.mixf(inner, 0.5, 0.0), p.inputs['Sheen Weight'])
    b.out(p.outputs[0])
    return m


# ---------------------------------------------------------------- suit, mitt hoof, gear

def suit_mat():
    m = _mat("Rust_suit")
    b = NB(m)
    v = rest_vec(b)
    p = b.n('ShaderNodeBsdfPrincipled')
    nz = b.noise(v, 18.0, 5.0, 0.55)
    nz2 = b.noise(v, 140.0, 3.0, 0.5)
    base = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.55), lin("#9C4C2E"), lin("#82381F"))
    base = b.mix(b.math('MULTIPLY', nz2.outputs['Fac'], 0.25), base, lin("#B86A48"))
    wear = b.attr('wear').outputs['Fac']
    dust = b.mix(b.math('MULTIPLY', nz2.outputs['Fac'], 0.8), lin("#B98A70"), lin("#C9A48E"))
    base = b.mix(b.math('MULTIPLY', wear, b.math('ADD', 0.35, b.math('MULTIPLY', nz.outputs['Fac'], 0.6))), base,
                 dust)
    lining = b.attr('lining').outputs['Fac']
    seam = b.attr('seam').outputs['Fac']
    # fold cavities read darker (Cycles pointiness; Eevee ignores it)
    geo = b.n('ShaderNodeNewGeometry')
    cav = b.n('ShaderNodeMapRange', inputs={'From Min': 0.43, 'From Max': 0.50, 'To Min': 1.0, 'To Max': 0.0})
    cav.clamp = True
    b.link(geo.outputs['Pointiness'], cav.inputs['Value'])
    base = b.mix(b.math('MULTIPLY', cav.outputs[0], 0.55), base, lin("#5E2614"))
    # stitches: dashes along the seam (cheap: 3D sine product in rest space)
    sx = b.n('ShaderNodeSeparateXYZ')
    b.link(v, sx.inputs[0])
    dash = b.math('GREATER_THAN', b.math('SINE', b.math('MULTIPLY', b.math('ADD', b.math('ADD', sx.outputs[0],
                                                                                           sx.outputs[1]),
                                                                         sx.outputs[2]), 1400.0)), 0.3)
    stitch = b.math('MULTIPLY', b.math('MULTIPLY', seam, dash), 1.0)
    base = b.mix(b.math('MULTIPLY', seam, 0.35), base, lin("#6E2E1A"))
    base = b.mix(b.math('MULTIPLY', stitch, 0.45), base, lin("#C87A55"))
    base = b.mix(lining, base, lin(COL['lining']))
    b.link(base, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.6
    p.inputs['Sheen Weight'].default_value = 0.25
    p.inputs['Sheen Roughness'].default_value = 0.45
    p.inputs['Sheen Tint'].default_value = lin("#F0B898")
    # ripstop grid: lattice of thin raised lines every ~6 mm, fine weave noise, soft cloth wrinkles
    sc = b.vmath('MULTIPLY', v, (165.0, 165.0, 165.0))
    fr = b.vmath('FRACTION', sc)
    sep = b.n('ShaderNodeSeparateXYZ')
    b.link(fr, sep.inputs[0])
    lines = None
    for i in range(3):
        d = b.math('ABSOLUTE', b.math('SUBTRACT', sep.outputs[i], 0.5))
        ln = b.math('GREATER_THAN', d, 0.44)
        lines = ln if lines is None else b.math('MAXIMUM', lines, ln)
    weave = b.noise(v, 900.0, 2.0, 0.6)
    wr = b.n('ShaderNodeTexNoise', noise_dimensions='3D')
    wr.inputs['Scale'].default_value = 28.0
    wr.inputs['Detail'].default_value = 3.0
    wr.inputs['Distortion'].default_value = 1.5
    b.link(v, wr.inputs['Vector'])
    h = b.math('ADD', b.math('MULTIPLY', lines, 0.18), b.math('MULTIPLY', weave.outputs['Fac'], 0.12))
    h = b.math('ADD', h, b.math('MULTIPLY', wr.outputs['Fac'], 1.4))
    h = b.math('SUBTRACT', h, b.math('MULTIPLY', seam, 0.9))
    b.link(bump(b, h, 0.22, 0.0012), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def mitt_mat():
    m = _mat("Rust_mitt")
    b = NB(m)
    v = rest_vec(b)
    hoof = b.attr('hoof').outputs['Fac']
    nz = b.noise(v, 80.0, 4.0, 0.5)
    fur = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.5), lin(COL['fur']), lin("#D3C3A9"))
    rub = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.6), lin(COL['hoof']), lin("#4A4440"))
    c = b.mix(hoof, fur, rub)
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    b.link(b.mixf(hoof, 0.8, 0.62), p.inputs['Roughness'])
    b.link(b.mixf(hoof, 0.55, 0.0), p.inputs['Sheen Weight'])
    vor = b.n('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 700.0
    b.link(v, vor.inputs['Vector'])
    h = b.math('MULTIPLY', vor.outputs['Distance'], hoof)
    b.link(bump(b, h, 0.35, 0.0006), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def webbing_mat():
    m = _mat("Rust_webbing")
    b = NB(m)
    uvn = b.n('ShaderNodeUVMap', uv_map='strap')
    sep = b.n('ShaderNodeSeparateXYZ')
    b.link(uvn.outputs[0], sep.inputs[0])
    along, across = sep.outputs[0], sep.outputs[1]
    ribs = b.math('SINE', b.math('MULTIPLY', across, 80.0))
    weave = b.math('SINE', b.math('MULTIPLY', along, 2600.0))
    edge = b.math('GREATER_THAN', b.math('ABSOLUTE', b.math('SUBTRACT', across, 0.5)), 0.40)
    h = b.math('ADD', b.math('MULTIPLY', ribs, 0.5), b.math('MULTIPLY', weave, 0.25))
    h = b.math('ADD', h, b.math('MULTIPLY', edge, 0.8))
    p = b.n('ShaderNodeBsdfPrincipled')
    c = b.mix(b.math('MULTIPLY', edge, 0.6), lin(COL['webbing']), lin("#2A3235"))
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.72
    p.inputs['Sheen Weight'].default_value = 0.25
    b.link(bump(b, h, 0.25, 0.0004), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def zip_mat():
    m = _mat("Rust_zip")
    b = NB(m)
    uvn = b.n('ShaderNodeUVMap', uv_map='strap')
    sep = b.n('ShaderNodeSeparateXYZ')
    b.link(uvn.outputs[0], sep.inputs[0])
    teeth = b.math('SINE', b.math('MULTIPLY', sep.outputs[0], 3000.0))
    mid = b.math('LESS_THAN', b.math('ABSOLUTE', b.math('SUBTRACT', sep.outputs[1], 0.5)), 0.22)
    tape = b.math('SUBTRACT', 1.0, mid)
    p = b.n('ShaderNodeBsdfPrincipled')
    c = b.mix(tape, lin(COL['zip']), lin("#B9B2A2"))
    b.link(c, p.inputs['Base Color'])
    b.link(b.mixf(mid, 0.7, 0.35), p.inputs['Roughness'])
    b.link(bump(b, b.math('MULTIPLY', teeth, mid), 0.4, 0.0004), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def steel_mat():
    return simple("Rust_steel", COL['steel'], 0.34, 1.0)


def boot_mat():
    m = _mat("Rust_boot")
    b = NB(m)
    v = rest_vec(b)
    nz = b.noise(v, 40.0, 6.0, 0.6)
    c = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.5), lin(COL['boot']), lin("#4A4744"))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.72
    b.link(bump(b, b.noise(v, 300.0, 3.0, 0.6).outputs['Fac'], 0.3, 0.0006), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def pack_mat():
    m = _mat("Rust_pack")
    b = NB(m)
    v = rest_vec(b)
    nz = b.noise(v, 30.0, 5.0, 0.6)
    c = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.45), lin(COL['pack']), lin("#3D5559"))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.7
    b.link(bump(b, b.noise(v, 500.0, 2.0, 0.5).outputs['Fac'], 0.2, 0.0005), p.inputs['Normal'])
    b.out(p.outputs[0])
    return m


def roll_mat():
    m = _mat("Rust_roll")
    b = NB(m)
    v = rest_vec(b)
    pole = b.attr('pole').outputs['Fac']
    nz = b.noise(v, 30.0, 4.0, 0.5)
    cloth = b.mix(b.math('MULTIPLY', nz.outputs['Fac'], 0.5), lin(COL['suit']), lin("#8E4228"))
    c = b.mix(pole, cloth, lin(COL['pole']))
    p = b.n('ShaderNodeBsdfPrincipled')
    b.link(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.62
    b.out(p.outputs[0])
    return m


def all_materials():
    return dict(
        fur=fur_skin(), mouth=mouth_mat(), eye=eye_mat(), cornea=cornea_mat(), lid=lid_mat(),
        horn=horn_mat(), brow=brow_mat(), ear=ear_mat(), suit=suit_mat(), mitt=mitt_mat(),
        webbing=webbing_mat(), zip=zip_mat(), steel=steel_mat(), boot=boot_mat(), pack=pack_mat(),
        roll=roll_mat(), teeth=simple("Rust_teeth", COL['teeth'], 0.3, Subsurface_Weight=0.1),
        tongue=simple("Rust_tongue", COL['tongue'], 0.4, Subsurface_Weight=0.3),
    )

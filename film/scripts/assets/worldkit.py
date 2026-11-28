"""Shared helpers for the SUMMIT world sets (terrain, glacier, crest). World-builder lane.

Imported by terrain.py, glacier.py, crest.py and the world shot scripts:
    import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import worldkit as W

Terrain coordinates (the space of the Terrain objects in terrain.blend):
    x = LV95 E - 2614000, y = LV95 N - 1086000 (metres, 10 m cells), z = altitude in metres.
Each set lives in its own local frame (origin at the set's hero point, metres, Z up) and places the
terrain with W.terrain_matrix(vantage_xyz, azimuth_of_local_plus_y).
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import common as C  # noqa: E402

DATA = os.path.join(C.REPO, "terrain", "public", "data")
TEXDIR = C.TEX
BLEND = C.BLEND
PREV = os.path.join(C.PREVIEWS, "world")
os.makedirs(PREV, exist_ok=True)

E0, N0 = 2614000.0, 1086000.0
BBOX_W, BBOX_H = 18000.0, 14000.0
DECK_ALT = 2950.0          # base altitude of the sea of clouds (terrain z)


# --------------------------------------------------------------------------------------------
# numpy noise
# --------------------------------------------------------------------------------------------
class _Perlin:
    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        p = rng.permutation(256).astype(np.int64)
        self.p = np.concatenate([p, p])
        a = rng.random(256) * 2 * np.pi
        self.gx, self.gy = np.cos(a), np.sin(a)

    def __call__(self, x, y):
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        x0, y0 = np.floor(x), np.floor(y)
        xf, yf = x - x0, y - y0
        xi = x0.astype(np.int64) & 255
        yi = y0.astype(np.int64) & 255
        xi1, yi1 = (xi + 1) & 255, (yi + 1) & 255
        p, gx, gy = self.p, self.gx, self.gy

        def g(ix, iy, dx, dy):
            h = p[p[ix] + iy] & 255
            return gx[h] * dx + gy[h] * dy
        n00 = g(xi, yi, xf, yf)
        n10 = g(xi1, yi, xf - 1, yf)
        n01 = g(xi, yi1, xf, yf - 1)
        n11 = g(xi1, yi1, xf - 1, yf - 1)
        u = xf ** 3 * (xf * (xf * 6 - 15) + 10)
        v = yf ** 3 * (yf * (yf * 6 - 15) + 10)
        a = n00 + u * (n10 - n00)
        b = n01 + u * (n11 - n01)
        return (a + v * (b - a)) * 1.41421356


_PCACHE = {}


def perlin(x, y, seed=0):
    if seed not in _PCACHE:
        _PCACHE[seed] = _Perlin(seed)
    return _PCACHE[seed](x, y)


def _octave_xy(x, y, o, f):
    a = 0.61 * o + 0.37
    c, s = math.cos(a), math.sin(a)
    return (x * c - y * s) * f + 31.7 * o, (x * s + y * c) * f + 17.3 * o


def fbm(x, y, octaves=5, lac=2.03, gain=0.5, seed=0):
    """Fractal gradient noise, roughly in [-1, 1]. x, y in noise units (1 = base wavelength)."""
    tot, amp, norm, f = 0.0, 1.0, 0.0, 1.0
    for o in range(octaves):
        xr, yr = _octave_xy(x, y, o, f)
        tot = tot + amp * perlin(xr, yr, seed + o)
        norm += amp
        amp *= gain
        f *= lac
    return tot / norm


def ridged(x, y, octaves=6, lac=2.0, gain=0.5, seed=0, offset=1.0):
    """Ridged multifractal in about [0, 1] (sharp crests, rounded valleys)."""
    tot, amp, norm, f = 0.0, 1.0, 0.0, 1.0
    w = 1.0
    for o in range(octaves):
        xr, yr = _octave_xy(x, y, o, f)
        n = offset - np.abs(perlin(xr, yr, seed + 101 * o))
        n = n * n * w
        w = np.clip(n * 1.6, 0.0, 1.0)
        tot = tot + n * amp
        norm += amp
        amp *= gain
        f *= lac
    return tot / norm


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------------------------
# meshes from numpy
# --------------------------------------------------------------------------------------------
def mesh_from_arrays(name, co, faces, smooth=True):
    """co: (n,3) float, faces: (m,k) int (all faces with k corners) or list of such arrays."""
    if isinstance(faces, np.ndarray):
        faces = [faces]
    co = np.asarray(co, dtype=np.float32).reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.ravel())
    loops, starts, off = [], [], 0
    for f in faces:
        if len(f) == 0:
            continue
        k = f.shape[1]
        loops.append(f.ravel())
        starts.append(off + np.arange(len(f)) * k)
        off += f.size
    loops = np.concatenate(loops).astype(np.int32)
    starts = np.concatenate(starts).astype(np.int32)
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(len(starts))
    me.polygons.foreach_set("loop_start", starts)
    me.update(calc_edges=True)
    if smooth:
        me.shade_smooth()
    return me


def grid_faces(ny, nx, keep=None):
    """Quad indices for a (ny, nx) vertex grid. x grows with column, y with row -> normals +Z."""
    idx = np.arange(ny * nx, dtype=np.int64).reshape(ny, nx)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1).reshape(-1, 4)
    if keep is not None:
        q = q[np.asarray(keep).ravel()]
    return q


def compact(co, faces):
    used = np.unique(faces)
    remap = -np.ones(len(co), dtype=np.int64)
    remap[used] = np.arange(len(used))
    return co[used], remap[faces], used


def grid_mesh(name, X, Y, Z, keep=None, smooth=True):
    ny, nx = Z.shape
    co = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
    q = grid_faces(ny, nx, keep)
    co, q, used = compact(co, q)
    return mesh_from_arrays(name, co, q, smooth), used


def set_point_attr(me, name, values, kind='FLOAT_VECTOR'):
    a = me.attributes.get(name) or me.attributes.new(name, kind, 'POINT')
    key = 'vector' if kind == 'FLOAT_VECTOR' else 'value'
    a.data.foreach_set(key, np.asarray(values, dtype=np.float32).ravel())
    return a


def geometric_axis(fine_lo, fine_hi, step, out_lo, out_hi, growth=1.06):
    """1D coordinates: uniform `step` spacing on [fine_lo, fine_hi], growing geometrically outside."""
    core = np.arange(fine_lo, fine_hi + step * 0.5, step)
    right, d, x = [], step, fine_hi
    while x < out_hi:
        d *= growth
        x += d
        right.append(min(x, out_hi))
    left, d, x = [], step, fine_lo
    while x > out_lo:
        d *= growth
        x -= d
        left.append(max(x, out_lo))
    return np.concatenate([np.array(left[::-1]), core, np.array(right)])


def new_object(name, me, coll, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    coll.objects.link(ob)
    return ob


def collection(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent or bpy.context.scene.collection
    if c.name not in par.children:
        par.children.link(c)
    return c


# --------------------------------------------------------------------------------------------
# node building
# --------------------------------------------------------------------------------------------
class NB:
    """Tiny node-tree builder. Inputs may be sockets or constants."""

    def __init__(self, nt):
        self.nt = nt
        self.N = nt.nodes
        self.L = nt.links

    def node(self, kind, **kw):
        n = self.N.new(kind)
        for k, v in kw.items():
            if hasattr(n, k) and not (k in n.inputs.keys()):
                setattr(n, k, v)
            else:
                self.set_in(n.inputs[k], v)
        return n

    def set_in(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        else:
            if isinstance(v, (int, float)) and hasattr(sock, 'default_value') and \
                    hasattr(sock.default_value, '__len__'):
                n = len(sock.default_value)
                sock.default_value = [v] * n if n != 4 else [v, v, v, 1.0]
            elif isinstance(v, (tuple, list)) and len(v) == 3 and hasattr(sock.default_value, '__len__') \
                    and len(sock.default_value) == 4:
                sock.default_value = (*v, 1.0)
            else:
                sock.default_value = v

    def link(self, a, b):
        self.L.new(a, b)

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.N.new('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        self.set_in(n.inputs[0], a)
        if b is not None:
            self.set_in(n.inputs[1], b)
        if c is not None:
            self.set_in(n.inputs[2], c)
        return n.outputs[0]

    def add(self, a, b): return self.math('ADD', a, b)
    def sub(self, a, b): return self.math('SUBTRACT', a, b)
    def mul(self, a, b, clamp=False): return self.math('MULTIPLY', a, b, clamp=clamp)
    def div(self, a, b): return self.math('DIVIDE', a, b)

    def vmath(self, op, a, b=None, scale=None):
        n = self.N.new('ShaderNodeVectorMath')
        n.operation = op
        self.set_in(n.inputs[0], a)
        if b is not None:
            self.set_in(n.inputs[1], b)
        if scale is not None:
            self.set_in(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs['Vector']

    def sep(self, v):
        n = self.N.new('ShaderNodeSeparateXYZ')
        self.set_in(n.inputs[0], v)
        return n.outputs

    def comb(self, x=0.0, y=0.0, z=0.0):
        n = self.N.new('ShaderNodeCombineXYZ')
        self.set_in(n.inputs[0], x)
        self.set_in(n.inputs[1], y)
        self.set_in(n.inputs[2], z)
        return n.outputs[0]

    def maprange(self, v, a, b, c=0.0, d=1.0, clamp=True, interp='LINEAR'):
        n = self.N.new('ShaderNodeMapRange')
        n.clamp = clamp
        n.interpolation_type = interp
        self.set_in(n.inputs['Value'], v)
        self.set_in(n.inputs['From Min'], a)
        self.set_in(n.inputs['From Max'], b)
        self.set_in(n.inputs['To Min'], c)
        self.set_in(n.inputs['To Max'], d)
        return n.outputs[0]

    def sstep(self, v, a, b):
        return self.maprange(v, a, b, 0.0, 1.0, True, 'SMOOTHSTEP')

    def _mixnode(self, dtype, fac, a, b, blend='MIX', clamp=False):
        n = self.N.new('ShaderNodeMix')
        n.data_type = dtype
        n.blend_type = blend
        n.clamp_result = clamp
        suf = {'RGBA': 'Color', 'FLOAT': 'Float', 'VECTOR': 'Vector'}[dtype]
        ins = {s.identifier: s for s in n.inputs}
        self.set_in(ins['Factor_Float'], fac)
        self.set_in(ins['A_' + suf], a)
        self.set_in(ins['B_' + suf], b)
        outs = {s.identifier: s for s in n.outputs}
        return outs['Result_' + suf]

    def mix(self, fac, a, b, blend='MIX', clamp=False):
        return self._mixnode('RGBA', fac, a, b, blend, clamp)

    def mixf(self, fac, a, b):
        return self._mixnode('FLOAT', fac, a, b)

    def mixv(self, fac, a, b):
        return self._mixnode('VECTOR', fac, a, b)

    def ramp(self, fac, stops, interp='LINEAR'):
        n = self.N.new('ShaderNodeValToRGB')
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        for i, (pos, col) in enumerate(stops):
            e = cr.elements[0] if i == 0 else cr.elements.new(pos)
            e.position = pos
            e.color = col if len(col) == 4 else (*col, 1.0)
        self.set_in(n.inputs[0], fac)
        return n.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.5, dims='3D', lac=2.0, distortion=0.0, ntype='FBM'):
        n = self.N.new('ShaderNodeTexNoise')
        n.noise_dimensions = dims
        n.noise_type = ntype
        self.set_in(n.inputs['Vector'], vec)
        self.set_in(n.inputs['Scale'], scale)
        self.set_in(n.inputs['Detail'], detail)
        self.set_in(n.inputs['Roughness'], rough)
        self.set_in(n.inputs['Lacunarity'], lac)
        self.set_in(n.inputs['Distortion'], distortion)
        return n.outputs

    def voronoi(self, vec, scale, feature='F1', metric='EUCLIDEAN', rand=1.0, dims='3D', detail=0.0):
        n = self.N.new('ShaderNodeTexVoronoi')
        n.voronoi_dimensions = dims
        n.feature = feature
        n.distance = metric
        self.set_in(n.inputs['Vector'], vec)
        self.set_in(n.inputs['Scale'], scale)
        self.set_in(n.inputs['Randomness'], rand)
        if 'Detail' in n.inputs:
            self.set_in(n.inputs['Detail'], detail)
        return n.outputs

    def image(self, path, vec=None, colorspace='sRGB', proj='FLAT', blend=0.2, interp='Linear',
              ext='REPEAT'):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        n = self.N.new('ShaderNodeTexImage')
        n.image = img
        n.projection = proj
        n.projection_blend = blend
        n.interpolation = interp
        n.extension = ext
        if vec is not None:
            self.set_in(n.inputs['Vector'], vec)
        return n.outputs

    def mapping(self, vec, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        n = self.N.new('ShaderNodeMapping')
        self.set_in(n.inputs['Vector'], vec)
        n.inputs['Location'].default_value = loc
        n.inputs['Rotation'].default_value = rot
        n.inputs['Scale'].default_value = scale
        return n.outputs[0]

    def texcoord(self):
        return self.N.new('ShaderNodeTexCoord').outputs

    def geometry(self):
        return self.N.new('ShaderNodeNewGeometry').outputs

    def attr(self, name, kind='GEOMETRY'):
        n = self.N.new('ShaderNodeAttribute')
        n.attribute_name = name
        n.attribute_type = kind
        return n.outputs

    def bump(self, height, strength=1.0, distance=1.0, normal=None):
        n = self.N.new('ShaderNodeBump')
        self.set_in(n.inputs['Height'], height)
        self.set_in(n.inputs['Strength'], strength)
        self.set_in(n.inputs['Distance'], distance)
        if normal is not None:
            self.set_in(n.inputs['Normal'], normal)
        return n.outputs[0]

    def principled(self, **kw):
        n = self.N.new('ShaderNodeBsdfPrincipled')
        for k, v in kw.items():
            name = k.replace('_', ' ')
            if name in n.inputs:
                self.set_in(n.inputs[name], v)
            else:
                setattr(n, k, v)
        return n

    def group(self, ng, **kw):
        n = self.N.new('ShaderNodeGroup')
        n.node_tree = ng
        for k, v in kw.items():
            self.set_in(n.inputs[k.replace('_', ' ')], v)
        return n

    def out(self, surface=None, volume=None, displacement=None):
        o = self.N.new('ShaderNodeOutputMaterial')
        o.target = 'ALL'
        if surface is not None:
            self.L.new(surface, o.inputs['Surface'])
        if volume is not None:
            self.L.new(volume, o.inputs['Volume'])
        if displacement is not None:
            self.L.new(displacement, o.inputs['Displacement'])
        return o


def new_mat(name):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, NB(m.node_tree)


def tex(name):
    """Poly Haven texture set paths: tex('rock_face_03') -> dict diff/nor/rough/disp."""
    d = os.path.join(TEXDIR, name)
    return {k: os.path.join(d, f"{name}_{s}_2k.jpg") for k, s in
            (('diff', 'diff'), ('nor', 'nor_gl'), ('rough', 'rough'), ('disp', 'disp'))}


# --------------------------------------------------------------------------------------------
# aerial perspective (camera rays only): mixes a shader toward the sky radiance along the view
# --------------------------------------------------------------------------------------------
SKY_DEFAULT = dict(elev=13.0, rot=71.0, altitude=3200.0, air=1.0, aerosol=1.2, ozone=1.0)


def haze_group(sky=None, beta=2.4e-5, scale_h=2000.0, ref_alt=3000.0):
    """Node group 'WK_Haze': Shader in -> hazed Shader out.
    Inputs: Shader, AltOffset (absolute altitude of the scene origin, m), Density (multiplier).
    Optical depth ~ beta * exp(-(z_mid - ref)/H) * distance, haze colour = physical sky along the
    view (z clamped just above the horizon), so far ridges melt into the real sky colour."""
    sky = dict(SKY_DEFAULT, **(sky or {}))
    name = 'WK_Haze'
    ng = bpy.data.node_groups.get(name)
    if ng:
        bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    it = ng.interface
    it.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader')
    s = it.new_socket('AltOffset', in_out='INPUT', socket_type='NodeSocketFloat')
    s.default_value = 0.0
    s = it.new_socket('Density', in_out='INPUT', socket_type='NodeSocketFloat')
    s.default_value = 1.0
    it.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    it.new_socket('Factor', in_out='OUTPUT', socket_type='NodeSocketFloat')
    b = NB(ng)
    gin = b.N.new('NodeGroupInput')
    gout = b.N.new('NodeGroupOutput')
    geo = b.geometry()
    cam = b.N.new('ShaderNodeCameraData')
    lp = b.N.new('ShaderNodeLightPath')
    d = cam.outputs['View Distance']
    inc = geo['Incoming']
    pz = b.sep(geo['Position'])[2]
    iz = b.sep(inc)[2]
    zc = b.add(pz, b.mul(d, iz))                         # camera z (world)
    zmid = b.add(b.mul(b.add(pz, zc), 0.5), gin.outputs['AltOffset'])
    dens = b.math('EXPONENT', b.div(b.sub(ref_alt, zmid), scale_h))
    tau = b.mul(b.mul(b.mul(dens, d), beta), gin.outputs['Density'])
    trans = b.math('EXPONENT', b.mul(tau, -1.0))
    fac = b.mul(b.sub(1.0, trans), lp.outputs['Is Camera Ray'])
    # sky lookup direction: -Incoming with z clamped above the horizon
    v = b.vmath('SCALE', inc, scale=-1.0)
    vx, vy, vz = b.sep(v)
    vz2 = b.math('MAXIMUM', vz, 0.035)
    dirv = b.vmath('NORMALIZE', b.comb(vx, vy, vz2))
    skyn = b.N.new('ShaderNodeTexSky')
    skyn.sky_type = 'MULTIPLE_SCATTERING'
    skyn.sun_disc = False
    skyn.sun_elevation = math.radians(sky['elev'])
    skyn.sun_rotation = math.radians(sky['rot'])
    skyn.altitude = sky['altitude']
    skyn.air_density = sky['air']
    skyn.aerosol_density = sky['aerosol']
    skyn.ozone_density = sky['ozone']
    b.link(dirv, skyn.inputs['Vector'])
    em = b.N.new('ShaderNodeEmission')
    b.link(skyn.outputs[0], em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.0
    mixs = b.N.new('ShaderNodeMixShader')
    b.link(fac, mixs.inputs[0])
    b.link(gin.outputs['Shader'], mixs.inputs[1])
    b.link(em.outputs[0], mixs.inputs[2])
    b.link(mixs.outputs[0], gout.inputs['Shader'])
    b.link(fac, gout.inputs['Factor'])
    return ng


def set_haze_sky(ng, elev, rot, altitude=None, aerosol=None, air=None, ozone=None):
    """Re-aim the sky inside WK_Haze (call after appending into a set with another sun)."""
    for n in ng.nodes:
        if n.bl_idname == 'ShaderNodeTexSky':
            n.sun_elevation = math.radians(elev)
            n.sun_rotation = math.radians(rot)
            if altitude is not None:
                n.altitude = altitude
            if aerosol is not None:
                n.aerosol_density = aerosol
            if air is not None:
                n.air_density = air
            if ozone is not None:
                n.ozone_density = ozone


SKY_LOOK = dict(aerosol=0.55, air=1.0, ozone=1.4)   # clean high-altitude air: deeper blue zenith, warm horizon


def world_look(sun_elev, sun_rot, name):
    """The film's physical sky with the SKY_LOOK air, matched inside every WK_Haze group."""
    w = C.world_sky(sun_elev_deg=sun_elev, sun_rot_deg=sun_rot, aerosol=SKY_LOOK['aerosol'],
                    air=SKY_LOOK['air'], ozone=SKY_LOOK['ozone'], name=name)
    for ng in bpy.data.node_groups:
        if ng.name.startswith("WK_Haze"):
            set_haze_sky(ng, sun_elev, sun_rot, **SKY_LOOK)
    return w


# --------------------------------------------------------------------------------------------
# set placement of the terrain
# --------------------------------------------------------------------------------------------
def terrain_matrix(vantage, az_plus_y_deg):
    """Matrix taking terrain coords to a set's local frame: vantage -> origin, local +Y = azimuth."""
    a = math.radians(az_plus_y_deg)
    # rotate world so that direction (sin a, cos a) maps to +Y: rotation about Z by +a (CCW)
    R = Matrix.Rotation(a, 4, 'Z')
    T = Matrix.Translation(-Vector(vantage))
    return R @ T


def local_from_terrain(vantage, az_plus_y_deg, x, y, z):
    M = terrain_matrix(vantage, az_plus_y_deg)
    return M @ Vector((x, y, z))


def az_of_local_dir(az_plus_y_deg, dx, dy):
    """Real azimuth (deg from north, clockwise) of a local horizontal direction (dx, dy)."""
    return (az_plus_y_deg + math.degrees(math.atan2(dx, dy))) % 360.0


def lv95_from_wgs(lat, lon):
    phi = (lat * 3600 - 169028.66) / 10000
    lam = (lon * 3600 - 26782.5) / 10000
    E = 2600072.37 + 211455.93 * lam - 10938.51 * lam * phi - 0.36 * lam * phi ** 2 - 44.54 * lam ** 3
    N = 1200147.07 + 308807.95 * phi + 3745.25 * lam ** 2 + 76.63 * phi ** 2 \
        - 194.56 * lam ** 2 * phi + 119.79 * phi ** 3
    return E, N


def load_heights():
    import json
    meta = json.load(open(os.path.join(DATA, "terrain.json")))
    h = np.fromfile(os.path.join(DATA, "heightmap_u16.bin"), dtype='<u2').reshape(meta['height'], meta['width'])
    z = h.astype(np.float64) / 65535.0 * (meta['max_m'] - meta['min_m']) + meta['min_m']
    return z[::-1].copy()   # row 0 = south (y = 0)


def height_at(zs, x, y):
    """Bilinear terrain height at terrain coords (x, y) from the south-up array zs (10 m cells)."""
    ny, nx = zs.shape
    fx = np.clip(np.asarray(x) / 10.0, 0, nx - 1.001)
    fy = np.clip(np.asarray(y) / 10.0, 0, ny - 1.001)
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0
    a = zs[y0, x0] * (1 - tx) + zs[y0, x0 + 1] * tx
    b = zs[y0 + 1, x0] * (1 - tx) + zs[y0 + 1, x0 + 1] * tx
    return a * (1 - ty) + b * ty


def world(sun_elev, sun_rot, strength=1.0):
    w = C.world_sky(sun_elev_deg=sun_elev, sun_rot_deg=sun_rot, strength=strength)
    return w


def preview_render(path, res=(960, 540), samples=24, engine='CYCLES'):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    if engine == 'CYCLES':
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
    else:
        sc.eevee.taa_render_samples = samples
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


# --------------------------------------------------------------------------------------------
# shared materials (Cycles-first, physically based)
# --------------------------------------------------------------------------------------------
def snow_material(name="WK_Snow", sparkle=0.35, sss=0.55, tint=(0.86, 0.885, 0.92), rest="rest",
                  ripple_dir=0.0, ripple=1.0, grain_scale=1.0):
    """Granular snow: albedo ~0.87, random-walk SSS (cm), snow_02 normal + procedural granules,
    wind ripples, sparse micro-glints (crystal facets catching the sun). Texture space = point
    attribute `rest` (rest position), so pieces that move keep their texture."""
    m, b = new_mat(name)
    p = attr(b, rest)
    T = tex("snow_02")
    rot = (0.0, 0.0, ripple_dir)
    v_tile = b.mapping(p, rot=rot, scale=(1 / 0.9, 1 / 0.9, 1 / 0.9))
    nmap_img = b.image(T['nor'], v_tile, colorspace='Non-Color', proj='BOX', blend=0.3)
    nmap = b.N.new('ShaderNodeNormalMap')
    b.link(nmap_img['Color'], nmap.inputs['Color'])
    nmap.inputs['Strength'].default_value = 0.55
    # granules (2-6 mm) and wind ripples (elongated across the wind)
    gs = 1.0 / grain_scale
    g1 = b.voronoi(p, 260.0 * gs, 'F1')['Distance']
    g2 = b.noise(p, 90.0 * gs, 3.0, 0.6)['Fac']
    vr = b.mapping(p, rot=rot, scale=(1.0, 6.0, 1.0))
    rip = b.noise(vr, 1.6, 4.0, 0.55, distortion=0.4)['Fac']
    rip2 = b.noise(b.mapping(p, rot=rot, scale=(1.0, 3.0, 1.0)), 0.35, 3.0, 0.5)['Fac']
    h = b.add(b.mul(g1, 0.25), b.mul(g2, 0.35))
    h = b.add(h, b.mul(b.add(b.mul(rip, 1.2), b.mul(rip2, 2.5)), ripple))
    nb = b.bump(h, strength=0.18, distance=0.004, normal=nmap.outputs[0])
    # albedo variation: very subtle (fresh snow is uniform), slightly greyer in old wind crust
    vcol = b.noise(p, 0.7, 3.0, 0.5)['Fac']
    col = b.mix(b.mul(b.sub(vcol, 0.5), 0.5), tint, (tint[0] * 0.93, tint[1] * 0.95, tint[2] * 0.98))
    snow = b.principled(Base_Color=col, Roughness=0.62, Normal=nb)
    snow.inputs['Specular IOR Level'].default_value = 0.5
    snow.inputs['IOR'].default_value = 1.31
    snow.inputs['Subsurface Weight'].default_value = sss
    snow.inputs['Subsurface Radius'].default_value = (0.55, 0.75, 1.0)
    snow.inputs['Subsurface Scale'].default_value = 0.025
    snow.inputs['Sheen Weight'].default_value = 0.15
    snow.inputs['Sheen Roughness'].default_value = 0.4
    snow.subsurface_method = 'RANDOM_WALK'
    out = snow.outputs[0]
    if sparkle > 0:
        vo = b.voronoi(p, 230.0 * gs, 'F1')
        cell = vo['Color']
        sel = b.sstep(b.sep(cell)[0], 0.93, 0.95)
        rnd = b.vmath('SUBTRACT', cell, (0.5, 0.5, 0.5))
        geo = b.geometry()
        pn = b.vmath('NORMALIZE', b.vmath('ADD', geo['Normal'], b.vmath('SCALE', rnd, scale=0.9)))
        gl = b.N.new('ShaderNodeBsdfGlossy')
        gl.distribution = 'GGX'
        gl.inputs['Roughness'].default_value = 0.10
        gl.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
        b.link(pn, gl.inputs['Normal'])
        ms = b.N.new('ShaderNodeMixShader')
        b.link(b.mul(sel, sparkle), ms.inputs[0])
        b.link(out, ms.inputs[1])
        b.link(gl.outputs[0], ms.inputs[2])
        out = ms.outputs[0]
    b.out(out)
    return m


def attr(b, name):
    return b.attr(name)['Vector']


def snow_section_material(name="WK_SnowSection", rest="rest"):
    """Cut faces of the snow pack: wind-packed layers, crumbly lumps, a touch bluer with depth."""
    m, b = new_mat(name)
    p = attr(b, rest)
    px, py, pz = b.sep(p)
    wob = b.noise(p, 2.5, 3.0, 0.5)['Fac']
    zz = b.add(pz, b.mul(b.sub(wob, 0.5), 0.05))
    layers = b.math('SINE', b.mul(zz, 95.0))
    layers2 = b.math('SINE', b.mul(zz, 31.0))
    lay = b.add(b.mul(layers, 0.5), b.mul(layers2, 0.5))
    depth = b.sstep(b.mul(pz, -1.0), 0.0, 0.7)
    lumps = b.voronoi(p, 14.0, 'F1')['Distance']
    lumps2 = b.noise(p, 30.0, 4.0, 0.65, distortion=0.4)['Fac']
    gr = b.noise(p, 160.0, 3.0, 0.6)['Fac']
    cav = b.sstep(lumps, 0.15, 0.55)
    col = b.mix(depth, (0.80, 0.84, 0.89), (0.62, 0.74, 0.86))
    col = b.mix(b.mul(b.sstep(lay, 0.3, 0.9), 0.3), col, (0.90, 0.92, 0.94))
    col = b.mix(b.mul(cav, 0.35), col, (0.55, 0.64, 0.76))
    h = b.add(b.add(b.mul(lumps, -1.2), b.mul(lumps2, 0.8)), b.add(b.mul(gr, 0.25), b.mul(lay, 0.1)))
    nb = b.bump(h, strength=0.75, distance=0.02)
    s = b.principled(Base_Color=col, Roughness=0.8, Normal=nb)
    s.inputs['Subsurface Weight'].default_value = 0.45
    s.inputs['Subsurface Radius'].default_value = (0.5, 0.8, 1.2)
    s.inputs['Subsurface Scale'].default_value = 0.03
    s.inputs['IOR'].default_value = 1.31
    s.subsurface_method = 'RANDOM_WALK'
    b.out(s.outputs[0])
    return m


def rock_material(name="WK_Rock", texset="rock_boulder_cracked", scale=1.2, snow_cover=0.6,
                  dark=(0.20, 0.185, 0.17), coords='OBJECT'):
    """Granite / gneiss boulders, box-projected Poly Haven set, snow on top-facing ledges."""
    m, b = new_mat(name)
    tc = b.texcoord()
    p = tc['Object'] if coords == 'OBJECT' else b.attr('rest')['Vector']
    nrm_obj = tc['Normal']
    T = tex(texset)
    v = b.mapping(p, scale=(1 / scale, 1 / scale, 1 / scale))
    dif = b.image(T['diff'], v, proj='BOX', blend=0.25)
    rgh = b.image(T['rough'], v, colorspace='Non-Color', proj='BOX', blend=0.25)
    dsp = b.image(T['disp'], v, colorspace='Non-Color', proj='BOX', blend=0.25)
    col = b.mix(0.45, dif['Color'], dark, blend='MULTIPLY')
    col = b.mix(0.25, col, dark)
    lich = b.sstep(b.noise(p, 3.0, 4.0, 0.6)['Fac'], 0.62, 0.72)
    col = b.mix(b.mul(lich, 0.35), col, (0.30, 0.25, 0.12))      # faint ochre lichen
    nb = b.bump(dsp['Color'], strength=0.8, distance=0.03 * scale)
    rock = b.principled(Base_Color=col, Roughness=b.maprange(rgh['Color'], 0, 1, 0.65, 0.95), Normal=nb)
    out = rock.outputs[0]
    if snow_cover > 0:
        nz = b.sep(b.geometry()['Normal'])[2]
        n1 = b.noise(p, 2.2, 4.0, 0.6)['Fac']
        cover = b.sstep(b.add(nz, b.mul(b.sub(n1, 0.5), 0.6)), 0.78 - 0.25 * snow_cover, 0.9 - 0.2 * snow_cover)
        cover = b.mul(cover, b.sstep(dsp['Color'], 0.25, 0.45))
        sn = b.principled(Base_Color=(0.84, 0.865, 0.9), Roughness=0.6, Normal=b.bump(n1, 0.3, 0.02))
        sn.inputs['Subsurface Weight'].default_value = 0.4
        sn.inputs['Subsurface Radius'].default_value = (0.55, 0.75, 1.0)
        sn.inputs['Subsurface Scale'].default_value = 0.02
        ms = b.N.new('ShaderNodeMixShader')
        b.link(cover, ms.inputs[0])
        b.link(out, ms.inputs[1])
        b.link(sn.outputs[0], ms.inputs[2])
        out = ms.outputs[0]
    b.out(out)
    return m


def make_rock(name, size=(1, 1, 1), seed=0, npts=28, subdiv=2, noise_amp=0.06, flat_bottom=True):
    """Angular boulder: convex hull of random points, bevel-ish smoothing, fractal displacement."""
    import bmesh
    rng = np.random.default_rng(seed)
    pts = rng.normal(size=(npts, 3))
    pts /= np.linalg.norm(pts, axis=1, keepdims=True)
    pts *= rng.uniform(0.75, 1.0, size=(npts, 1))
    if flat_bottom:
        pts[:, 2] = np.maximum(pts[:, 2], -0.45)
    bm = bmesh.new()
    for q in pts:
        bm.verts.new(q)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(subdiv):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    co = np.array([v.co[:] for v in bm.verts])
    nrm = co / np.maximum(np.linalg.norm(co, axis=1, keepdims=True), 1e-6)
    d = 0.0
    for k, (f, a) in enumerate(((1.3, 1.0), (3.1, 0.45), (7.0, 0.2))):
        d = d + a * perlin(co[:, 0] * f + co[:, 2] * 0.37 + 11 * seed, co[:, 1] * f - co[:, 2] * 0.21, seed + k)
    co = co + nrm * (d * noise_amp)[:, None]
    co *= np.array(size)
    for v, c in zip(bm.verts, co):
        v.co = c
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return me


# --------------------------------------------------------------------------------------------
# sea of clouds
# --------------------------------------------------------------------------------------------
def cloud_billows(X, Y, spacing, seed=40, amp=1.0, amp_large=None):
    """|noise| billows (rounded heaps, sharp creases). `amp` scales the heaps (<= 300 m), `amp_large` the
    km-scale swell of the deck (defaults to amp)."""
    z = np.zeros_like(X)
    al = amp if amp_large is None else amp_large
    # domain warp so the heaps are irregular, and a heap mask: towers in some places, flat sheets in others
    wx = X + 60.0 * perlin(X / 420.0 + 7.0, Y / 420.0, seed + 50) + 14.0 * perlin(X / 70.0, Y / 70.0 + 3.0, seed + 51)
    wy = Y + 60.0 * perlin(X / 420.0, Y / 420.0 - 5.0, seed + 52) + 14.0 * perlin(X / 70.0 + 2.0, Y / 70.0, seed + 53)
    heap = smoothstep(-0.35, 0.55, perlin(X / 650.0 + 1.3, Y / 650.0 - 0.7, seed + 54)) * 0.85 + 0.25
    octs = ((2600.0, 55.0), (900.0, 38.0), (300.0, 20.0), (110.0, 11.0), (42.0, 7.0), (16.0, 3.8), (6.0, 1.8),
            (2.4, 0.7))
    for k, (wl, a) in enumerate(octs):
        w = smoothstep(wl / 2.2, wl / 4.5, spacing)
        if np.all(w == 0):
            continue
        n = np.abs(perlin(wx / wl + 3.1 * k, wy / wl - 1.7 * k, seed + k))
        m = 1.0 if wl >= 900.0 else heap
        z = z + a * (al if wl >= 900.0 else amp) * w * m * (n * 2.0 - 0.55)
    return z


def cloud_deck(name, coll, z_local, r0=60.0, r1=60000.0, n_ang=1440, n_rings=240, seed=40,
               amp=1.0, holes=None, amp_large=None):
    """Polar-grid deck around the set origin (fine near the set, coarse far away)."""
    q = (r1 / r0) ** (1.0 / n_rings)
    r = r0 * q ** np.arange(n_rings + 1)
    th = np.linspace(0.0, 2 * np.pi, n_ang, endpoint=False)
    R, TH = np.meshgrid(r, th, indexing='ij')
    X, Y = R * np.sin(TH), R * np.cos(TH)
    spacing = R * (q - 1.0)
    Z = z_local + cloud_billows(X, Y, spacing, seed, amp, amp_large)
    co = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    idx = np.arange((n_rings + 1) * n_ang).reshape(n_rings + 1, n_ang)
    nxt = np.roll(idx, -1, axis=1)
    quads = np.stack([idx[:-1], nxt[:-1], nxt[1:], idx[1:]], -1).reshape(-1, 4)
    me = mesh_from_arrays(name, co, quads)
    ob = new_object(name, me, coll)
    return ob


def cloud_material(haze, name="WK_Cloud", mfp=18.0):
    """Sea-of-clouds surface: random-walk SSS with a mean free path of ~18 m (dense stratocumulus),
    soft fluffy bump; WK_Haze on top for distance."""
    m, b = new_mat(name)
    tc = b.texcoord()
    p = tc['Object']
    n1 = b.noise(p, 1 / 9.0, 4.0, 0.6, distortion=0.3)['Fac']
    n2 = b.noise(p, 1 / 2.5, 3.0, 0.55)['Fac']
    nb = b.bump(b.add(n1, b.mul(n2, 0.4)), strength=0.35, distance=1.5)
    c = b.principled(Base_Color=(0.93, 0.94, 0.955), Roughness=1.0, Normal=nb)
    c.inputs['Specular IOR Level'].default_value = 0.0
    c.inputs['Subsurface Weight'].default_value = 1.0
    c.inputs['Subsurface Radius'].default_value = (1.0, 1.0, 1.0)
    c.inputs['Subsurface Scale'].default_value = mfp
    c.inputs['Subsurface Anisotropy'].default_value = 0.6
    c.subsurface_method = 'RANDOM_WALK'
    hz = b.group(haze)
    b.link(c.outputs[0], hz.inputs['Shader'])
    b.out(hz.outputs['Shader'])
    return m


def _crop_behind(me, M, keep_behind=2500.0):
    """Delete terrain faces more than `keep_behind` m behind the set (local y < -keep_behind): every camera
    of both sets looks roughly along +Y; this halves the BVH and the memory of each shot."""
    import bmesh
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    R = np.array(M.to_3x3())
    t = np.array(M.translation)
    ly = co @ R[1] + t[1]
    bad = ly < -keep_behind
    if not bad.any():
        return
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    kill = [v for v in bm.verts if bad[v.index]]
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()


def append_terrain(coll, vantage, az_deg, hide_radius=1300.0, deck_alt=DECK_ALT, sun=None, crop=True):
    """Append Terrain + TerrainFar from terrain.blend into `coll`, push the real terrain within
    `hide_radius` of the vantage below the cloud deck (the set's own ground replaces it), and place
    it in the set frame. Returns the objects."""
    path = os.path.join(BLEND, "terrain.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in ("Terrain", "TerrainFar")]
    M = terrain_matrix(vantage, az_deg)
    obs = []
    for ob in dst.objects:
        coll.objects.link(ob)
        if ob.name.startswith("Terrain") and not ob.name.startswith("TerrainFar") and hide_radius > 0:
            me = ob.data
            n = len(me.vertices)
            co = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            d = np.hypot(co[:, 0] - vantage[0], co[:, 1] - vantage[1])
            f = smoothstep(hide_radius + 500.0, hide_radius, d)
            co[:, 2] = co[:, 2] * (1 - f) + np.minimum(co[:, 2], deck_alt - 180.0) * f
            me.vertices.foreach_set("co", co.ravel())
            me.update()
        if crop:
            _crop_behind(ob.data, M)
        ob.matrix_world = M
        obs.append(ob)
    ng = bpy.data.node_groups.get("WK_Haze")
    if ng and sun:
        set_haze_sky(ng, sun[0], sun[1])
    set_alt_offset(vantage[2])
    return obs


def set_alt_offset(alt):
    """Absolute altitude of the set origin for every WK_Haze group node (aerial perspective)."""
    for mat in bpy.data.materials:
        if mat.node_tree:
            for nd in mat.node_tree.nodes:
                if nd.bl_idname == 'ShaderNodeGroup' and nd.node_tree and nd.node_tree.name.startswith("WK_Haze"):
                    nd.inputs['AltOffset'].default_value = alt

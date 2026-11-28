"""Blender helpers for the Rust build (mesh from numpy, collections, simple tube meshes)."""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix


def collection(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent or bpy.context.scene.collection
    if c.name not in [x.name for x in par.children]:
        par.children.link(c)
    return c


def mesh_object(name, verts, faces, coll, smooth=True, mat=None):
    verts = np.asarray(verts, dtype=np.float32)
    me = bpy.data.meshes.new(name)
    if isinstance(faces, np.ndarray) and faces.ndim == 2:
        k = faces.shape[1]
        me.vertices.add(len(verts))
        me.vertices.foreach_set('co', verts.ravel())
        me.loops.add(faces.size)
        me.loops.foreach_set('vertex_index', faces.ravel().astype(np.int32))
        me.polygons.add(len(faces))
        me.polygons.foreach_set('loop_start', (np.arange(len(faces)) * k).astype(np.int32))
        me.update(calc_edges=True)
    else:
        me.from_pydata(verts.tolist(), [], [list(f) for f in faces])
        me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob


def assign_materials(ob, mats, face_index):
    """mats: list of materials; face_index: int array (len faces) into mats."""
    me = ob.data
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.asarray(face_index, dtype=np.int32))
    me.update()


def verts_np(ob):
    me = ob.data
    a = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', a)
    return a.reshape(-1, 3).astype(np.float64)


def face_centers(ob):
    me = ob.data
    a = np.empty(len(me.polygons) * 3, dtype=np.float32)
    me.polygons.foreach_get('center', a)
    return a.reshape(-1, 3).astype(np.float64)


def face_normals(ob):
    me = ob.data
    a = np.empty(len(me.polygons) * 3, dtype=np.float32)
    me.polygons.foreach_get('normal', a)
    return a.reshape(-1, 3).astype(np.float64)


def vert_normals(ob):
    me = ob.data
    a = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('normal', a)
    return a.reshape(-1, 3).astype(np.float64)


def set_point_attr(ob, name, values, kind='FLOAT_VECTOR'):
    me = ob.data
    at = me.attributes.get(name) or me.attributes.new(name, kind, 'POINT')
    flat = np.asarray(values, dtype=np.float32).ravel()
    key = 'vector' if kind == 'FLOAT_VECTOR' else ('color' if kind == 'FLOAT_COLOR' else 'value')
    at.data.foreach_set(key, flat)
    return at


def store_rest(ob):
    """Rest position (object space) as a point attribute so procedural textures stick when skinned."""
    set_point_attr(ob, "rest", verts_np(ob))


def vgroup(ob, name, weights, thresh=1e-3):
    g = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
    w = np.asarray(weights, dtype=np.float64)
    idx = np.nonzero(w > thresh)[0]
    # group by rounded weight to cut python calls
    if len(idx) == 0:
        return g
    q = np.round(w[idx], 3)
    for val in np.unique(q):
        sel = idx[q == val]
        g.add(sel.tolist(), float(val), 'REPLACE')
    return g


def parallel_frames(pts):
    """Tangents + parallel-transport normals along a polyline."""
    pts = np.asarray(pts, dtype=np.float64)
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n0 = np.cross(t[0], [0, 0, 1.0])
    if np.linalg.norm(n0) < 1e-3:
        n0 = np.cross(t[0], [1.0, 0, 0])
    n0 /= np.linalg.norm(n0)
    ns = [n0]
    for i in range(1, len(pts)):
        n = ns[-1] - np.dot(ns[-1], t[i]) * t[i]
        n /= np.linalg.norm(n)
        ns.append(n)
    ns = np.array(ns)
    bs = np.cross(t, ns)
    return t, ns, bs


def tube_mesh(pts, radii, segs=16, cap_end=True, profile=None):
    """Quad tube along pts. radii: per point (or (rx, ry) pairs). profile(i, ang)->scale optional."""
    pts = np.asarray(pts, dtype=np.float64)
    t, n, b = parallel_frames(pts)
    verts, faces = [], []
    ang = np.linspace(0, 2 * math.pi, segs, endpoint=False)
    for i, p in enumerate(pts):
        r = radii[i]
        rx, ry = (r, r) if np.isscalar(r) else r
        for j, a in enumerate(ang):
            s = profile(i, a) if profile else 1.0
            verts.append(p + s * (rx * math.cos(a) * n[i] + ry * math.sin(a) * b[i]))
    for i in range(len(pts) - 1):
        for j in range(segs):
            a = i * segs + j
            bb = i * segs + (j + 1) % segs
            faces.append((a, bb, bb + segs, a + segs))
    if cap_end:
        tip = len(verts)
        verts.append(pts[-1] + t[-1] * 1e-4)
        last = (len(pts) - 1) * segs
        for j in range(segs):
            faces.append((last + j, last + (j + 1) % segs, tip))
    return np.array(verts), faces


def look_rot(forward, up=(0, 0, 1)):
    f = Vector(forward).normalized()
    return f.to_track_quat('-Z', 'Y')

import sys, os, math, bpy
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common as C
ELEV, ROT = 14.0, -60.0
sc = C.reset()
C.setup_render("CYCLES", res=(720, 360), pct=100, samples=4)
sc.cycles.use_denoising = False
w = C.world_sky(ELEV, ROT)
sky = [n for n in w.node_tree.nodes if n.type == 'TEX_SKY'][0]
sky.sun_disc = True
cd = bpy.data.cameras.new("pano"); cd.type = "PANO"; cd.clip_end = 100000
cd.panorama_type = 'EQUIRECTANGULAR'
cam = bpy.data.objects.new("pano", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.rotation_euler = (math.pi/2, 0, 0)   # looking along +Y, Z up
sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = -10
# Marker: emissive green sphere far away along our computed sun direction.
d = C.sun_dir(ELEV, ROT)
bpy.ops.mesh.primitive_uv_sphere_add(radius=60, location=tuple(d * 2000))
mk = bpy.context.object
mm = bpy.data.materials.new("mk"); mm.use_nodes = True
nt = mm.node_tree; nt.nodes.clear()
em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (0, 1, 0, 1); em.inputs[1].default_value = 5e4
o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(em.outputs[0], o.inputs[0])
mk.data.materials.append(mm)
sc.render.image_settings.file_format = 'OPEN_EXR'
p = os.path.join(C.PREVIEWS, "calib", "pano.exr")
C.render_still(p)
img = bpy.data.images.load(p)
px = np.array(img.pixels[:]).reshape(img.size[1], img.size[0], 4)[..., :3]
g = px[..., 1] - px[..., 0] - px[..., 2]
gy, gx = np.unravel_index(np.argmax(g), g.shape)
print("green marker pixel", gx, gy)
px[..., 1] = np.minimum(px[..., 1], px[..., 0])
a = px.sum(-1)
yy, xx = np.unravel_index(np.argmax(a), a.shape)
H, W = a.shape
# Equirect: u in [0,1] maps to longitude; v (from bottom) to latitude.
lon = (xx + 0.5) / W * 2 * math.pi - math.pi
lat = (yy + 0.5) / H * math.pi - math.pi / 2
print("brightest pixel", xx, yy, "lon deg", math.degrees(lon), "lat deg", math.degrees(lat))
# Cycles equirect: direction = (cos(lat)cos(lon), cos(lat)sin(lon), sin(lat)) in camera space (x forward)
from mathutils import Vector
d_cam = Vector((math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat)))
# camera space for Cycles panorama: +X forward? transform via camera matrix assuming -Z forward, Y up
print("expected sun dir", tuple(round(c,3) for c in C.sun_dir(ELEV, ROT)))
# Brute force: find which world dir projects to the brightest pixel by testing the expected and mirrored
for name, d in [("expected", C.sun_dir(ELEV, ROT)), ("mirror_x", Vector((-C.sun_dir(ELEV,ROT).x, C.sun_dir(ELEV,ROT).y, C.sun_dir(ELEV,ROT).z)))]:
    print(name, tuple(round(c,3) for c in d))

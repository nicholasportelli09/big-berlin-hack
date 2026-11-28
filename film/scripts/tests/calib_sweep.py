import sys, os, math, bpy
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common as C
ELEV, ROT = 14.0, -60.0
def build():
    sc = C.reset()
    C.setup_render("EEVEE", res=(1920, 1080), pct=25, samples=24)
    C.world_sky(ELEV, ROT, strength=1.0)
    C.sun_lamp(ELEV, ROT, strength=4.0)
    bpy.ops.mesh.primitive_plane_add(size=60)
    bpy.context.object.data.materials.append(C.new_material("snow", "#F4F6F8", rough=0.55))
    for i, (x, col) in enumerate([(-0.6, "#808080"), (0.0, "#E8DCC8"), (0.6, "#A75434")]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(x, 0, 0.25), segments=48, ring_count=24)
        bpy.ops.object.shade_smooth()
        bpy.context.object.data.materials.append(C.new_material(f"m{i}", col, rough=0.5))
    C.camera("Cam", focal=35, loc=(0.2, -4.0, 1.1), target=(0.3, 0, 0.45))
    return sc
sc = build()
out = os.path.join(C.PREVIEWS, "calib")
for ex, sun in [(-3.0, 45.0), (-3.0, 60.0)]:
    sc.view_settings.exposure = ex
    bpy.data.objects["Sun"].data.energy = sun
    C.render_still(os.path.join(out, f"sweep_ex{ex}_sun{sun}.png"))
# Disc check: show the sky's own sun disc and aim the camera along our sun direction.
w = sc.world; sky = [n for n in w.node_tree.nodes if n.type == 'TEX_SKY'][0]
sky.sun_disc = True
el, rot = math.radians(ELEV), math.radians(ROT)
d = C.sun_dir(ELEV, ROT)
cam = sc.camera; cam.location = (0, 0, 1.5); C.look_at(cam, cam.location + d)
sc.view_settings.exposure = -8
C.render_still(os.path.join(out, "disc_check.png"))
print("DONE")

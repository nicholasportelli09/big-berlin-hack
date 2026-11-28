import sys, os, math, bpy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common as C
sc = C.reset()
C.setup_render("EEVEE", res=(1920, 1080), pct=33, samples=32)
ELEV, ROT = 14.0, -60.0
C.world_sky(ELEV, ROT, strength=1.0)
C.sun_lamp(ELEV, ROT, strength=float(os.environ.get("SUN", "4.0")))
bpy.ops.mesh.primitive_plane_add(size=40)
bpy.context.object.data.materials.append(C.new_material("snow", "#F4F6F8", rough=0.55))
for i, (x, col) in enumerate([(-0.6, "#808080"), (0.0, "#E8DCC8"), (0.6, "#A75434")]):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(x, 0, 0.25), segments=48, ring_count=24)
    bpy.ops.object.shade_smooth()
    bpy.context.object.data.materials.append(C.new_material(f"m{i}", col, rough=0.5))
# a 0.84 m post for goat scale
bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.84, location=(1.2, 0.3, 0.42))
C.camera("Cam", focal=35, loc=(0.2, -4.0, 1.1), target=(0.3, 0, 0.45))
out = C.render_still(os.path.join(C.PREVIEWS, "calib", f"calib_sun{os.environ.get('SUN','4.0')}.png"))
print("WROTE", out)

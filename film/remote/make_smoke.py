"""Build the 10-frame cloud smoke-test package (a tiny stand-in for a real shot package).

    film/scripts/bl -b --factory-startup -P film/remote/make_smoke.py

Writes ~/summit-assets/film/remote/smoke/{smoke.blend, seq/screen_0001..0010.png, shot.json} following the
shot-package contract (film/PRODUCTION.md section 0): scene camera, frames 1..10, 1920x1080 at 100 %, 24 fps,
Cycles with denoise + motion blur, AgX 'Medium High Contrast' at exposure -3, a packed image texture, an
unpacked image sequence under //seq/ (relative), output //frames/####.png. It exercises every part of the
cloud pipeline (upload incl. the sequence, GPU render, download, verification) in about two minutes.
"""
import json
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts", "lib"))
import common as C  # noqa: E402
from pngcheck import write_png  # noqa: E402

PKG = os.path.expanduser("~/summit-assets/film/remote/smoke")
BLEND = os.path.join(PKG, "smoke.blend")
FRAMES = 10
SAMPLES = 64

os.makedirs(os.path.join(PKG, "seq"), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups inside the package
C.reset()
sc = bpy.context.scene
C.setup_render(engine="CYCLES", samples=SAMPLES)
sc.frame_start, sc.frame_end = 1, FRAMES
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.5
sc.render.filepath = "//frames/####"
sc.cycles.use_adaptive_sampling = True
sc.cycles.use_denoising = True

sun_elev, sun_rot = 13.0, 71.0
C.world_sky(sun_elev_deg=sun_elev, sun_rot_deg=sun_rot)
C.sun_lamp(sun_elev_deg=sun_elev, sun_rot_deg=sun_rot)

# Snow ground with a bumpy noise so the sun angle reads.
bpy.ops.mesh.primitive_plane_add(size=40)
ground = bpy.context.active_object
snow = C.new_material("Snow", "#F2F4F7", rough=0.45)
nt = snow.node_tree
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 6.0
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.15
nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
ground.data.materials.append(snow)

# The triangular grey stone, spinning a little (motion blur check).
bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.17, depth=0.2, location=(0, 0, 0.08))
stone = bpy.context.active_object
stone.data.materials.append(C.new_material("Stone", "#6E6A66", rough=0.8))
stone.rotation_euler = (0, 0, 0)
stone.keyframe_insert("rotation_euler", frame=1)
stone.rotation_euler = (0, 0, math.radians(40))
stone.keyframe_insert("rotation_euler", frame=FRAMES)

# Packed image texture on a marker post (packing check).
tex = bpy.data.images.new("SmokePacked", 128, 128)
px = []
for y in range(128):
    for x in range(128):
        on = ((x // 16) + (y // 16)) % 2
        px += [0.42, 0.77, 0.83, 1.0] if on else [0.95, 0.95, 0.95, 1.0]
tex.pixels = px
tex.pack()
bpy.ops.mesh.primitive_cube_add(size=0.12, location=(0.6, 0.4, 0.3))
post = bpy.context.active_object
post.scale = (1, 1, 5)
mpost = C.new_material("Post")
ti = mpost.node_tree.nodes.new("ShaderNodeTexImage")
ti.image = tex
mpost.node_tree.links.new(ti.outputs["Color"], mpost.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
post.data.materials.append(mpost)

# Save once so '//' paths resolve next to the .blend, then add the unpacked image sequence.
C.save(BLEND)
for i in range(1, FRAMES + 1):
    write_png(os.path.join(PKG, "seq", "screen_%04d.png" % i), 120, 260, rgb=(40, 44, 52), stripe=i * 3)
seq = bpy.data.images.load("//seq/screen_0001.png")
seq.source = "SEQUENCE"
bpy.ops.mesh.primitive_plane_add(size=1, location=(-0.5, 0.3, 0.35), rotation=(math.radians(75), 0, 0))
screen = bpy.context.active_object
screen.scale = (0.08, 0.166, 1)
mscr = bpy.data.materials.new("Screen")
mscr.use_nodes = True
n = mscr.node_tree.nodes
n.clear()
ts = n.new("ShaderNodeTexImage")
ts.image = seq
ts.image_user.frame_duration = FRAMES
ts.image_user.frame_start = 1
ts.image_user.use_auto_refresh = True
em = n.new("ShaderNodeEmission")
em.inputs["Strength"].default_value = 40.0
out = n.new("ShaderNodeOutputMaterial")
mscr.node_tree.links.new(ts.outputs["Color"], em.inputs["Color"])
mscr.node_tree.links.new(em.outputs["Emission"], out.inputs["Surface"])
screen.data.materials.append(mscr)

# Camera dolly at boot height, still moving at the cut.
cam = C.camera("Cam", focal=50.0, loc=(1.4, -2.6, 0.45), target=(0, 0, 0.15))
cam.keyframe_insert("location", frame=1)
cam.location = (1.0, -2.2, 0.5)
cam.keyframe_insert("location", frame=FRAMES)

C.save(BLEND)
meta = {
    "shot": "smoke",
    "frames": FRAMES,
    "samples": SAMPLES,
    "est_vram_gb": 1,
    "est_s_per_frame": 8,
    "est_gpu": "RTX6000ADA",
    "notes": "Cloud pipeline smoke test (make_smoke.py): packed texture, //seq image sequence, motion blur.",
}
with open(os.path.join(PKG, "shot.json"), "w") as f:
    json.dump(meta, f, indent=2)
print("SMOKE package written:", PKG)

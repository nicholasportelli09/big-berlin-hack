"""Render the SUMMIT end-card text as a transparent 1920x1080 PNG overlay.

Run: Blender -b --factory-startup -P film/scripts/endcard_overlay.py -- [out.png]
Output default: ~/summit-assets/film/animatic/endcard_text.png
"""
import bpy, os, sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.expanduser("~/summit-assets/film/animatic/endcard_text.png")
FONT_DIR = os.path.expanduser("~/Library/Fonts")
W, H = 1920, 1080

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.render.image_settings.media_type = 'IMAGE'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.image_settings.color_depth = '16'

world = bpy.data.worlds.new("w"); sc.world = world

cam_data = bpy.data.cameras.new("cam")
cam_data.type = 'ORTHO'
cam_data.ortho_scale = W / 100.0          # 1 BU = 100 px
cam = bpy.data.objects.new("cam", cam_data)
cam.location = (0, 0, 10)
sc.collection.objects.link(cam)
sc.camera = cam

def mat(name, rgb, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*rgb, 1)
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs[0])
    return m

def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def text(body, font_file, size, y_px_from_top, spacing, color, name):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(os.path.join(FONT_DIR, font_file))
    cu.size = size
    cu.space_character = spacing
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    ob = bpy.data.objects.new(name, cu)
    ob.location = (0, (H / 2 - y_px_from_top) / 100.0, 0)
    ob.data.materials.append(mat(name + "_m", srgb(color)))
    sc.collection.objects.link(ob)
    return ob

# Wordmark and tagline sit in the open sky of shot 14.
# Gauntlet r1: both lines moved up into the clear sky of the 3D shot 14 (the horizon haze sits at ~y 400) and the
# tagline is white and heavier; the cut adds a soft shadow under both lines for legibility on the pale sky.
text("SUMMIT", "InterTight-Medium.ttf", 1.30, 190, 1.55, "#FFFFFF", "wordmark")
text("Find another way. Offline.", "InterTight-Medium.ttf", 0.52, 282, 1.06, "#FFFFFF", "tagline")

sc.render.filepath = OUT
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.render.render(write_still=True)
print("WROTE", OUT)

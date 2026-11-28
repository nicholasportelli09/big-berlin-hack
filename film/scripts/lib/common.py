"""Shared Blender helpers for the SUMMIT film so every part (goat, world, phone, shots) matches.

Conventions
- Metres, Z up. Rust stands 0.84 m from the crampon contact plane to the crown (1 U = 0.21 m),
  horn tips at 0.907 m. Phone 80 x 166 mm.
- Colour: AgX view, 'AgX - Medium High Contrast' look, exposure -3.0 baseline (physical sky is bright).
- Light: physical multiple-scattering sky (no sun disc) + one Sun lamp that matches its direction.
  Late warm light; the sun sits camera right in most shots.
- Eevee with ray tracing for most shots; Cycles (Metal GPU) only where it clearly pays.
- Heavy files: ~/summit-assets/film/{blend,tex,cache,renders}. Only scripts and small previews go in git.

Use from a script run with Blender:
    import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
    import common as C
"""
import bpy, math, os, subprocess
from mathutils import Vector, Euler

ASSETS = os.path.expanduser("~/summit-assets/film")
BLEND = os.path.join(ASSETS, "blend")
TEX = os.path.join(ASSETS, "tex")
PREVIEWS = os.path.join(ASSETS, "previews")
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
for d in (BLEND, TEX, PREVIEWS):
    os.makedirs(d, exist_ok=True)

GOAT_HEIGHT = 0.84
U = GOAT_HEIGHT / 4.0


def model_lane_busy():
    """True while the model lane's llama-server or eval runs: keep renders small then."""
    try:
        out = subprocess.run(["pgrep", "-fl", "llama-server|eval_llama|eval_mlx|mlx_lm|llama-bench|SummitBench"],
                             capture_output=True, text=True).stdout
        return bool(out.strip())
    except Exception:
        return False


def srgb_to_linear(hex_or_rgb):
    if isinstance(hex_or_rgb, str):
        h = hex_or_rgb.lstrip('#')
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        c = list(hex_or_rgb)
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def rgba(hex_):
    return (*srgb_to_linear(hex_), 1.0)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def setup_render(engine="EEVEE", res=(1920, 1080), pct=100, samples=None, exposure=-3.0,
                 look='AgX - Medium High Contrast', transparent=False):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = pct
    sc.render.fps = 24
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = look
    sc.view_settings.exposure = exposure
    sc.render.image_settings.media_type = 'IMAGE'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA' if transparent else 'RGB'
    if engine == "EEVEE":
        sc.render.engine = 'BLENDER_EEVEE'
        ee = sc.eevee
        ee.taa_render_samples = samples or 64
        ee.use_raytracing = True
        ee.ray_tracing_method = 'SCREEN'
        ee.use_shadows = True
        ee.shadow_ray_count = 2
        ee.shadow_step_count = 8
        ee.use_fast_gi = True
        ee.fast_gi_method = 'GLOBAL_ILLUMINATION'
        ee.use_volumetric_shadows = True
        ee.volumetric_tile_size = '4'
        ee.volumetric_samples = 64
        ee.use_overscan = True
        ee.overscan_size = 0.05
        try:
            sc.eevee.ray_tracing_options.resolution_scale = '1'
            sc.eevee.ray_tracing_options.use_denoise = True
        except Exception:
            pass
    else:
        sc.render.engine = 'CYCLES'
        cy = sc.cycles
        cy.device = 'GPU'
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'METAL')
        cy.samples = samples or 128
        cy.use_denoising = True
        cy.denoiser = 'OPENIMAGEDENOISE'
        try:
            cy.denoising_use_gpu = True
        except Exception:
            pass
        cy.use_adaptive_sampling = True
        cy.max_bounces = 8
        cy.transparent_max_bounces = 16
        cy.volume_bounces = 1
    return sc


def world_sky(sun_elev_deg=14.0, sun_rot_deg=-60.0, strength=1.0, altitude=3200.0,
              air=1.0, aerosol=1.2, ozone=1.0, name="SUMMIT sky"):
    """Physical sky without the sun disc; pair it with sun_lamp() using the same angles."""
    sc = bpy.context.scene
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_disc = False
    sky.sun_elevation = math.radians(sun_elev_deg)
    sky.sun_rotation = math.radians(sun_rot_deg)
    sky.altitude = altitude
    sky.air_density = air
    sky.aerosol_density = aerosol
    sky.ozone_density = ozone
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    sc.world = w
    return w


def sun_dir(sun_elev_deg, sun_rot_deg):
    """Unit vector toward the sun, same convention as Blender's Sky Texture.
    Verified 2026-11-28 with film/scripts/tests/calib_sundir.py (Cycles equirect panorama: the sky's
    sun disc and an emissive marker placed along this vector land on the same pixel).
    Example: elev 14, rot -60 -> (-0.84, 0.485, 0.24), i.e. the sun is toward -X/+Y."""
    el, rot = math.radians(sun_elev_deg), math.radians(sun_rot_deg)
    return Vector((math.sin(rot) * math.cos(el), math.cos(rot) * math.cos(el), math.sin(el)))


def sun_rot_for_azimuth(dx, dy):
    """Sky 'sun_rotation' (degrees) that puts the sun toward the horizontal direction (dx, dy)."""
    return math.degrees(math.atan2(dx, dy))


def sun_lamp(sun_elev_deg=14.0, sun_rot_deg=-60.0, strength=45.0, color="#FFD9A8", angle_deg=0.6,
             name="Sun"):
    """Sun lamp shining from the sky's sun direction (pair with world_sky using the same angles).
    Calibrated with exposure -3.0: strength ~45 gives bright snow and deep blue shadows."""
    ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, 'SUN')
    ld.energy = strength
    ld.color = srgb_to_linear(color)
    ld.angle = math.radians(angle_deg)
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, ld)
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    d = sun_dir(sun_elev_deg, sun_rot_deg)
    # A sun lamp shines along its local -Z; point -Z away from the sun.
    ob.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    return ob


def camera(name="Cam", focal=50.0, loc=(0, -3, 1), target=(0, 0, 0.5), sensor=36.0,
           fstop=None, focus=None, clip=(0.01, 60000.0)):
    cd = bpy.data.cameras.new(name)
    cd.lens = focal
    cd.sensor_width = sensor
    cd.clip_start, cd.clip_end = clip
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = focus if focus else (Vector(target) - Vector(loc)).length
    bpy.context.scene.camera = ob
    return ob


def look_at(ob, target, roll_deg=0.0):
    d = Vector(target) - ob.location
    q = d.to_track_quat('-Z', 'Y')
    ob.rotation_euler = q.to_euler()
    if roll_deg:
        ob.rotation_euler.rotate_axis('Z', math.radians(roll_deg))


def new_material(name, color="#808080", rough=0.5, metal=0.0, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = rgba(color) if isinstance(color, str) else color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for k, v in inputs.items():
        p.inputs[k.replace('_', ' ')].default_value = v
    return m


def link_collection_from(blend_path, coll_name, link=False):
    """Append (default) or link a collection from an asset .blend into the scene."""
    with bpy.data.libraries.load(blend_path, link=link) as (src, dst):
        dst.collections = [c for c in src.collections if c == coll_name]
    coll = dst.collections[0]
    bpy.context.scene.collection.children.link(coll)
    return coll


def render_still(path, pct=None, samples=None):
    sc = bpy.context.scene
    if pct is not None:
        sc.render.resolution_percentage = pct
    if samples is not None:
        if sc.render.engine == 'CYCLES':
            sc.cycles.samples = samples
        else:
            sc.eevee.taa_render_samples = samples
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def save(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    return path

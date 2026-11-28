"""SUMMIT launch film: assemble the 30 s cut in Blender's video sequencer.

Each of the 14 storyboard v5 shots comes from the best source on disk:
  1. a rendered shot   ~/summit-assets/film/renders/final/shot-XX/####.png  (or .../shot-XX.mp4)
  2. a screen composite ~/summit-assets/film/renders/comp/shot-XX/####.png (still + real app UI, move baked in)
  3. otherwise the storyboard still docs/launch-animation/frames-v5/shot-XX.jpg with a gentle move
Rendered shots and composites play as is; stills get a slow push or pan and are cut while still moving.

Run:  Blender -b --factory-startup -P film/scripts/cut.py -- --out <file.mp4> [--stills-only] [--no-comp]
                                                            [--frames A B] [--png] [--audio mix.wav]
"""
import bpy, os, sys, glob, argparse

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "film", "scripts", "lib"))
import shotlist  # noqa: E402
from shotlist import SHOTS, FPS, W, H  # noqa: E402

ASSETS = os.path.expanduser("~/summit-assets/film")
FRAMES_V5 = os.path.join(REPO, "docs", "launch-animation", "frames-v5")
RENDERS = os.path.join(ASSETS, "renders", "final")
COMPS = os.path.join(ASSETS, "renders", "comp")
ENDCARD = os.path.join(ASSETS, "animatic", "endcard_text.png")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(ASSETS, "animatic", "summit-animatic.mp4"))
ap.add_argument("--stills-only", action="store_true")
ap.add_argument("--no-comp", action="store_true", help="ignore the screen composites in renders/comp")
ap.add_argument("--frames", nargs=2, type=int, default=None)
ap.add_argument("--blend", default=os.path.join(ASSETS, "blend", "cut.blend"))
ap.add_argument("--png", action="store_true", help="write a PNG sequence instead of MP4")
ap.add_argument("--audio", default=None, help="48 kHz WAV mix laid from frame 1 (AAC in the MP4)")
args = ap.parse_args(argv)


def rendered_source(sid):
    if args.stills_only:
        return None
    seq = sorted(glob.glob(os.path.join(RENDERS, f"shot-{sid}", "*.png")))
    if seq:
        return ("seq", seq, "render")
    for ext in ("mp4", "mov"):
        p = os.path.join(RENDERS, f"shot-{sid}.{ext}")
        if os.path.exists(p):
            return ("movie", p, "render")
    if not args.no_comp:
        seq = sorted(glob.glob(os.path.join(COMPS, f"shot-{sid}", "*.png")))
        if seq:
            return ("seq", seq, "comp")
    return None


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "SUMMIT cut"
sc.render.fps = FPS
sc.render.fps_base = 1
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
sc.frame_start = 1
sc.frame_end = 720
if args.frames:
    sc.frame_start, sc.frame_end = args.frames
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.render.use_sequencer = True
sc.render.use_compositing = False

se = sc.sequence_editor_create()
report = []
f0 = 1
for sid, n, move in SHOTS:
    src = rendered_source(sid)
    name = f"shot-{sid}"
    if src and src[0] == "seq":
        files = src[1][:n]
        st = se.strips.new_image(name, files[0], 1, f0, fit_method='FIT')
        for p in files[1:]:
            st.elements.append(os.path.basename(p))
        st.frame_final_duration = n
        if len(files) < n:
            print(f"WARNING shot {sid}: only {len(files)} of {n} frames, the last one holds")
        report.append((sid, src[2], len(files)))
    elif src and src[0] == "movie":
        st = se.strips.new_movie(name, src[1], 1, f0, fit_method='FIT')
        st.frame_final_duration = n
        report.append((sid, "movie", src[1]))
    else:
        still = os.path.join(FRAMES_V5, f"shot-{sid}.jpg")
        st = se.strips.new_image(name, still, 1, f0, fit_method='FIT')
        st.frame_final_duration = n
        st.transform.filter = 'CUBIC_MITCHELL'
        base = st.transform.scale_x  # the FIT scale Blender set on creation (1440 px still -> 1.333)
        for i in range(n):
            s, ox, oy = shotlist.move_at(sid, i)
            st.transform.scale_x = st.transform.scale_y = s * base
            st.transform.offset_x, st.transform.offset_y = ox, oy
            for prop in ("scale_x", "scale_y", "offset_x", "offset_y"):
                st.transform.keyframe_insert(prop, frame=f0 + i)
        report.append((sid, "still", still))
    st.blend_type = 'ALPHA_OVER'
    if sid == "01":  # short fade up from black
        for fr, a in ((f0, 0.0), (f0 + 6, 1.0)):
            st.blend_alpha = a
            st.keyframe_insert("blend_alpha", frame=fr)
    f0 += n

# End card: SUMMIT + tagline fade in over 0.5 s at the start of shot 14, hold 2.0 s.
if os.path.exists(ENDCARD) and not rendered_source("14-endcard-baked"):
    start14 = 1 + sum(s[1] for s in SHOTS[:-1])
    ec = se.strips.new_image("endcard", ENDCARD, 3, start14, fit_method='FIT')
    ec.frame_final_duration = SHOTS[-1][1]
    ec.blend_type = 'ALPHA_OVER'
    for i in range(13):
        a = (i / 12.0)
        a = a * a * (3 - 2 * a)
        ec.blend_alpha = a
        ec.keyframe_insert("blend_alpha", frame=start14 + i)

os.makedirs(os.path.dirname(args.out), exist_ok=True)
im = sc.render.image_settings
if args.png:
    im.media_type = 'IMAGE'
    im.file_format = 'PNG'
    sc.render.filepath = args.out.rstrip("/") + "/"
else:
    im.media_type = 'VIDEO'
    im.file_format = 'FFMPEG'
    ff = sc.render.ffmpeg
    ff.format = 'MPEG4'
    ff.codec = 'H264'
    ff.constant_rate_factor = 'HIGH'
    ff.ffmpeg_preset = 'GOOD'
    ff.gopsize = 24
    ff.audio_codec = 'NONE'
    if args.audio:
        snd = se.strips.new_sound("mix", args.audio, 5, 1)
        snd.frame_final_duration = 720
        ff.audio_codec = 'AAC'
        ff.audio_bitrate = 320
        ff.audio_mixrate = 48000
        ff.audio_channels = 'STEREO'
        sc.render.ffmpeg.audio_mixrate = 48000
    sc.render.filepath = args.out

os.makedirs(os.path.dirname(args.blend), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=args.blend)
for r in report:
    print("SHOT", *r)
bpy.ops.render.render(animation=True)
print("WROTE", args.out)

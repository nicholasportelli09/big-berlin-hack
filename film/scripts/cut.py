"""SUMMIT launch film: assemble the 30 s cut in Blender's video sequencer.

Each of the 14 storyboard v5 shots comes from the best source on disk:
  1. a rendered shot  ~/summit-assets/film/renders/final/shot-XX/####.png  (or .../shot-XX.mp4)
  2. otherwise the storyboard still docs/launch-animation/frames-v5/shot-XX.jpg with a gentle move
Rendered shots play as is; stills get a slow push or pan and are cut while still moving.

Run:  Blender -b --factory-startup -P film/scripts/cut.py -- --out <file.mp4> [--stills-only] [--frames A B]
"""
import bpy, os, sys, math, glob, argparse

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS = os.path.expanduser("~/summit-assets/film")
FRAMES_V5 = os.path.join(REPO, "docs", "launch-animation", "frames-v5")
RENDERS = os.path.join(ASSETS, "renders", "final")
ENDCARD = os.path.join(ASSETS, "animatic", "endcard_text.png")
FPS, W, H = 24, 1920, 1080

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(ASSETS, "animatic", "summit-animatic.mp4"))
ap.add_argument("--stills-only", action="store_true")
ap.add_argument("--frames", nargs=2, type=int, default=None)
ap.add_argument("--blend", default=os.path.join(ASSETS, "blend", "cut.blend"))
ap.add_argument("--png", action="store_true", help="write a PNG sequence instead of MP4")
args = ap.parse_args(argv)

# Shot list: id, length in frames (storyboard v5 timings at 24 fps), move for the still.
# Move = (scale0, scale1, ox0, ox1, oy0, oy1, ease); offsets in px at 1080p, +y is up.
SHOTS = [
    ("01", 36, (1.04, 1.10,   0, -40,   0,  20, "in")),    # push toward the crampon and the dip
    ("02", 24, (1.06, 1.09,  20, -20,   0,   0, "lin")),   # drift right toward the crest
    ("03", 36, (1.07, 1.07,   0,   0,  20, -24, "lin")),   # tilt up with the phone
    ("04", 48, (1.04, 1.08,   0, -15,   0,   0, "lin")),   # slow push on the error
    ("05", 36, (1.05, 1.09,   0,   0,   0, -40, "lin")),   # tilt up after the raised phone
    ("06", 36, (1.08, 1.06,   0,   0, -30,   5, "out")),   # phone lowers into frame
    ("07", 36, (1.04, 1.09,   0, -30,   0,   5, "lin")),   # push toward the viewfinder
    ("08", 96, (1.03, 1.06,   0,   0,   0,   4, "lin")),   # locked insert, barely moving
    ("09", 48, (1.07, 1.07,  30, -30,   0,   0, "lin")),   # pan right with the backstep
    ("10", 60, (1.07, 1.09,   0,   0,   0,   0, "lin")),   # collapse, with a short shake
    ("11", 72, (1.12, 1.05,  30, -30,  50, -10, "lin")),   # start on the crampon, rise right
    ("12", 48, (1.04, 1.08,   0, -25,   0,  10, "lin")),   # push to hoof and pole
    ("13", 84, (1.12, 1.02,   0,   0,  25,  -6, "lin")),   # dolly back with a gentle rise
    ("14", 60, (1.05, 1.00,   0,   0,   8,   0, "out")),   # continue the pullback and settle
]
assert sum(s[1] for s in SHOTS) == 720


def ease(t, kind):
    if kind == "in":
        return t * t
    if kind == "out":
        return 1 - (1 - t) ** 2
    if kind == "inout":
        return t * t * (3 - 2 * t)
    return t


def shake(local_f, start=3, end=30, amp=7.0):
    """Decaying camera shake for the collapse (pseudo-random sum of sines)."""
    if local_f < start or local_f > end:
        return 0.0, 0.0
    k = (local_f - start) / (end - start)
    a = amp * math.exp(-3.2 * k) * min(1.0, (local_f - start) / 2.0)
    x = math.sin(local_f * 2.9) * 0.6 + math.sin(local_f * 5.3 + 1.1) * 0.4
    y = math.sin(local_f * 3.7 + 0.5) * 0.6 + math.sin(local_f * 6.1 + 2.0) * 0.4
    return a * x, a * y


def rendered_source(sid):
    if args.stills_only:
        return None
    seq = sorted(glob.glob(os.path.join(RENDERS, f"shot-{sid}", "*.png")))
    if seq:
        return ("seq", seq)
    for ext in ("mp4", "mov"):
        p = os.path.join(RENDERS, f"shot-{sid}.{ext}")
        if os.path.exists(p):
            return ("movie", p)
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
        report.append((sid, "render", len(files)))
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
        s0, s1, x0, x1, y0, y1, kind = move
        for i in range(n):
            t = ease(i / (n - 1), kind)
            s = s0 + (s1 - s0) * t
            ox = x0 + (x1 - x0) * t
            oy = y0 + (y1 - y0) * t
            if sid == "10":
                dx, dy = shake(i)
                ox += dx
                oy += dy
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
    sc.render.filepath = args.out

os.makedirs(os.path.dirname(args.blend), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=args.blend)
for r in report:
    print("SHOT", *r)
bpy.ops.render.render(animation=True)
print("WROTE", args.out)

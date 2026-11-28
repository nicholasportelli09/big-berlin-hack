"""Check and preview a self-contained shot package (run on the package .blend, never saves it).

    film/scripts/bl -b <copy>/shot-08.blend -P film/scripts/shots/package_tools.py -- --verify 50
        lists libraries / images (packed or relative + present), renders frame 50 at 25 % with 8 spp on the
        CPU into the system temp dir, prints VERIFY OK or VERIFY FAIL.
    film/scripts/bl -b shot-08.blend -P film/scripts/shots/package_tools.py -- --preview OUTDIR [--pct 25 --spp 12]
        renders the whole frame range small (CPU) to OUTDIR/####.png for a preview mp4.
"""
import bpy, os, sys, tempfile, time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
sc = bpy.context.scene


def arg(name, default=None, cast=str):
    return cast(argv[argv.index(name) + 1]) if name in argv else default


def small(pct, spp):
    dev = os.environ.get("FILM_PREVIEW_DEVICE", "CPU")
    if dev == "GPU":                            # Metal on this Mac (only while the model lane is idle)
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'METAL')
        sc.cycles.device = 'GPU'
    else:
        sc.cycles.device = 'CPU'
        sc.render.threads_mode = 'FIXED'
        sc.render.threads = int(os.environ.get("FILM_PREVIEW_THREADS", "10"))
    sc.render.resolution_percentage = pct
    sc.cycles.samples = spp
    sc.cycles.adaptive_threshold = 0.05
    try:
        sc.cycles.denoising_prefilter = 'FAST'
        sc.cycles.denoising_use_gpu = False
    except Exception:
        pass
    sc.render.use_motion_blur = False


if "--verify" in argv:
    ok = True
    blend_dir = os.path.dirname(bpy.data.filepath)
    print("VERIFY file", bpy.data.filepath)
    if bpy.data.libraries:
        ok = False
        print("VERIFY linked libraries:", [l.filepath for l in bpy.data.libraries])
    for img in bpy.data.images:
        if img.source in ('GENERATED', 'VIEWER') or img.type != 'IMAGE':
            continue
        if img.packed_file:
            print(f"VERIFY image packed   {img.name}")
            continue
        fp = img.filepath
        absf = bpy.path.abspath(fp)
        rel = fp.startswith("//")
        exists = os.path.exists(absf)
        print(f"VERIFY image {'relative' if rel else 'ABSOLUTE'} {'ok' if exists else 'MISSING'} {fp}")
        if not rel or not exists:
            ok = False
        if img.source == 'SEQUENCE' and exists:
            d = os.path.dirname(absf)
            print(f"VERIFY   sequence dir {os.path.relpath(d, blend_dir)} files {len(os.listdir(d))}")
    f = arg("--verify", 1, int)
    small(25, 8)
    sc.frame_set(f)
    out = os.path.join(tempfile.gettempdir(), f"verify_{os.path.basename(bpy.data.filepath)}_{f:04d}.png")
    sc.render.filepath = out
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"VERIFY rendered frame {f} at 25 % in {time.time() - t0:.1f}s -> {out}")
    print("VERIFY OK" if ok else "VERIFY FAIL")

if "--measure" in argv:                      # one frame at 100 % to estimate cloud s/frame
    f = arg("--measure", 1, int)
    spp = arg("--spp", 64, int)
    small(100, spp)
    sc.cycles.adaptive_threshold = 0.01
    sc.render.use_motion_blur = True
    sc.frame_set(f)
    out = os.path.join(tempfile.gettempdir(), f"measure_{os.path.basename(bpy.data.filepath)}_{f:04d}.png")
    sc.render.filepath = out
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"MEASURE frame {f} 1920x1080 {spp} spp ({sc.cycles.device}): {time.time() - t0:.1f}s -> {out}")

if "--preview" in argv:
    outdir = arg("--preview")
    os.makedirs(outdir, exist_ok=True)
    small(arg("--pct", 25, int), arg("--spp", 12, int))
    t0 = time.time()
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(outdir, f"{f:04d}.png")
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError as e:                 # Metal OOM when other renders hold the GPU -> CPU
            print(f"PREVIEW frame {f}: GPU failed ({str(e)[:80]}), retrying on CPU")
            sc.cycles.device = 'CPU'
            sc.render.threads_mode = 'FIXED'
            sc.render.threads = int(os.environ.get("FILM_PREVIEW_THREADS", "10"))
            bpy.ops.render.render(write_still=True)
    n = sc.frame_end - sc.frame_start + 1
    print(f"PREVIEW {n} frames in {time.time() - t0:.0f}s ({(time.time() - t0) / n:.1f}s/frame) -> {outdir}")

"""Render a frame range of one SUMMIT shot package. Runs INSIDE Blender (on the GPU instance).

    blender -b shot-XX.blend --python-exit-code 2 -P render_shot.py -- --frames A B --out DIR [--samples N]
    blender -b shot-XX.blend -P render_shot.py -- --probe          # JSON report of the file, no render
    blender -b --factory-startup -P render_shot.py -- --list-devices

- Cycles on every visible NVIDIA GPU: OptiX first, CUDA as fallback (--device to force one; METAL or CPU only
  for tests on the Mac). Multi-GPU instances run one Blender per GPU with CUDA_VISIBLE_DEVICES=i
  (instance_driver.py does that), so every process sees exactly one GPU.
- Keeps the file's quality settings (samples, denoiser, motion blur, colour management, resolution) unless
  --samples / --res-pct override them. Output is forced to PNG in DIR, named by scene frame: DIR/0001.png.
- Each frame renders to DIR/.tmp/ and is moved into place only when complete and valid, so a downloader
  never sees a half-written frame. --skip-existing skips frames whose PNG is already valid (resume).
- --jpeg Q also writes DIR/0001.jpg (quality Q, 4:4:4 chroma, via OpenImageIO from the final PNG) for a lean
  download; the PNG stays. Without OpenImageIO it falls back to Blender's JPEG writer (4:2:0) and says so.
- Refuses to render when the file has missing external files or linked libraries (exit 4), or when the
  engine is not Cycles (exit 5, unless --allow-engine). No GPU found -> exit 3. Failed frame -> exit 1.
- One machine-readable line per frame on stdout:  RENDER_FRAME {"frame": 5, "seconds": 61.2, ...}
"""
import json
import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngcheck import check_jpeg, check_png  # noqa: E402


def parse_args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(prog="render_shot.py")
    ap.add_argument("--frames", nargs=2, type=int, metavar=("FIRST", "LAST"))
    ap.add_argument("--out")
    ap.add_argument("--samples", type=int)
    ap.add_argument("--res-pct", type=int, help="override resolution percentage (tests only)")
    ap.add_argument("--device", default="auto", choices=["auto", "OPTIX", "CUDA", "METAL", "CPU"])
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--allow-engine", action="store_true", help="render even if the engine is not Cycles")
    ap.add_argument("--allow-missing", action="store_true", help="render even with missing files (tests)")
    ap.add_argument("--persistent-data", action="store_true", help="keep scene data between frames")
    ap.add_argument("--cpu-denoise", action="store_true", help="keep OIDN on the CPU (default: GPU when rendering on GPU)")
    ap.add_argument("--jpeg", type=int, default=0, metavar="Q", help="also write ####.jpg at quality Q (4:4:4)")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--list-devices", action="store_true")
    a = ap.parse_args(argv)
    if not (a.probe or a.list_devices) and (not a.frames or not a.out):
        ap.error("--frames FIRST LAST and --out DIR are required")
    return a


def emit(tag, obj):
    print(tag + " " + json.dumps(obj, sort_keys=True), flush=True)


def cycles_prefs():
    return bpy.context.preferences.addons["cycles"].preferences


def list_devices():
    prefs = cycles_prefs()
    found = {}
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.refresh_devices()
        found[kind] = [d.name for d in prefs.devices if d.type == kind]
    return found


def setup_device(scene, want):
    """Enable every GPU of the best available backend; return (backend, [device names])."""
    prefs = cycles_prefs()
    order = ["OPTIX", "CUDA"] if want == "auto" else [want]
    for kind in order:
        if kind == "CPU":
            prefs.compute_device_type = "NONE"
            scene.cycles.device = "CPU"
            return "CPU", []
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue  # backend not compiled in / not supported on this platform
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if not gpus:
            continue
        for d in prefs.devices:
            d.use = d.type == kind  # GPUs only: a CPU device in the mix slows GPU renders down
        scene.cycles.device = "GPU"
        return kind, [d.name for d in gpus]
    return None, []


def external_problems():
    """Missing external files, linked libraries and absolute paths (the package must be self-contained)."""
    missing, absolute, libs, sequences = [], [], [], []
    for lib in bpy.data.libraries:
        libs.append(lib.filepath)

    def check(kind, name, raw, packed):
        if packed or not raw:
            return
        if not raw.startswith("//"):
            absolute.append("%s %s: %s" % (kind, name, raw))
        path = bpy.path.abspath(raw)
        if not os.path.exists(path):
            missing.append("%s %s: %s" % (kind, name, raw))

    for img in bpy.data.images:
        if img.source in ("FILE", "SEQUENCE", "MOVIE", "TILED") and img.library is None:
            packed = bool(img.packed_file) or len(getattr(img, "packed_files", [])) > 0
            raw = img.filepath_raw or img.filepath
            if img.source == "SEQUENCE" and not packed:
                sequences.append(raw)
                folder = os.path.dirname(bpy.path.abspath(raw))
                if not raw.startswith("//"):
                    absolute.append("image sequence %s: %s" % (img.name, raw))
                if not os.path.isdir(folder) or not os.listdir(folder):
                    missing.append("image sequence %s: %s" % (img.name, raw))
                continue
            if img.source == "TILED" and not packed:
                continue  # UDIM tiles: token paths, checked by the shot agent
            check("image", img.name, raw, packed)
    for coll, kind in ((bpy.data.sounds, "sound"), (bpy.data.movieclips, "movieclip"),
                       (bpy.data.cache_files, "cache file"), (bpy.data.volumes, "volume")):
        for item in coll:
            packed = bool(getattr(item, "packed_file", None))
            check(kind, item.name, getattr(item, "filepath", ""), packed)
    for font in bpy.data.fonts:
        if font.filepath and font.filepath != "<builtin>":
            check("font", font.name, font.filepath, bool(font.packed_file))
    return {"missing": missing, "absolute": absolute, "libraries": libs, "sequences": sequences}


def probe(scene):
    r, cy, vs = scene.render, scene.cycles, scene.view_settings
    info = {
        "blend": bpy.data.filepath,
        "scene": scene.name,
        "camera": scene.camera.name if scene.camera else None,
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "fps": r.fps / r.fps_base,
        "resolution": [r.resolution_x, r.resolution_y, r.resolution_percentage],
        "engine": r.engine,
        "samples": cy.samples if r.engine == "CYCLES" else None,
        "adaptive": cy.use_adaptive_sampling if r.engine == "CYCLES" else None,
        "denoise": cy.use_denoising if r.engine == "CYCLES" else None,
        "denoiser": cy.denoiser if r.engine == "CYCLES" else None,
        "denoise_gpu": getattr(cy, "denoising_use_gpu", None) if r.engine == "CYCLES" else None,
        "motion_blur": r.use_motion_blur,
        "persistent_data": r.use_persistent_data,
        "view": [vs.view_transform, vs.look, vs.exposure],
        "output": r.filepath,
        "format": [r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth],
    }
    info.update(external_problems())
    warn = []
    if not scene.camera:
        warn.append("no scene camera")
    if r.engine != "CYCLES":
        warn.append("engine %s is not CYCLES" % r.engine)
    if (r.resolution_x, r.resolution_y, r.resolution_percentage) != (1920, 1080, 100):
        warn.append("resolution %dx%d at %d%% (contract: 1920x1080 at 100%%)" % tuple(info["resolution"]))
    if abs(info["fps"] - 24) > 1e-6:
        warn.append("fps %.3f (contract: 24)" % info["fps"])
    if scene.frame_start != 1:
        warn.append("frame_start %d (contract: 1)" % scene.frame_start)
    if vs.view_transform != "AgX":
        warn.append("view transform %s (contract: AgX)" % vs.view_transform)
    for key in ("missing", "absolute", "libraries"):
        if info[key]:
            warn.append("%d %s" % (len(info[key]), key))
    info["warnings"] = warn
    return info


def jpeg_from_png(png, jpg, quality):
    """PNG (final display-referred 8-bit) -> JPEG quality Q, 4:4:4, atomically. Returns the method or None."""
    tmp = os.path.join(os.path.dirname(jpg), ".tmp", os.path.basename(jpg))
    try:
        import OpenImageIO as oiio
    except ImportError:
        return None
    buf = oiio.ImageBuf(png)
    if buf.nchannels > 3:
        buf = oiio.ImageBufAlgo.channels(buf, (0, 1, 2))
    buf.specmod().attribute("Compression", "jpeg:%d" % quality)
    buf.specmod().attribute("jpeg:subsampling", "4:4:4")
    if not buf.write(tmp, "uint8") or not check_jpeg(tmp)[0]:
        raise RuntimeError("JPEG write failed: %s" % buf.geterror())
    os.replace(tmp, jpg)
    return "oiio q%d 4:4:4" % quality


def jpeg_from_render(scene, jpg, quality):
    """Fallback without OpenImageIO: save the fresh Render Result as JPEG (Blender's writer uses 4:2:0)."""
    tmp = os.path.join(os.path.dirname(jpg), ".tmp", os.path.basename(jpg))
    s = scene.render.image_settings
    keep = (s.file_format, s.quality, s.color_mode)
    try:
        s.file_format = "JPEG"
        s.color_mode = "RGB"
        s.quality = quality
        bpy.data.images["Render Result"].save_render(filepath=tmp, scene=scene)
    finally:
        s.file_format, s.quality, s.color_mode = keep
    if not check_jpeg(tmp)[0]:
        raise RuntimeError("JPEG fallback write failed")
    os.replace(tmp, jpg)
    return "blender q%d 4:2:0 (no OpenImageIO)" % quality


def force_png(scene):
    s = scene.render.image_settings
    if s.file_format != "PNG":
        print("render_shot: output format %s -> PNG" % s.file_format, flush=True)
        try:
            s.media_type = "IMAGE"
        except (AttributeError, TypeError):
            pass
        s.file_format = "PNG"
    scene.render.use_file_extension = True


def main():
    a = parse_args()
    if a.list_devices:
        emit("DEVICES", list_devices())
        return 0
    scene = bpy.context.scene
    if a.probe:
        emit("PROBE", probe(scene))
        return 0

    problems = external_problems()
    if (problems["missing"] or problems["libraries"]) and not a.allow_missing:
        for line in problems["missing"]:
            print("MISSING " + line, flush=True)
        for line in problems["libraries"]:
            print("LINKED_LIBRARY " + line, flush=True)
        return 4
    if scene.render.engine != "CYCLES" and not a.allow_engine:
        print("render_shot: engine is %s, the contract says CYCLES (use --allow-engine)" % scene.render.engine,
              flush=True)
        return 5
    if not scene.camera:
        print("render_shot: the scene has no camera", flush=True)
        return 5

    backend, names = ("n/a", [])
    if scene.render.engine == "CYCLES":
        backend, names = setup_device(scene, a.device)
        if backend is None:
            print("render_shot: no %s GPU found (CUDA_VISIBLE_DEVICES=%s)" % (
                "OptiX/CUDA" if a.device == "auto" else a.device, os.environ.get("CUDA_VISIBLE_DEVICES")),
                flush=True)
            return 3
        if a.samples:
            scene.cycles.samples = a.samples
        cy = scene.cycles
        if backend in ("OPTIX", "CUDA") and cy.use_denoising and cy.denoiser == "OPENIMAGEDENOISE" and \
                hasattr(cy, "denoising_use_gpu") and not cy.denoising_use_gpu and not a.cpu_denoise:
            cy.denoising_use_gpu = True  # same OIDN result, on the GPU instead of the instance's few CPU cores
            print("render_shot: OIDN denoising moved to the GPU", flush=True)
    if a.res_pct:
        scene.render.resolution_percentage = a.res_pct
    # Persistent data is OFF unless asked: with it on, Cycles renders shape-keyed meshes (Rust's face, the flag)
    # solid black after a few frames (found by gear-builder, 2026-11-28).
    scene.render.use_persistent_data = bool(a.persistent_data)
    force_png(scene)

    r = scene.render
    w = r.resolution_x * r.resolution_percentage // 100
    h = r.resolution_y * r.resolution_percentage // 100
    out = os.path.abspath(a.out)
    tmpdir = os.path.join(out, ".tmp")
    os.makedirs(tmpdir, exist_ok=True)
    emit("RENDER_START", {"blend": bpy.data.filepath, "frames": a.frames, "backend": backend, "devices": names,
                          "samples": scene.cycles.samples if r.engine == "CYCLES" else None,
                          "size": [w, h], "cuda_visible": os.environ.get("CUDA_VISIBLE_DEVICES")})
    t_all = time.time()
    rendered = skipped = 0
    first, last = a.frames
    jpeg_via = None
    for frame in range(first, last + 1):
        final = os.path.join(out, "%04d.png" % frame)
        jpg = os.path.join(out, "%04d.jpg" % frame)
        if a.skip_existing and check_png(final, w, h)[0]:
            if not a.jpeg or check_jpeg(jpg, w, h)[0]:
                skipped += 1
                emit("RENDER_SKIP", {"frame": frame})
                continue
            jpeg_via = jpeg_from_png(final, jpg, a.jpeg)
            if jpeg_via:  # PNG was there, only the JPEG was missing
                skipped += 1
                emit("RENDER_SKIP", {"frame": frame, "jpeg": jpeg_via})
                continue
        tmp = os.path.join(tmpdir, "%04d.png" % frame)
        if os.path.exists(tmp):
            os.remove(tmp)
        scene.frame_set(frame)
        r.filepath = tmp
        t0 = time.time()
        try:
            result = bpy.ops.render.render(write_still=True, scene=scene.name)
        except Exception as e:  # Cycles device errors surface here
            print("render_shot: frame %d failed: %s" % (frame, e), flush=True)
            return 1
        dt = time.time() - t0
        ok, why = check_png(tmp, w, h)
        if "FINISHED" not in result or not ok:
            print("render_shot: frame %d produced no valid PNG (%s, %s)" % (frame, result, why), flush=True)
            return 1
        if a.jpeg:  # JPEG first, then the PNG lands: a frame counts as done only with both
            try:
                jpeg_via = jpeg_from_png(tmp, jpg, a.jpeg) or jpeg_from_render(scene, jpg, a.jpeg)
            except Exception as e:  # noqa: BLE001 - reported, frame fails
                print("render_shot: frame %d JPEG failed: %s" % (frame, e), flush=True)
                return 1
        os.replace(tmp, final)
        rendered += 1
        rec = {"frame": frame, "seconds": round(dt, 2), "bytes": os.path.getsize(final), "backend": backend}
        if a.jpeg:
            rec.update({"jpeg_bytes": os.path.getsize(jpg), "jpeg": jpeg_via})
        emit("RENDER_FRAME", rec)
    emit("RENDER_DONE", {"rendered": rendered, "skipped": skipped, "seconds": round(time.time() - t_all, 1)})
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    if code:
        sys.exit(code)

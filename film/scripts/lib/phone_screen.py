"""SUMMIT phone screen pipeline: grade the real app UI for the film's view transform and drive the
phone's emissive display (object 'Phone_Display', material 'PhoneScreen' in phone.blend).

Why grading: the film renders with AgX + 'AgX - Medium High Contrast' at exposure -3. A plain sRGB
plate on an emission shader comes out dull or washed out and AgX shifts its colours. grade() runs the
exact inverse of that display chain (OCIO, Blender's own config) so the UI displays as its sRGB plate
times `gain` (white text ~0.92, true blacks, exact amber/cyan), and stores scene-linear EXRs.

CLI (Blender's bundled Python; no Blender process needed):
    PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
    $PY -I film/scripts/lib/phone_screen.py grade a.png b.png --out DIR [--gain 0.92]
    $PY -I film/scripts/lib/phone_screen.py sequence MAP.txt --out DIR [--gain 0.92]
        MAP.txt: one source image path per output frame (line 1 -> DIR/0001.exr ...).
        Each unique source is graded once; repeats become hard links.

In Blender (after appending collection 'Phone' from ~/summit-assets/film/blend/phone.blend):
    import phone_screen as PS
    PS.set_source("/path/0001.exr", sequence=True, frames=96)       # image sequence 0001..0096
    PS.set_source("/path/still.exr")                                 # one still
    PS.set_source("/path/plate.png", graded=False)                   # raw sRGB plate (auto gain)
    PS.key_brightness([(1, 1.0), (14, 0.08), (16, 1.0)])             # blinks / fades (1.0 = graded)
    PS.set_exposure_comp(scene_exposure)                             # if a shot leaves exposure -3
"""
import os
import sys

CFG = "/Applications/Blender.app/Contents/Resources/5.2/datafiles/colormanagement/config.ocio"
FILM_EXPOSURE = -3.0
DEFAULT_GAIN = 0.92
# Plate geometry (iPhone 16 Pro class, native pixels). The display plane in phone.blend has this aspect.
PLATE_W, PLATE_H = 1206, 2622


# ----------------------------------------------------------------------------------------------
# Grading (OpenImageIO + numpy; works in Blender's bundled Python and inside Blender)
# ----------------------------------------------------------------------------------------------
def _oiio():
    import OpenImageIO as oiio
    return oiio


def grade_array(rgb, gain=DEFAULT_GAIN, exposure=FILM_EXPOSURE, look="AgX - Medium High Contrast"):
    """rgb: float32 HxWx3 display-encoded sRGB in 0..1. Returns scene-linear emission (HxWx3) that the
    film's view (AgX, look, exposure) displays as rgb*gain."""
    import numpy as np
    oiio = _oiio()
    h, w = rgb.shape[:2]
    src = oiio.ImageBuf(oiio.ImageSpec(w, h, 3, oiio.FLOAT))
    src.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, 3), (np.clip(rgb, 0, 1) * gain).astype(np.float32))
    inv = oiio.ImageBufAlgo.ociodisplay(src, "sRGB", "AgX", "Linear Rec.709", look, True, True, "", "", CFG)
    if inv.has_error:
        raise RuntimeError(inv.geterror())
    lin = inv.get_pixels(oiio.FLOAT)[:, :, :3]
    # AgX cannot display a few saturated UI colours at full chroma: clamp the tiny negative lobes.
    lin = np.maximum(lin, 0.0) / (2.0 ** exposure)
    return lin.astype(np.float32)


def read_srgb(path):
    oiio = _oiio()
    b = oiio.ImageBuf(path)
    a = b.get_pixels(oiio.FLOAT)
    if a.shape[2] == 1:
        import numpy as np
        a = np.repeat(a, 3, axis=2)
    return a[:, :, :3]


def resize_linear(lin, scale):
    """High-quality downsample of a scene-linear image (OIIO resize, default windowed filter)."""
    if scale == 1.0:
        return lin
    oiio = _oiio()
    h, w = lin.shape[:2]
    src = oiio.ImageBuf(oiio.ImageSpec(w, h, 3, oiio.FLOAT))
    src.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, 3), lin)
    nw, nh = int(round(w * scale)), int(round(h * scale))
    dst = oiio.ImageBufAlgo.resize(src, filtername="lanczos3", roi=oiio.ROI(0, nw, 0, nh, 0, 1, 0, 3))
    import numpy as np
    return np.maximum(dst.get_pixels(oiio.FLOAT)[:, :, :3], 0.0)


def write_exr(path, lin, compression="zip"):
    oiio = _oiio()
    h, w = lin.shape[:2]
    spec = oiio.ImageSpec(w, h, 3, oiio.HALF)
    spec.attribute("compression", compression)
    out = oiio.ImageBuf(spec)
    out.set_pixels(oiio.ROI(0, w, 0, h, 0, 1, 0, 3), lin)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if not out.write(path):
        raise RuntimeError(out.geterror())
    return path


def grade_file(src, dst, gain=DEFAULT_GAIN):
    return write_exr(dst, grade_array(read_srgb(src), gain=gain))


def grade_sequence(sources, out_dir, gain=DEFAULT_GAIN, start=1, cache_dir=None):
    """sources: list of image paths, one per output frame. Writes out_dir/####.exr (from `start`).
    Unique sources are graded once into cache_dir (default out_dir/_src) and hard-linked."""
    out_dir = os.path.abspath(os.path.expanduser(out_dir))
    cache_dir = cache_dir or os.path.join(out_dir, "_src")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)
    tag = f"g{int(round(gain * 1000))}"
    done = {}
    for i, src in enumerate(sources):
        src = os.path.abspath(os.path.expanduser(src))
        key = src
        if key not in done:
            base = os.path.splitext(os.path.basename(src))[0]
            parent = os.path.basename(os.path.dirname(src))
            cached = os.path.join(cache_dir, f"{parent}_{base}_{tag}.exr")
            if not os.path.exists(cached) or os.path.getmtime(cached) < os.path.getmtime(src):
                grade_file(src, cached, gain)
            done[key] = cached
        dst = os.path.join(out_dir, f"{start + i:04d}.exr")
        if os.path.lexists(dst):
            os.remove(dst)
        try:
            os.link(done[key], dst)
        except OSError:
            import shutil
            shutil.copyfile(done[key], dst)
    return out_dir


# ----------------------------------------------------------------------------------------------
# Screen timelines: one place per shot that says what the display shows on every frame
# ----------------------------------------------------------------------------------------------
def extract_recording(mp4, out_dir):
    """Extract every frame of a (variable-frame-rate) screen recording with its real timestamp:
    out_dir/####.png (from 0000) + out_dir/times.txt ('index seconds'). Skips work if already done."""
    import re
    import subprocess
    out_dir = os.path.abspath(os.path.expanduser(out_dir))
    tfile = os.path.join(out_dir, "times.txt")
    if os.path.exists(tfile) and os.path.getmtime(tfile) > os.path.getmtime(os.path.expanduser(mp4)):
        return out_dir
    os.makedirs(out_dir, exist_ok=True)
    vf = ("scale=in_color_matrix=bt709:in_range=tv:out_range=pc:"
          "flags=bicubic+accurate_rnd+full_chroma_int+full_chroma_inp,format=rgb24,showinfo")
    r = subprocess.run(["ffmpeg", "-v", "info", "-y", "-i", os.path.expanduser(mp4), "-vf", vf,
                        "-fps_mode", "passthrough", "-start_number", "0",
                        os.path.join(out_dir, "%04d.png")], capture_output=True, text=True)
    rows = re.findall(r"n:\s*(\d+)\s+pts:\s*\d+\s+pts_time:([0-9.]+)", r.stderr)
    if not rows:
        raise RuntimeError("ffmpeg extraction failed:\n" + r.stderr[-2000:])
    with open(tfile, "w") as f:
        for n, t in rows:
            f.write(f"{n} {t}\n")
    return out_dir


def load_times(rec_dir):
    rows = []
    for l in open(os.path.join(os.path.expanduser(rec_dir), "times.txt")):
        a = l.split()
        rows.append((int(a[0]), float(a[1])))
    return rows


def frame_at(times, t):
    """Index of the frame on screen at time t (the last frame whose timestamp <= t)."""
    best = times[0][0]
    for i, ti in times:
        if ti <= t + 1e-6:
            best = i
        else:
            break
    return best


def _ease(x, kind):
    x = min(max(x, 0.0), 1.0)
    if kind == "inout":
        return x * x * (3 - 2 * x)
    if kind == "out":
        return 1 - (1 - x) ** 3
    if kind == "in":
        return x ** 3
    if kind == "out2":
        return 1 - (1 - x) ** 2
    return x


def timeline_sources(segments, fps=24.0, shutter=0.5, subsamples=5):
    """segments: [{"frames": (a, b), "still": path}  |
                  {"frames": (a, b), "rec": rec_dir, "t": (t0, t1), "ease": "linear|inout|out|in"}]
    frames are scene frames, b exclusive except for the last segment (inclusive).
    Returns {frame: [(source_png, weight), ...]}: a 180-degree shutter (shutter=0.5 frame) integrates
    the recording over the exposure, so retimed UI motion carries the same blur as the 3D."""
    out = {}
    for k, sg in enumerate(segments):
        a, b = sg["frames"]
        last = (k == len(segments) - 1)
        rng_ = range(a, b + 1) if last else range(a, b)
        if "still" in sg:
            for f in rng_:
                out[f] = [(os.path.expanduser(sg["still"]), 1.0)]
            continue
        rec = os.path.expanduser(sg["rec"])
        times = load_times(rec)
        t0, t1 = sg["t"]
        ease = sg.get("ease", "linear")
        span = max(b - a, 1)

        def src_t(fr):
            return t0 + (t1 - t0) * _ease((fr - a) / span, ease)

        for f in rng_:
            picks = {}
            for j in range(subsamples):
                off = (j + 0.5) / subsamples - 0.5          # -0.5..0.5
                fr = f + off * shutter
                fr = min(max(fr, a), b)
                idx = frame_at(times, src_t(fr))
                pth = os.path.join(rec, f"{idx:04d}.png")
                picks[pth] = picks.get(pth, 0.0) + 1.0 / subsamples
            out[f] = sorted(picks.items())
    return out


def build_timeline(segments, out_dir, gain=DEFAULT_GAIN, fps=24.0, shutter=0.5, cache_dir=None,
                   subsamples=5):
    """Grade + retime a screen timeline into out_dir/####.exr (scene frame numbers). Unique source
    images are graded once (cache_dir); single-source frames are hard links. Returns (first, last)."""
    import numpy as np
    out_dir = os.path.abspath(os.path.expanduser(out_dir))
    cache_dir = os.path.abspath(os.path.expanduser(cache_dir or os.path.join(out_dir, "..", "_graded")))
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)
    tag = f"g{int(round(gain * 1000))}"
    src = timeline_sources(segments, fps, shutter, subsamples)

    def cached(path):
        base = os.path.splitext(os.path.basename(path))[0]
        parent = os.path.basename(os.path.dirname(path))
        c = os.path.join(cache_dir, f"{parent}_{base}_{tag}.exr")
        if not os.path.exists(c) or os.path.getmtime(c) < os.path.getmtime(path):
            grade_file(path, c, gain)
        return c

    def read_lin(path):
        oiio = _oiio()
        return oiio.ImageBuf(path).get_pixels(oiio.FLOAT)[:, :, :3]

    blend_cache = {}
    for f in sorted(src):
        picks = src[f]
        dst = os.path.join(out_dir, f"{f:04d}.exr")
        if os.path.lexists(dst):
            os.remove(dst)
        if len(picks) == 1:
            os.link(cached(picks[0][0]), dst)
            continue
        key = tuple((p, round(w, 4)) for p, w in picks)
        if key in blend_cache:
            os.link(blend_cache[key], dst)
            continue
        acc = None
        for p, w in picks:
            a = read_lin(cached(p)) * w
            acc = a if acc is None else acc + a
        write_exr(dst, acc.astype(np.float32))
        blend_cache[key] = dst
    fs = sorted(src)
    with open(os.path.join(out_dir, "timeline.txt"), "w") as fh:
        for f in fs:
            fh.write(f"{f:04d} " + " + ".join(f"{os.path.basename(os.path.dirname(p))}/"
                                             f"{os.path.basename(p)}*{w:.2f}" for p, w in src[f]) + "\n")
    return fs[0], fs[-1]


def build_sequence(n_frames, fn, resolve, out_dir, gain=DEFAULT_GAIN, shutter=0.5, subsamples=5,
                   start=1, cache_dir=None, scale=0.5, compression="dwaa:45", dedupe="copy"):
    """Generic screen sequence: for each local frame i (0..n_frames-1) fn(i, x) -> (key, fx), where x is
    the (fractional) time position inside the shutter (i + offset) for moving segments; resolve(key) ->
    display-space sRGB float image (H, W, 3). fx: {"flash": k} multiplies the whole screen, {"press":
    (("rect", x0, y0, x1, y1) | ("circle", cx, cy, r), k)} dims a button (plate px), both in display space
    like a pressed state / blink. Frames are graded (inverse AgX) and the shutter subsamples averaged in
    scene-linear (UI motion blur). Writes out_dir/####.exr numbered from `start` (= scene frames)."""
    import numpy as np
    out_dir = os.path.abspath(os.path.expanduser(out_dir))
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        if f.endswith(".exr"):
            os.remove(os.path.join(out_dir, f))
    graded = {}
    order = []

    def apply_fx(img, fx):
        if not fx:
            return img
        img = img.copy()
        if "press" in fx:
            shape, k = fx["press"]
            if shape[0] == "rect":
                _, x0, y0, x1, y1 = shape
                img[int(y0):int(y1) + 1, int(x0):int(x1) + 1] *= k
            else:
                _, cx, cy, r = shape
                yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
                m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
                img[m] *= k
        if "flash" in fx:
            img *= fx["flash"]
        return img

    def lin(key, fx):
        k = (key, tuple(sorted((a, repr(b)) for a, b in (fx or {}).items())))
        if k not in graded:
            if len(graded) > 24:
                graded.pop(order.pop(0))
            graded[k] = resize_linear(grade_array(apply_fx(resolve(key), fx), gain=gain), scale)
            order.append(k)
        return graded[k], k

    sigs, acc_cache, log = [], {}, []
    for i in range(n_frames):
        offs = [((j + 0.5) / subsamples - 0.5) * shutter for j in range(subsamples)]
        picks = {}
        for o in offs:
            key, fx = fn(i, i + o)
            kk = (key, tuple(sorted((a, repr(b)) for a, b in (fx or {}).items())))
            w0 = picks.get(kk, (key, fx, 0.0))[2]
            picks[kk] = (key, fx, w0 + 1.0 / subsamples)
        sig = tuple(sorted((k, round(w, 4)) for k, (_, _, w) in picks.items()))
        sigs.append(sig)
        acc_cache.setdefault(sig, picks)
        log.append(f"{start + i:04d} " + " + ".join(f"{k[0]}{dict(k[1]) if k[1] else ''}*{w:.2f}"
                                                   for k, (_, _, w) in picks.items()))

    def frame_lin(sig):
        acc = None
        for k, (key, fx, w) in acc_cache[sig].items():
            a = lin(key, fx)[0] * w
            acc = a if acc is None else acc + a
        return acc.astype(np.float32)

    # runs: a hold (>= 2 identical frames) -> one still; consecutive changing frames -> a short sequence
    runs, i = [], 0
    while i < n_frames:
        j = i
        while j + 1 < n_frames and sigs[j + 1] == sigs[i]:
            j += 1
        if j > i:
            runs.append(("hold", i, j))
            i = j + 1
            continue
        j = i
        while j + 1 < n_frames and sigs[j + 1] != sigs[j] and not (j + 2 < n_frames and sigs[j + 2] == sigs[j + 1]):
            j += 1
        runs.append(("seq", i, j))
        i = j + 1
    manifest = []
    for kind, a, b in runs:
        fa, fb = start + a, start + b
        if kind == "hold":
            name = f"hold_{fa:04d}.exr"
            write_exr(os.path.join(out_dir, name), frame_lin(sigs[a]), compression)
            manifest.append(dict(kind="still", start=fa, end=fb, file=name))
        else:
            pre = f"run{fa:04d}_"
            for k in range(a, b + 1):
                write_exr(os.path.join(out_dir, f"{pre}{k - a + 1:04d}.exr"), frame_lin(sigs[k]), compression)
            manifest.append(dict(kind="sequence", start=fa, end=fb, file=f"{pre}0001.exr", frames=b - a + 1))
    import json
    with open(os.path.join(out_dir, "manifest.json"), "w") as fh:
        json.dump(dict(frames=[start, start + n_frames - 1], gain=gain, scale=scale, slots=manifest), fh, indent=1)
    with open(os.path.join(out_dir, "timeline.txt"), "w") as fh:
        fh.write("\n".join(log) + "\n")
    return manifest


# ----------------------------------------------------------------------------------------------
# Blender side
# ----------------------------------------------------------------------------------------------
def _screen_nodes(mat_name="PhoneScreen"):
    import bpy
    m = bpy.data.materials.get(mat_name)
    if m is None:
        raise RuntimeError("material PhoneScreen not found: append collection 'Phone' from phone.blend first")
    nt = m.node_tree
    return m, nt.nodes["ScreenImage"], nt.nodes["ScreenBrightness"], nt.nodes.get("ScreenGain")


def set_source(path, sequence=False, frames=None, frame_start=1, offset=0, graded=None, cyclic=False,
               interpolation=None, mat_name="PhoneScreen"):
    """Point the display at an image (graded EXR or raw sRGB plate) or an image sequence.
    sequence=True: `path` is the first file of a numbered sequence (e.g. .../0001.exr); `frames` is its
    length; it starts playing at scene frame `frame_start`, `offset` skips source frames."""
    import bpy
    path = os.path.abspath(os.path.expanduser(path))
    m, node, bright, gainnode = _screen_nodes(mat_name)
    img = bpy.data.images.load(path, check_existing=True)
    if graded is None:
        graded = path.lower().endswith(".exr")
    img.colorspace_settings.name = "Linear Rec.709" if graded else "sRGB"
    node.image = img
    if sequence:
        img.source = 'SEQUENCE'
        iu = node.image_user
        iu.frame_duration = int(frames or 1)
        iu.frame_start = int(frame_start)
        iu.frame_offset = int(offset)
        iu.use_cyclic = cyclic
        iu.use_auto_refresh = True
    else:
        img.source = 'FILE'
    # Raw sRGB plates: approximate the graded white level (AgX shoulder) with a flat gain.
    if gainnode is not None:
        gainnode.outputs[0].default_value = 1.0 if graded else 16.0
    if interpolation:
        node.interpolation = interpolation
    return img


def set_manifest(manifest_path, mat_name="PhoneScreen", pack_stills=True):
    """Drive the display from a screen manifest (phone_screen.build_sequence): hold stills (packable)
    and short image sequences, switched per frame by a keyframed slot value (constant interpolation).
    Image paths are absolute here; save the .blend next to the seq folder and make paths relative."""
    import bpy, json
    man = json.load(open(manifest_path))
    seq_dir = os.path.dirname(os.path.abspath(manifest_path))
    m, node, bright, gainnode = _screen_nodes(mat_name)
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.name.startswith("ScreenSlot")]:
        nt.nodes.remove(n)
    mix_out = node.outputs["Color"].links[0].to_socket if node.outputs["Color"].links else None
    sel = nt.nodes.new("ShaderNodeValue")
    sel.name = sel.label = "ScreenSlotSelect"
    sel.location = (node.location.x - 600, node.location.y + 400)
    total = None
    uv = node.inputs["Vector"].links[0].from_socket if node.inputs["Vector"].links else None
    for k, sl in enumerate(man["slots"]):
        im = nt.nodes.new("ShaderNodeTexImage")
        im.name = im.label = f"ScreenSlot{k:02d}"
        im.location = (node.location.x - 300, node.location.y - 300 * (k + 1))
        im.interpolation = node.interpolation
        im.extension = 'EXTEND'
        img = bpy.data.images.load(os.path.join(seq_dir, sl["file"]), check_existing=False)
        img.name = f"screen_{sl['file']}"
        img.colorspace_settings.name = "Linear Rec.709"
        im.image = img
        if sl["kind"] == "sequence":
            img.source = 'SEQUENCE'
            im.image_user.frame_duration = sl["frames"]
            im.image_user.frame_start = sl["start"]
            im.image_user.frame_offset = 0
            im.image_user.use_auto_refresh = True
            im.image_user.use_cyclic = False
        elif pack_stills:
            img.pack()
        if uv:
            nt.links.new(uv, im.inputs["Vector"])
        cmp = nt.nodes.new("ShaderNodeMath")
        cmp.name = f"ScreenSlotCmp{k:02d}"
        cmp.operation = 'COMPARE'
        cmp.inputs[1].default_value = float(k)
        cmp.inputs[2].default_value = 0.25
        cmp.location = (im.location.x + 250, im.location.y + 120)
        nt.links.new(sel.outputs[0], cmp.inputs[0])
        mul = nt.nodes.new("ShaderNodeMix")
        mul.name = f"ScreenSlotMul{k:02d}"
        mul.data_type = 'RGBA'
        mul.blend_type = 'MULTIPLY'
        mul.inputs["Factor"].default_value = 1.0
        mul.location = (im.location.x + 450, im.location.y)
        nt.links.new(im.outputs["Color"], mul.inputs["A"])
        cc = nt.nodes.new("ShaderNodeCombineColor")
        cc.name = f"ScreenSlotW{k:02d}"
        cc.location = (im.location.x + 300, im.location.y - 120)
        for ch in ("Red", "Green", "Blue"):
            nt.links.new(cmp.outputs[0], cc.inputs[ch])
        nt.links.new(cc.outputs["Color"], mul.inputs["B"])
        if total is None:
            total = mul.outputs["Result"]
        else:
            add = nt.nodes.new("ShaderNodeMix")
            add.name = f"ScreenSlotAdd{k:02d}"
            add.data_type = 'RGBA'
            add.blend_type = 'ADD'
            add.inputs["Factor"].default_value = 1.0
            add.location = (im.location.x + 650, im.location.y)
            nt.links.new(total, add.inputs["A"])
            nt.links.new(mul.outputs["Result"], add.inputs["B"])
            total = add.outputs["Result"]
        # slot value keyframes (constant)
        sel.outputs[0].default_value = float(k)
        sel.outputs[0].keyframe_insert("default_value", frame=sl["start"])
    if mix_out is not None and total is not None:
        nt.links.new(total, mix_out)
    ad = nt.animation_data
    for fc in _fcurves(ad.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
    if gainnode is not None:
        gainnode.outputs[0].default_value = 1.0
    node.image = None
    return man


def set_brightness(value, mat_name="PhoneScreen"):
    _, _, bright, _ = _screen_nodes(mat_name)
    bright.outputs[0].default_value = value


def key_brightness(keys, mat_name="PhoneScreen", interpolation='LINEAR'):
    """keys: [(frame, value), ...]; 1.0 = graded level, 0 = screen off."""
    import bpy
    m, _, bright, _ = _screen_nodes(mat_name)
    sock = bright.outputs[0]
    for f, v in keys:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    ad = m.node_tree.animation_data
    if ad and ad.action:
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = interpolation


def _fcurves(action):
    try:
        return list(action.fcurves)
    except AttributeError:  # layered actions (Blender 4.4+)
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    out.extend(cb.fcurves)
        return out


def set_exposure_comp(scene_exposure, mat_name="PhoneScreen"):
    """Graded EXRs assume exposure -3. Keep the screen's look if a shot uses another exposure."""
    set_brightness(2.0 ** (FILM_EXPOSURE - scene_exposure), mat_name)


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------
def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="phone_screen.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grade")
    g.add_argument("src", nargs="+")
    g.add_argument("--out", required=True)
    g.add_argument("--gain", type=float, default=DEFAULT_GAIN)
    s = sub.add_parser("sequence")
    s.add_argument("map")
    s.add_argument("--out", required=True)
    s.add_argument("--gain", type=float, default=DEFAULT_GAIN)
    s.add_argument("--start", type=int, default=1)
    a = ap.parse_args(argv)
    if a.cmd == "grade":
        for p in a.src:
            dst = os.path.join(a.out, os.path.splitext(os.path.basename(p))[0] + ".exr")
            grade_file(p, dst, a.gain)
            print("graded", dst)
    else:
        srcs = [l.strip() for l in open(a.map) if l.strip() and not l.startswith("#")]
        grade_sequence(srcs, a.out, a.gain, a.start)
        print(f"sequence: {len(srcs)} frames -> {a.out}")


if __name__ == "__main__" and "bpy" not in sys.modules:
    _main(sys.argv[1:])

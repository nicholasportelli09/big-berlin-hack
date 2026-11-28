"""Phone-screen timelines for the inserts (shots 07, 08), the team's Liquid Glass app.

No bpy: runs in Blender or in Blender's bundled Python. Preview a timeline without Blender:
    PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
    $PY -I film/scripts/shots/screen_tl.py 08 OUT_DIR      # graded EXR sequence + timeline.txt
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import phone_screen as PS  # noqa: E402

A = os.path.expanduser("~/summit-assets/film")
UI_CACHE = os.path.join(A, "cache", "ui")

# ------------------------------------------------------------------------------------------------
# UI source: the team's Liquid Glass app (final plates + one-take recording). The per-frame timelines
# below mirror the lead's animatic composite (film/scripts/comp/ui_comp.py tl_07 / tl_08) frame for frame,
# so a rendered shot drops into the cut without changing its screen timing. To retime, edit tl_07/tl_08.
# ------------------------------------------------------------------------------------------------
UI_DIR = os.path.join(A, "ui-plates-glass")
UI_MP4 = os.path.join(UI_DIR, "hero.mp4")
UI_REC = os.path.join(UI_CACHE, "hero-glass")          # full-res frames + times.txt (extracted on demand)
UI_GAIN = 0.86          # white glass cards display at ~0.86: readable, below the sunlit snow, not glowing
UI_SET = "glass"
# Plate px (1206 x 2622), same constants as ui_comp.py
CAMERA_BTN = ("circle", 949, 2376, 82)
SHOW_ON_MAP = ("rect", 626, 2262, 1112, 2430)
CARD_TOP = 1650


class Screens:
    def __init__(self):
        PS.extract_recording(UI_MP4, UI_REC)
        self.times = PS.load_times(UI_REC)
        self.cache = {}

    def _img(self, path):
        if path not in self.cache:
            if len(self.cache) > 12:
                self.cache.pop(next(iter(self.cache)))
            self.cache[path] = PS.read_srgb(path)
        return self.cache[path]

    def plate(self, name):
        return self._img(os.path.join(UI_DIR, name))

    def rec(self, t):
        return self._img(os.path.join(UI_REC, f"{PS.frame_at(self.times, t):04d}.png"))

    def slide(self, t):
        """The result card rising over the checking screen (t 0..1, ease-out), as ui_comp.card_slide."""
        base, card = self.plate("03-checking.png"), self.plate("04-result.png")
        e = 1 - (1 - min(max(t, 0.0), 1.0)) ** 3
        H = base.shape[0]
        d = int(round((H - CARD_TOP) * (1 - e)))
        out = base.copy()
        if d < H - CARD_TOP:
            out[CARD_TOP + d:] = card[CARD_TOP:H - d]
        return out

    def resolve(self, key):
        kind, arg = key
        if kind == "plate":
            return self.plate(arg)
        if kind == "rec":
            return self.rec(arg)
        if kind == "slide":
            return self.slide(arg)
        raise KeyError(key)


CLOUD_DIR = os.path.join(A, "ui-cloud")      # lead's per-frame screens (1206x2622 sRGB PNG, 1-based)


class FileSeq:
    """One PNG per film frame (the lead's ui-cloud/<shot>/0001.png ...). Identical frames (same bytes) share
    a key, so holds become single stills in the package."""

    def __init__(self, d, n):
        import hashlib
        self.paths = [os.path.join(d, f"{i + 1:04d}.png") for i in range(n)]
        self.md5 = [hashlib.md5(open(p, "rb").read()).hexdigest() for p in self.paths]
        self.by = {h: p for h, p in zip(self.md5, self.paths)}

    def tl(self, i, x):
        return ("file", self.md5[i]), {}

    def resolve(self, key):
        return PS.read_srgb(self.by[key[1]])


# Right-pad taps per close-up: scene frames of contact and the target on the glass (plate px)
TAPS = {
    "03": dict(frames=(15, 16), px=(1081, 2447)),     # send (purple arrow, message field)
    "04": dict(frames=(18, 19), px=(602, 1004)),      # "Try again"
    "06": dict(frames=(27, 28), px=(949, 2376)),      # round camera button (bottom right)
    "07": dict(frames=(13, 14), px=(603, 2362)),      # shutter
}


def tl_06(i, x):
    """Shot 06 (36 f): SUMMIT home (glass); the right pad presses the round camera button (26-29, x0.8), then
    the camera sheet starts to rise as we cut (recording 14.94 s on), as ui_comp.tl_06."""
    if i < 26:
        return ("plate", "01-home.png"), {}
    if i < 30:
        return ("plate", "01-home.png"), {"press": (CAMERA_BTN, 0.8)}
    return ("rec", round(14.94 + max(x - 30, 0.0) / 24.0, 4)), {}


def tl_07(i, x):
    """Shot 07 (36 f, i = 0-based local frame, x = time inside the shutter): live viewfinder; shutter
    pressed at 12 with a 2-frame blink; the captured frame holds with the pressed shutter; checking."""
    if i < 12:
        return ("plate", "02-viewfinder.png"), {}
    if i < 28:
        return ("rec", 34.57), {"flash": {12: 0.62, 13: 0.86}.get(i, 1.0)}
    return ("plate", "03-checking.png"), {}


def tl_08(i, x):
    """Shot 08 (96 f): checking (readable), the AVOID card rises (10-15), result (16-33), Show on map
    pressed (34-37), the camera sheet drops onto the map (38-52, recording 58.53-59.16 s), detour hold."""
    if i < 10:
        return ("plate", "03-checking.png"), {}
    if i < 16:
        return ("slide", round(min(max((x - 9) / 6.0, 0.0), 1.0), 4)), {}
    if i < 34:
        return ("plate", "04-result.png"), {}
    if i < 38:
        return ("plate", "04-result.png"), {"press": (SHOW_ON_MAP, 0.86)}
    if i < 53:
        t = 58.53 + (x - 38) * (0.63 / 15.0)
        return ("rec", round(min(max(t, 58.53), 59.16), 4)), {}
    return ("plate", "05-detour.png"), {}


def build_screen(shot, n_frames, tl, pkg_dir):
    """Grade + time the screen into pkg_dir/seq/ (holds as stills, moves as short sequences, half res,
    DWAA) + manifest.json. Returns the manifest path."""
    scr = Screens()
    seq = os.path.join(pkg_dir, "seq")
    PS.build_sequence(n_frames, tl, scr.resolve, seq, gain=UI_GAIN, shutter=0.5, subsamples=5, start=1)
    return os.path.join(seq, "manifest.json")


def build_screen_files(shot, n_frames, pkg_dir):
    """Lead's per-frame PNGs (ui-cloud/<shot>) -> graded package screen (holds as stills) + manifest."""
    fs = FileSeq(os.path.join(CLOUD_DIR, shot), n_frames)
    seq = os.path.join(pkg_dir, "seq")
    PS.build_sequence(n_frames, fs.tl, fs.resolve, seq, gain=UI_GAIN, shutter=0.5, subsamples=1, start=1)
    return os.path.join(seq, "manifest.json")


if __name__ == "__main__":
    shot, out = sys.argv[1], sys.argv[2]
    if shot in ("03", "04", "06c"):
        sid = shot[:2]
        n = {"03": 36, "04": 48, "06": 36}[sid]
        man = build_screen_files(sid, n, os.path.dirname(out.rstrip("/")))
        print("built", shot, "->", man)
    else:
        n, tl = {"06": (36, tl_06), "07": (36, tl_07), "08": (96, tl_08)}[shot]
        scr = Screens()
        PS.build_sequence(n, tl, scr.resolve, out, gain=UI_GAIN, shutter=0.5, subsamples=5, start=1)
        print("built", shot, "->", out)

#!/usr/bin/env python3
"""Build dist/summit-preview.html (desktop) and dist/summit-mobile.html (phone): each ONE self-contained file.

Inputs are the repo's real data: terrain/public/data (swisstopo grid + imagery, SLF bulletin) and
model/results.jsonl (measured scores; any `tuned-*` rows appear on the results slide automatically).
Run: python3 pitch/preview/build.py [preview|mobile]   (needs `npm install` in pitch/preview once)
"""
import array
import base64
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "terrain/public/data"
OUTS = {  # entry point -> (template dir, output file)
    "src/main.js": (HERE / "src", HERE / "dist/summit-preview.html"),
    "src/mobile/main.js": (HERE / "src/mobile", HERE / "dist/summit-mobile.html"),
}
TEXTURE_WIDTH = 4000  # px: the full SWISSIMAGE mosaic (about 4.5 m per pixel)
TEXTURE_QUALITY = "86"


def heights():
    """The full 10 m grid, delta-coded along each row (wrapping uint16), gzip, base64.

    Neighbouring heights differ by little, so the deltas compress about twice as well as the raw grid.
    The page undoes it with a running sum per row.
    """
    t = json.loads((DATA / "terrain.json").read_text())
    w, h = t["width"], t["height"]
    a = array.array("H")
    a.frombytes((DATA / "heightmap_u16.bin").read_bytes())
    if sys.byteorder != "little":
        a.byteswap()
    d = array.array("H", a)
    for i in range(h):
        r = i * w
        for j in range(w - 1, 0, -1):
            d[r + j] = (a[r + j] - a[r + j - 1]) & 0xFFFF
    if sys.byteorder != "little":
        d.byteswap()
    meta = {
        "bbox_lv95": t["bbox_lv95"], "width": w, "height": h,
        "min_m": t["min_m"], "max_m": t["max_m"], "cell_m": t["cell_m"],
    }
    return meta, base64.b64encode(gzip.compress(d.tobytes(), 9)).decode()


def texture(tmp: Path):
    src = DATA / "texture.jpg"
    dst = tmp / "texture.jpg"
    if shutil.which("sips"):
        subprocess.run(["sips", "--resampleWidth", str(TEXTURE_WIDTH), "-s", "format", "jpeg",
                        "-s", "formatOptions", TEXTURE_QUALITY, str(src), "--out", str(dst)],
                       check=True, capture_output=True)
    else:
        dst = src
    return "data:image/jpeg;base64," + base64.b64encode(dst.read_bytes()).decode()


def slf():
    raw = json.loads((DATA / "slf_zermatt.json").read_text())
    b = raw["bulletin"]
    rating = b["dangerRatings"][0]
    probs = b["avalancheProblems"]
    lows = [int(p["elevation"]["lowerBound"]) for p in probs if p.get("elevation", {}).get("lowerBound")]
    return {
        "sector": raw["sector"]["sector_name"],
        "level": rating["mainValue"],
        "subdivision": rating.get("customData", {}).get("CH", {}).get("subdivision"),
        "problems": [p["problemType"] for p in probs],
        "aspects": sorted({a for p in probs for a in p.get("aspects", [])}),
        "lower_m": min(lows) if lows else None,
        "core": probs[0].get("customData", {}).get("CH", {}).get("coreZoneText") if probs else None,
        "valid_from": b["validTime"]["startTime"],
        "valid_to": b["validTime"]["endTime"],
        "fetched_at": raw.get("fetched_at"),
    }


def results():
    rows = []
    for line in (ROOT / "model/results.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["label"].startswith(("base-", "tuned-")):
            rows.append({k: r[k] for k in ("label", "n", "exact_match", "tool_name_match", "per_tool")})
    return rows


def bundle(entry: str):
    esbuild = HERE / "node_modules/.bin/esbuild"
    if not esbuild.exists():
        sys.exit("run `npm install` in pitch/preview first")
    res = subprocess.run([str(esbuild), str(HERE / entry), "--bundle", "--minify",
                          "--format=iife", "--target=es2022", "--legal-comments=none"],
                         check=True, capture_output=True, text=True)
    return res.stdout


def main():
    only = sys.argv[1:]  # optional: "preview" or "mobile"
    with tempfile.TemporaryDirectory() as tmp:
        meta, h64 = heights()
        payload = {
            "terrain": meta, "heights": h64, "texture": texture(Path(tmp)),
            "places": json.loads((DATA / "places.json").read_text()),
            "slf": slf(), "results": results(),
        }
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    for entry, (src, out) in OUTS.items():
        if only and not any(k in out.name for k in only):
            continue
        if not (HERE / entry).exists():
            print(f"skipped {out.name}: {entry} not written yet")
            continue
        html = (src / "template.html").read_text()
        html = html.replace("/*__CSS__*/", (src / "style.css").read_text())
        html = html.replace("__DATA__", data)
        html = html.replace("/*__JS__*/", bundle(entry).replace("</script", "<\\/script"))
        out.parent.mkdir(exist_ok=True)
        out.write_text(html)
        print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()

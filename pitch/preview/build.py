#!/usr/bin/env python3
"""Build pitch/preview/dist/summit-preview.html: ONE self-contained file (works with no network).

Inputs are the repo's real data: terrain/public/data (swisstopo grid + imagery, SLF bulletin) and
model/results.jsonl (measured scores; any `tuned-*` rows appear on the results slide automatically).
Run: python3 pitch/preview/build.py   (needs `npm install` in pitch/preview once, for three + esbuild)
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
OUT = HERE / "dist/summit-preview.html"
TEXTURE_WIDTH = 3200  # px; the source is 4000 px, this keeps the file near 6 MB


def heights():
    """Downsample the 10 m grid to 20 m (2x2 mean), gzip, base64."""
    t = json.loads((DATA / "terrain.json").read_text())
    w0, h0 = t["width"], t["height"]
    a = array.array("H")
    a.frombytes((DATA / "heightmap_u16.bin").read_bytes())
    if sys.byteorder != "little":
        a.byteswap()
    w, h = w0 // 2, h0 // 2
    out = array.array("H", bytes(2 * w * h))
    for i in range(h):
        r0 = 2 * i * w0
        r1 = r0 + w0
        for j in range(w):
            c = 2 * j
            out[i * w + j] = (a[r0 + c] + a[r0 + c + 1] + a[r1 + c] + a[r1 + c + 1] + 2) // 4
    meta = {
        "bbox_lv95": t["bbox_lv95"], "width": w, "height": h,
        "min_m": t["min_m"], "max_m": t["max_m"], "cell_m": t["cell_m"] * 2,
    }
    return meta, base64.b64encode(gzip.compress(out.tobytes(), 9)).decode()


def texture(tmp: Path):
    src = DATA / "texture.jpg"
    dst = tmp / "texture.jpg"
    if shutil.which("sips"):
        subprocess.run(["sips", "--resampleWidth", str(TEXTURE_WIDTH), "-s", "format", "jpeg",
                        "-s", "formatOptions", "84", str(src), "--out", str(dst)],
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


def bundle():
    esbuild = HERE / "node_modules/.bin/esbuild"
    if not esbuild.exists():
        sys.exit("run `npm install` in pitch/preview first")
    res = subprocess.run([str(esbuild), str(HERE / "src/main.js"), "--bundle", "--minify",
                          "--format=iife", "--target=es2022", "--legal-comments=none"],
                         check=True, capture_output=True, text=True)
    return res.stdout


def main():
    with tempfile.TemporaryDirectory() as tmp:
        meta, h64 = heights()
        payload = {
            "terrain": meta, "heights": h64, "texture": texture(Path(tmp)),
            "places": json.loads((DATA / "places.json").read_text()),
            "slf": slf(), "results": results(),
        }
    html = (HERE / "src/template.html").read_text()
    html = html.replace("/*__CSS__*/", (HERE / "src/style.css").read_text())
    html = html.replace("__DATA__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))
    html = html.replace("/*__JS__*/", bundle().replace("</script", "<\\/script"))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()

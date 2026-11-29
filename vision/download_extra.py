"""Download the rows in extra.jsonl into raw/<class>/<id>.jpg (1024 px), then make sheets for them."""
import json, sys, time, urllib.error
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from safe_fetch import open_url  # noqa: E402
UA = "SummitHazardDataset/0.3 (https://github.com/nicholasportelli09/big-berlin-hack)"
here = Path(__file__).resolve().parent
rows = [json.loads(l) for l in open(here / "extra.jsonl")]
done = []
for i, r in enumerate(rows):
    out = here / "raw" / r["class"] / f"{r['id']}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        for t in range(4):
            try:
                im = Image.open(BytesIO(open_url(r["thumb_url"], 60, {"User-Agent": UA}).read())).convert("RGB")
                if im.width > 1024:
                    im = im.resize((1024, round(im.height * 1024 / im.width)), Image.LANCZOS)
                im.save(out, "JPEG", quality=85)
                break
            except urllib.error.HTTPError as e:
                time.sleep(int(e.headers.get("Retry-After") or 15 * (t + 1)))
            except Exception as e:
                print("skip", r["id"], e, file=sys.stderr); break
        time.sleep(1.0)
    if out.exists():
        done.append(out)
    if i % 20 == 0:
        print(i, len(rows), flush=True)
sheets = here / "sheets_extra"; sheets.mkdir(exist_ok=True)
for cls in sorted({p.parent.name for p in done}):
    files = sorted(p for p in done if p.parent.name == cls)
    for s in range(0, len(files), 16):
        sh = Image.new("RGB", (1200, 1280), "white"); d = ImageDraw.Draw(sh)
        for j, f in enumerate(files[s:s + 16]):
            im = Image.open(f); im.thumbnail((300, 300))
            x, y = (j % 4) * 300, (j // 4) * 320
            sh.paste(im, (x + (300 - im.width) // 2, y + 20 + (300 - im.height) // 2)); d.text((x + 4, y + 4), f.stem, fill="black")
        sh.save(sheets / f"{cls}_{s // 16 + 1:02d}.jpg", quality=80)
print("done", len(done))

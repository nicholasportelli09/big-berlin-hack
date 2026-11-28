"""Make numbered contact sheets so every downloaded photo can be checked by eye.

python3 data/vision/contact_sheet.py RAW_DIR OUT_DIR  -> OUT_DIR/<class>_<n>.jpg, 4x4 tiles, each labelled with its id
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

TILE, COLS, ROWS = 300, 4, 4


def main(raw, out):
    out.mkdir(parents=True, exist_ok=True)
    for cls_dir in sorted(p for p in raw.iterdir() if p.is_dir()):
        files = sorted(cls_dir.glob("*.jpg"))
        per = COLS * ROWS
        for s in range(0, len(files), per):
            sheet = Image.new("RGB", (COLS * TILE, ROWS * (TILE + 20)), "white")
            draw = ImageDraw.Draw(sheet)
            for i, f in enumerate(files[s:s + per]):
                im = Image.open(f).convert("RGB")
                im.thumbnail((TILE, TILE))
                x, y = (i % COLS) * TILE, (i // COLS) * (TILE + 20)
                sheet.paste(im, (x + (TILE - im.width) // 2, y + 20 + (TILE - im.height) // 2))
                draw.text((x + 4, y + 4), f.stem, fill="black")
            sheet.save(out / f"{cls_dir.name}_{s // per + 1}.jpg", quality=80)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

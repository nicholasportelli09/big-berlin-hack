"""The vision describer on MLX (mlx-vlm, mlx-community/Qwen3.5-0.8B-4bit, used as is) on the 25 hazard photos.

Same prompt as the app (shared/prompts/vision_describer.txt) and the same score as the llama.cpp test (LOG.md,
14:20: 9/25): does the first shape it names match the photo's hazard class? Writes descriptions_mlx.jsonl (or --out).
Run: ~/summit-assets/tools/venv/bin/python model/specialists/vision/describe_mlx.py ~/summit-assets/hazard-photos
Another describer: DESCRIBER=~/summit-assets/models/mlx/Qwen3.5-2B-4bit ... --out vision/descriptions_mlx_2B-4bit.jsonl
"""
import csv
import json
import os
import re
import sys
import time
from pathlib import Path

import mlx.core as mx
from mlx_vlm import generate, load
from mlx_vlm.prompt_utils import apply_chat_template

from describe import first_shape_class  # same score as the llama.cpp describer

HERE = Path(__file__).resolve().parent
MODEL = Path(os.environ.get("DESCRIBER", str(Path.home() / "summit-assets/models/mlx/Qwen3.5-0.8B-4bit"))).expanduser()
PROMPT = (HERE.parents[2] / "shared/prompts/vision_describer.txt")


def main() -> int:
    photos = Path(sys.argv[1]).expanduser()
    prompt_text = PROMPT.read_text().strip() if PROMPT.exists() else (
        Path.home() / "orca/big-berlin-hack/shared/prompts/vision_describer.txt").read_text().strip()
    model, processor = load(str(MODEL))
    try:
        prompt = apply_chat_template(processor, model.config, prompt_text, num_images=1, enable_thinking=False)
    except TypeError:
        prompt = apply_chat_template(processor, model.config, prompt_text, num_images=1)
    rows = list(csv.DictReader((photos / "manifest.csv").open()))
    hits, out = 0, []
    for r in rows:
        t = time.time()
        res = generate(model, processor, prompt, [str(photos / r["file"])], max_tokens=200, temperature=0.0, verbose=False)
        text = re.sub(r"<think>.*?</think>", "", getattr(res, "text", res), flags=re.S).strip()
        first = first_shape_class(text)
        hits += first == r["class"]
        out.append({"file": r["file"], "class": r["class"], "description": text, "first_shape_class": first,
                    "seconds": round(time.time() - t, 2)})
        print(f"{out[-1]['seconds']:5.2f}s {r['class']:16} -> {first:16} {text[:90]!r}")
    dest = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "descriptions_mlx.jsonl"
    dest.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
    secs = sorted(o["seconds"] for o in out)
    print(f"MLX describer {MODEL.name}: first named shape matches the class in {hits}/{len(rows)}; median "
          f"{secs[len(secs) // 2]} s per photo; peak memory {mx.get_peak_memory() / 1e9:.2f} GB; wrote {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

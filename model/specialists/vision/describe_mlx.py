"""The vision describer on MLX (mlx-vlm, mlx-community/Qwen3.5-0.8B-4bit, used as is) on the 25 hazard photos.

Same prompt as the app (shared/prompts/vision_describer.txt) and the same score as the llama.cpp test (LOG.md,
14:20: 9/25): does the first shape it names match the photo's hazard class? Writes descriptions_mlx.jsonl.
Run: ~/summit-assets/tools/venv/bin/python model/specialists/vision/describe_mlx.py ~/summit-assets/hazard-photos
"""
import csv
import json
import re
import sys
import time
from pathlib import Path

from mlx_vlm import generate, load
from mlx_vlm.prompt_utils import apply_chat_template

HERE = Path(__file__).resolve().parent
MODEL = Path.home() / "summit-assets/models/mlx/Qwen3.5-0.8B-4bit"
PROMPT = (HERE.parents[2] / "shared/prompts/vision_describer.txt")
MAP = {"crevasse": r"crack|slot|crevass|fissure", "serac_icefall": r"wall|tower|serac|ice cliff|ice block",
       "cornice": r"overhang|lip|cornice", "avalanche_debris": r"pile|broken snow|debris|avalanche"}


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
        shapes = (re.search(r"shapes?:(.*)", text, re.I) or [None, text])[1]
        found = [c for c, w in MAP.items() if re.search(w, shapes, re.I)]
        first = min(found, key=lambda c: re.search(MAP[c], shapes, re.I).start()) if found else "none"
        hits += first == r["class"]
        out.append({"file": r["file"], "class": r["class"], "description": text, "first_shape_class": first,
                    "seconds": round(time.time() - t, 2)})
        print(f"{out[-1]['seconds']:5.2f}s {r['class']:16} -> {first:16} {text[:90]!r}")
    (HERE / "descriptions_mlx.jsonl").write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
    print(f"MLX describer: first named shape matches the class in {hits}/{len(rows)} (llama.cpp Q8 describer: 9/25)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Build the distil vision Dataset that teaches the 0.8B photo describer to name the right hazard shape.

Input: the data worker's export (~/summit-assets/vision-data/distil/{train,test}.jsonl: one photo per row, the image
as a data URI, the true class as the answer; split by creator, the 25 Wikimedia test photos deduped out) and the
shipped describer's own descriptions of the same photos (describe_export.py), which give the ground and people lines.
Row: user = the app's describer prompt (shared/prompts/vision_describer.txt, exactly what the app sends, no photo id)
+ the image; answer = "ground: <the describer's>\nshapes: <the true class's sign phrase>\npeople: <the describer's>".
The sign phrases are the interpreter's own (build_vision.TASK rule 1), so vision-it1 maps them to the right hazard.
Train: every train photo plus 2 augmented copies (mirrored; cropped to 85-95 % with a light brightness / contrast
change), JPEG at most 1024 px. Test (distil's own evaluation only): the test photos whose answer is not also a train
answer (distil rejects identical prompt + answer pairs across splits); the real scores come from camera_path.py.
Run: ~/summit-assets/tools/venv/bin/python model/specialists/vision/describer_train_rows.py <out-dir> [--train <export>]
  --train: the train export to use (default distil/train.jsonl). Use distil/train_no_test25.jsonl: the team set's
  train split holds 18 of the 25 Wikimedia test photos (found 29 Nov 09:58), and that file has them removed.
"""
from __future__ import annotations

import base64
import io
import json
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

HERE = Path(__file__).resolve().parent
PROMPT = (HERE.parents[2] / "shared/prompts/vision_describer.txt").read_text().strip()
EXPORT = Path.home() / "summit-assets/vision-data/distil"
BASE = HERE / "describer-ft"
SHAPES = {
    "crevasse": "a crack or slot in the snow or ice",
    "serac_icefall": "a wall or tower of ice blocks",
    "cornice": "an overhanging lip of snow on a ridge",
    "avalanche_debris": "a pile of broken snow below a slope",
    "rockfall": "fallen rocks on the snow or path",
    "glacier_stream": "water running on the ice",
    "whiteout_fog": "fog, no horizon",
    "loose_moraine": "a slope of loose rubble",
    "wet_snow_glide": "cracks opening in a snow slab on grass",
    "slip_hard_snow_ice": "a steep, shiny ice slope",
    "none": "none",
}


def field(desc: str, name: str, default: str) -> str:
    """The describer's own value for one line ("ground" / "people"), short and on one line."""
    m = re.search(rf"^\s*{name}\s*:\s*(.+)$", desc or "", re.I | re.M)
    if not m:
        return default
    value = re.split(r"(?<=[a-z])\.\s", m.group(1).strip())[0].strip().rstrip(".")
    return value[:60].rsplit(" ", 1)[0] if len(value) > 60 else (value or default)


def target(cls: str, desc: str | None) -> str:
    return f"ground: {field(desc, 'ground', 'snow and ice')}\nshapes: {SHAPES[cls]}\npeople: {field(desc, 'people', 'none')}"


def to_image(uri: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB")


def to_uri(img: Image.Image) -> str:
    img = img.copy()
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def augment(img: Image.Image, k: int, rng: random.Random) -> Image.Image:
    if k == 1:
        return ImageOps.mirror(img)
    w, h = img.size
    s = rng.uniform(0.85, 0.95) ** 0.5            # side scale for 85-95 % of the area
    cw, ch = int(w * s), int(h * s)
    x, y = rng.randint(0, w - cw), rng.randint(0, h - ch)
    out = img.crop((x, y, x + cw, y + ch))
    out = ImageEnhance.Brightness(out).enhance(rng.uniform(0.85, 1.15))
    return ImageEnhance.Contrast(out).enhance(rng.uniform(0.85, 1.15))


def photo_id(row: dict) -> str:
    return row["messages"][0]["content"].split(".")[0].replace("Photo ", "").strip()


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    desc = {}
    for split in ("train", "test"):
        for l in (BASE / f"base_descriptions_{split}.jsonl").open():
            d = json.loads(l)
            desc[d["id"]] = d["description"]
    train_rows, train_answers, counts = [], set(), {}
    train_export = Path(sys.argv[sys.argv.index("--train") + 1]) if "--train" in sys.argv else EXPORT / "train.jsonl"
    for l in train_export.open():
        r = json.loads(l)
        pid, cls = photo_id(r), r["messages"][-1]["content"].strip()
        answer = target(cls, desc.get(pid))
        img = to_image(r["messages"][0]["images"][0])
        rng = random.Random(pid)
        for k in range(3):
            pic = img if k == 0 else augment(img, k, rng)
            train_rows.append({"messages": [{"role": "user", "content": PROMPT, "images": [to_uri(pic)]},
                                            {"role": "assistant", "content": answer}]})
        train_answers.add(answer)
        counts[cls] = counts.get(cls, 0) + 1
    test_rows, dropped = [], 0
    for l in (EXPORT / "test.jsonl").open():
        r = json.loads(l)
        answer = target(r["messages"][-1]["content"].strip(), desc.get(photo_id(r)))
        if answer in train_answers:
            dropped += 1
            continue
        test_rows.append({"messages": [{"role": "user", "content": PROMPT, "images": r["messages"][0]["images"]},
                                       {"role": "assistant", "content": answer}]})
    (out / "train.jsonl").write_text("".join(json.dumps(x) + "\n" for x in train_rows))
    (out / "test.jsonl").write_text("".join(json.dumps(x) + "\n" for x in test_rows))
    (out / "job_description.json").write_text(json.dumps({
        "task_description": PROMPT,
        "llm_as_a_judge_instructions": (
            "Pass when the answer has the three lines ground, shapes and people, and its shapes line names the same "
            "kind of hazard shape as the reference answer (or none when the reference says none). Small wording "
            "differences in the ground and people lines do not matter."),
    }, indent=1, ensure_ascii=False) + "\n")
    (out / "config.yaml").write_text(
        "# distil labs config for SUMMIT's photo describer (vision student); built by describer_train_rows.py.\n"
        "base:\n  task: question-answering\n  visual_task: true\n  student_model_name: Qwen3.5-0.8B\n"
        "  teacher_model_name: moonshotai.kimi-k3-low-thinking\n"
        "trace_processing:\n  observation_format: openai_messages_with_images\n"
        "  teacher_model_name: moonshotai.kimi-k3-low-thinking\n"
        "evaluation:\n  llm_as_a_judge_model_name: moonshotai.kimi-k3-low-thinking\n"
        "tuning:\n  num_train_epochs: 3\n  learning_rate: 0.0002\n  max_completion_length: 128\n")
    print(f"train {len(train_rows)} rows ({sum(counts.values())} photos x3) {counts}; distil test {len(test_rows)} "
          f"rows ({dropped} test photos left out: same answer as a train row); -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

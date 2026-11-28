"""Write the checked hazard photos in distil labs' vision format (visual_task: true, task question-answering).

python3 data/vision/export_distil.py  -> data/vision/distil/{train.jsonl,test.jsonl,train-traces.jsonl,test-traces.jsonl}

Format (https://www.distillabs.ai/docs/reference/vision-models/, .../build/dataset/traces/):
- every photo is embedded as a data:image/jpeg;base64 string (URLs and file paths are refused); max 1024 px long side
- train/test rows: {"messages":[{"role":"user","content":TEXT,"images":[DATA_URI]},{"role":"assistant","content":ANSWER}]}
- traces (unlabelled, for the teacher):
  {"messages":[{"role":"user","content":[{"type":"text","text":TEXT},{"type":"image_url","image_url":{"url":DATA_URI}}]}]}
- the photo id goes into TEXT, because distil's train/test overlap check ignores images
val split = distil test set. These files are generated, large, and NOT committed (see .gitignore).
"""
import base64
import json
from io import BytesIO
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SET = HERE / "hazard-photos"
OUT = HERE / "distil"
LABELS = ["crevasse", "cornice", "icefall_serac", "avalanche", "rockfall", "none"]
QUESTION = (
    "Photo {id}. You see one photo from a mountaineer's phone in the Alps. Which hazard is the main one visible? "
    "Answer with exactly one id: " + ", ".join(LABELS) + ". Use none when no listed hazard is clearly visible."
)


def data_uri(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((1024, 1024))
    buf = BytesIO()
    im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def main():
    OUT.mkdir(exist_ok=True)
    rows = [json.loads(l) for l in (SET / "manifest.jsonl").open()]
    files = {n: (OUT / n).open("w") for n in ["train.jsonl", "test.jsonl", "train-traces.jsonl", "test-traces.jsonl"]}
    for r in rows:
        uri = data_uri(SET / r["file"])
        text = QUESTION.format(id=r["id"])
        part = "test" if r["split"] == "val" else "train"
        files[f"{part}.jsonl"].write(json.dumps({"messages": [
            {"role": "user", "content": text, "images": [uri]},
            {"role": "assistant", "content": r["assess_hazards_id"]}]}) + "\n")
        files[f"{part}-traces.jsonl"].write(json.dumps({"messages": [{"role": "user", "content": [
            {"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": uri}}]}]}) + "\n")
    for f in files.values():
        f.close()
    print({n: sum(1 for _ in (OUT / n).open()) for n in files})


if __name__ == "__main__":
    main()

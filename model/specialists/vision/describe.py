"""Describe hazard photos with the vision describer (Qwen3.5-0.8B + mmproj, used as is), as the app will.

Needs a llama-server with the describer, for example:
  llama-server -m ~/summit-assets/models/vision/Qwen3.5-0.8B-Q8_0.gguf \
    --mmproj ~/summit-assets/models/vision/mmproj-F16.gguf --jinja --port 8091 \
    --chat-template-kwargs '{"enable_thinking": false}'
Run: python3 model/specialists/vision/describe.py ~/summit-assets/hazard-photos [--port 8091] [--out <file>]
Writes model/specialists/vision/descriptions.jsonl (or --out): {file, class, description, seconds,
first_shape_class}. Photos stay out of git (they are on lane/content with their licences in manifest.csv).
Score (LOG.md 14:20): does the first shape named on the shapes line match the photo's class?
"""
import base64
import csv
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = {"crevasse": r"crack|slot|crevass|fissure", "serac_icefall": r"wall|tower|serac|ice cliff|ice block",
       "cornice": r"overhang|lip|cornice", "avalanche_debris": r"pile|broken snow|debris|avalanche"}


def first_shape_class(text: str) -> str:
    """The hazard class of the first shape named on the shapes line (the whole text if there is none), or none."""
    shapes = (re.search(r"shapes?:(.*)", text, re.I) or [None, text])[1]
    found = [(m.start(), c) for c, w in MAP.items() for m in [re.search(w, shapes, re.I)] if m]
    return min(found)[1] if found else "none"
PROMPT = (HERE.parents[2] / "shared" / "prompts" / "vision_describer.txt")
DEFAULT_PROMPT = (
    "Describe this mountain photo for a climber who cannot see it. Say what is on the ground and around: snow, "
    "ice, rock, cracks or holes, overhanging snow, piled-up snow or debris, how steep it looks, people, weather "
    "and light. Plain sentences, no advice, at most 80 words."
)


def n_adapters(port: int) -> int:
    """LoRA adapters loaded on the server (0 when none or the endpoint is missing)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/lora-adapters", timeout=10) as r:
            return len(json.load(r))
    except Exception:
        return 0


def describe(path: Path, port: int, prompt: str, adapters: int = 0) -> tuple[str, float]:
    data = base64.b64encode(path.read_bytes()).decode()
    body = {
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}},
        ]}],
        "temperature": 0, "max_tokens": 200,
    }
    if adapters:  # the describer is the base model as is: every adapter at scale 0 (the server's default is 1)
        body["lora"] = [{"id": i, "scale": 0.0} for i in range(adapters)]
    if "--system" in sys.argv:  # also send the prompt as the system message (how distil trains a vision student)
        body["messages"].insert(0, {"role": "system", "content": prompt})
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"].strip()
    return text, round(time.time() - t, 2)


def main() -> int:
    photos = Path(sys.argv[1]).expanduser()
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8091
    prompt = PROMPT.read_text().strip() if PROMPT.exists() else DEFAULT_PROMPT
    rows = list(csv.DictReader((photos / "manifest.csv").open()))
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "descriptions.jsonl"
    hits, adapters = 0, n_adapters(port)
    with out.open("w") as f:
        for row in rows:
            text, secs = describe(photos / row["file"], port, prompt, adapters)
            first = first_shape_class(text)
            hits += first == row["class"]
            f.write(json.dumps({"file": row["file"], "class": row["class"], "description": text, "seconds": secs,
                                "first_shape_class": first}, ensure_ascii=False) + "\n")
            print(f"{secs:6.2f}s {row['class']:16} -> {first:16} {text[:100]!r}")
    print(f"wrote {out}: first named shape matches the class in {hits}/{len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

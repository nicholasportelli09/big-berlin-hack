"""Describe hazard photos with the vision describer (Qwen3.5-0.8B + mmproj, used as is), as the app will.

Needs a llama-server with the describer, for example:
  llama-server -m ~/summit-assets/models/vision/Qwen3.5-0.8B-Q8_0.gguf \
    --mmproj ~/summit-assets/models/vision/mmproj-F16.gguf --jinja --port 8091 \
    --chat-template-kwargs '{"enable_thinking": false}'
Run: python3 model/specialists/vision/describe.py ~/summit-assets/hazard-photos [--port 8091]
Writes model/specialists/vision/descriptions.jsonl: {file, class, description, seconds}. Photos stay out of git
(they are on lane/content with their licences in manifest.csv).
"""
import base64
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMPT = (HERE.parents[2] / "shared" / "prompts" / "vision_describer.txt")
DEFAULT_PROMPT = (
    "Describe this mountain photo for a climber who cannot see it. Say what is on the ground and around: snow, "
    "ice, rock, cracks or holes, overhanging snow, piled-up snow or debris, how steep it looks, people, weather "
    "and light. Plain sentences, no advice, at most 80 words."
)


def describe(path: Path, port: int, prompt: str) -> tuple[str, float]:
    data = base64.b64encode(path.read_bytes()).decode()
    body = {
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}},
        ]}],
        "temperature": 0, "max_tokens": 200,
    }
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
    out = HERE / "descriptions.jsonl"
    with out.open("w") as f:
        for row in rows:
            text, secs = describe(photos / row["file"], port, prompt)
            f.write(json.dumps({"file": row["file"], "class": row["class"], "description": text, "seconds": secs},
                               ensure_ascii=False) + "\n")
            print(f"{secs:6.2f}s {row['class']:16} {text[:110]}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Describe every photo of a distil vision export with a describer llama-server (the app's prompt), in parallel.

The export (~/summit-assets/vision-data/distil/{train,test}.jsonl, made by the data worker) holds one row per photo:
the user text starts with "Photo <id>.", the image is a data URI in "images", the answer is the photo's class.
Writes one line per photo: {"id", "class", "description", "seconds"} (description = the describer's 3 lines).
Run: python3 model/specialists/vision/describe_export.py <export.jsonl> <out.jsonl> [--port 8091] [--workers 2]
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMPT = (HERE.parents[2] / "shared/prompts/vision_describer.txt").read_text().strip()


def photo_id(row: dict) -> str:
    return row["messages"][0]["content"].split(".")[0].replace("Photo ", "").strip()


SYSTEM = "--system" in sys.argv   # also send the prompt as the system message (how distil trains a vision student)


def describe(uri: str, port: int) -> tuple[str, float]:
    msgs = [{"role": "user", "content": [{"type": "text", "text": PROMPT},
                                         {"type": "image_url", "image_url": {"url": uri}}]}]
    if SYSTEM:
        msgs.insert(0, {"role": "system", "content": PROMPT})
    body = {"messages": msgs, "temperature": 0, "max_tokens": 200}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"].strip()
    return text, round(time.time() - t, 2)


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8091
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 2
    rows = [json.loads(l) for l in src.open()]

    def one(row: dict) -> dict:
        text, secs = describe(row["messages"][0]["images"][0], port)
        return {"id": photo_id(row), "class": row["messages"][-1]["content"].strip(), "description": text,
                "seconds": secs}

    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(one, rows))
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in results))
    print(f"described {len(results)} photos -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

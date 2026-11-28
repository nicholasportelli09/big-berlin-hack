"""Record how llama-server renders each SUMMIT role's prompt, as a byte-exact test fixture for QwenPrompt.

The model lane scores base and tuned models through llama-server --jinja with enable_thinking=false
(model/specialists/eval_llama.py). This script asks a running server to render one request per role with the
bundled prompts and tools, and writes Tests/SummitEngineTests/Fixtures/rendered-prompts.json. The unit tests
then check that the engine sends the same bytes.

  llama-server -m Qwen3.5-2B-Q4_K_M.gguf --mmproj mmproj-F16.gguf --jinja --port 18431 \
    --chat-template-kwargs '{"enable_thinking": false}'
  python3 -I ios/SummitEngine/Scripts/render_fixture.py 18431 "llama-server b12359, Qwen3.5-2B-Q4_K_M.gguf"
The describer case needs the projector (--mmproj): it is the prompt text followed by a photo in one user turn,
as model/specialists/vision/describe.py sends it. The server's random media marker is stored as <__media__>.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
CONTRACT = PACKAGE / "Sources" / "SummitEngine" / "Resources" / "Contract"
OUT = PACKAGE / "Tests" / "SummitEngineTests" / "Fixtures" / "rendered-prompts.json"
# A 1x1 white PNG: the template only places the image, so any photo renders the same text.
PIXEL = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC")
USERS = {
    "router": "zeig mir die hornli hütte und wie steil ist es hier",
    "controller": "show the slope layer on the map",
    "emergency": "my friend fell into a crevasse he is conscious but his leg hurts",
    "knowledge": "what's the avalanche danger at the matterhorn today",
    "vision": "said: check this\nphoto: ground: snow | shapes: a dark crack across the snow | people: none\n"
              "near: Gandegg hut; goal: Breithorn; came from: Trockener Steg\navalanche danger today: 3",
}


def main(port: str, source: str) -> int:
    roles = json.loads((CONTRACT / "specialists.json").read_text())
    tools = {t["function"]["name"]: t for t in json.loads((CONTRACT / "tools.json").read_text())}
    cases = []
    for role, user in USERS.items():
        system = (CONTRACT / f"{role}.txt").read_text()
        body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        names = roles[role].get("tools", [])
        if names:
            body["tools"] = [tools[name] for name in names]
        request = urllib.request.Request(f"http://127.0.0.1:{port}/apply-template", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as response:
            prompt = json.load(response)["prompt"]
        cases.append({"role": role, "user": user, "prompt": prompt})
        print(f"{role}: {len(prompt)} characters")
    describer = (CONTRACT / "vision_describer.txt").read_text().strip()
    body = {"messages": [{"role": "user", "content": [
        {"type": "text", "text": describer},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{PIXEL}"}}]}]}
    request = urllib.request.Request(f"http://127.0.0.1:{port}/apply-template", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        prompt = re.sub(r"<__media_[A-Za-z0-9]+__>", "<__media__>", json.load(response)["prompt"])
    cases.append({"role": "vision_describer", "user": describer, "media_marker": "<__media__>", "prompt": prompt})
    print(f"vision_describer: {len(prompt)} characters")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"source": source, "cases": cases}, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(64)
    sys.exit(main(sys.argv[1], sys.argv[2]))

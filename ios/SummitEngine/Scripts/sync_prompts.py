"""Copy the model lane's training prompts into the engine's bundled contract.

The adapters only reach their measured lift with the exact system prompt they were trained on. The source of
truth is the task description the model lane sends to distil (`TASK` in model/specialists/build.py and in
model/specialists/vision/build_vision.py), which can be newer than shared/prompts/.

Run from the repository (stdlib only):
  python3 -I ios/SummitEngine/Scripts/sync_prompts.py lane/model
Writes Sources/SummitEngine/Resources/Contract/{router,controller,emergency,knowledge,vision}.txt and
PROMPTS.json (source commit and SHA-256 of each file). Afterwards regenerate the rendered-prompt fixture with
Scripts/render_fixture.py and run `swift test`.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
CONTRACT = PACKAGE / "Sources" / "SummitEngine" / "Resources" / "Contract"
ROLES = ("router", "controller", "emergency", "knowledge")


def main(ref: str) -> int:
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=PACKAGE, text=True).strip())
    commit = subprocess.check_output(["git", "rev-parse", ref], cwd=repo, text=True).strip()
    with tempfile.TemporaryDirectory() as work:
        archive = subprocess.run(["git", "archive", commit, "model/specialists", "shared"], cwd=repo,
                                 check=True, capture_output=True).stdout
        tar_path = Path(work) / "lane.tar"
        tar_path.write_bytes(archive)
        with tarfile.open(tar_path) as tar:
            tar.extractall(work, filter="data") if sys.version_info >= (3, 12) else tar.extractall(work)
        sys.path.insert(0, str(Path(work) / "model" / "specialists"))
        sys.path.insert(0, str(Path(work) / "model" / "specialists" / "vision"))
        import build  # noqa: E402
        import build_vision  # noqa: E402

        prompts = {role: build.TASK[role] for role in ROLES}
        prompts["vision"] = build_vision.TASK
        tools = json.loads((Path(work) / "shared" / "tools.json").read_text())
    bundled = json.loads((CONTRACT / "tools.json").read_text())
    if tools != bundled:
        print("warning: shared/tools.json at", commit[:7], "differs from the bundled tools.json", file=sys.stderr)

    record = {"source": f"{ref} {commit}", "files": {}}
    for role, text in prompts.items():
        data = text.encode()
        (CONTRACT / f"{role}.txt").write_bytes(data)
        record["files"][f"{role}.txt"] = hashlib.sha256(data).hexdigest()
    describer = (CONTRACT / "vision_describer.txt").read_bytes()
    record["files"]["vision_describer.txt"] = hashlib.sha256(describer).hexdigest()
    (CONTRACT / "PROMPTS.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(64)
    sys.exit(main(sys.argv[1]))

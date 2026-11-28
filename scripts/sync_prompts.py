#!/usr/bin/env python3
"""Copy the model lane's frozen task prompts into shared/prompts/ so the app runs each adapter with the exact
system prompt it was trained and scored with.

Source of truth: TASK in model/specialists/build.py (router, controller, emergency, knowledge) and in
model/specialists/vision/build_vision.py (vision), on the branch given (default origin/lane/model). distil labs
trains with that text verbatim as the system prompt, and model/specialists/eval_llama.py scores with it.

  python3 scripts/sync_prompts.py            # write shared/prompts/<name>.txt
  python3 scripts/sync_prompts.py --check    # exit 1 if any shared prompt differs (for tests / before a merge)
"""
import argparse
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {
    "model/specialists/build.py": ["router", "controller", "emergency", "knowledge"],
    "model/specialists/vision/build_vision.py": ["vision"],
}


def frozen_prompts(ref: str) -> dict[str, str]:
    """Import the model lane's build scripts from a clean copy of `ref` and read their TASK prompts."""
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", ref, "model", "shared"], capture_output=True)
        if archive.returncode != 0:
            sys.exit(f"cannot read {ref}: {archive.stderr.decode().strip()} (run `git fetch origin` first?)")
        subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
        prompts = {}
        for path, names in SOURCES.items():
            file = Path(tmp) / path
            sys.path[:0] = [str(file.parent), str(Path(tmp) / "model" / "specialists")]
            spec = importlib.util.spec_from_file_location(f"lane_{file.stem}", file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)  # module level only defines constants; main() is not called
            task = module.TASK
            for name in names:
                prompts[name] = (task[name] if isinstance(task, dict) else task).strip() + "\n"
        return prompts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", default="origin/lane/model", help="branch holding the model lane's build scripts")
    parser.add_argument("--check", action="store_true", help="only compare, write nothing")
    args = parser.parse_args()

    stale = []
    for name, text in frozen_prompts(args.ref).items():
        target = ROOT / "shared" / "prompts" / f"{name}.txt"
        current = target.read_text() if target.exists() else None
        if current == text:
            print(f"ok       {target.relative_to(ROOT)}")
            continue
        stale.append(name)
        if args.check:
            print(f"DIFFERS  {target.relative_to(ROOT)}")
        else:
            target.write_text(text)
            print(f"written  {target.relative_to(ROOT)} ({len(text)} chars)")
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())

"""Turn the model lane's held-out test sets into SummitEngine benchmark case files.

Each model's test set (model/specialists/<model>/upload/test.jsonl, groups in test_groups.json) becomes
cases-<model>.jsonl with `role` set, so the engine runs that model alone, and every seed test row
(model/seed/*_test.jsonl) becomes cases-e2e.jsonl for the whole pipeline. Expected answers are scored like
model/specialists/eval_llama.py, so the numbers compare with the model lane's llama-server scores.

The vision interpreter's test set gives cases-vision.jsonl (the interpreter alone on each four-line message)
and, with a photo folder, cases-photos.jsonl: its real_photo rows start from the photo itself (describer, then
interpreter, with the row's said/near/goal/came-from/danger), so they measure the whole camera path. Photos are
copied next to the cases as photo-<class>-<name>.jpg.

  python3 -I ios/SummitEngine/Scripts/make_accuracy_suite.py lane/model ~/summit-bench/suites/accuracy-2b \
      [~/summit-assets/hazard-photos]
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
MODELS = ("router", "controller", "emergency", "knowledge", "vision")


def context(message: str) -> dict:
    """The said / near / goal / came-from / danger lines of an interpreter message."""
    lines = dict(line.split(": ", 1) for line in message.splitlines()[:1] + message.splitlines()[3:])
    places = dict(part.split(": ", 1) for part in message.splitlines()[2].split("; "))
    value = {"said": lines["said"], "near": places["near"], "avalancheDanger": int(lines["avalanche danger today"])}
    for key, name in (("goal", "goal"), ("cameFrom", "came from")):
        if places[name] != "none":
            value[key] = places[name]
    return value


def call(raw: dict) -> dict:
    function = raw.get("function", raw)
    arguments = function.get("arguments") or {}
    if isinstance(arguments, str):
        arguments = json.loads(arguments)
    return {"name": function["name"], "arguments": arguments}


def write(path: Path, cases: list[dict]) -> None:
    path.write_text("".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases))
    print(f"{path.name}: {len(cases)} cases")


def main(ref: str, out: Path, photos: Path | None) -> int:
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=PACKAGE, text=True).strip())
    commit = subprocess.check_output(["git", "rev-parse", ref], cwd=repo, text=True).strip()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        archive = subprocess.run(["git", "archive", commit, "model/specialists", "model/seed", "shared"], cwd=repo,
                                 check=True, capture_output=True).stdout
        (Path(work) / "lane.tar").write_bytes(archive)
        with tarfile.open(Path(work) / "lane.tar") as tar:
            tar.extractall(work)
        lane = Path(work) / "model" / "specialists"
        sys.path.insert(0, str(lane))
        import build  # noqa: E402

        for model in MODELS:
            # The vision set keeps its generated rows in test_full.jsonl (aligned with test_groups.json).
            full = lane / model / "upload" / "test_full.jsonl"
            source = full if full.exists() else lane / model / "upload" / "test.jsonl"
            rows = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
            groups = json.loads((lane / model / "test_groups.json").read_text())
            cases = []
            for index, (row, group) in enumerate(zip(rows, groups)):
                answer = row["messages"][-1]
                if model == "router":
                    expected = {"labels": answer["content"].split()}
                elif answer.get("tool_calls"):
                    expected = {"calls": [call(c) for c in answer["tool_calls"]]}
                else:
                    expected = {"text": answer["content"].strip()}
                cases.append({"id": f"{model}-{index:03d}", "role": model, "group": group,
                              "transcript": row["messages"][0]["content"], "expected": expected})
            write(out / f"cases-{model}.jsonl", cases)

        cases = []
        for index, (group, seed) in enumerate(build.load("test")):
            calls = [call(c) for c in build.calls_of(seed)]
            expected = {"calls": calls} if calls else {"text": build.NO_TOOL_REPLY}
            cases.append({"id": f"e2e-{index:03d}", "group": group, "transcript": seed["utterance"],
                          "expected": expected})
        write(out / "cases-e2e.jsonl", cases)

        if photos is not None:
            rows = [json.loads(line) for line in (lane / "vision" / "upload" / "test.jsonl").read_text().splitlines()
                    if line.strip()]
            groups = json.loads((lane / "vision" / "test_groups.json").read_text())
            described = [json.loads(line) for line in
                         (lane / "vision" / "descriptions_D_structured.jsonl").read_text().splitlines() if line.strip()]
            cases = []
            # build_vision.py writes two rows per described photo, in order, at the start of the test set.
            for index, (row, group) in enumerate(zip(rows, groups)):
                if group != "real_photo":
                    continue
                source = described[index // 2]["file"]
                name = "photo-" + source.replace("/", "-")
                if not (out / name).exists():
                    shutil.copyfile(photos / source, out / name)
                cases.append({"id": f"photo-{index:03d}", "group": group, "image": name,
                              "context": context(row["messages"][0]["content"]),
                              "expected": {"calls": [call(c) for c in row["messages"][-1]["tool_calls"]]}})
            write(out / "cases-photos.jsonl", cases)
            # A quick camera-path set for the phone: the first two photos of each class, first context only.
            quick, seen = [], {}
            for case in cases:
                kind = case["image"].split("-")[1]
                if int(case["id"].split("-")[1]) % 2 == 0 and seen.get(kind, 0) < 2:
                    seen[kind] = seen.get(kind, 0) + 1
                    quick.append(case)
            write(out / "cases-photos-quick.jsonl", quick)
    (out / "SOURCE.txt").write_text(f"{ref} {commit}\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        sys.exit(64)
    sys.exit(main(sys.argv[1], Path(sys.argv[2]).expanduser(),
                  Path(sys.argv[3]).expanduser() if len(sys.argv) == 4 else None))

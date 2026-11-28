"""Turn the model lane's held-out test sets into SummitEngine benchmark case files.

Each model's test set (model/specialists/<model>/upload/test.jsonl, groups in test_groups.json) becomes
cases-<model>.jsonl with `role` set, so the engine runs that model alone, and every seed test row
(model/seed/*_test.jsonl) becomes cases-e2e.jsonl for the whole pipeline. Expected answers are scored like
model/specialists/eval_llama.py, so the numbers compare with the model lane's llama-server scores.

  python3 -I ios/SummitEngine/Scripts/make_accuracy_suite.py lane/model ~/summit-bench/suites/accuracy-2b
"""
from __future__ import annotations

import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
MODELS = ("router", "controller", "emergency", "knowledge")


def call(raw: dict) -> dict:
    function = raw.get("function", raw)
    arguments = function.get("arguments") or {}
    if isinstance(arguments, str):
        arguments = json.loads(arguments)
    return {"name": function["name"], "arguments": arguments}


def write(path: Path, cases: list[dict]) -> None:
    path.write_text("".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases))
    print(f"{path.name}: {len(cases)} cases")


def main(ref: str, out: Path) -> int:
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
            rows = [json.loads(line) for line in (lane / model / "upload" / "test.jsonl").read_text().splitlines()
                    if line.strip()]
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
    (out / "SOURCE.txt").write_text(f"{ref} {commit}\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(64)
    sys.exit(main(sys.argv[1], Path(sys.argv[2]).expanduser()))

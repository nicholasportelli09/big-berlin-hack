"""Read a smoke (or full) generation: the new rows' mix against the test set, plus a sample to read by eye.

Run: python3 model/specialists/smoke_check.py <name> <run> [sample size]
Compares model/specialists/<name>/synthetic-data-generation-train/<run>/output/train.jsonl with the uploaded
seed rows (upload/train.jsonl): the new rows are the generated ones.
"""
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANG = {"de": r"\b(zeig|mir|bitte|hütte|ich|wir|und|der|die|das|ist|nicht|karte|lawine)\b",
        "fr": r"\b(montre|moi|vers|le|la|les|est|pas|carte|je|nous|cabane|avalanche|où)\b",
        "it": r"\b(mostra|mi|verso|il|la|è|non|mappa|capanna|siamo|dove|aiuto)\b"}


def answer(row: dict) -> str:
    a = row["messages"][-1]
    if "tool_calls" in a and a["tool_calls"]:
        return "+".join(c["function"]["name"] for c in a["tool_calls"])
    return a.get("content", "").strip() if len(a.get("content", "")) < 40 else "fixed sentence"


def user(row: dict) -> str:
    return [m for m in row["messages"] if m["role"] == "user"][-1]["content"]


def key(row: dict) -> str:
    a = row["messages"][-1]
    return json.dumps([user(row), a.get("tool_calls") or a.get("content")], sort_keys=True, ensure_ascii=False)


def lang(text: str) -> str:
    scores = {k: len(re.findall(v, text.lower())) for k, v in LANG.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 2 else "en"


def main() -> int:
    name, run = sys.argv[1], sys.argv[2]
    k = int(sys.argv[3]) if len(sys.argv) > 3 else 15
    out = HERE / name / "synthetic-data-generation-train" / run / "output" / "train.jsonl"
    seeds = {key(json.loads(l)) for l in (HERE / name / "upload" / "train.jsonl").open()}
    rows = [json.loads(l) for l in out.open()]
    new = [r for r in rows if key(r) not in seeds]
    test = [json.loads(l) for l in (HERE / name / "upload" / "test.jsonl").open()]
    print(f"{name} {run}: {len(rows)} rows, {len(new)} new")
    for label, data in (("new rows", new), ("test set", test)):
        n = len(data) or 1
        a = Counter(answer(r) for r in data)
        langs = Counter(lang(user(r)) for r in data)
        words = sum(len(user(r).split()) for r in data) / n
        print(f"\n{label}: {len(data)} rows, {words:.1f} words per message, languages {dict(langs)}")
        print("  " + ", ".join(f"{k} {v / n:.0%}" for k, v in a.most_common()))
    print("\nsample of new rows:")
    random.seed(0)
    for r in random.sample(new, min(k, len(new))):
        a = r["messages"][-1]
        calls = [f"{c['function']['name']} {json.dumps(c['function']['arguments'], ensure_ascii=False)}"
                 for c in a.get("tool_calls") or []]
        print(f"- {user(r)!r}\n    -> {' | '.join(calls) or a.get('content')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

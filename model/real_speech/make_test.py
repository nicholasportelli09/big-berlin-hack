"""Build the real-recordings test group from teammates reading model/real_speech/prompts.csv.

Recordings: model/real_speech/audio/<speaker>_<id>.<m4a|wav|mp3|flac|aiff>, e.g. nicholas_de04.m4a
(gitignored: voices are personal data and this repo is public).

Transcribe with a MULTILINGUAL whisper model (not *.en) of the size the app uses (base), either here:
  python3 model/real_speech/make_test.py --whisper-cli <whisper.cpp>/build/bin/whisper-cli \
      --whisper-model <whisper.cpp>/models/ggml-base.bin [--prompt "Zermatt, Matterhorn, Hörnli hut, ..."]
or reuse transcripts the iOS app (WhisperKit openai_whisper-base) produced, as a CSV with columns file,transcript:
  python3 model/real_speech/make_test.py --transcripts transcripts.csv

Writes model/seed/recorded_test.jsonl (group "recorded", test only, never trained on). Then
`python3 model/build_distil.py` adds it to model/distil/test.jsonl and model/test_groups.json, and
`python3 model/eval_local.py --label ...` reports the "recorded" group on its own.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED_OUT = HERE.parent / "seed" / "recorded_test.jsonl"
sys.path.insert(0, str(HERE.parent))
from build_distil import NO_TOOL_REPLY, check_call  # noqa: E402

AUDIO = HERE / "audio"
EXTS = {".wav", ".m4a", ".mp3", ".flac", ".caf", ".aiff"}


def to_wav16k(src: Path, dst: Path) -> None:
    if shutil.which("afconvert"):
        subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(src), str(dst)], check=True)
    elif shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-ar", "16000", "-ac", "1", str(dst)],
                       check=True)
    else:
        sys.exit("need afconvert (macOS) or ffmpeg to convert audio")


def transcribe(cli: str, model: str, audio: Path, prompt: str | None) -> str:
    with tempfile.TemporaryDirectory() as t:
        wav = Path(t) / "a.wav"
        to_wav16k(audio, wav)
        cmd = [cli, "-m", model, "-f", str(wav), "-l", "auto", "-nt", "-np"]
        if prompt:
            cmd += ["--prompt", prompt]
        out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return " ".join(out.split()).strip()


def normalise(text: str) -> str:
    """Like the app's input: lower case, no sentence punctuation (apostrophes and hyphens kept)."""
    keep = "".join(ch if ch.isalnum() or ch in " '’-" else " " for ch in text.lower())
    return " ".join(keep.split())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--whisper-cli")
    ap.add_argument("--whisper-model", help="multilingual ggml model, e.g. ggml-base.bin (not ggml-base.en.bin)")
    ap.add_argument("--prompt", help="optional vocabulary prompt; use the same one as the app, or none")
    ap.add_argument("--transcripts", help="CSV with file,transcript instead of running whisper")
    a = ap.parse_args()

    prompts = {r["id"]: r for r in csv.DictReader((HERE / "prompts.csv").open())}
    given: dict[str, str] = {}
    if a.transcripts:
        given = {Path(r["file"]).name: r["transcript"] for r in csv.DictReader(open(a.transcripts))}
        files = [AUDIO / n for n in given]
    else:
        if not (a.whisper_cli and a.whisper_model):
            sys.exit("pass --whisper-cli and --whisper-model, or --transcripts")
        if a.whisper_model.endswith(".en.bin"):
            sys.exit("use a multilingual model (ggml-base.bin), not an English-only *.en.bin model")
        files = sorted(p for p in AUDIO.glob("*") if p.suffix.lower() in EXTS) if AUDIO.exists() else []

    rows, problems = [], []
    for f in files:
        speaker, _, pid = f.stem.rpartition("_")
        if pid not in prompts:
            problems.append(f"{f.name}: no prompt id {pid!r} in prompts.csv")
            continue
        p = prompts[pid]
        raw = given[f.name] if a.transcripts else transcribe(a.whisper_cli, a.whisper_model, f, a.prompt)
        expected = json.loads(p["expected_call"]) if p["expected_call"] else None
        row = {"utterance": normalise(raw), "lang": p["lang"], "id": pid, "speaker": speaker, "said": p["say"],
               "raw_transcript": raw}
        if isinstance(expected, list):
            row["calls"] = expected
        else:
            row["call"] = expected
            if expected is None:
                row["reply"] = NO_TOOL_REPLY
        for c in expected if isinstance(expected, list) else ([expected] if expected else []):
            problems += [f"{pid}: {e}" for e in check_call(c)]
        rows.append(row)
        print(f"{f.name}: {row['utterance']!r}")

    SEED_OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(f"{len(rows)} rows -> {SEED_OUT}\nnext: python3 model/build_distil.py, then model/eval_local.py")
    if problems:
        print("\n".join(problems), file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

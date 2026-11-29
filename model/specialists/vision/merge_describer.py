"""Merge a distil vision LoRA adapter into Qwen3.5-0.8B and write llama.cpp files for the phone's describer.

Run: ~/summit-assets/tools/venv/bin/python model/specialists/vision/merge_describer.py <adapter-dir|none> <out-dir>
1. loads Qwen/Qwen3.5-0.8B (HF weights in ~/summit-assets/models/hf/Qwen3.5-0.8B), applies the PEFT adapter (LoRA on
   the language model and, for a vision student, the vision tower / connector) and merges it (peft merge_and_unload);
   with "none" it saves the base as is (a rehearsal of the save and convert steps);
2. saves the merged model plus the base's tokenizer and processor files to <out-dir>/hf;
3. converts with our llama.cpp (b12359): <out-dir>/describer-Q8_0.gguf (text) and <out-dir>/describer-mmproj-F16.gguf
   (vision projector), the same formats and sizes the phone runs today.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import torch
from transformers import AutoModelForImageTextToText

BASE = Path.home() / "summit-assets/models/hf/Qwen3.5-0.8B"
CONVERT = Path.home() / "summit-assets/tools/llama.cpp-src/convert_hf_to_gguf.py"
KEEP = ("tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt", "chat_template.jinja",
        "preprocessor_config.json", "video_preprocessor_config.json")


def main() -> int:
    adapter, out = sys.argv[1], Path(sys.argv[2])
    hf = out / "hf"
    model = AutoModelForImageTextToText.from_pretrained(str(BASE), dtype=torch.bfloat16)
    if adapter != "none":
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter).merge_and_unload()
    hf.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(hf), safe_serialization=True)
    for name in KEEP:
        if (BASE / name).exists():
            shutil.copy(BASE / name, hf / name)
    py = sys.executable
    subprocess.run([py, str(CONVERT), str(hf), "--outtype", "q8_0", "--outfile", str(out / "describer-Q8_0.gguf")],
                   check=True, capture_output=True)
    subprocess.run([py, str(CONVERT), str(hf), "--mmproj", "--outtype", "f16",
                    "--outfile", str(out / "describer-mmproj-F16.gguf")], check=True, capture_output=True)
    for f in ("describer-Q8_0.gguf", "describer-mmproj-F16.gguf"):
        print(f, (out / f).stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

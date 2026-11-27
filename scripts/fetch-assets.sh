#!/bin/sh
# Rebuild the offline asset folder (~/summit-assets by default) on any Apple-silicon Mac.
# Usage: sh scripts/fetch-assets.sh [--with-merge-weights]
# Downloads ~3 GB (+6.3 GB with --with-merge-weights, only needed on the Mac that merges the fine-tune).
# Idempotent: re-running skips what is already there. Faster: copy ~/summit-assets from Nicholas by AirDrop/USB.
set -eu

A="${SUMMIT_ASSETS:-$HOME/summit-assets}"
export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$A/models/base-gguf" "$A/ios" "$A/tools" "$A/web" "$A/reference"

need() { command -v "$1" >/dev/null 2>&1; }
need brew || { echo "Install Homebrew first: https://brew.sh" >&2; exit 1; }
need llama-server || brew install llama.cpp
need uv || brew install uv
need git-lfs || brew install git-lfs
need whisperkit-cli || brew install whisperkit-cli
need hf || uv tool install "huggingface_hub[cli]"
need distil || curl -fsSL https://cli-assets.distillabs.ai/install.sh | sh

get() { # url dest
  [ -s "$2" ] || curl -fL --retry 5 --retry-all-errors -o "$2" "$1"
}

# Base models (baseline score + llama.cpp smoke test)
[ -s "$A/models/base-gguf/Qwen3.5-2B-Q4_K_M.gguf" ] || hf download unsloth/Qwen3.5-2B-GGUF Qwen3.5-2B-Q4_K_M.gguf --local-dir "$A/models/base-gguf"
[ -s "$A/models/base-gguf/Qwen3.5-0.8B-Q8_0.gguf" ] || hf download unsloth/Qwen3.5-0.8B-GGUF Qwen3.5-0.8B-Q8_0.gguf --local-dir "$A/models/base-gguf"
rm -rf "$A/models/base-gguf/.cache"

# iOS: Phonon (offline TTS), llama.cpp xcframework, WhisperKit Core ML model + tokenizer
R=https://github.com/gradium-ai/xn-ptts/releases/download/v0.7.1
get "$R/phonon-31m-en-coreml.zip" "$A/ios/phonon-31m-en-coreml.zip"
get "$R/PhononCore.xcframework.zip" "$A/ios/PhononCore.xcframework.zip"
get "$R/ptts-swift-0.7.1.zip" "$A/ios/ptts-swift-0.7.1.zip"
get https://github.com/ggml-org/llama.cpp/releases/download/b12816/llama-b12816-xcframework.zip "$A/ios/llama-b12816-xcframework.zip"
get https://github.com/rive-app/rive-ios/releases/download/6.31.0/RiveRuntime.xcframework.zip "$A/ios/RiveRuntime-6.31.0.xcframework.zip"
[ -d "$A/ios/Models" ] || (cd "$A/ios" && unzip -q phonon-31m-en-coreml.zip && mv phonon-31m-en Models)
[ -d "$A/ios/ptts-swift" ] || (mkdir -p "$A/ios/ptts-swift" && unzip -q "$A/ios/ptts-swift-0.7.1.zip" -d "$A/ios/ptts-swift")
[ -d "$A/ios/whisperkit/openai_whisper-base" ] || hf download argmaxinc/whisperkit-coreml --include "openai_whisper-base/*" --local-dir "$A/ios/whisperkit"
T="$A/ios/whisperkit/tokenizers/models/openai/whisper-base"
[ -s "$T/tokenizer.json" ] || hf download openai/whisper-base tokenizer.json tokenizer_config.json vocab.json merges.txt \
  special_tokens_map.json added_tokens.json normalizer.json config.json generation_config.json --local-dir "$T"
rm -rf "$A/ios/whisperkit/.cache" "$T/.cache"

# Phonon CLI for the Mac (quick TTS tests)
if [ ! -x "$A/tools/ptts/ptts" ]; then
  get "$R/ptts-0.7.1-aarch64-apple-darwin.tar.gz" "$A/tools/ptts.tgz"
  (cd "$A/tools" && tar -xzf ptts.tgz && mv ptts-0.7.1-aarch64-apple-darwin ptts && rm ptts.tgz)
fi

# llama.cpp source at the tag of the installed llama-server (convert_hf_to_gguf.py must match it)
TAG="b$(llama-server --version 2>&1 | sed -n 's/.*build \([0-9]*\).*/\1/p' | head -1)"
[ -d "$A/tools/llama.cpp-src" ] || git clone -q --depth 1 --branch "$TAG" https://github.com/ggml-org/llama.cpp "$A/tools/llama.cpp-src"

# distil labs hackathon reference (merge.py, score_local.py, examples)
[ -d "$A/reference/distil-hackathon" ] || git clone -q --depth 1 https://github.com/distil-labs/hackathon "$A/reference/distil-hackathon"

# three.js for the terrain page, offline copy + npm cache
if [ ! -d "$A/web/three-0.187.0" ]; then
  (cd "$A/web" && npm pack three@0.187.0 --silent && tar -xzf three-0.187.0.tgz && mv package three-0.187.0)
fi
npm cache add three@0.187.0 vite@8.4.0 >/dev/null 2>&1 || true

# Optional: full base weights for merging a distil LoRA adapter (HF cache, ~6.3 GB)
if [ "${1:-}" = "--with-merge-weights" ]; then
  hf download Qwen/Qwen3.5-0.8B >/dev/null && hf download Qwen/Qwen3.5-2B >/dev/null
fi

echo "Assets ready in $A"
du -sh "$A"/* 2>/dev/null

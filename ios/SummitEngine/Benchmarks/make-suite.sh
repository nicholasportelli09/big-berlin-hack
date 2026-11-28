#!/bin/sh
# Stage a benchmark suite folder from the model lane's files (APFS clones, so no extra disk space), the
# model lane's test sets and the manifests in Benchmarks/manifests.
#
#   sh Benchmarks/make-suite.sh <suite-dir> [git ref of the model lane, default lane/model]
#
# File names inside the suite are the ones the manifests use. Override a source with ROUTER=..., CONTROLLER=...,
# EMERGENCY=..., KNOWLEDGE=..., VISION=... (adapter GGUF paths), BASE=..., MMPROJ=..., PHOTOS=... (folder).
set -eu

SUITE=${1:?usage: make-suite.sh <suite-dir> [git ref]}
REF=${2:-lane/model}
PACKAGE=$(cd "$(dirname "$0")/.." && pwd)
MODELS=${SUMMIT_ASSETS:-$HOME/summit-assets}/models
BASE=${BASE:-$MODELS/base-2B/Qwen3.5-2B-Q4_K_M.gguf}
MMPROJ=${MMPROJ:-$MODELS/base-2B/mmproj-F16.gguf}
ROUTER=${ROUTER:-$MODELS/adapters-gguf/router-it3-2B-f16.gguf}
CONTROLLER=${CONTROLLER:-$MODELS/adapters-gguf/controller-it2-2B-f16.gguf}
EMERGENCY=${EMERGENCY:-$MODELS/adapters-gguf/emergency-it1-2B-f16.gguf}
KNOWLEDGE=${KNOWLEDGE:-$MODELS/adapters-gguf/knowledge-it1-2B-f16.gguf}
VISION=${VISION:-$MODELS/adapters-gguf/vision-it1-2B-f16.gguf}
PHOTOS=${PHOTOS:-${SUMMIT_ASSETS:-$HOME/summit-assets}/hazard-photos}

mkdir -p "$SUITE"
clone() {
    test -f "$1" || { echo "missing $1" >&2; exit 1; }
    rm -f "$SUITE/$2"
    cp -c "$1" "$SUITE/$2" 2>/dev/null || cp "$1" "$SUITE/$2"
}
clone "$BASE" Qwen3.5-2B-Q4_K_M.gguf
clone "$MMPROJ" mmproj-2b-F16.gguf
clone "$ROUTER" router.gguf
clone "$CONTROLLER" controller.gguf
clone "$EMERGENCY" emergency.gguf
clone "$KNOWLEDGE" knowledge.gguf
clone "$VISION" vision.gguf
# The 0.8B describer the model lane measured the camera path with (photos-08b-describer.json).
clone "$MODELS/vision/Qwen3.5-0.8B-Q8_0.gguf" Qwen3.5-0.8B-Q8_0.gguf
clone "$MODELS/vision/mmproj-F16.gguf" mmproj-0.8b-F16.gguf
# Test photos: Wikimedia Commons, credits in the photo folder's manifest.csv (not copied into git).
clone "$PHOTOS/crevasse/gorner_open_crevasses.jpg" crevasse.jpg
clone "$PHOTOS/cornice/wildspitze_corniced_ridge.jpg" cornice.jpg
clone "$PHOTOS/serac_icefall/glacier_des_bans_serac.jpg" serac.jpg

python3 -I "$PACKAGE/Scripts/make_accuracy_suite.py" "$REF" "$SUITE" "$PHOTOS"
# benchmark.json is the default manifest, and the SUMMIT app (same container) reads its "stacks" to use these
# models without a second copy.
cp "$PACKAGE"/Benchmarks/manifests/*.json "$SUITE/"
echo "suite ready: $SUITE"
ls -la "$SUITE"

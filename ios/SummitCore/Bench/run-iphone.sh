#!/bin/sh
# Local test harness (not part of SummitCore): build the SummitCore bench app, install it on the connected
# iPhone, copy each engine's model files into Documents/SummitCoreModels, run each engine in a fresh process and
# copy its JSON report back to Bench/results/.
#
#   sh Bench/run-iphone.sh [llama.cpp] [mlx]          (default: both, llama.cpp first)
#
# Environment: SUMMIT_DEVICE, SUMMIT_TEAM (required: your Apple Developer team ID), SUMMIT_BUNDLE_ID (default app.summit.alpine, the
# SUMMIT app's slot), SUMMIT_MODELS_DIR (default ~/summit-assets/models/summit), SUMMIT_SKIP_BUILD=1,
# SUMMIT_SKIP_INSTALL=1, SUMMIT_CONFIG=<summit-models.json to use instead of the bundled one>,
# SUMMIT_MODE=-snapshot-check (snapshot answers against fresh ones instead of the benchmark).
set -eu

BENCH=$(cd "$(dirname "$0")" && pwd)
MODELS=${SUMMIT_MODELS_DIR:-$HOME/summit-assets/models/summit}
BUNDLE_ID=${SUMMIT_BUNDLE_ID:-app.summit.alpine}
TEAM=${SUMMIT_TEAM:?set SUMMIT_TEAM to your Apple Developer team ID}
DERIVED=${SUMMIT_DERIVED_DATA:-$HOME/Library/Developer/Xcode/DerivedData/SummitCoreBench-cli}
APP="$DERIVED/Build/Products/Release-iphoneos/SummitCoreBench.app"
RESULTS="$BENCH/results"
ENGINES=${*:-llama.cpp mlx}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/summitcore-iphone.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$RESULTS"

if [ -z "${SUMMIT_DEVICE:-}" ]; then
    xcrun devicectl list devices --json-output "$WORK/devices.json" >/dev/null
    SUMMIT_DEVICE=$(python3 -I -c '
import json, sys
devices = json.load(open(sys.argv[1]))["result"]["devices"]
phones = [d for d in devices if d["hardwareProperties"].get("platform") == "iOS"
          and d["connectionProperties"].get("pairingState") == "paired"]
print(phones[0]["identifier"] if phones else "")' "$WORK/devices.json")
fi
test -n "$SUMMIT_DEVICE" || { echo "no paired iPhone found" >&2; exit 1; }
echo "device: $SUMMIT_DEVICE"

if [ "${SUMMIT_SKIP_BUILD:-0}" != 1 ]; then
    (cd "$BENCH" && xcodegen generate --quiet)
    xcodebuild -quiet -project "$BENCH/SummitCoreBench.xcodeproj" -scheme SummitCoreBench -configuration Release \
        -destination 'generic/platform=iOS' -derivedDataPath "$DERIVED" -allowProvisioningUpdates \
        DEVELOPMENT_TEAM="$TEAM" CODE_SIGN_STYLE=Automatic PRODUCT_BUNDLE_IDENTIFIER="$BUNDLE_ID" build
fi
test -d "$APP/Frameworks/llama.framework" && test -f "$APP/mlx-swift_Cmlx.bundle/default.metallib" || {
    echo "the app lacks llama.framework or MLX's Metal library" >&2; exit 1; }
# A free team's app is verified online after each install: install while the phone has network, then run
# offline with SUMMIT_SKIP_INSTALL=1.
if [ "${SUMMIT_SKIP_INSTALL:-0}" != 1 ]; then
    xcrun devicectl device install app --device "$SUMMIT_DEVICE" "$APP" >/dev/null
    echo "installed $BUNDLE_ID"
fi

# Sends every model file of an engine's folder (gguf/ or mlx/) whose SHA-256 differs from what this Mac last
# sent to this phone; the record is kept in Bench/results/.
send_models() {
    folder=$1
    state="$RESULTS/.sent-$SUMMIT_DEVICE-$BUNDLE_ID.json"
    (cd "$MODELS" && find "$folder" -type f ! -name '.*' ! -name '*.partial') | sort > "$WORK/files.txt"
    python3 -I -c '
import hashlib, json, os, sys
models, state_path, listing = sys.argv[1:4]
try:
    sent = json.load(open(state_path))
except (OSError, ValueError):
    sent = {}
for relative in open(listing).read().split("\n"):
    if not relative:
        continue
    h = hashlib.sha256()
    with open(os.path.join(models, relative), "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    if sent.get(relative) != h.hexdigest():
        print(relative + "\t" + h.hexdigest())' "$MODELS" "$state" "$WORK/files.txt" > "$WORK/to-send.txt"
    while IFS="$(printf '\t')" read -r relative sha; do
        echo "copying $relative ($(du -h "$MODELS/$relative" | cut -f1))"
        xcrun devicectl device copy to --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
            --domain-identifier "$BUNDLE_ID" --source "$MODELS/$relative" \
            --destination "Documents/SummitCoreModels/$relative" >/dev/null
        python3 -I -c '
import json, sys
path, name, sha = sys.argv[1:4]
try:
    sent = json.load(open(path))
except (OSError, ValueError):
    sent = {}
sent[name] = sha
json.dump(sent, open(path, "w"), indent=1, sort_keys=True)' "$state" "$relative" "$sha"
    done < "$WORK/to-send.txt"
}

# SUMMIT_CONFIG=<summit-models.json> replaces the bundled config for this run (another MLX base, say).
CONFIG_ARGS=""
if [ -n "${SUMMIT_CONFIG:-}" ]; then
    CONFIG_NAME="config-$(shasum -a 256 "$SUMMIT_CONFIG" | cut -c1-12).json"
    xcrun devicectl device copy to --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "$SUMMIT_CONFIG" \
        --destination "Documents/SummitCoreModels/$CONFIG_NAME" >/dev/null
    CONFIG_ARGS="-config $CONFIG_NAME"
    echo "config: $SUMMIT_CONFIG as $CONFIG_NAME"
fi

FAILED=""
for ENGINE in $ENGINES; do
    case "$ENGINE" in
        llama.cpp) send_models gguf ;;
        mlx) send_models mlx ;;
        *) echo "unknown engine $ENGINE" >&2; exit 64 ;;
    esac
    OUTPUT="$ENGINE-$(date +%Y%m%d-%H%M%S).json"
    echo "running $ENGINE on the phone (report $OUTPUT)"
    xcrun devicectl device process launch --device "$SUMMIT_DEVICE" --terminate-existing --console \
        "$BUNDLE_ID" -- -summit-core-bench -engine "$ENGINE" -output "$OUTPUT" $CONFIG_ARGS ${SUMMIT_MODE:-} || true
    if ! xcrun devicectl device copy from --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "Documents/SummitCoreBench/$OUTPUT" \
        --destination "$RESULTS/$OUTPUT" >/dev/null; then
        echo "no report for $ENGINE: see the console output above (a crash, or iOS ending the app for memory)" >&2
        FAILED="$FAILED $ENGINE"
        continue
    fi
    if ! printf '%s' "${SUMMIT_MODE:-}" | grep -q -- -snapshot-check; then python3 -I "$BENCH/summarize.py" "$RESULTS/$OUTPUT"
    else python3 -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["engine"], "snapshot check:", r["identical"], "of", r["total"], "identical"); [print("  DIFF", x["role"], x["input"], repr(x["with_snapshot"][:80]), repr(x["fresh"][:80])) for x in r["rows"] if not x["identical"]]' "$RESULTS/$OUTPUT"; fi
done
test -z "$FAILED" || { echo "no report for:$FAILED" >&2; exit 1; }

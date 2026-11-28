#!/bin/sh
# Build the benchmark app, install it on the connected iPhone, copy the suite into the app's Documents, run
# each manifest in a fresh process, and copy the JSONL results back.
#
#   sh Benchmarks/run-iphone.sh <suite-dir> [manifest.json ...]     (default benchmark.json)
#
# The suite directory holds the manifests and every file they name. Unchanged files already on the phone are
# not copied again. Environment overrides: SUMMIT_DEVICE (devicectl identifier),
# SUMMIT_TEAM (signing team, default Z9GMQ54D7R), SUMMIT_BUNDLE_ID, SUMMIT_SKIP_BUILD=1, SUMMIT_RESULTS.
#
# The bundle id defaults to the SUMMIT app's own (app.summit.alpine): a free team may have only three of its
# apps on a device, so the benchmark shares the SUMMIT app's slot. Installing the SUMMIT app afterwards
# replaces the benchmark app; copy the results off first (this script does).
set -eu

SUITE=$(cd "${1:?usage: run-iphone.sh <suite-dir> [manifest.json ...]}" && pwd)
shift
MANIFESTS=${*:-benchmark.json}
PACKAGE=$(cd "$(dirname "$0")/.." && pwd)
BUNDLE_ID=${SUMMIT_BUNDLE_ID:-app.summit.alpine}
TEAM=${SUMMIT_TEAM:-Z9GMQ54D7R}
DERIVED=${SUMMIT_DERIVED_DATA:-$HOME/Library/Developer/Xcode/DerivedData/SummitEngineBench-cli}
APP="$DERIVED/Build/Products/Release-iphoneos/SummitEngineBench.app"
RESULTS=${SUMMIT_RESULTS:-$PACKAGE/Benchmarks/results}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/summit-iphone.XXXXXX")
trap 'rm -rf "$WORK"' EXIT

for MANIFEST in $MANIFESTS; do
    test -f "$SUITE/$MANIFEST" || { echo "missing $SUITE/$MANIFEST" >&2; exit 1; }
done
test -f "$PACKAGE/Vendor/llama.xcframework/Info.plist" || {
    echo "missing Vendor/llama.xcframework (see README: stage the b12359 XCFramework)" >&2; exit 1; }

# 1. The device: the first paired iPhone, unless SUMMIT_DEVICE names one.
if [ -z "${SUMMIT_DEVICE:-}" ]; then
    xcrun devicectl list devices --json-output "$WORK/devices.json" >/dev/null
    SUMMIT_DEVICE=$(python3 -I -c '
import json, sys
devices = json.load(open(sys.argv[1]))["result"]["devices"]
phones = [d for d in devices if d["hardwareProperties"].get("platform") == "iOS"
          and d["connectionProperties"].get("pairingState") == "paired"]
print(phones[0]["identifier"] if phones else "")' "$WORK/devices.json")
fi
test -n "$SUMMIT_DEVICE" || { echo "no paired iPhone found (xcrun devicectl list devices)" >&2; exit 1; }
echo "device: $SUMMIT_DEVICE"

# 2. Build. DerivedData stays outside the package: Xcode cannot load a local package that contains it.
if [ "${SUMMIT_SKIP_BUILD:-0}" != 1 ]; then
    (cd "$PACKAGE/Benchmarks/iOS" && xcodegen generate --quiet)
    xcodebuild -quiet -project "$PACKAGE/Benchmarks/iOS/SummitEngineBench.xcodeproj" -scheme SummitEngineBench \
        -configuration Release -destination 'generic/platform=iOS' -derivedDataPath "$DERIVED" \
        -packageCachePath "$DERIVED/package-cache" -allowProvisioningUpdates \
        DEVELOPMENT_TEAM="$TEAM" CODE_SIGN_STYLE=Automatic PRODUCT_BUNDLE_IDENTIFIER="$BUNDLE_ID" build
fi
# A cached package manifest from before the XCFramework was staged builds an app without llama.cpp.
test -d "$APP/Frameworks/llama.framework" || {
    echo "the app has no llama.framework: delete $DERIVED/package-cache and build again" >&2; exit 1; }

test "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$APP/Info.plist")" = "$BUNDLE_ID" || {
    echo "the built app is not $BUNDLE_ID: build again without SUMMIT_SKIP_BUILD" >&2; exit 1; }

# 3. Install (keeps the app's Documents from earlier runs).
xcrun devicectl device install app --device "$SUMMIT_DEVICE" "$APP" >/dev/null
echo "installed $BUNDLE_ID"

# 4. Copy the suite. Every LoRA GGUF has the same size, so a file is sent again when its SHA-256 differs from
# the copy this Mac last sent to this phone (recorded in the suite) or when the phone's size differs.
xcrun devicectl device info files --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
    --domain-identifier "$BUNDLE_ID" --subdirectory Documents/SummitBenchmark \
    --json-output "$WORK/remote.json" >/dev/null 2>&1 || echo '{}' > "$WORK/remote.json"
STATE="$SUITE/.sent-$SUMMIT_DEVICE-$BUNDLE_ID.json"
python3 -I -c '
import hashlib, json, os, sys
suite, remote_path, state_path = sys.argv[1:4]
try:
    files = json.load(open(remote_path))["result"]["files"]
except (KeyError, ValueError):
    files = []
remote = {}
for item in files:
    path = item.get("relativePath") or item.get("name") or ""
    remote[path.split("/")[-1]] = (item.get("metadata") or {}).get("size")
try:
    sent = json.load(open(state_path))
except (OSError, ValueError):
    sent = {}
def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()
for name in sorted(os.listdir(suite)):
    path = os.path.join(suite, name)
    if not os.path.isfile(path) or name.startswith(".") or name.endswith(".jsonl") and not name.startswith("cases-"):
        continue
    current = digest(path)
    if remote.get(name) != os.path.getsize(path) or sent.get(name) != current:
        print(name + "\t" + current)' "$SUITE" "$WORK/remote.json" "$STATE" > "$WORK/to-copy.txt"
while IFS="$(printf '\t')" read -r name sha; do
    echo "copying $name ($(du -h "$SUITE/$name" | cut -f1))"
    xcrun devicectl device copy to --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "$SUITE/$name" \
        --destination "Documents/SummitBenchmark/$name" >/dev/null
    python3 -I -c '
import json, sys
path, name, sha = sys.argv[1:4]
try:
    sent = json.load(open(path))
except (OSError, ValueError):
    sent = {}
sent[name] = sha
json.dump(sent, open(path, "w"), indent=1, sort_keys=True)' "$STATE" "$name" "$sha"
done < "$WORK/to-copy.txt"
# Manifests are small: always send the current ones.
for MANIFEST in $MANIFESTS; do
    xcrun devicectl device copy to --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "$SUITE/$MANIFEST" \
        --destination "Documents/SummitBenchmark/$MANIFEST" >/dev/null
done

# 5. Each manifest in a fresh process (a cold load each time); copy every result back and summarise it.
mkdir -p "$RESULTS"
FAILED=""
for MANIFEST in $MANIFESTS; do
    OUTPUT="${MANIFEST%.json}-$(date +%Y%m%d-%H%M%S).jsonl"
    echo "running $MANIFEST on the phone (output $OUTPUT)"
    # "--" keeps devicectl from reading the app's arguments as its own short options.
    xcrun devicectl device process launch --device "$SUMMIT_DEVICE" --terminate-existing --console \
        "$BUNDLE_ID" -- -summit-benchmark -summit-manifest "$MANIFEST" -summit-output "$OUTPUT" || true
    if ! xcrun devicectl device copy from --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "Documents/SummitBenchmark/$OUTPUT" \
        --destination "$RESULTS/$OUTPUT" >/dev/null; then
        echo "the app wrote no $OUTPUT: see its console output above (a crash, or iOS ending it for memory)" >&2
        FAILED="$FAILED $MANIFEST"
        continue
    fi
    INFO="${OUTPUT%.jsonl}.run-info.json"
    xcrun devicectl device copy from --device "$SUMMIT_DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "Documents/SummitBenchmark/$INFO" \
        --destination "$RESULTS/$INFO" >/dev/null 2>&1 || true
    echo "result: $RESULTS/$OUTPUT"
    test -f "$RESULTS/$INFO" && cat "$RESULTS/$INFO" && echo
    python3 -I "$PACKAGE/Benchmarks/summarize.py" "$RESULTS/$OUTPUT" --requests
done
test -z "$FAILED" || { echo "no result for:$FAILED" >&2; exit 1; }

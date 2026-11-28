#!/bin/sh
# Local check (branch app-summitcore): launch the installed Summit app with -summit-auto on the connected iPhone,
# wait for its log, and copy the log and the screen snapshots back.
#
#   sh ios/SummitAppConfig/run-auto.sh [llama.cpp|mlx] [results folder]
set -eu
ENGINE=${1:-llama.cpp}
OUT=${2:-$HOME/summit-bench/app-runs/$ENGINE-$(date +%Y%m%d-%H%M%S)}
DEVICE=${SUMMIT_DEVICE:-C4D7D2F1-902E-5CBB-9A0A-A95786886AF1}
BUNDLE_ID=app.summit.alpine
WORK=$(mktemp -d "${TMPDIR:-/tmp}/summit-auto.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"

echo "launching Summit with -summit-auto -engine $ENGINE"
xcrun devicectl device process launch --device "$DEVICE" --terminate-existing "$BUNDLE_ID" \
    -- -summit-auto -engine "$ENGINE" >/dev/null

# The app writes log.json last; wait for it (at most 10 minutes).
for _ in $(seq 1 120); do
    sleep 5
    if xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source Documents/SummitAppRun/log.json \
        --destination "$OUT/log.json" >/dev/null 2>&1; then
        break
    fi
done
test -f "$OUT/log.json" || { echo "no log after 10 minutes" >&2; exit 1; }

xcrun devicectl device info files --device "$DEVICE" --domain-type appDataContainer \
    --domain-identifier "$BUNDLE_ID" --subdirectory Documents/SummitAppRun --json-output "$WORK/files.json" >/dev/null
python3 -I -c '
import json, sys
for item in json.load(open(sys.argv[1]))["result"]["files"]:
    name = item.get("relativePath") or item.get("name")
    if name and name.endswith(".jpg"):
        print(name)' "$WORK/files.json" | while read -r name; do
    xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source "Documents/SummitAppRun/$name" --destination "$OUT/$name" >/dev/null
done
echo "results: $OUT"
ls "$OUT"

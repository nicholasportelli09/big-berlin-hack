#!/bin/sh
# Unattended check of the real app on a connected iPhone: (install,) launch Summit with -summit-auto (ten requests and
# three photos through the on-device backend, no permission prompts), wait until the run's log says "done", then copy
# the log and the screen snapshots back.
#
#   sh ios/run-auto.sh [results folder] [-spoken]          launch the installed app
#   SUMMIT_INSTALL=<Summit.app> sh ios/run-auto.sh ...      install that build first (needs Wi-Fi: a free team's app
#                                                            is verified online after every install)
#   SUMMIT_PHOTOS=<folder of .jpg>                          the photos to check (copied to Documents/SummitAppPhotos)
# -spoken: each request is spoken by the app's voice and heard by WhisperKit before the models see it.
set -eu
OUT=${1:-$HOME/summit-bench/app-runs/merge-$(date +%Y%m%d-%H%M%S)}
SPOKEN=${2:-}
DEVICE=${SUMMIT_DEVICE:-C4D7D2F1-902E-5CBB-9A0A-A95786886AF1}
BUNDLE_ID=app.summit.alpine
WORK=$(mktemp -d "${TMPDIR:-/tmp}/summit-auto.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"

if [ -n "${SUMMIT_INSTALL:-}" ]; then
    echo "installing $SUMMIT_INSTALL"
    xcrun devicectl device install app --device "$DEVICE" "$SUMMIT_INSTALL" >/dev/null
fi
if [ -n "${SUMMIT_PHOTOS:-}" ]; then
    for photo in "$SUMMIT_PHOTOS"/*.jpg; do
        xcrun devicectl device copy to --device "$DEVICE" --domain-type appDataContainer --domain-identifier "$BUNDLE_ID" \
            --source "$photo" --destination "Documents/SummitAppPhotos/$(basename "$photo")" >/dev/null
    done
fi

echo "launching Summit with -summit-auto $SPOKEN"
# shellcheck disable=SC2086
xcrun devicectl device process launch --device "$DEVICE" --terminate-existing "$BUNDLE_ID" -- -summit-auto $SPOKEN >/dev/null

# The app rewrites log.json after every step; wait for the "done" step (at most 20 minutes).
done=no
for _ in $(seq 1 240); do
    sleep 5
    if xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
        --domain-identifier "$BUNDLE_ID" --source Documents/SummitAppRun/log.json \
        --destination "$OUT/log.json" >/dev/null 2>&1 && grep -q '"step" : "done"' "$OUT/log.json"; then
        done=yes
        break
    fi
done
[ "$done" = yes ] || echo "warning: the run did not finish within 20 minutes; copying what is there" >&2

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

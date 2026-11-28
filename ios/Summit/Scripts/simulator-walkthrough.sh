#!/bin/sh
set -eu

# Usage: simulator-walkthrough.sh [simulator name or UDID] [test, e.g. SummitUITests/SummitFlowTests/testCameraHazardDrawsDetour]
#
# Runs the UI tests in the Simulator (demo position, bundled camera photo, scripted engine). Each step's
# screenshot is taken with `simctl io screenshot` (the test asks by writing out/simulator/<step>.request) and
# lands in out/simulator/<step>.png; the full log is out/walkthrough.log. Exit status is the test result.
app=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
device=${1:-"iPhone 16 Pro"}
only=${2:-SummitUITests}
# A name matches exactly or as the end of a simulator's name ("iPhone 16 Pro" finds "SUMMIT iPhone 16 Pro").
case $device in
    *-*-*-*-*) udid=$device ;;
    *) udid=$(xcrun simctl list devices available | grep -F "$device (" | head -n 1 | grep -oE '[0-9A-F-]{36}' || true) ;;
esac
test -n "$udid" || { echo "simulator-walkthrough: no available simulator named '$device'" >&2; exit 1; }
xcrun simctl boot "$udid" 2>/dev/null || true

shots="$app/out/simulator"
mkdir -p "$shots"
rm -f "$shots"/*.request
(
    while :; do
        for request in "$shots"/*.request; do
            [ -e "$request" ] || continue
            xcrun simctl io "$udid" screenshot "${request%.request}.png" >/dev/null 2>&1 || true
            rm -f "$request"
        done
        sleep 0.1
    done
) &
watcher=$!
trap 'kill $watcher 2>/dev/null || true' EXIT INT TERM

log="$app/out/walkthrough.log"
status=0
cd "$app"
TEST_RUNNER_SUMMIT_SCREENSHOT_DIR="$shots" xcodebuild test \
    -project Summit.xcodeproj -scheme Summit -configuration Debug \
    -destination "platform=iOS Simulator,id=$udid" -derivedDataPath "$app/build/simulator" \
    -parallel-testing-enabled NO -only-testing:"$only" > "$log" 2>&1 || status=$?
grep -E "Test Case .*(passed|failed)|error:|\*\* TEST" "$log" || true
exit $status

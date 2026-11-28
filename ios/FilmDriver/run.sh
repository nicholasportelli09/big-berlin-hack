#!/bin/sh
set -eu
# Usage: run.sh <output folder> <camera feed image>   (film plates of the team app; simulator only)
D=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
TEAM=/Users/aristeguillochet/orca/workspaces/big-berlin-hack/team-app
U=7C89AA1B-607E-4434-9762-2328DC43A4EB
mkdir -p "$1"
OUT=$(cd "$1" && pwd)
PHOTO=$2
test -f "$PHOTO"
xcrun simctl boot "$U" 2>/dev/null || true
xcodebuild -project "$TEAM/ios/Summit.xcodeproj" -scheme Summit -configuration Debug \
    -destination "platform=iOS Simulator,id=$U" -derivedDataPath "$TEAM/ios/build/sim" build > "$D/team-build.log" 2>&1
xcrun simctl terminate "$U" app.summit.alpine 2>/dev/null || true
xcrun simctl install "$U" "$TEAM/ios/build/sim/Build/Products/Debug-iphonesimulator/Summit.app"
xcrun simctl privacy "$U" grant location app.summit.alpine 2>/dev/null || true
xcrun simctl location "$U" set 45.9908,7.70683
xcrun simctl status_bar "$U" override --time 16:47 --dataNetwork hide --wifiMode failed --wifiBars 0 \
    --cellularMode failed --cellularBars 0 --operatorName "No Service" --batteryState discharging --batteryLevel 100
rm -f "$OUT"/*.request
(
    recorder=
    while :; do
        for request in "$OUT"/*.request; do
            [ -e "$request" ] || continue
            name=$(basename "$request" .request)
            case $name in
                record-start)
                    # Re-applied here: the app is up, so nothing resets it between the plates.
                    xcrun simctl status_bar "$U" override --time 16:47 --dataNetwork hide --wifiMode failed \
                        --wifiBars 0 --cellularMode failed --cellularBars 0 --operatorName "No Service" \
                        --batteryState discharging --batteryLevel 100 >/dev/null 2>&1 || true
                    sleep 1
                    xcrun simctl io "$U" recordVideo --codec=h264 --force "$OUT/hero.mp4" >/dev/null 2>&1 &
                    recorder=$!
                    sleep 1.5 ;;
                record-stop)
                    if [ -n "$recorder" ]; then kill -INT "$recorder" 2>/dev/null || true; wait "$recorder" || true; fi
                    recorder= ;;
                *) xcrun simctl io "$U" screenshot "$OUT/$name.png" >/dev/null 2>&1 || true ;;
            esac
            rm -f "$request"
        done
        sleep 0.1
    done
) &
watcher=$!
trap 'kill $watcher 2>/dev/null || true; xcrun simctl status_bar "$U" clear' EXIT INT TERM
(cd "$D" && xcodegen generate --quiet)
status=0
TEST_RUNNER_FILM_OUT="$OUT" TEST_RUNNER_FILM_CAMERA_PHOTO="$PHOTO" TEST_RUNNER_FILM_CHECK_SECONDS=4 \
    xcodebuild test -project "$D/FilmDriver.xcodeproj" -scheme FilmDriverHost \
    -destination "platform=iOS Simulator,id=$U" -derivedDataPath "$D/dd" -parallel-testing-enabled NO \
    > "$D/test.log" 2>&1 || status=$?
grep -E "Test Case .*(passed|failed)|error:|\*\* TEST" "$D/test.log" || true
exit $status

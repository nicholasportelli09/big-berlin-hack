#!/bin/sh
set -eu

# Usage: film-plates.sh <camera feed image> <output folder> [simulator name or UDID]
#
# Plates for the launch film from the real app in the Simulator (UI test testFilmPlates, launched with
# -summit-film, so no demo-only labels): a-home, b-camera, c-checking, d-result, e-detour as native-resolution
# PNGs, and hero.mp4, the same flow a -> e at a natural pace with tap ripples. The status bar reads 16:47, no
# Wi-Fi, no service, full battery (the Simulator always draws a Wi-Fi glyph, dimmed here, and shows no
# operator name on a Dynamic Island phone); it is restored afterwards. The camera shows <camera feed image>.
app=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
photo=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
test -f "$photo" || { echo "film-plates: no image at $photo" >&2; exit 1; }
mkdir -p "$2"
out=$(cd "$2" && pwd)
device=${3:-"iPhone 16 Pro"}
case $device in
    *-*-*-*-*) udid=$device ;;
    *) udid=$(xcrun simctl list devices available | grep -F "$device (" | head -n 1 | grep -oE '[0-9A-F-]{36}' || true) ;;
esac
test -n "$udid" || { echo "film-plates: no available simulator named '$device'" >&2; exit 1; }
xcrun simctl boot "$udid" 2>/dev/null || true

xcrun simctl status_bar "$udid" override --time 16:47 --dataNetwork hide --wifiMode failed --wifiBars 0 \
    --cellularMode failed --cellularBars 0 --operatorName "No Service" --batteryState discharging --batteryLevel 100
rm -f "$out"/*.request
(
    recorder=
    while :; do
        for request in "$out"/*.request; do
            [ -e "$request" ] || continue
            name=$(basename "$request" .request)
            case $name in
                record-start)
                    xcrun simctl io "$udid" recordVideo --codec=h264 --force "$out/hero.mp4" >/dev/null 2>&1 &
                    recorder=$!
                    sleep 1.5 ;;
                record-stop)
                    if [ -n "$recorder" ]; then kill -INT "$recorder" 2>/dev/null || true; wait "$recorder" || true; fi
                    recorder= ;;
                *) xcrun simctl io "$udid" screenshot "$out/$name.png" >/dev/null 2>&1 || true ;;
            esac
            rm -f "$request"
        done
        sleep 0.1
    done
) &
watcher=$!
trap 'kill $watcher 2>/dev/null || true; xcrun simctl status_bar "$udid" clear' EXIT INT TERM

mkdir -p "$app/out"; log="$app/out/film-plates.log"
status=0
cd "$app"
TEST_RUNNER_SUMMIT_SCREENSHOT_DIR="$out" TEST_RUNNER_SUMMIT_FILM_PHOTO="$photo" TEST_RUNNER_SUMMIT_FILM_TAPS=1 \
    xcodebuild test -project Summit.xcodeproj -scheme Summit -configuration Debug \
    -destination "platform=iOS Simulator,id=$udid" -derivedDataPath "$app/build/simulator" \
    -parallel-testing-enabled NO -only-testing:SummitUITests/SummitFlowTests/testFilmPlates > "$log" 2>&1 || status=$?
grep -E "Test Case .*(passed|failed|skipped)|error:|\*\* TEST" "$log" || true
exit $status

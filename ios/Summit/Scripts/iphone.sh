#!/bin/sh
set -eu

# Usage:
#   iphone.sh build                       signed Release build for any iPhone; needs no phone: build/device/Summit.xcarchive
#   iphone.sh install [device]            installs that build on the phone
#   iphone.sh launch [device] [args...]   starts it, e.g. `iphone.sh launch "" -summit-demo` (empty device = default)
#   iphone.sh run [device] [args...]      build, install and launch in one step
#   iphone.sh models <folder> [device]    copies model-stacks.json and the GGUFs it names into the app's
#                                         Documents/Models (only files whose size differs); needs the app installed
#
# Signing is automatic with the Apple Development identity already in this Mac's keychain; the team is read from
# that certificate (override: SUMMIT_TEAM=XXXXXXXXXX). Nothing here signs in to an Apple ID. A free personal team's
# profile lasts 7 days: run `build` again after it expires.
# Device: a name, UDID or identifier from `xcrun devicectl list devices`; default: the only paired iPhone.
# SUMMIT_MODEL_DIR=/path/to/models (with model-stacks.json) bundles the models into the build instead; the app
# looks in Documents/Models, then Documents/SummitBenchmark (the engine benchmark's files), then the bundle.
# On-device models need the engine package: SUMMIT_ENGINE_PACKAGE=/path/to/SummitEngine links it into `build`
# (e.g. the ios-engine worktree's ios/SummitEngine); without it the app runs the scripted DemoEngine.

app=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
archive="$app/build/device/Summit.xcarchive"
bundle="$archive/Products/Applications/Summit.app"
command=${1:-}
[ $# -gt 0 ] && shift

team() {
    if [ -n "${SUMMIT_TEAM:-}" ]; then echo "$SUMMIT_TEAM"; return; fi
    security find-certificate -a -c "Apple Development" -p 2>/dev/null | openssl x509 -noout -subject 2>/dev/null \
        | sed -n 's/.*OU *= *\([A-Z0-9]\{10\}\).*/\1/p' | head -n 1
}

device() {
    if [ -n "${1:-}" ]; then echo "$1"; return; fi
    list=$(mktemp)
    xcrun devicectl list devices --json-output "$list" >/dev/null 2>&1 || true
    found=$(python3 -I - "$list" <<'EOF'
import json, sys
devices = json.load(open(sys.argv[1]))["result"]["devices"]
phones = [d["identifier"] for d in devices
          if d.get("hardwareProperties", {}).get("deviceType") == "iPhone"
          and d.get("connectionProperties", {}).get("pairingState") == "paired"]
print(phones[0] if len(phones) == 1 else "")
EOF
)
    rm -f "$list"
    test -n "$found" || { echo "iphone.sh: no single paired iPhone; pass its name or identifier" >&2; exit 1; }
    echo "$found"
}

build() {
    signing_team=$(team)
    test -n "$signing_team" || { echo "iphone.sh: no Apple Development certificate in the keychain" >&2; exit 1; }
    mkdir -p "$app/build/device"
    project="$app/Summit.xcodeproj"
    if [ -n "${SUMMIT_ENGINE_PACKAGE:-}" ]; then
        package=$(cd "$SUMMIT_ENGINE_PACKAGE" && pwd)
        test -f "$package/Package.swift" || { echo "iphone.sh: no Package.swift in $package" >&2; exit 1; }
        # A throwaway spec (gitignored) so Summit.xcodeproj stays the Simulator project.
        cat > "$app/.device-engine.yml" <<EOF
include:
  - project.yml
name: SummitDevice
packages:
  SummitEngine:
    path: $package
targets:
  Summit:
    dependencies:
      - package: SummitEngine
        product: SummitEngine
EOF
        (cd "$app" && xcodegen generate --quiet --spec .device-engine.yml)
        project="$app/SummitDevice.xcodeproj"
        echo "Linking SummitEngine from $package"
    fi
    echo "Signing with team $signing_team; log: build/device/archive.log"
    xcodebuild archive -project "$project" -scheme Summit -configuration Release \
        -destination 'generic/platform=iOS' -archivePath "$archive" -derivedDataPath "$app/build/device/dd" \
        -allowProvisioningUpdates DEVELOPMENT_TEAM="$signing_team" CODE_SIGN_STYLE=Automatic \
        > "$app/build/device/archive.log" 2>&1 || { grep -E "error:" "$app/build/device/archive.log" >&2; exit 1; }
    codesign --verify --deep --strict "$bundle"
    if [ -n "${SUMMIT_ENGINE_PACKAGE:-}" ]; then
        test -d "$bundle/Frameworks/llama.framework" || {
            echo "iphone.sh: the build has no llama.framework; is Vendor/llama.xcframework staged in the package?" >&2; exit 1; }
    fi
    echo "Signed: $bundle"
}

case $command in
    build) build ;;
    install)
        test -d "$bundle" || { echo "iphone.sh: run 'iphone.sh build' first" >&2; exit 1; }
        xcrun devicectl device install app --device "$(device "${1:-}")" "$bundle" ;;
    launch)
        target=$(device "${1:-}")
        [ $# -gt 0 ] && shift
        xcrun devicectl device process launch --device "$target" --terminate-existing app.summit.alpine "$@" ;;
    run)
        target=$(device "${1:-}")
        [ $# -gt 0 ] && shift
        build
        xcrun devicectl device install app --device "$target" "$bundle"
        xcrun devicectl device process launch --device "$target" --terminate-existing app.summit.alpine "$@" ;;
    models)
        folder=$(cd "${1:?usage: iphone.sh models <folder> [device]}" && pwd)
        test -f "$folder/model-stacks.json" || { echo "iphone.sh: $folder has no model-stacks.json" >&2; exit 1; }
        target=$(device "${2:-}")
        remote=$(mktemp)
        xcrun devicectl device info files --device "$target" --domain-type appDataContainer \
            --domain-identifier app.summit.alpine --subdirectory Documents/Models \
            --json-output "$remote" >/dev/null 2>&1 || echo '{}' > "$remote"
        python3 -I - "$folder" "$remote" <<'EOF' | while IFS= read -r name; do
import json, os, sys
folder, remote_path = sys.argv[1:3]
try:
    files = json.load(open(remote_path))["result"]["files"]
except (KeyError, ValueError):
    files = []
sizes = {(f.get("relativePath") or f.get("name") or "").split("/")[-1]: (f.get("metadata") or {}).get("size")
         for f in files}
for name in sorted(os.listdir(folder)):
    path = os.path.join(folder, name)
    if os.path.isfile(path) and not name.startswith(".") and sizes.get(name) != os.path.getsize(path):
        print(name)
EOF
            echo "copying $name ($(du -h "$folder/$name" | cut -f1))"
            xcrun devicectl device copy to --device "$target" --domain-type appDataContainer \
                --domain-identifier app.summit.alpine --source "$folder/$name" \
                --destination "Documents/Models/$name" >/dev/null
        done
        rm -f "$remote" ;;
    *) sed -n '4,18p' "$0"; exit 64 ;;
esac

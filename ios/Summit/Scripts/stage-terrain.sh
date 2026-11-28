#!/bin/sh
set -eu

# Usage: stage-terrain.sh /path/to/terrain /path/to/esbuild [terrain-commit]
#
# Builds the terrain page (terrain/ on claude/project-thread-1ksvzn, PR #6) into Resources/TerrainWeb as one
# classic script, one stylesheet and the fonts, so the app serves it offline through summit://terrain/.
# The terrain checkout needs its dependencies at the lockfile versions (three 0.187.0, camera-controls 3.1.2);
# the script stops if they differ. Resources/TerrainWeb/SOURCE.txt records what the bundle was built from.
terrain=$(cd "$1" && pwd)
esbuild=$2
commit=${3:-unknown}
app=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

test -f "$terrain/index.html"
test -f "$terrain/src/main.js"

version() { sed -n 's/^  "version": "\(.*\)",$/\1/p' "$1" | head -n 1; }
locked() { grep -A 1 "\"node_modules/$1\": {" "$terrain/package-lock.json" | sed -n 's/.*"version": "\(.*\)",/\1/p'; }
for package in three camera-controls; do
    installed=$(version "$terrain/node_modules/$package/package.json")
    expected=$(locked "$package")
    if [ "$installed" != "$expected" ]; then
        echo "stage-terrain: $package is $installed, the terrain lockfile wants $expected" >&2
        exit 1
    fi
done

# The film uses the strongest cyan for the primary line and amber for the estimated marker.
# Apply those app-specific colors in a disposable copy of the terrain sources; stop if a pattern no longer matches.
cp -R "$terrain/src" "$stage/src"
ln -s "$terrain/node_modules" "$stage/node_modules"
recolor() {
    sed -i '' "$2" "$1"
    grep -qF "$3" "$1" || { echo "stage-terrain: '$3' missing from $1; the terrain source changed" >&2; exit 1; }
}
recolor "$stage/src/summit.js" "s/\['#ffffff', '#4cc9ff', '#c86bff'\]/['#7fe3ff', '#ffffff', '#c86bff']/" \
    "['#7fe3ff', '#ffffff', '#c86bff']"
recolor "$stage/src/markers.js" "s/color: 0xff3b30, transparent: true/color: 0xffad4a, transparent: true/" \
    "color: 0xffad4a, transparent: true"
recolor "$stage/src/markers.js" "s/bg: '#c81e14', warn: true/bg: '#8d4d14', warn: true/" \
    "bg: '#8d4d14', warn: true"

mkdir "$stage/web"
"$esbuild" "$stage/src/main.js" --bundle --minify --format=iife --target=safari18 \
    --legal-comments=linked --outfile="$stage/web/terrain.js" \
    --loader:.woff2=file --asset-names='fonts/[name]'

sed -e 's|</head>|<link rel="stylesheet" href="./terrain.css" /></head>|' \
    -e 's|<script type="module" src="./src/main.js"></script>|<script defer src="./terrain.js"></script>|' \
    "$terrain/index.html" > "$stage/web/index.html"
grep -qF '<script defer src="./terrain.js"></script>' "$stage/web/index.html"
cp "$terrain/src/ui/fonts/OFL.txt" "$stage/web/fonts/OFL.txt"

cat > "$stage/web/SOURCE.txt" <<EOF
Built by ios/Summit/Scripts/stage-terrain.sh; do not edit by hand.
terrain: $commit
three: $(version "$terrain/node_modules/three/package.json")
camera-controls: $(version "$terrain/node_modules/camera-controls/package.json")
esbuild: $("$esbuild" --version)
app colours: primary route #7fe3ff, possible-hazard marker #ffad4a with label #8d4d14
EOF

mkdir -p "$app/Resources/TerrainWeb"
/usr/bin/rsync -a --delete "$stage/web/" "$app/Resources/TerrainWeb/"

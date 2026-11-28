#!/bin/sh
set -eu

# Usage: stage-terrain.sh /path/to/terrain /path/to/esbuild
# The terrain checkout must already have its dependencies installed.
terrain=$(cd "$1" && pwd)
esbuild=$2
app=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

test -f "$terrain/index.html"
test -f "$terrain/src/main.js"

# The film uses the strongest cyan for the primary line and amber for the estimated marker.
# Apply those app-specific colors in a disposable copy of the terrain sources.
cp -R "$terrain/src" "$stage/src"
ln -s "$terrain/node_modules" "$stage/node_modules"
sed -i '' "s/\['#ffffff', '#4cc9ff', '#c86bff'\]/['#7fe3ff', '#ffffff', '#c86bff']/" "$stage/src/summit.js"
sed -i '' "s/color: 0xff3b30, transparent: true/color: 0xffad4a, transparent: true/;s/bg: '#c81e14', warn: true/bg: '#8d4d14', warn: true/" "$stage/src/markers.js"

mkdir "$stage/web"
"$esbuild" "$stage/src/main.js" --bundle --minify --format=iife --target=safari18 \
    --legal-comments=linked --outfile="$stage/web/terrain.js" \
    --loader:.woff2=file --asset-names='fonts/[name]'

sed -e 's|</head>|<link rel="stylesheet" href="./terrain.css" /></head>|' \
    -e 's|<script type="module" src="./src/main.js"></script>|<script defer src="./terrain.js"></script>|' \
    "$terrain/index.html" > "$stage/web/index.html"
cp "$terrain/src/ui/fonts/OFL.txt" "$stage/web/fonts/OFL.txt"

mkdir -p "$app/Resources/TerrainWeb"
/usr/bin/rsync -a --delete "$stage/web/" "$app/Resources/TerrainWeb/"

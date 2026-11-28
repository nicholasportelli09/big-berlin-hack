#!/bin/sh
# SUMMIT film: string the 3D playblasts of the given shots into one review reel (1280x720, 24 fps, H.264).
# Usage: sh film/scripts/comp/reel.sh OUT.mp4 01 08 10 [...]   (reads ~/summit-assets/film/renders/blocking/shot-XX)
# Each shot plays its frames as is; shots without frames are skipped (listed on stderr).
set -e
OUT=$1; shift
B=$HOME/summit-assets/film/renders/blocking
TMP=$(mktemp -d)
LIST=$TMP/list.txt
: > "$LIST"
for s in "$@"; do
  d=$B/shot-$s
  n=$(ls "$d" 2>/dev/null | grep -cE '\.(png|jpg)$' || true)
  if [ "$n" -eq 0 ]; then echo "skip shot $s (no frames)" >&2; continue; fi
  ext=png; ls "$d"/0001.png >/dev/null 2>&1 || ext=jpg
  ffmpeg -nostdin -loglevel error -framerate 24 -i "$d/%04d.$ext" \
    -vf "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1" \
    -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -y "$TMP/shot-$s.mp4"
  echo "file '$TMP/shot-$s.mp4'" >> "$LIST"
  echo "shot $s: $n frames" >&2
done
ffmpeg -nostdin -loglevel error -f concat -safe 0 -i "$LIST" -c copy -movflags +faststart -y "$OUT"
rm -rf "$TMP"
echo "wrote $OUT"

#!/bin/sh
# tools/final.sh <name>: capture at 4K, 4K master, 1080p copy, checks.
set -e
[ -n "$NOCAP" ] || sh capture/all.sh 3 | grep -E "width|rror"
CRF=15 sh tools/render.sh "$1-4k" 2 | tail -1
ffmpeg -v error -y -i "out/$1-4k.mp4" -vf scale=1920:1080:flags=lanczos -c:v libx264 -preset slow -crf 15 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a copy -movflags +faststart "out/$1-1080.mp4"
python3 -I tools/check.py "out/$1-1080.mp4"
python3 -I ~/.claude/skills/saas-launch-video/scripts/flow.py "out/$1-1080.mp4"
MIX_TIMELINE=./sound.mjs MIX_STEMS=out/summit python3 -I tools/sync.py "out/$1-1080.mp4" | grep -E "offset \(|over 2|no sound"

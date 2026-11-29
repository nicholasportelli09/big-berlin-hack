#!/bin/sh
# sh tools/cut.sh 30|50 : choose which cut the timeline, capture, sound and render build.
[ "$1" = 30 ] || [ "$1" = 50 ] || { echo "usage: cut.sh 30|50"; exit 1; }
echo "export const CUT = $1; // which cut is built: 50 or 30 (tools/cut.sh writes this)" > cut.mjs
sh tools/music.sh >/dev/null

#!/bin/sh
# SUMMIT film: promote a reviewed cloud render into the cut (renders/cloud/shot-XX -> renders/final/shot-XX).
# Usage: sh film/scripts/comp/promote.sh 08 [10 ...]   Checks the frame count first; the old final is kept as .prev.
set -e
A=$HOME/summit-assets/film/renders
for s in "$@"; do
  case $s in 01) n=36;; 02) n=24;; 03) n=36;; 04) n=48;; 05) n=36;; 06) n=36;; 07) n=36;; 08) n=96;;
             09) n=48;; 10) n=60;; 11) n=72;; 12) n=48;; 13) n=84;; 14) n=60;; *) echo "unknown shot $s"; exit 1;; esac
  src=$A/cloud/shot-$s; dst=$A/final/shot-$s
  c=$(ls "$src" 2>/dev/null | grep -cE '\.(png|jpg)$' || true)
  if [ "$c" -lt "$n" ]; then echo "shot $s: only $c of $n frames in $src, not promoted"; continue; fi
  mkdir -p "$A/final"
  [ -d "$dst" ] && { rm -rf "$dst.prev"; mv "$dst" "$dst.prev"; }
  mkdir -p "$dst"
  for f in "$src"/*.png "$src"/*.jpg; do [ -f "$f" ] && cp -p "$f" "$dst/"; done
  echo "shot $s: promoted $c frames -> $dst"
done

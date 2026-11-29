#!/bin/sh
# tools/web.sh <4k master> : web versions for site/ (4K, 1080p, 720p; H.264, fast start). Vercel takes files up to 100 MB.
set -e
S=$1; C="-pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart -c:a aac -b:a 192k"
ffmpeg -v error -y -i "$S" -vf scale=1920:1080:flags=lanczos -c:v libx264 -preset medium -crf 21 -maxrate 9M -bufsize 18M $C site/summit-1080.mp4
ffmpeg -v error -y -i "$S" -vf scale=1280:720:flags=lanczos -c:v libx264 -preset medium -crf 23 -maxrate 4M -bufsize 8M $C site/summit-720.mp4
ls -la site/*.mp4
ffmpeg -v error -y -i "$S" -c:v libx264 -preset fast -crf 22 -maxrate 14M -bufsize 28M $C site/summit-2160.mp4
ls -la site/*.mp4

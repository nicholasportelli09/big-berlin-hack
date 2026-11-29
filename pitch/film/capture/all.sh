#!/bin/sh
# Both takes: the wide map at 2560 x 1440 (dsf 2 on 1280 x 720; at 3840 the page's photo sharpening turns shadowed
# rock black, see CAPTURE.md) and the phone at its native 3x (1206 x 2622).
# Run from pitch/film/. One browser at a time.
set -e
D=${1:-3}; W=${2:-2}
(cd ../../terrain && npx vite build --config ../pitch/film/capture/vite.config.mjs >/dev/null 2>&1)
mkdir -p footage/page/data && cp ../../terrain/dist/data/slf_* footage/page/data/   # the newest bulletin fetched (data/fetch_slf.py)
rm -rf footage/wide footage/phone
node capture/take.mjs wide $W wide 212 1136
node capture/take.mjs phone $D phone 320 1300
node capture/take.mjs phone $D phone 1560 1800
node tools/track.mjs

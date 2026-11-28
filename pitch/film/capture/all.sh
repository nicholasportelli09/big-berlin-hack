#!/bin/sh
# The whole map take at 4K (dsf 3 on 1280 x 720). Run from pitch/film/.
set -e
D=${1:-3}
(cd ../../terrain && npx vite build --config ../pitch/film/capture/vite.config.mjs >/dev/null 2>&1)
cp ../../terrain/dist/data/slf_* footage/page/ 2>/dev/null || true
node capture/take.mjs $D map 206 1320
node capture/take.mjs $D map 1509 1800
node tools/track.mjs

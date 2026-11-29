#!/bin/sh
# Both takes of the cut that cut.mjs names: the wide map at 2560 x 1440 (dsf 2 on 1280 x 720; at 3840 the page's photo
# sharpening turns shadowed rock black, see CAPTURE.md) and the phone at its native 3x (1206 x 2622).
# Run from pitch/film/. One browser at a time. Frame ranges come from the timeline.
set -e
D=${1:-3}; W=${2:-2}
(cd ../../terrain && npx vite build --config ../pitch/film/capture/vite.config.mjs >/dev/null 2>&1)
mkdir -p footage/page/data && cp ../../terrain/dist/data/slf_* footage/page/data/   # the newest bulletin fetched (data/fetch_slf.py)
eval $(node -e "import('./timeline.mjs').then(T=>console.log('C='+T.CUT+' W0='+(T.EV.open-14)+' W1='+(T.EV.sos+24)+' P0='+(T.EV.phoneIn-20)+' P1='+(T.EV.arch+12)+' E0='+(T.EV.end-15)+' N='+T.FRAMES))")
node capture/take.mjs wide $W wide-$C $W0 $W1
node capture/take.mjs phone $D phone-$C $P0 $P1
node capture/take.mjs phone $D phone-$C $E0 $N

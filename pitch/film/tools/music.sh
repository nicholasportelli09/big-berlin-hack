#!/bin/sh
# "Life's a Movie" (Arulo, Mixkit) 105.00 BPM, first beat 0.010 s. Track bars (0-based, loudness measured bar by bar,
# PROGRESS.md): 16-19 break and build, 20-27 the drop, 28-29 dip, 30-35 the middle, 36-40 loudest.
# 50 s cut, 120 BPM, 25 bars: track 16-27 (break under the pain, the drop on the title at beat 16), 30-35 (the middle),
#   28-29 (the track's own dip under the emergency, beats 72-80), 36-40 (loudest, architecture and end). Three splices.
# 30 s cut, 128 BPM, 16 bars: track 17-29 (the drop on the title at beat 12, the dip under the emergency, beats 44-52),
#   36-38 (loudest, architecture and end). One splice. All splices on downbeats.
set -e
SRC=music/lifes-a-movie.mp3
CUT=$(node -e "import('./timeline.mjs').then(T=>console.log(T.CUT))")
B=$(python3 -c "print(60/105)"); F=0.02
seg() { python3 -c "print(0.010+$1*4*$B)"; }
dur() { python3 -c "print($1*4*$B+$F)"; }
if [ "$CUT" = 50 ]; then
ffmpeg -v error -y -ss $(seg 16) -t $(dur 12) -i $SRC -ss $(seg 30) -t $(dur 6) -i $SRC -ss $(seg 28) -t $(dur 2) -i $SRC -ss $(seg 36) -t $(python3 -c "print(5*4*$B+1.5)") -i $SRC -filter_complex \
 "[0][1]acrossfade=d=$F:c1=qsin:c2=qsin[a];[a][2]acrossfade=d=$F:c1=qsin:c2=qsin[b];[b][3]acrossfade=d=$F:c1=qsin:c2=qsin,atempo=1.1428571,aresample=48000" -t 50.3 -ac 2 music/bed.wav
else
ffmpeg -v error -y -ss $(seg 17) -t $(dur 13) -i $SRC -ss $(seg 36) -t $(python3 -c "print(3*4*$B+1.5)") -i $SRC -filter_complex \
 "[0][1]acrossfade=d=$F:c1=qsin:c2=qsin,atempo=1.2190476,aresample=48000" -t 30.3 -ac 2 music/bed.wav
fi
ffprobe -v error -show_entries format=duration -of csv=p=0 music/bed.wav

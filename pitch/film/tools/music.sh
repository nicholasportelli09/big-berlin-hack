#!/bin/sh
# "Life's a Movie" (Arulo, Mixkit) 105.00 BPM, first beat 0.010 s -> 120 BPM for the film (100 beats = 25 bars = 50.0 s).
# Track bars (0-based, loudness measured bar by bar, PROGRESS.md): 16-19 break and build, 20-27 the drop, 28-29 dip,
# 30-35 the middle, 36-40 loudest. Film bars:
#   0-3   = track 16-19  the break under the pain, the build into the title
#   4-11  = track 20-27  the drop on the title (beat 16), through fly, slope, avalanche
#   12-17 = track 30-35  the middle under trails, ridge, route, ground, photo
#   18-19 = track 28-29  the track's own dip and near-silence under the emergency (beats 72-80)
#   20-24 = track 36-40  its loudest bars under the architecture and the end
# Three splices, each on a downbeat.
set -e
SRC=music/lifes-a-movie.mp3
B=$(python3 -c "print(60/105)"); F=0.02
seg() { python3 -c "print(0.010+$1*4*$B)"; }
dur() { python3 -c "print($1*4*$B+$F)"; }
ffmpeg -v error -y -ss $(seg 16) -t $(dur 12) -i $SRC -ss $(seg 30) -t $(dur 6) -i $SRC -ss $(seg 28) -t $(dur 2) -i $SRC -ss $(seg 36) -t $(python3 -c "print(5*4*$B+1.5)") -i $SRC -filter_complex \
 "[0][1]acrossfade=d=$F:c1=qsin:c2=qsin[a];[a][2]acrossfade=d=$F:c1=qsin:c2=qsin[b];[b][3]acrossfade=d=$F:c1=qsin:c2=qsin,atempo=1.1428571,aresample=48000" -t 50.3 -ac 2 music/bed.wav
ffprobe -v error -show_entries format=duration -of csv=p=0 music/bed.wav

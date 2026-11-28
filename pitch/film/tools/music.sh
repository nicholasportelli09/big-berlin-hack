#!/bin/sh
# "Life's a Movie" (Arulo, Mixkit) 105.00 BPM, first beat 0.010 s -> 112 BPM for the film. Track bars (0-based):
# film beats 0..49 = track from bar 17.75 (so bar 20's lift lands on the burst, beat 9, and the bar 28 dip under the
# red cut, beat 41); beats 49..56 = the track's loudest bars, from bar 36. One splice, on a downbeat.
set -e
SRC=music/lifes-a-movie.mp3
B=$(python3 -c "print(60/105)")
A=$(python3 -c "print(0.010+17.75*4*$B)"); AD=$(python3 -c "print(49*$B)")
C=$(python3 -c "print(0.010+36*4*$B)"); CD=$(python3 -c "print(7*$B+0.6)")
FADE=0.02
ffmpeg -v error -y -ss $A -t $(python3 -c "print($AD+$FADE)") -i $SRC -ss $(python3 -c "print($C)") -t $CD -i $SRC -filter_complex \
 "[0][1]acrossfade=d=$FADE:c1=qsin:c2=qsin,atempo=1.0666667,aresample=48000" -t 30.2 -ac 2 music/bed.wav
ffprobe -v error -show_entries format=duration -of csv=p=0 music/bed.wav

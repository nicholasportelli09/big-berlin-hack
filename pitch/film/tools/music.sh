#!/bin/sh
# "Life's a Movie" (Arulo, Mixkit) 105.00 BPM, first beat 0.010 s -> 128 BPM for the film (64 beats = 30.0 s).
# Track bars (0-based, measured loudness in PROGRESS.md): 18-19 break and build, 20-27 the drop, 28-29 dip, 36-39 loudest.
# Film beats 0..48 = track bars 18..29, so the drop lands on the title (beat 8) and the dip sits under the red shot
# (beats 40..48); beats 48..64 = bars 36..39, the loudest, under the stack and the end card. One splice, on a downbeat.
set -e
SRC=music/lifes-a-movie.mp3
B=$(python3 -c "print(60/105)")
A=$(python3 -c "print(0.010+18*4*$B)"); AD=$(python3 -c "print(48*$B)")
C=$(python3 -c "print(0.010+36*4*$B)"); CD=$(python3 -c "print(16*$B+1.2)")
FADE=0.02
ffmpeg -v error -y -ss $A -t $(python3 -c "print($AD+$FADE)") -i $SRC -ss $(python3 -c "print($C)") -t $CD -i $SRC -filter_complex \
 "[0][1]acrossfade=d=$FADE:c1=qsin:c2=qsin,atempo=1.2190476,aresample=48000" -t 30.3 -ac 2 music/bed.wav
ffprobe -v error -show_entries format=duration -of csv=p=0 music/bed.wav

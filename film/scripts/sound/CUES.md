# SUMMIT launch film: sound cue sheet (mix v1)

30.000 s, 24 fps, 720 frames. Music, SFX, wind and UI tones, mixed to the fixed picture timings.
Sources are the licensed Epidemic Sound files in `~/summit-assets/film/sound/epidemic/`. Some tones,
ticks, breaths, rustle and sub weight are synthesized in numpy.

## Rebuild (one command, about 8 s)

```sh
BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
$BP -I film/scripts/sound/mix.py            # mix + stems + loudness check + PNG + review mux
$BP -I film/scripts/sound/mix.py --quick    # mix + stems + loudness only
```

Run it from the worktree root. It prints the cue report (film time, frame, source and offset, gain), the
master's gain reduction, a stem null test, per-shot loudness and ffmpeg's loudnorm and ebur128 numbers.
Decodes are cached in `~/summit-assets/film/sound/cache/48k/` and rebuild when a source changes.

| Output | Path |
| --- | --- |
| Mix (48 kHz, 24-bit stereo, 1,440,000 samples) | `~/summit-assets/film/sound/mix/summit-mix-v1.wav` |
| Stems (sum to the mix, null test -124 dBFS) | `~/summit-assets/film/sound/mix/summit-mix-v1-stem-{music,sfx,wind,ui}.wav` |
| Waveform, loudness lanes and spectrogram with shot cuts | `~/summit-assets/film/previews/sound/summit-mix-v1.png` |
| Review mux (v2 picture stream-copied, AAC 320k) | `~/summit-assets/film/animatic/summit-animatic-v2-sound.mp4` |

Code: `mix.py` holds the cues, the master and the reports. `dsp.py` is the numpy DSP kit: ffmpeg decode and
resample (swr, Kaiser), FFT-exact biquads, convolution, synthetic reverbs, BS.1770 loudness and 4x true peak.
`viz.py` draws the PNG (this OpenImageIO has no FreeType, so it uses a built-in 5x7 font).

## Loudness (measured on the WAV)

- ffmpeg ebur128: **I -16.0 LUFS**, **true peak -1.6 dBTP**, LRA 11.5 LU.
- ffmpeg loudnorm: I -16.30 LUFS, TP -1.55 dBTP, LRA 10.8 LU, threshold -27.0. numpy BS.1770: I -16.03 LUFS, TP -1.60 dBTP.
- Loudest moments (momentary): collapse -10.4 LUFS, then the music climax in 08 (-11.1, kept down so 08
  stays gentle), the bleat (-11.7) and the crunch in 11 (-11.7). The quiet opening sits around -25 LUFS
  short-term, with the wind at about -28.
- Master: gentle compressor (0.6 dB max), +4.55 dB make-up to -16 LUFS, and a 4x oversampled true-peak limiter
  at -1.6 dBTP (3.7 dB max, only on the first milliseconds of the collapse transients). Cracks, crunches, taps
  and the bleat are peak-controlled clip by clip first, so the master never pumps the bed.
- The AAC 320k review track measures I -16.1 LUFS but peaks at -0.3 dBTP, because the encoder overshoots.
  The WAV is the deliverable. If the final film's AAC must stay under -1 dBTP, encode it from a copy turned
  down about 1.5 dB.

## Music

- `music_abode_of_snow_30s.wav` is laid from 0.000. The analysis is done by `mix.py` and by my scratch
  scripts (onsets, RMS, chroma, cross-correlation of the two edits).
- Key C#: open fifths C#-G#, with D# and E as colours. Tuned to A = 440. Tempo 65.0 bpm: beats at
  1.81 + k x 0.9228 s, bar downbeats at 9.19, 12.89, 16.58, 20.27, 23.96 and 27.66.
- Shape of the 30 s edit: quiet intro, an opening chord at 1.786, phrases at 5.2, 7.4 and 9.2, a sub swell
  from 8.6 into the 9.2 hit, an onset at 11.97 (on the Show on map tap), and the climax at 12.9 (0.2 s after
  the detour appears). From 13 s on it is only a 17 s low C# drone ring-out, mostly below 150 Hz.
- The 22.5 s edit is the same material with the climax cut out. Its tail matches the 30 s edit 7.48 s later.
  Laid from 7.5 s, its strongest hit would land at 16.62, exactly on the collapse creak, so it was rejected.
- Automation:
  - silent until 7.40; eases in (-32 dB at 8.30, -6 dB at 8.75 as the camera opens);
  - -5.5 dB on the 9.2 hit and -9 dB on the 12.9 climax;
  - down to -32 dB by 15.30 and -44 dB through the collapse;
  - back from 18.78, at level by 19.30;
  - ducked by 8 dB from 24.28 to 25.80 (back by 26.40);
  - natural raised-cosine fade from 29.0 to 30.0.
- What the second half adds, because the edit's ring-out has no phrase of its own:
  - **11:** the two-note motif returns an octave lower and warmer, on the beat grid: D#4 at 19.35, C#4 at 20.27.
  - **12:** "one open chord" is the edit's own opening chord (C# open fifth, never heard because the intro is
    muted), on the beat at 23.04. It is high-passed so its low pulse doesn't double the drone.
  - **14:** the same chord again at the 27.66 downbeat, softer, darker and wetter, as the warm resolved ending.

## Cue sheet

Times are film seconds; `f` is the film frame (t x 24, 0-based); `shot fN` is the frame inside the shot. Levels
are set before the master (+4.55 dB make-up). Sustained cues are set by loudness (LUFS over 100 ms),
impulsive ones by true peak (dBTP).

| t (s) | f | shot fN | Cue | Source @ offset (s) | Level |
| --- | --- | --- | --- | --- | --- |
| 0.00–30.0 | | | Wind bed: mid = 28.0–58.6, side = 100.0–130.6 (wide, never repeats), HP 85 Hz, flutter band +2.5 dB | wind_alpine_calm @ 28.0 / 100.0 | -38 LUFS nominal; +4.5 dB in 01–05, +3.5 in 07, -0.5 in 08, +3.5 in the pause, +2.5 in 13–14 |
| 0.00–30.0 | | | Music bed, automated as above | music_abode_of_snow_30s @ 0.000 | +6.0 dB |
| 0.050 | 1 | 01 f1 | Rear boot planted (crunch) | footsteps_snow_crunch @ 8.292 | -20 |
| 0.550 | 13 | 01 f13 | Hollow creak: stress crackle with a groan underneath, in a small cavity. The groan is the file's "singing ice" (~980 Hz) slowed to ~0.46x, rising and falling a little in pitch | ice_creak_crack @ 23.265 (+ 24.44–25.40) | -18.5 |
| 0.860 | 21 | 01 f21 | Startled intake, then the breath is held through 02 | synth breath | -30 |
| 2.700, 2.850 | 65, 68 | 03 f5, f8 | Typing taps (+1, +0.5 st) | touch_tap @ 0.016 | -27, -28 |
| 3.080 | 74 | 03 f14 | SEND tap | touch_tap @ 0.016 | -25 |
| 3.350, 3.750 | 80, 90 | 03 f20, f30 | Spinner wait ticks (tiny 3.4 kHz ping) | synth | -31 |
| 4.050 | 97 | 04 f1 | Error tick: flat, dull, inharmonic knock at 178 Hz, between semitones | synth | -22 |
| 4.710 | 113 | 04 f17 | Try again tap | touch_tap @ 0.016 | -23 |
| 4.850 | 116 | 04 f20 | Wait tick | synth | -31 |
| 5.210 | 125 | 04 f29 | The same error tick | synth | -22 |
| 6.030 | 145 | 05 f1 | Jacket stretch (ripstop swish and crackle) | synth | -31 |
| 6.860 | 165 | 05 f21 | Exasperated dry sigh (formant-shaped breath, closes from "haah" to "hh") | synth | -24.5 |
| 7.520 | 180 | 06 f0 | App-switch swipe, 7.52–7.86 (friction noise brightening), with a faint contact tap | synth + touch_tap | -31, -35 |
| 8.583 | 206 | 06 f26 | Camera button press | touch_tap @ 0.016 | -25.5 |
| 9.490 | 228 | 07 f12 | Shutter: the cleanest single click of the file; its main transient (9.535) falls in the flash frame | phone_shutter @ 0.991 | -17 |
| 10.920 | 262 | 08 f10 | Answer tone 1: D#5, as the AVOID card rises | synth, music reverb | -20 |
| 11.917 | 286 | 08 f34 | Show on map tap | touch_tap @ 0.016 | -26 |
| 12.170 | 292 | 08 f40 | Answer tone 2: C#5 (2 -> 1 resolution), as the map with the traced lines appears. Tone 1 releases into it | synth, music reverb | -19.5 |
| 14.600 | 350 | 09 f2 | Short exhale | synth breath | -25.5 |
| 15.000 | 360 | 09 f12 | Back-step crunch 1 | footsteps_snow_crunch @ 3.931 | -21.5 |
| 15.500 | 372 | 09 f24 | Back-step crunch 2 | footsteps_snow_crunch @ 13.296 | -22.5 |
| 16.620 | 399 | 10 f3 | The opening creak again, 6 semitones lower (varispeed from the 96 kHz source), in a larger cavity | ice_creak_crack @ 23.265 | -15.5 |
| 16.850 | 404 | 10 f8 | Low crack: double crack, -3 st, in the slot's reverb; plus sub weight (72 -> 46 Hz) | ice_creak_crack @ 31.108 + synth | peak -5 dBTP; sub -17.5 |
| 17.050 | 409 | 10 f13 | Snow crash and debris | snow_crash_small @ 0.459 | peak -5 dBTP |
| 17.160 | 412 | 10 f16 | Blocks falling and rolling snow, +3 dB below 120 Hz; plus sub (62 -> 42 Hz) | snow_rolling_blocks @ 0.420 + synth | peak -6 dBTP; sub -18.5 |
| 18.350 | 440 | 10 f44 | Late impact from below: the crash file's first hit, -4 st, LP 260 Hz, deep dark reverb, small sub | snow_crash_small @ 0.071 | -21.5 |
| 18.6–19.0 | | | Pause: wind only | | |
| 19.350 | 464 | 11 f8 | Motif returns, warmer: D#4 (beat) | synth, music reverb | -20 |
| 19.620 | 471 | 11 f15 | Solid crampon crunch (sharp bite, then crunch), with a low knock under it | footsteps_snow_crunch @ 14.486 (+ knock @ 24.811, LP 320 Hz) | peak -7.5 / -11 dBTP |
| 20.270 | 486 | 11 f30 | Motif resolves: C#4 (downbeat) | synth, music reverb | -19 |
| 20.550 | 493 | 11 f37 | Second, lighter step | footsteps_snow_crunch @ 10.348 | -19.5 |
| 22.550 | 541 | 12 f13 | Pole into packed snow: short crunch and low knock | footsteps_snow_crunch @ 28.584 (+ 24.365, LP 420 Hz) | -19.5 / peak -9 dBTP |
| 22.750 | 546 | 12 f18 | Flag snaps open, then keeps flapping in gusts. From 24.0 it recedes (darker, -8 dB) | flag_light_wind @ 17.057, then 8.30–14.60 | -17.5 |
| 23.040 | 553 | 12 f25 | One open chord (see Music) | music_abode_of_snow_30s @ 1.786 | -16.5 |
| 24.330 | 584 | 13 f8 | Draws a breath | synth breath | -26 |
| 24.620 | 591 | 13 f15 | Bleat, dry, 0.69 s: goat_bleat_01's third call (natural, light quaver) | goat_bleat_01 @ 4.302 | -12 |
| 25.220 | 605 | 13 f29 | Valley echo 1: LP 2.6 kHz, diffuse, wider, panned -0.35 | goat_bleat_01 @ 4.302 | bleat -10.5 dB |
| 25.970 | 623 | 13 f47 | Valley echo 2: LP 1.8 kHz, more diffuse, panned +0.40 | goat_bleat_01 @ 4.302 | bleat -16.5 dB |
| 27.660 | 664 | 14 f4 | Warm resolved chord (see Music); wind and the far flag under it | music_abode_of_snow_30s @ 1.786 | -18.5 |
| 29.0–30.0 | | | Natural fade of everything; nothing passes 30.000 | | |

The lead's list of 3D key frames matches these cues: 09 back steps at shot frames 12 and 24, 11 crampon
plant at about frame 15, 12 pole impact at frames 12–14, 13 bleat at about frame 15.

## Verification

- Sync: onsets measured in the stems land within one frame of each picture event, most within 2 ms. I
  also checked against frames of the rebuilt `summit-animatic-v2.mp4`: typing, send, spinner, both errors,
  swipe, camera press, shutter flash, AVOID card, Show on map.
- Clicks: a scan for high-frequency spikes finds only intended transients. Every cut has a fade of at least 3 ms.
  The synth tones are one voice each (no detune beating) and release before they end.
- Mono check: folding to mono drops loudness by 0.5–1.8 LU (most in the collapse, which comes from
  decorrelated stereo files). DC is negligible, and every stem is high-passed at 20 Hz.
- The stems sum to the mix (residual -124.5 dBFS). No stem exceeds 0 dBFS; `mix.py` warns if one does.

## Moving a cue, changing a sound

- Each cue is one `mx.add(...)` line in `build()`, named as in the cue report. Change its film time
  (1 frame = 0.0417 s) and re-run. The source's sync point (a measured transient) stays locked to that time.
- Bleat: B3 of `goat_bleat_01.wav` (4.302 s). For a more comic "meh-eh-eh", try `goat_bleat_02.wav`
  (0.03–0.9 s, stronger quaver, darker). Change the `cut(...)` line under "13".
- Levels: change `target=` (LUFS) or `peak=` (dBTP) on the cue. Overall loudness is fixed at -16 LUFS by
  the master, so raising one cue lowers everything else slightly.

## Not checked by ear (built without listening)

Please listen for:
- the 01 creak reads as a warning, not a footstep;
- the answer tones (pure synthesized tones) sound soft, not "app-like";
- the breaths sound like breaths;
- the low C# drone under 11–14 isn't too heavy on big speakers (it is mostly below 150 Hz, so laptops lose it);
- the echo spacing feels like a valley.

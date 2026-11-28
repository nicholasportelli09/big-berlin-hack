# SUMMIT launch film (Blender)

30 s, 16:9, 1920×1080, 24 fps. Storyboard: `docs/launch-animation/storyboard-3d-v5.md` (14 shots).
Heavy files live outside git in `~/summit-assets/film/` (blend files, caches, renders, the full-size cut).
This folder holds only scripts, small previews and notes.

## Where things are

| What | Path |
| --- | --- |
| Current cut (full size) | `~/summit-assets/film/animatic/summit-animatic-v1.mp4` |
| Cut assembly (VSE) | `~/summit-assets/film/blend/cut.blend`, built by `film/scripts/cut.py` |
| End-card text overlay | `~/summit-assets/film/animatic/endcard_text.png`, built by `film/scripts/endcard_overlay.py` |
| Rendered shots (swap-in) | `~/summit-assets/film/renders/final/shot-XX/####.png` or `shot-XX.mp4` |
| Small previews | `film/previews/` |
| Shared Blender helpers (scale, colour, calibrated sky/sun) | `film/scripts/lib/common.py` |
| State, plans and gotchas for the next worker | `film/HANDOFF.md` |

## Rebuild the cut

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup -P film/scripts/endcard_overlay.py
$B -b --factory-startup -P film/scripts/cut.py -- --out ~/summit-assets/film/animatic/summit-cut.mp4
```

`cut.py` takes each shot from the best source on disk: a rendered shot in `renders/final/` if present, else the
v5 storyboard still with a slow push or pan (cut while the move is still running). `--stills-only` forces the
animatic. The end card fades in "SUMMIT" and "Find another way. Offline." over 0.5 s at the start of shot 14
and holds for 2.0 s.

## Passes

1. **Animatic v1** (done): the 14 v5 stills at storyboard timings, gentle moves, a short shake on the
   collapse, end card. No sound.
2. Blender scenes, hero shots first (08, 10, 11, 14), then the rest.
3. Eevee for most shots; Cycles only where it pays, after timing a sample frame.
4. Sound and music last, only with approved sources.

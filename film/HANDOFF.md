# SUMMIT film: handoff (2026-11-28, ~17:55 Berlin)

From the first film worker (Opus 5.5, task_8b005f51b77f) to the next one. Branch `launch-film`, worktree
`/Users/aristeguillochet/orca/workspaces/big-berlin-hack/launch-film`. Local commits only: no push, no PR,
no edits to the team board. Deadline: finished film by **Sun 29 Nov 12:00** (submission 14:00).

## 1. State in one look

| Part | State | Where |
| --- | --- | --- |
| Animatic v1 (shippable fallback) | **Done.** 30.0 s, 1920×1080, 24 fps, H.264, 720 frames, no audio | `~/summit-assets/film/animatic/summit-animatic-v1.mp4` |
| Cut assembly | **Done**, rebuilds in ~14 s, swaps rendered shots in automatically | `film/scripts/cut.py` → `~/summit-assets/film/blend/cut.blend` |
| End card text | **Done** (InterTight, transparent PNG overlay) | `film/scripts/endcard_overlay.py` → `~/summit-assets/film/animatic/endcard_text.png` |
| Shared Blender lib | **Done + calibrated** (scale, colour, sky/sun, cameras, preview) | `film/scripts/lib/common.py` |
| Goat model / fur / rig | Not started (plan in §5) | — |
| Environment (glacier, crevasse, bridge, stone, crest, clouds, terrain) | Not started (plan in §5) | — |
| Phone mesh + screen pipeline | Not started (plan in §5) | — |
| Real-UI animatic v2 (shots 06–08) | Waiting for the ios-app worker's plates (plan in §4) | `~/summit-assets/film/ui-plates/` (not there yet) |
| Downloads | **Approved by Wiktor (A + C)**, not started (I was told to stop before downloading) | list in §6 |
| Sound | Not started | — |

Previews in git: `film/previews/animatic-v1-360p.mp4`, `film/previews/animatic-v1-contact.jpg`.
Coordinator review stills: `~/summit-assets/film/animatic/check/contact.jpg`, `~/summit-assets/film/animatic/check_endcard.jpg`.

## 2. Shot status (storyboard v5 + Wiktor's change)

| Shot | Time | Now in the cut | Change / clearance |
| --- | --- | --- | --- |
| 01 missed step | 0:00.0–1.5 | v5 still + push, 0.25 s fade up | unchanged, cleared for shot work |
| 02 looks like snow | 1.5–2.5 | still + drift right | unchanged, cleared |
| 03 ask the cloud | 2.5–4.0 | still + tilt up | Cloud Assistant stays generic, unbranded (not SUMMIT UI) |
| 04 try again | 4.0–6.0 | still + slow push | same as 03 |
| 05 one bar? | 6.0–7.5 | still + tilt up | wait for revised list |
| 06 SUMMIT, offline | 7.5–9.0 | still, phone lowers in | **real app home (No Service)** composited onto the phone |
| 07 photograph the dip | 9.0–10.5 | still + push | **real app camera** (snow/stone fixture), shutter, "Checking photo offline" |
| 08 possible snow bridge | 10.5–14.5 | still, near-locked | **real app result view**: result card over the 3D terrain with the hazard marker, then the cyan detour + Suggested route card. Not the concept's dashed outline on the photo |
| 09 step back | 14.5–16.5 | still + pan right | unchanged, cleared |
| 10 bridge gives way | 16.5–19.0 | still + push + decaying shake | unchanged, cleared (hero) |
| 11 step that holds | 19.0–22.0 | still, crampon then rise right | unchanged, cleared (hero) |
| 12 flag in | 22.0–24.0 | still + push | unchanged, cleared |
| 13 small sound, big valley | 24.0–27.5 | still, dolly back + rise | unchanged, cleared |
| 14 SUMMIT end card | 27.5–30.0 | still, settle + end card fade 0.5 s, hold 2.0 s | unchanged, cleared (hero) |

Hero priority from the brief: 08, 10, 11, 14, then the rest. Shots 01–10 shot-specific animation was on hold
until the revised list; the coordinator then cleared 01–02 and 09–14 and gave the UI change for 06–08.

## 3. How `cut.py` works

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup -P film/scripts/cut.py -- --out ~/summit-assets/film/animatic/summit-cut.mp4
#   --stills-only  force the v5 stills    --frames A B  partial range    --png  PNG sequence instead of MP4
```

- `SHOTS` holds id, length in frames (sum 720) and, for stills, a move `(scale0, scale1, ox0, ox1, oy0, oy1, ease)`:
  scale relative to full-frame fit, offsets in px at 1080p, +y up, ease `lin`/`in`/`out`/`inout`.
  Moves are keyed every frame (linear), so the camera is still moving at each cut (Wiktor's rule).
- Source per shot, first match wins: `~/summit-assets/film/renders/final/shot-XX/*.png` (image sequence) →
  `~/summit-assets/film/renders/final/shot-XX.mp4|mov` → v5 still `docs/launch-animation/frames-v5/shot-XX.jpg`
  with its move. Rendered shots play as is (no move). Drop a render in place and re-run: it is swapped in.
- Shot 10 still gets a decaying shake (`shake()`), shot 01 a 6-frame fade up.
- End card: `endcard_text.png` on channel 3 from the first frame of shot 14, alpha 0→1 over 12 frames
  (smoothstep), held to the end. If shot 14 is ever rendered with the text baked in, remove that block.
- Colour: VSE scene uses view transform **Standard** (AgX would shift the stills). Output H.264 CRF HIGH, GOP 24.
- **Gotcha:** `new_image(..., fit_method='FIT')` stores the fit as `transform.scale_x/y` (1.333 for the
  1440×810 stills). Keyframing scale overwrites it, so the script multiplies by that base (`base`).
- To add composited-still sequences that should *keep* the Ken Burns move (the UI plan below), add a source
  type that loads `renders/comp/shot-XX/*.png` at 1440×810 and applies the same move code as stills.

## 4. Pending: real app screens (shots 06–08) → animatic v2

The ios-app worker is writing real plates and a screen recording from the current build to
`~/summit-assets/film/ui-plates/`: home with No Service, camera on the snow/stone fixture, "Checking photo
offline", result card ("possible hidden crevasse / snow bridge" + Go around), detour on the terrain +
Suggested route card. The coordinator will announce when they land.

Plan agreed with the coordinator:
1. **Animatic v2 right away:** perspective-warp (corner-pin) the real screens onto the phone screen quad in the
   v5 stills 06, 07, 08 (stills are 1440×810). Measure the 4 screen corners per still; mask the rounded screen
   corners; match brightness/contrast to the still and add back a little of the still's glass glare (screen
   blend of the original highlights); restore the hooves on top with a hand-drawn occlusion polygon:
   06 right hoof over the lower right (Camera button area), 07 right hoof over the shutter at the bottom,
   08 left hoof along the left edge. Blender's compositor **Corner Pin** node or a numpy homography in
   Blender's Python both work; render per frame to `~/summit-assets/film/renders/comp/shot-0X/####.png`
   at 1440×810, then let `cut.py` apply the existing move. For 08 play the app's real result flow
   (result card → hazard marker → cyan detour drawn in) over the 4.0 s (1.5 s warning, 0.5 s detour draw, 2.0 s hold).
2. **Later, on the Blender phone mesh:** use the same plates / recording as the emissive screen texture
   (image sequence or movie in an Image Texture node).
3. Cloud Assistant screens (03–04) stay fictional, generic, text-only, no logo; animating their spinner /
   error / retry with the same corner-pin pipeline is a nice-to-have.

## 5. Plans for the change-proof parts (nothing built yet)

**Shared conventions (`film/scripts/lib/common.py`)** — metres, Z up; Rust 0.84 m crampon-plane to crown
(1 U = 0.21 m), horn tips 0.907 m; phone 80×166 mm. AgX + 'AgX - Medium High Contrast', **exposure −3.0**.
Physical sky `MULTIPLE_SCATTERING`, no sun disc, plus a Sun lamp from `sun_dir()` at the same angles:
**strength ~45, colour #FFD9A8, elevation ~14°** gives bright snow and deep blue shadows (calibration renders in
`~/summit-assets/film/previews/calib/`). `sun_dir()` matches Blender's sky convention, verified with
`film/scripts/tests/calib_sundir.py`: toward-sun = (sin rot·cos el, cos rot·cos el, sin el).
`sun_rot_for_azimuth(dx, dy)` puts the sun where a shot needs it (camera right, warm late light).

**Goat (Rust)** — references extracted to `~/summit-assets/film/ref/character-sheet/*.png` (turnaround,
expressions, poses, phone-contact, gear, glacier, summit, options) + `character-sheet.md` (approved Option A,
outline-free; colour table, mesh budget, rig notes). My intended route: Skin-modifier body for the one-piece
rust suit (`skin_armature_create` gives an armature + weights), metaball-built head (cranium, muzzle, cheeks,
brows; negative balls for sockets) → mesh → voxel remesh → subdivision; separate eyes (iris #996226, horizontal
bar pupils, cornea shell), pink ears (Thin Wall + SSS), ridged charcoal horns along a curve, legacy particle hair
(type HAIR, interpolated children, clump/roughness) for ivory fur #E8DCC8 and beard; mittens with two pads +
fur cuffs; boots #29292B with steel crampons #9AA5A9; slate harness; petrol pack #30464B with the rolled
pennant on the right. Poses needed: walk/step, phone hold (left hoof) + tap (right pad), raised phone, step
back, climb, flag plant (two-hoof grip), bleat (head back 20–30°, jaw 35–45°). Note: Wiktor's vault prefs say
3D assets normally come from BlenderKit (add-on installed at
`~/Library/Application Support/Blender/5.2/extensions/user_default/blenderkit`), but this brief says model the
goat; any BlenderKit asset is a download that needs approval.

**Environment** — real Zermatt/Matterhorn terrain is in the repo: `terrain/public/data/heightmap_u16.bin`
(1800×1400, 10 m cells, LV95 bbox 2614000–2632000 E / 1086000–1100000 N, 1459.8–4475.6 m, see `terrain.json`),
`texture.jpg` (SWISSIMAGE, **summer**, and a mismatched tile bottom-left: use only as a faint rock tint),
`places.json` (Matterhorn 45.97639 N 7.65861 E, Theodul pass, Breithorn, …). Shade it procedurally (snow
under ~40° slope and by altitude, rock on steep faces) with fine bump detail; 10 m cells are fine for distant
peaks. Matterhorn sits near the west edge of the bbox: hide the edge under the cloud deck/haze or add a
procedural far range. Glacier set: gently sloping névé, faint sag over the snow bridge (the story's clue,
visible only with low side light), small triangular grey stone, pre-fractured bridge pieces + rigid-body
collapse (shot 10: 60 frames), blue ice walls with banding, powder falling. Crest set: narrow snowy rock crest
above a dense cloud deck (volume or displaced deck + volume), Matterhorn right, sun right.

**Phone** — graphite frame #282C34, cover glass IOR ~1.45 rough 0.10–0.18, separate emissive display plane,
**no logo or brand**; plain back for shot 05.

**Render** — Eevee with ray tracing for most shots; Cycles (Metal) only where it clearly pays, after timing a
sample frame. Measure s/frame before committing to a full render.

## 6. Downloads approved (A + C) — not started

Poly Haven (CC0), into `~/summit-assets/film/tex/` (each download in its own new folder; the API needs a
User-Agent header, plain urllib gets 403):
1. `rock_face_03` 2k JPG set (Diffuse, nor_gl, Rough, Displacement) 11.7 MB
2. `rock_boulder_cracked` 2k set 10.4 MB
3. `snow_02` 2k set 7.1 MB
4. HDRI `pizzo_pernice` 4k `.hdr` 25.1 MB (reflections/fill; visible sky stays the physical sky)

Epidemic Sound via the connected MCP account (licence caveat sent to Wiktor: OK only if his plan covers this
public pitch video): music **"The Abode of Snow"** (Johannes Bornlöf / Bonnie Grace, 65 bpm, 2:25,
id a8f16fcb-8827-3bcf-aaf7-bdff31aa0ab8; use Epidemic's EditRecording for a 30 s cut), alternate
"Monuments" (5d22812c-b001-3d0a-baaf-b7be38025167). SFX ids: snow footsteps crunch 14d26730-ddc1-4b0c-be93-a4ec463fbf6b,
ice creak/crack 1d994ef3-ae19-43ff-aa12-d413c8ed3127, snow crack 3e7e5af7-a7f0-483b-b47b-5a524269778e,
snow crash small 9348e5c4-8d95-4086-bdf0-365150196088, rolling snow blocks 30ef0e20-7186-4c3c-a712-fd75240158b9,
alpine calm wind 10e91035-a3d1-4988-9ba8-025bd83bba63, goat bleating 01 80e0c0d6-79d4-485e-a4ba-af1385148c77 and
02 12db5b1f-f14e-495e-beb8-00a17ece2e33, phone shutter 6c14f9b0-fc31-4527-aa70-7c65fd5417f1,
touchscreen tap 31365f66-785d-400a-a12f-be19c84f1e92, flag in light wind a4f698a5-aaac-4e87-b931-b6da9270d36e.
UI tones (error tick, spinner tick, two-note resolve) can be synthesized with ffmpeg, no download.

## 7. Gotchas

- **GPU is shared with the model lane** (team's top priority). `pgrep -fl "llama-server|eval_llama"` was busy
  all session (llama-server on :8093 + `eval_llama.py`). Keep test renders small (≤960×540, few samples) while
  it runs; heavy finals when idle or overnight. `C.model_lane_busy()` checks this.
- Disk: ~62 GB free at start; keep `~/summit-assets/film` under ~20 GB. Only scripts, notes, small previews in git.
- Blender 5.2 API: VSE is `se.strips` (no `sequences`); set `image_settings.media_type = 'VIDEO'` before
  `file_format = 'FFMPEG'`; `frame_final_duration` prints a deprecation warning (harmless); Eevee id is
  `'BLENDER_EEVEE'`; AgX looks only exist once the view is AgX; sky types are SINGLE_/MULTIPLE_SCATTERING,
  PREETHAM, HOSEK_WILKIE; legacy particle hair (`type='HAIR'`) still exists; Principled BSDF has `Thin Wall`.
  The VSE text strip has no letter spacing, hence the rendered end-card PNG.
- ffmpeg here is 8.x: `-vsync` is gone, use `-fps_mode vfr`.
- On-screen text: never "safe", "safely" or "safety"; no real brands or logos. Cloud Assistant is fictional.
- Wiktor's general prefs (Scoria vault): calm eased motion, cut while the camera still moves; reviews of stills
  and cuts go through his ChatGPT tab (report what it says, don't claim a pass); final renders only after review.
- Rigify is not in the factory add-on list; check `addon_utils` before relying on it.

## 8. What I would do next, in order

1. Downloads A (textures + HDRI) now; C when sound starts.
2. When the plates land: corner-pin real UI into stills 06–08 → animatic v2 (§4). Report it.
3. In parallel: goat (model, fur, rig, poses), environment (terrain + glacier set + crest/clouds), phone.
4. Hero renders 14 → 11 → 10 → 08, then 09, 12, 13, 01, 02; swap each into the cut as it finishes, and only
   when it beats the still.
5. Sound + music last; final cut to `~/summit-assets/film/final/`.

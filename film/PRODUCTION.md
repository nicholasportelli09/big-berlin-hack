# SUMMIT film: production contract (read before touching Blender)

Shared by every worker on the film (lead + builder/shot agents). Lead: the film worker on branch `launch-film`.
Worktree: `/Users/aristeguillochet/orca/workspaces/big-berlin-hack/launch-film`. Today is Sat 28 Nov 2026.
**Finished film due Sun 29 Nov 12:00 Berlin.** Always keep a shippable cut; a rendered shot replaces its still
only after the lead approves it.

## 000. SCHEDULE after the outage (resume 21:55) — freezes so the cloud renders get final assets

| Time | What |
| --- | --- |
| ~23:00 | first 3D previews (done 22:00) · shot 11 / 02 / 03 / 04 playblasts (done) |
| 00:30 | **gear freeze** (boots, crampons, pack, pennant): after this only bug fixes |
| 01:00 | **glacier freeze** (glacier.blend); shot 14 blocking |
| 01:30 | **Rust look freeze** (rust.blend: face, fur, suit, gear swapped in) and **crest freeze** (crest.blend) |
| 02:00 | full 3D blocking cut of all 14 shots (every shot has renders/blocking/shot-XX) |
| 02:00–04:30 | refine + package (re-run shot scripts so they pick up the frozen assets); hero shots first |
| from ~03:00 | cloud renders in order 08, 10, 11, 13–14, 01, 12, 09, 07, 06, 02, 05, 03–04 |
| 10:30 | final cut + sound · 12:00 delivery |

## 00. CHANGE 19:20 (Wiktor): the film is REAL 3D ANIMATION in all 14 shots

- No animated stills in the final film. Every shot = the 3D goat moving in the 3D world, a 3D phone with the real
  UI on its screen, real camera moves. The 2D animatic is only the timing reference and last-resort fallback.
- **Block first, refine second.** Every shot gets a blocking pass (set + camera + rough animation) delivered as a
  playblast: Eevee (or Cycles 8–16 spp) at 960×540, exact frame count, 1-based PNGs in
  `~/summit-assets/film/renders/blocking/shot-XX/0001.png …`, plus a small mp4 in `previews/<area>/`.
  The lead assembles all blocking playblasts into a 30 s 3D cut (target ~00:00), then shots are refined and
  rendered on Verda in priority order 08, 10, 11, 13–14, 01, 12, 09, 07, 06, 02, 05, 03–04.
- Shot ownership: 01 gear · 03, 04, 06, 07, 08 phone-inserts · 10, 14 world · 11, 12, 13 layout-crest ·
  02, 05, 09 layout-glacier. Rust (rig + `film/scripts/lib/rust_pose.py`) from rust-builder; shots append
  `rust.blend` at build time so look upgrades flow into every shot when its script is re-run.

## 0. CHANGE 17:45 (Wiktor): final renders run on Verda cloud GPUs, not on this Mac

- **On this Mac: modelling, layout, lookdev, animation and only small low-sample previews.** No full-shot or
  1080p final renders here. Previews: ≤ 960×540, Cycles (Metal) 16–64 spp + denoise, or Eevee for blocking.
- **Final engine = Cycles** (OptiX on NVIDIA, best quality: enough samples + denoising, motion blur, 1080p24).
  Look-dev in Cycles so the previews match the finals; don't rely on Eevee-only tricks.
- **Deliver every shot as a self-contained package** in `~/summit-assets/film/remote/shot-XX/`:
  `shot-XX.blend` (scene camera set, frame range 1..N, 1920×1080 at 100 %, 24 fps, Cycles with final
  samples/denoise/motion blur, AgX + 'AgX - Medium High Contrast' + exposure, output `//frames/####.png`),
  **all images packed** (`bpy.ops.file.pack_all()`), **no linked libraries** (append/make local), simulations
  baked into the file (rigid body → keyframes, cloth → shape keys/keyframes or procedural; no disk caches),
  no absolute paths. Anything that cannot be packed (image sequences, e.g. the phone screen) goes in the same
  folder with relative paths (`//seq/...`). Add `shot.json`: frames, samples, est. VRAM, notes.
  The lead's runner uploads the folder to the GPU instance, renders, and drops frames in `renders/final/`.
- Verify a package by opening it in a fresh headless Blender from another folder and rendering 1 frame at
  25 % with few samples (no missing-file warnings in the log).

## 1. Machine rules (hard)

- **Run Blender only through `film/scripts/bl`** (same arguments as Blender). It holds one of two shared slots,
  so the machine never runs more than 2 Blender processes. Each agent runs at most one Blender at a time.
  `film/scripts/bl --status` shows who holds the slots and whether the model lane is measuring.
- The model lane (llama-server, `eval_llama.py`, SummitBench) shares the GPU and the 24 GB RAM, and its
  measurements are the team's top priority. While it measures: test renders only, ≤ 960×540, few samples.
  **Final or long renders:** prefix `FILM_BL_HEAVY=1`; the wrapper then waits until the model lane is idle.
- Run long renders in the background (`run_in_background`) and poll the output folder; Bash calls time out
  after 10 min. Use `-b` (headless) always, add `--factory-startup` for build scripts.
- Measure s/frame on 1–3 frames before any full-shot render. Keep a frame under ~60 s at 1080p.
- Heavy files stay out of git, under `~/summit-assets/film/` (keep the whole folder under ~20 GB):
  `blend/` asset and shot .blend files · `tex/` downloaded textures · `cache/` sims · `renders/wip/shot-XX/`
  your shot renders · `renders/final/` (**lead only**: the cut picks these up) · `previews/<area>/` review
  stills and small mp4s · `status/<agent>.md` your progress notes.
- **Do not git commit** (the lead commits scripts and notes). Only create or edit files your brief owns.
- No downloads beyond what is already on disk. Anything else (BlenderKit assets, models, textures): stop and
  tell the lead; the owner approves each download.
- Image tools without Blender: Blender's bundled Python has numpy + OpenImageIO:
  `/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I your_script.py`. ffmpeg 9 is
  installed (`-vsync` is gone; use `-fps_mode`).

## 2. On-screen and content rules

- Never real brands or logos (no fruit logo on the phone, no camera-maker marks, no brand on gear).
- Never the words "safe", "safely" or "safety" in any on-screen text.
- SUMMIT phone screens are the **real current app UI**: the NEW Liquid Glass app (glass/white, orange, black,
  Geist fonts), plates coming to `~/summit-assets/film/ui-plates-glass/`. The older dark plates in
  `~/summit-assets/film/ui-plates/` are superseded: placeholders only until the glass plates land.
  The "Cloud Assistant" screens (shots 03–04) are fictional, generic and unbranded.
- Motion: calm and eased; the camera is still moving when a shot cuts (except the locked insert 08).

## 3. Look and scale (from `film/scripts/lib/common.py`, calibrated)

- Metres, Z up. Rust stands 0.84 m from the crampon contact plane to the crown (1 U = 0.21 m); horn tips
  0.907 m. Phone 80 × 166 mm in its case (screen plates 1206 × 2622 px, iPhone 16 Pro class).
- AgX view, look 'AgX - Medium High Contrast', exposure −3.0. Physical sky `MULTIPLE_SCATTERING` without the
  sun disc + one Sun lamp along `C.sun_dir()` at the same angles: strength ~45, colour #FFD9A8, elevation
  12–16°. Warm late light, deep blue shadows. The sun sits camera right in most shots; per-shot cheats are fine.
- Stylized cartoon goat (outline-free, character sheet Option A) in a **photoreal** Alpine world.
- Render 1920 × 1080, 24 fps, PNG sequences `####.png` numbered from 0001, exactly the shot's frame count.
  Final engine Cycles (on the cloud GPUs, see §0); previews on the Mac small and low-sample.
- Colour targets (sRGB hex): fur ivory #E8DCC8 · ear rose #B67E71 · muzzle ash #7E6C64 · iris amber #996226 ·
  horn charcoal #403832 · rust ripstop #A75434 · pack petrol #30464B · webbing slate #364044 · boot graphite
  #29292B · crampon steel #9AA5A9 · phone graphite #282C34 · route cyan #6AC4D4.

## 4. Asset contract (who builds what)

| Asset | Builder | Script | Output (.blend in `~/summit-assets/film/blend/`) |
| --- | --- | --- | --- |
| Rust (goat, suit, gear, pennant, rig, poses) | rust-builder | `film/scripts/assets/rust*.py` | `rust.blend`, collection `Rust`, armature `Rust_rig` |
| Pose / expression API | rust-builder | `film/scripts/lib/rust_pose.py` | used by shot scripts |
| Terrain (real Zermatt heightmap) | world-builder | `film/scripts/assets/terrain.py` | `terrain.blend`, collection `Terrain` |
| Glacier set + snow-bridge collapse | world-builder | `film/scripts/assets/glacier.py` | `glacier.blend`, collections `Glacier`, `Crevasse`, `Bridge`, `GlacierBG` |
| Crest set + cloud deck | world-builder | `film/scripts/assets/crest.py` | `crest.blend`, collections `Crest`, `Clouds`, `CrestBG` |
| Phone + screen pipeline | phone-inserts | `film/scripts/assets/phone.py`, `film/scripts/lib/phone_screen.py` | `phone.blend`, collection `Phone` |
| Insert mitts + sleeves (07/08) | phone-inserts | inside the shot scripts or `phone.py` | |
| Layout notes | world-builder | `film/scripts/assets/LAYOUT.md` | |
| Rust usage notes | rust-builder | `film/scripts/assets/RUST.md` | |

Every build script rebuilds its .blend from scratch, headless:
`film/scripts/bl -b --factory-startup -P film/scripts/assets/<x>.py`. Shot scripts live in
`film/scripts/shots/shotXX.py`, append/link the assets, animate, and render to `renders/wip/shot-XX/`.
Rust faces **−Y** in rest pose, origin on the crampon contact plane between the feet.

## 5. Glacier layout (shots 01, 02, 07–10) — world-builder may refine, then documents it in LAYOUT.md

Origin = centre of the small triangular grey stone at snow level. Rust walks uphill along **+Y**.
- Snow: flat-ish névé within ~8 m (undulation < 3 cm), rising gently uphill (+Y) beyond.
- Stone: triangular grey stone at (0, 0, 0), ~0.30 m across, ~0.20 m showing, drifted snow around it.
  Match `~/summit-assets/film/ui-plates/source/camera-feed.jpg` (the stone the app photographs).
- Snow bridge: irregular patch centred (1.2, 0.3, 0), ~2.2 m (X) × 1.3 m (Y), a faint 2–4 cm sag that only
  reads in low side light. Under it the crevasse: a slot along X (x −3…+5), 1.0–1.6 m wide, ≥ 10 m deep,
  blue ice walls with banding, covered by thick snow outside the bridge.
- Rust's path: from (1.2, −6) up +Y; **shot 01** he stops at (1.2, −1.0), front crampon hovering over the
  bridge edge (y ≈ −0.75). **Shot 09** steps back to (1.3, −1.6), turns right. Detour: (3.6, −1.0) →
  (4.0, 1.5) → uphill. **Shot 10** Rust at ≈ (4.0, 2.0) walking away (+Y), glancing back at the hole.
- Sun: azimuth toward (+X, +0.35 Y) → `sun_rot ≈ 71°`, elevation ~13°, unless a shot needs a cheat.

## 6. Shots (storyboard `docs/launch-animation/storyboard-3d-v5.md`, stills `docs/launch-animation/frames-v5/`)

Frame counts are fixed (the cut is 720 frames). Each rendered shot carries its own camera move.

| Shot | Frames | Camera | Action (short) | Plan |
| --- | --- | --- | --- | --- |
| 01 missed step | 36 | 50 mm, boot height | front crampon arrests above the patch by the stone | 3D (boots + glacier) |
| 02 looks like snow | 24 | 28 mm rear ¾ | checks the dip, looks uphill, reaches for phone | 3D if Rust holds up, else still |
| 03 ask the cloud | 36 | 65 mm near-frontal | Cloud Assistant spinner | still + generic screen |
| 04 try again | 48 | 65 mm | error, retry, error | still + generic screen |
| 05 one bar? | 36 | 45 mm ¾ medium | phone raised above horns, sigh | still |
| 06 SUMMIT, offline | 36 | 65 mm near-frontal | switch to SUMMIT home (real UI), tap Camera | still + real UI composite |
| 07 photograph the dip | 36 | 65 mm over the hoof | real camera UI, shutter, "Checking photo offline…" | 3D insert (phone-inserts) |
| 08 possible snow bridge | 96 | 65 mm locked, near-perpendicular | real result card + hazard marker, Go around, cyan detour, Suggested route | **hero** 3D insert |
| 09 step back | 48 | 50 mm knee height | steps back, stows phone, clears right | 3D if Rust holds up |
| 10 bridge gives way | 60 | 40 mm wide | lip drops, span folds into the blue slot; Rust clear right | **hero** 3D |
| 11 step that holds | 72 | 28 mm rear ¾ | crampon plants on the crest above clouds, rise | **hero** 3D |
| 12 flag in | 48 | 45 mm low ¾ | plants the pennant, wind opens it, smile | 3D |
| 13 small sound, big valley | 84 | 24 mm dolly back + rise | bleat beside the flag | 3D |
| 14 SUMMIT | 60 | 24 mm, continue pullback, settle | tiny crest + flag, open sky (end card is added in the cut) | **hero** 3D |

## 7. Status and review

- Write progress to `~/summit-assets/film/status/<agent>.md` at least every ~45 min: what works, latest
  preview paths, measured render times, blockers. The lead reads these instead of interrupting you.
- Review stills: `~/summit-assets/film/previews/<area>/`, 960×540 PNG/JPG (contact sheets welcome).
- A shot is "ready for review" when its package exists in `remote/shot-XX/` plus a low-res preview of the
  whole range (e.g. 480×270 Eevee or Cycles 8 spp, mp4 in `previews/<area>/`). The lead compares it with the
  still, sends it to the cloud render, and promotes the frames to `renders/final/`.

## 8. Blender 5.2 notes

VSE `se.strips`; set `image_settings.media_type = 'VIDEO'` before `file_format = 'FFMPEG'`; Eevee id
`'BLENDER_EEVEE'`; AgX looks exist once the view is AgX; sky types SINGLE_/MULTIPLE_SCATTERING, PREETHAM,
HOSEK_WILKIE; legacy particle hair (`type='HAIR'`) still exists; Principled BSDF has `Thin Wall`; Rigify is
not a factory add-on (check `addon_utils`). Verify any other API you rely on with a 10-line test first.

# SUMMIT film: production state and handoff

## MORNING STATUS (Sun 29 Nov, 08:35) — read this first

- Orca crashed ~00:20–07:45; restarted 07:49. Final MP4 due **12:00** (coordinator: one gauntlet round, fix only
  clear breakage; any unrendered shot uses its 3D playblast, never a storyboard still).
- **Finals rendered on Verda and promoted** (`~/summit-assets/film/renders/final/shot-XX`): 02 03 04 05 06 07 08 11 12 14.
  Rendering at 08:35: 13 (run A, 4x RTX PRO 6000), 09 (run D, 1x Ada), 01 + 10 (run I, on-demand 4x RTX PRO 6000).
  Logs: `~/summit-assets/film/remote/_run_{A,D,I}.log`; promote with `sh film/scripts/comp/promote.sh 01 09 10 13`.
- Settings: 128 spp (most), crest 11–14 at 64 spp and 75 % resolution (cloud volumes are slow), 96 spp for 10 and
  late frames of 01/02/05/06/07. Ledger ~$11 of the $50 cap. `python3 film/remote/verda_run.py status` / `cleanup`.
- 3D playblast fallbacks for every shot in `renders/blocking/shot-XX` (05 and 14 rendered this morning).
- Soundtrack v2 `~/summit-assets/film/sound/mix/summit-mix-v2.wav` (recorded breaths, music edit with the real
  ending; -16.0 LUFS, -1.6 dBTP), rebuilt 07:58 from `film/scripts/sound/mix.py`.
- Cut: `$BP -I film/scripts/comp/cut_np.py --blocking --audio ~/summit-assets/film/sound/mix/summit-mix-v2.wav
  --crf 16 --out ~/summit-assets/film/final/summit-film.mp4` (40 s). Interim: `~/summit-assets/film/final/summit-film-interim.mp4`.
- Gauntlet round 1: `film/review/GAUNTLET_BRIEF.md`, pack `~/summit-assets/film/review/round-1/` (REVIEW.md when done).


Lead: the film worker on branch `launch-film` (worktree
`/Users/aristeguillochet/orca/workspaces/big-berlin-hack/launch-film`), Opus 5.5, ultracode, orchestrating
builder agents. Local commits only (no push, no PR, no team-board edits). **Finished film due Sun 29 Nov 12:00
Berlin** (submission 14:00). Rules for every worker: `film/PRODUCTION.md` (read it first).

Updated 2026-11-28 ~19:20.

## 1. Where the film is

| Part | State | Where |
| --- | --- | --- |
| Animatic v1 (stills only) | done | `~/summit-assets/film/animatic/summit-animatic-v1.mp4` |
| **Animatic v2** (current shippable cut) | **done**: real Liquid Glass app UI in 06–08, animated generic Cloud Assistant in 03–04, app-switch swipe into SUMMIT in 06 | `~/summit-assets/film/animatic/summit-animatic-v2.mp4`, preview `film/previews/animatic-v2-360p.mp4` |
| Screen composites | done (stills + UI, move baked) | `film/scripts/comp/ui_comp.py` → `~/summit-assets/film/renders/comp/shot-XX/` |
| Cut assembly | done, two equivalent builders | `film/scripts/comp/cut_np.py` (numpy + ffmpeg, no Blender slot, 90 s) and `film/scripts/cut.py` (VSE) |
| Cloud render pipeline (Verda) | done, smoke-tested ($0.54 of the $50 cap) | `film/remote/` (README), ledger `~/summit-assets/film/remote/spend.json` |
| Sound | in progress (sound agent) | `film/scripts/sound/` → `~/summit-assets/film/sound/mix/` |
| Goat (Rust) | in progress (rust-builder) | `film/scripts/assets/rust*.py` → `~/summit-assets/film/blend/rust.blend` |
| Gear (boots, crampons, pack, pennant) + shot 01 | in progress (gear-builder) | `film/scripts/assets/gear.py` → `gear.blend`, `remote/shot-01/` |
| Phone + inserts 07/08 | in progress (phone-inserts) | `film/scripts/assets/phone.py`, `film/scripts/shots/shot08.py` → `remote/shot-08/` |
| Glacier + collapse, crest + clouds + terrain, shots 10/14 | in progress (world-builder) | `film/scripts/assets/{terrain,glacier,crest}.py`, `LAYOUT.md` |

## 2. Owner decisions in force (from the coordinator)

- Phone screens = the team's newest **Liquid Glass** app: `~/summit-assets/film/ui-plates-glass/` (01-home …
  06-route-options + one-take `hero.mp4`, 80 s with long holds). The old dark plates in `ui-plates/` are dead.
  The real app has no "Go around" button and no cyan "Suggested route" card: the result is the red AVOID card
  "Possible crevasse ahead" → "Show on map" → the map with three numbered lines and the red marker.
- **Final renders run on Verda cloud GPUs** (Cycles OptiX), never as full renders on this Mac. Hard cap **$50**
  for all Verda usage. Credentials: `~/.config/verda/credentials.env` (never print, log or commit).
- Downloads approved: Poly Haven set (done, `~/summit-assets/film/tex/`), Epidemic Sound music + SFX list (done,
  `~/summit-assets/film/sound/epidemic/`). Anything else needs the owner's yes (orca orchestration ask).
- Machine: max 2 Blender processes (`film/scripts/bl` enforces it), model lane has priority (heavy renders wait
  while `eval_llama` / `eval_mlx` / SummitBench run).

## 3. Screen timeline used by the composites (the 3D inserts match it)

- 06 (36 f): 0–8 app switch (Cloud Assistant out, glass home in) · 9–25 home · 26–29 camera button pressed ·
  30–35 camera sheet rises (recording 14.94 s →).
- 07 (36 f): 0–11 viewfinder · 12 shutter press + blink (×0.62, ×0.86) · 12–27 captured frame with the pressed
  shutter · 28–35 "Checking on this phone…".
- 08 (96 f): 0–9 checking · 10–15 AVOID card rises · 16–33 result · 34–37 "Show on map" pressed ·
  38–52 sheet drops onto the map (recording 58.53 → 59.16 s) · 53–95 detour map holds.
- 03 (36 f): typing field, last letters 2–12 · send at 14 (bubble rises) · spinner from 18.
- 04 (48 f): error lands 0–3 · "Try again" pressed 17–18 · spinner 19–28 · same error 29–47.

## 4. How to rebuild

```sh
BP=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
$BP -I film/scripts/comp/ui_comp.py                       # screen composites 03 04 06 07 08 (~4-10 min)
$BP -I film/scripts/comp/cut_np.py --out ~/summit-assets/film/animatic/summit-cut.mp4 [--audio mix.wav]
python3 film/remote/verda_run.py check | estimate | run --shots 10 14 --gpu ... --budget-usd N [--spot] | cleanup
```
Cut source priority per shot: `renders/final/shot-XX/*.png|jpg` > `renders/comp/shot-XX/*.png` > still + move.
Cloud frames land in `renders/cloud/shot-XX/`; the lead promotes reviewed shots to `renders/final/`.

## 5. Next steps (lead)

1. Review builder checkpoints (rust CP2 ~22:00, CP3 ~23:45; world glacier ~21:30, crest ~23:30; gear boots/pack/
   pennant ~21:30; phone shot 08 ~22:00) and send fixes.
2. Phase 2 shot agents once rust.blend + sets exist: 11 (+13) on the crest, 12, 09 (+02) on the glacier.
   If Rust doesn't beat the stills, keep those shots as stills (with their moves) and give the 3D effort to
   01, 07, 08, 10, 14.
3. Cloud renders per shot after review (spot, RTX 6000 Ada, packages lean: link is ~12 Mbit/s each way).
4. Sound mix onto the cut; final cut to `~/summit-assets/film/final/`; report to the coordinator with MP4 + stills.

## 6. Gotchas

- Blender 5.2: VSE `se.strips`; `media_type = 'VIDEO'` before `'FFMPEG'`; Eevee id `'BLENDER_EEVEE'`.
- ffmpeg 9: no `-vsync` (use `-fps_mode`), no drawtext (built without freetype); OpenImageIO has no FreeType.
- zsh: `$n:l` in a string is a lowercase modifier; use `${n}` in shell loops.
- The glass `hero.mp4` is VFR with long static gaps: always map by timestamps (`hero_times.csv`).
- Still 08's concept phone is wider than a real handset: `ui_comp.py` narrows it (shift 58 px) before pinning.
- Never "safe", "safely" or "safety" on screen; no real brands or logos.

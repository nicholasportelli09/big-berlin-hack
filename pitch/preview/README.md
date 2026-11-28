# SUMMIT pitch preview (3D)

A single, self-contained web page that plays the SUMMIT demo story on the real Zermatt terrain. Use it on the
pitch screen, as the background for the demo video, or as the laptop Plan B if the phone fails. It needs no
network: everything (three.js, terrain, imagery, bulletin, scores) is inside one HTML file.

**Honest framing (say this if asked):** the voice exchanges are scripted. The terrain, the imagery, the
avalanche bulletin and the model scores are real data. Relief is exaggerated ×1.3 (the slope and elevation maths
undo this, and the footer says so). The real app does the same steps live: WhisperKit -> fine-tuned model ->
tool call -> map / Phonon voice.

## Open it

```sh
cd pitch/preview
npm install          # once: three 0.187.0 + esbuild 0.25.12
python3 build.py     # writes dist/summit-preview.html (about 7.5 MB, gitignored)
open dist/summit-preview.html
```

`build.py` uses only the Python standard library plus `sips` (macOS) to shrink the imagery. Rebuild after:
- refreshing the SLF bulletin (`python3 data/fetch_slf.py`): the card, reply and footer pick it up;
- a new eval row in `model/results.jsonl`: rows labelled `tuned-*` replace the "Measured tonight" bar on the
  results slide. Only `base-*` and `tuned-*` rows are shown (the rehearsal row is skipped).

## Controls

| Input | Action |
|---|---|
| Space or the round button | pause / play (all animation stops on the director's own clock) |
| 1 to 6, or the chapter buttons | jump to a chapter (its start state is set instantly) |
| Left / right arrows | previous / next chapter |
| Drag | rotate the view |
| Scroll / pinch | zoom |

After a drag or zoom the slow camera drift resumes by itself after 4 s. The sequence loops forever.

## The six chapters

Every voice step uses the exact tool call format the model is trained on (`shared/tools.json`).

| # | Heard (scripted) | Tool call | What the map does |
|---|---|---|---|
| 1 Intro | none | none | Title "SUMMIT: Talk to the mountain. No signal needed."; glowing contour map, aerial imagery sweeps out from the Matterhorn, place labels appear |
| 2 Slopes | "Show me the slopes steeper than thirty degrees" | `set_layer({ layer: "slope", visible: true })` | Slope colours (30/35/40/45°) sweep across the terrain; legend appears |
| 3 Fly to | "Fly to the Hörnli hut" | `fly_to({ place: "Hörnli hut" })` | Camera arcs to the hut; its label highlights |
| 4 Avalanche | "What's the avalanche danger here?" | `get_avalanche_forecast({ place: "my_position" })` | SLF card (level, problems, aspect rose, elevation, valid from/to); orange hatching on slopes ≥30° on the bulletin's aspects above its elevation; spoken reply built from the bulletin |
| 5 Rescue | "Emergency. My friend fell, he's conscious but his leg is broken, there are two of us" | `create_emergency_report({ incident_type: "fall", casualties: 1, group_size: 2, injury: "leg", conscious: true })` | Red beacon and light beam on the Hörnli ridge; rescue card with GPS, LV95, altitude, "Call 1414 · Rega" / 112, SMS-when-signal note; "Breathing: not stated" (it was not said) |
| 6 Results | none | none | Camera pulls back; held-out results slide with animated bars |

The rescue position is a fixed point 30% of the way from the Hörnli hut to the summit. Its coordinates and
altitude are computed from the terrain, so they are real for that point.

## What is real

| Shown | Source |
|---|---|
| Terrain, 18 × 14 km (252 km²) | swisstopo swissALTI3D, `terrain/public/data/heightmap_u16.bin`, downsampled 10 m -> 20 m for the page |
| Imagery | swisstopo SWISSIMAGE, `terrain/public/data/texture.jpg`, 3200 px in the page |
| Place names and heights | `terrain/public/data/places.json` (8 of them are labelled) |
| Avalanche card and hatching | SLF bulletin for the Zermatt region, `terrain/public/data/slf_zermatt.json`, read at build time |
| Results slide | `model/results.jsonl`: base Qwen3.5-2B 78% exact match (emergency reports 4/9), base Qwen3.5-0.8B 50% (0/9), on the 50 frozen held-out commands, run offline on a laptop |
| Results note | The base 2B model invents rescue details nobody said ("0 casualties", "breathing: yes"), seen in our eval runs |

Not real: the voice (scripted text and timing), the "Airplane mode / No signal" pills (it is a web page), and
the fine-tuned bar until a `tuned-*` row exists. Footer credits: © swisstopo, avalanche bulletin © SLF.

## Files

| File | What it does |
|---|---|
| `build.py` | Packs data + bundled JS/CSS into `dist/summit-preview.html` |
| `src/template.html` | Page skeleton: header pills, hero, voice capsule, tool-call chip, reply, cards, results, nav |
| `src/style.css` | Dark glass UI; phone layout under 900 px |
| `src/main.js` | Renderer, camera rig (orbit around a target), drag/zoom, label placement (hidden behind ridges, no overlaps) |
| `src/terrain.js` | Terrain mesh and shader: contour hologram, imagery reveal, slope layer, SLF aspect layer, beacon, fog, diorama walls; WGS84 -> LV95 |
| `src/director.js` | The scripted sequence: chapters, camera shots, tweens on a pausable clock, jump-to-chapter states |
| `src/ui.js` | Voice capsule, transcript, tool-call chip, reply, avalanche + rescue cards, results bars, labels, nav, footer |

Map scale: 1 world unit = 10 m, y = 0 is 1400 m, vertical ×1.3. The SLF layer marks slopes ≥30° that face one of
the bulletin's aspects and lie above its lower elevation; it is a visual aid, never a statement that other
slopes are safe.

## Checked

28 Nov 2026, Chrome via Playwright: all six chapters at 1440 × 900 and at phone size 402 × 874, 60 fps on this
Mac, no horizontal scroll, no console errors. Not tested on a real phone or a projector.

## Ideas not built

- Show the real fine-tuned model's numbers (automatic once the `tuned-*` row lands; rebuild).
- Record the sequence as the 2-minute demo video background.
- Live mode: drive the page from the real model through `window.summit.apply(cmd)` (the terrain lane's page).

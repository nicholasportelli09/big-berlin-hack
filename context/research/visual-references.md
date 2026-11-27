# Visual references for SUMMIT

## TL;DR
1. The best 3D outdoor apps (FATMAP, which closed in 2024, PeakVisor, onX Backcountry, Apple Maps, Strava Flyover) share one move: **imagery is the hero and the UI is minimal glass on top**. They use a few strong overlay colours with thin white outlines and dark halos, never boxed panels.
2. Strava's Flyover (FATMAP's descendant) shows that a **cinematic route film** is the "wow" moment. Draw the line as you fly, then end on the summit.
3. Voice UIs that feel premium (Siri's edge glow since iOS 18, ChatGPT's voice orb) use **one living shape with four distinct states**: idle, listening (reacts to mic level), thinking, speaking. There is no text wall; a short transcript fades in.
4. "Mission control" HUD styling (monospace numerals, hairline rules, corner ticks) adds credibility for coordinates, height and bulletin age. Use it sparingly, only for data.
5. A proposal sits at the end: graphite and ink palette, imagery-first, EAWS and swisstopo colours reserved for hazard data, a white route, and an ice-blue voice orb. Safety text is always neutral, dated and sourced.

---

## 1. Outdoor and mapping apps
| App | What to take |
|---|---|
| **FATMAP** (closed by Strava on 1 Oct 2024) | It set the standard for 3D ski-touring maps: satellite 3D by default, slope-angle and aspect overlays, route lines in bright white or cyan with a dark halo, and a clean bottom sheet with an elevation profile. Take its restraint and its "terrain first" framing. Its slope/avalanche layers were what users missed most after the shutdown. |
| **PeakVisor** | Tilted satellite "fly-over" map with a winter-mode toggle, tilt-angle chips, a layer-stack button, and a bottom route sheet with a "Plan route" pill. Also an AR compass/peak-label view. Take the peak labels with leader lines and the compact chips for view modes, which map well to `set_view`. Appllama screens: `1187259191/oth_noa82` (Fly-over Map), `1187259191/oth_ao6jd` (Tracking Map), `1187259191/oth_y6xse` (Compass AR View). |
| **onX Backcountry** | 3D trail maps, slope-angle shading, a basemap picker with thumbnails (Aerial / Terrain / Topo) and an "offline" status label in the sheet. Take the **visible offline status** and the thumbnail basemap switcher, which matches `set_layer(satellite/topo)`. Appllama: `1529165366/oth_kgsc2`, `1529165366/oth_8jker`, `1529165366/oth_mxrdy` (layer library), `1529165366/oth_wojuc`. |
| **Apple Maps** (3D cities, Flyover, hiking/topographic maps since 2024) | Smooth "look first, then travel" camera, soft atmospheric haze, labels that fade by distance, and SF Pro with rounded weights. Take the camera feel and label fading. Its hiking topo mode uses quiet contours with a green-brown tint, which is a good model for the `topo` look. |
| **Gaia GPS** | Dense layer catalogue with a strong legend screen. Take the **legend discipline**: every overlay has a one-tap legend with units and source. |
| **Strava** (3D maps, Flyover, 3D heatmaps) | Flyover is a cinematic 3D recap of a route on real elevation data. Take the pacing (ease in, draw the line, slow at the climax) and the brand-orange line on muted imagery. Use our own colour, but copy the contrast principle. |
| **Google Earth** | The canonical fly-to arc, atmosphere and sky gradient, and a "tour" mode. Take the aerial perspective (distance fading to blue-grey) and the title cards that appear when you arrive. |
| **OS Maps** (3D route navigation) | Shows a 3D route on terrain with progress. Useful as a "done vs remaining" reference. Appllama: `978307846/oth_r4xrx`. |
| **swisstopo app / map.geo.admin 3D** | The local "truth" look: users in Switzerland know swisstopo's slope colours and map style. Matching them builds instant trust. |

### Route-view references (whole-route 3D)
- **Strava Flyover**: the route film; the line draws progressively and the camera trails with a look-ahead.
- **FATMAP route pages**: whole route framed side-on, with the elevation profile synced to a scrubber on the line.
- **PeakVisor fly-over plus route sheet**: tilted overview with a route card below.
- **OS Maps 3D route navigation**: GPS dot on a 3D line, with the walked part dimmed.
- Pattern to adopt: an **overview, side-on** shot with a profile strip at the bottom. Scrubbing the profile moves a marker on the 3D line. Saying "fly the route" plays the film, and waypoint cards (hut, ski depot, summit) slide in as the camera passes them.

## 2. Voice UI references
| Reference | What to take |
|---|---|
| **Siri (iOS 18+)** | The glow wraps the screen edge and ripples with the voice, so the content (the map) stays visible. This suits SUMMIT: the terrain never gets covered. |
| **ChatGPT voice mode** | A single orb that breathes when idle, deforms with input level and pulses when speaking. Mute and stop controls sit at the bottom. Take the **single-object state machine** and the large, glove-friendly stop button. |
| **Rabbit r1** | Hardware push-to-talk with a playful orange identity. Take the push-to-talk certainty: a clear "I am listening now" affordance, important with wind noise and gloves. |
| **Humane Ai Pin** (discontinued in 2025) | Projected, minimal and glanceable. Mostly a lesson in what not to do: voice-only with no visual confirmation erodes trust. Always echo the parsed command visually ("Showing slope > 30° · Zermatt"). |
| Appllama voice screens | `6670790792/oth_610uc` (voice assistant listening, dark), `6743953410/oth_ffeei` (voice chat listening on black). Generic, but useful for orb sizing on black. |

## 3. Cinematic HUD / "mission control"
- References: SpaceX Dragon and NASA mission-control displays, film UI studios (Territory Studio's work for *The Martian*, *Blade Runner 2049*), and aircraft synthetic-vision displays (Garmin SVT), which are the closest real analogue to "3D terrain + hazard + position".
- Take: monospace tabular numerals for E/N, height, slope and accuracy; hairline 1 px rules; corner ticks around the focus area; small-caps labels; data that **states its age** ("GPS ±8 m · 4 s ago", "Bulletin 08:00 · 3 h old").
- Avoid: scan lines, glitch effects, neon everywhere. On a sunny glacier at 4000 m, contrast and legibility beat style.

## 4. Proposed visual direction (PROPOSAL, for the team to react to)
**Palette**
- Base UI: graphite glass `#0E1114` at 72 % with a backdrop blur, hairline `rgba(255,255,255,0.12)`, text `#F2F4F5` / secondary `#9AA3AB`.
- Accent (voice and interactive): glacier ice `#8FD3FF`. It is the only non-data hue in the chrome, so hazard colours never compete with it.
- **Reserved data colours:** EAWS danger levels (`#CCFF66 #FFFF00 #FF9900 #FF0000` plus a red/black chequer for 5) and the swisstopo-matched slope ramp (yellow, orange, red, violet, dark grey). Never use these hues for buttons or decoration.
- Route: white `#FFFFFF` core 4 px with a 2 px dark halo `rgba(0,0,0,0.55)`; done portion at 55 % white; GPS: ice-blue dot with a white ring.
- A light/"high sun" variant has the same structure, with the glass going to `#F7F8F9` at 80 %. Test it outdoors.

**Type**
- SF Pro (system) for UI. Keep **SF Mono or SF Pro tabular figures** for all numbers (height, slope, coordinates, times).
- Sizes: 15–17 pt body, 13 pt minimum for captions. Place names on the terrain are 13–15 pt semibold with a 1.5 px dark halo, fading out beyond about 6 km.

**Motion principles**
- Camera: look first, then travel. Use ease-in-out and 1.2–3.5 s flights scaled by distance. Never roll.
- Overlays fade in over 240 ms and never pop, which reads as "data arriving". Route lines draw on over 600 ms.
- Rive is for the voice orb and small state transitions only. The map is never decorated.
- Reduce Motion: cuts and cross-fades, no pulses, a static orb with a state label.

**Voice states** (one orb, bottom centre, about 64 pt; edge glow optional)
| State | Look | Copy |
|---|---|---|
| Idle | Small, dim ice ring, slow 4 s breathe | — |
| Listening | Ring expands and the radius follows mic RMS; faint edge glow | Live partial transcript, 1 line |
| Thinking | Ring turns into an orbiting arc (0.8 s) | "Understanding…" (≤ 400 ms, often skipped) |
| Acting | Ring snaps to a check and a command chip appears | "Slope > 30° on · Zermatt" |
| Speaking | Soft pulse synced to TTS amplitude | Short answer text, auto-dismiss |
| Error / not understood | Ring jitters once, amber outline | "Didn't catch that, try 'fly to Hörnli hut'" |
| Offline (always true) | Small "On-device" badge | Builds trust: nothing leaves the phone |

**Overlays and safety wording**
- Every hazard layer has a persistent legend chip: `Slope · swisstopo classes · from 10 m DEM`, `Avalanche · SLF · issued 27 Nov 17:00 · valid to 28 Nov 17:00`.
- Bulletin age escalates visually: under 24 h neutral, past validity amber "Out of date", over 48 h the layer is desaturated with an "Old bulletin, do not rely on it" banner.
- Fixed phrasing (never "safe", "OK", "green light"):
  - "This shows slope steepness from a terrain model. It does not tell you if a slope is safe."
  - "Danger level 3, considerable, in Zermatt region. Core zone: N–NE–E–W–NW above 2400 m. Danger also exists outside it."
  - "Not flagged by this layer" in place of any implied all-clear.
- Spoken answers end with the source and age ("…according to the SLF bulletin from this morning").
- The emergency report screen is high-contrast, plain and calm: big type, LV95 and WGS84 coordinates in mono, the 1414 (Rega) and 112 numbers. No glass and no animation.

## Sources
- FATMAP shutdown: https://techcrunch.com/2024/06/26/strava-to-shutter-3d-mapping-platform-fatmap-18-months-after-acquisition ; user reaction and replacements: https://peakvisor.com/en/news/FATMAP-replacement.html
- PeakVisor: https://peakvisor.com/
- onX Backcountry: https://www.onxmaps.com/backcountry
- Apple Maps hiking/topo: https://www.apple.com/maps/ ; https://www.theinertia.com/mountain/strava-hiking-app-market-users-alltrails-apple/
- Gaia GPS: https://www.gaiagps.com/
- Strava 3D maps: https://bikeradar.com/news/strava-3d-maps ; Flyover: https://9to5mac.com/2026/06/11/strava-expands-hiking-tools-with-better-maps-route-planning-and-trail-navigation/
- Google Earth: https://earth.google.com/web/
- swisstopo map viewer: https://map.geo.admin.ch/
- Siri: https://www.apple.com/siri/
- ChatGPT voice mode FAQ: https://help.openai.com/en/articles/8400625-voice-mode-faq
- Rabbit r1: https://www.rabbit.tech/
- Humane (discontinued): https://humane.com/
- Territory Studio (film UI): https://territorystudio.com/
- EAWS colours: https://www.avalanches.org/downloads/
- Appllama screen refs (open with `get_screen`, screen_ref `app_id/screen_id`): PeakVisor 1187259191 (oth_noa82, oth_ao6jd, oth_y6xse), onX Backcountry 1529165366 (oth_kgsc2, oth_8jker, oth_mxrdy, oth_wojuc), OS Maps 978307846/oth_r4xrx, voice 6670790792/oth_610uc, 6743953410/oth_ffeei. Appllama media links expire after about 1 h, so none are embedded here.

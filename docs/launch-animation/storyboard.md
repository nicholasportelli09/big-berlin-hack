# SUMMIT · Launch storyboard

**22.0 seconds · 9 shots · 16:9 · Big Berlin Hack / Distil Labs “Going Offline”**

**Submission:** Sunday, 29 November 2026 at 14:00 Berlin time.

A mountain goat in a rust-orange mountaineering suit spots an open crevasse, checks it offline, and follows a different line to a summit barely above the clouds. Keep the crevasse, the camera preview, and the map marker aligned across the cuts. The cut from phone to ridge compresses the travel time.

## Phone and title references

The repo brief and team note use **SUMMIT**. This is the working title pending owner confirmation. No native SwiftUI screens or approved mockups were found in the checked-out or fetched Git refs. The phone previews are **placeholders** based on the terrain branch at `f3834d0`: shaded Zermatt terrain, dark translucent rounded cards, an SLF bulletin card, and a cyan proposed route. Swap in recordings from the iPhone build when available. The camera hazard flow is a stretch feature, so use these shots as a concept preview until the team verifies the flow on the phone. [Project brief](../../context/BRIEF.md) · [Camera and routing contract](../../context/CONTRACT.md) · [Terrain reference](https://github.com/nicholasportelli09/big-berlin-hack/tree/f3834d0/terrain).

## Shot list

### 01 · Across the glacier · 0:00.0–0:02.0 · 2.0 s

- **Camera** — Low wide tracking shot, 24 mm feel. Travel left to right alongside the goat.
- **Action** — A horned mountain goat in a rust-orange suit, harness, pack, and crampons hikes uphill across blue ice. Set the ridge in the distance and leave space ahead.
- **Sound** — Crampon crunch, fabric rustle, and cold wind. A single low note enters.

### 02 · The break in the ice · 0:02.0–0:04.0 · 2.0 s

- **Camera** — Over the shoulder, 40 mm feel. Ease forward as focus moves from the horns to the ice.
- **Action** — He stops short. A clearly visible dark zigzag with blue ice walls cuts across his line. His eyes follow the crack to the right.
- **Sound** — The last footstep stops. Leave wind in the gap, with a dry ice tick.

### 03 · Phone out · 0:04.0–0:06.0 · 2.0 s

- **Camera** — 65 mm close-up. Follow the phone out of his chest pocket, then settle square to the screen.
- **Action** — His gloved split hoof lifts the phone. A second hoof taps the app icon and reaches for the camera button. Keep the contact below the map HUD.
- **Phone · placeholder** — SUMMIT opens on the 3D Zermatt map. Show a dark avalanche bulletin card, an airplane/offline indicator, and a large camera button.
- **Sound** — Zipper pull, glove drag, two soft taps.

### 04 · Take the photo · 0:06.0–0:08.5 · 2.5 s

- **Camera** — Locked over-the-hoof insert, 75 mm feel. Match the position of the phone from shot 03; keep the real ice soft behind it.
- **Action** — Freeze the composition as the hoof presses the shutter. The same black zigzag and blue wall sit inside the camera frame.
- **Phone · placeholder** — Full-bleed camera preview, framing guides, and a circular shutter. After the press, hold the captured frame with “Checking photo offline…”. Cut on the check to compress the wait for the pitch.
- **Sound** — Short shutter click. Wind drops slightly under the check.

### 05 · A different line · 0:08.5–0:12.5 · 4.0 s

- **Camera** — Locked, nearly square phone insert, 85 mm feel. Keep the screen tall and glare-free through the full read.
- **Action** — Give “Possible crevasse” the first two seconds. Bring up the cyan line around the amber marker over the next half-second. Hold the full result for the remaining 1.5 seconds.
- **Phone · placeholder** — One combined result and reroute view. The card reads “Possible crevasse” / “Go around”. The terrain app proposes a cyan detour around the marked area under “Suggested route”, with “Check conditions before proceeding” visible. Preserve the airplane/offline indicator.
- **Sound** — One subdued result tone. Add a restrained rising note as the route appears.

### 06 · Up to the crest · 0:12.5–0:16.0 · 3.5 s

- **Camera** — 28 mm wide follow shot. Track up behind him and crane gently as he tops out.
- **Action** — Match-cut the cyan bend to the curve of a snow ridge. He climbs up and right along the new line, then steps onto a tiny summit lip just above a dense cloud deck. He throws his head back and grins.
- **Sound** — Two close boot crunches and a short musical lift as the clouds come into view.

### 07 · Plant the flag · 0:16.0–0:18.0 · 2.0 s

- **Camera** — Low medium shot, 45 mm feel. Hold the goat against the sky with snow visible under the pole.
- **Action** — He pulls a rolled pennant from his pack and drives the pole into the summit snow. The small rust-orange flag snaps open.
- **Sound** — Cloth snap and a compact snow thump.

### 08 · The valley answers · 0:18.0–0:20.0 · 2.0 s

- **Camera** — Begin on the planted flag and goat; dolly back and up into an 18 mm-feel valley wide. Leave open sky for the title.
- **Action** — Beside the flag, he looks out across the valley and throws his head up to bleat. The summit shrinks to a point above the cloud sea.
- **Sound** — One unmistakable goat bleat, followed by quieter echoes across the valley. Duck the score under the call.

### 09 · Title over the clouds · 0:20.0–0:22.0 · 2.0 s

- **Camera** — Carry the same wide shot into a gentle settle. Keep the summit below the title.
- **Action** — Fade **SUMMIT** into the negative space over 0.5 s. Hold for 1.5 s, then cut to the pitch.
- **Sound** — Wind and the final echo fade into a short resolved chord.

## 3D tool: three.js vs Blender

**Use Blender with Eevee for the pitch opener.** Build one stylized alpine set, reuse it across cuts, and keyframe a pre-rigged goat. Start with the phone insert and a one-second cloud/crest test. Use modeled tufts on the face and horns, opaque rough snow, blue ice faces, and layered cloud cards or one shallow volume. Keep the crest just above the cloud plane. Composite flat phone recordings or renders into the screen with four-corner placement, keeping a foreground hoof mask above the UI. For the 22-second cut at 24 fps, budget 528 frames at 1080p. Time the cloud-heavy test and use cloud cards or lower samples if it misses the available window. Export an H.264 MP4 with stereo audio for the pitch edit. If the same clip is wanted in the app, bundle that file for offline playback. [Blender Eevee](https://docs.blender.org/manual/en/latest/render/eevee/index.html) · [Blender plane tracking composite](https://docs.blender.org/manual/en/latest/compositing/types/tracking/plane_track_deform.html).

**Use three.js if an interactive app scene is the deliverable or the team already has a scene and animated goat GLB ready.** The existing web terrain can supply mountain geometry. Bake the goat animation and fur tufts or cards into the asset. Use lightweight snow/ice materials and billboard cloud layers for iPhone; test cloud overlap and frame pacing early. Use textures for the phone or composite the flat inserts afterward. The scene draws in real time, while a pitch video still needs a stable 24 fps capture, encoding, and sound mix. In-app use needs bundled assets and device testing in the offline WKWebView. [three.js GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html) · [three.js AnimationMixer](https://threejs.org/docs/pages/AnimationMixer.html).

**Assets either way** — A licensed or team-owned goat mesh and rig with climb, stop, phone grip/tap, flag plant, and bleat poses; suit, pack, harness, crampons, phone and pennant; one glacier mesh with a crevasse, a short crest, snow/ice materials, and layered clouds; approved iPhone screen captures or labeled concept plates; cleared music, wind, crunch, shutter, flag, and goat bleat with echo; approved wordmark.

## Open questions for the owner

- Is **SUMMIT** the final on-screen name and wordmark, including casing?
- Is the stylized orange-suited mountain goat approved, and is there a ready-to-use rig or mascot asset?
- Who can supply final iPhone recordings of home, camera, hazard and reroute? If the camera flow misses the deadline, should the pitch label this sequence as a concept preview?
- Which music and goat bleat are cleared, and can the bleat lead the mix?
- Is this a 16:9 pitch opener only, or should the edit also be framed for an in-app crop?

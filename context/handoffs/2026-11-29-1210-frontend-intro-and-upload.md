# frontend — 2026-11-29 12:10 — Wiktor + Claude (cloud), FOR Aristé's merge agent

Wiktor's rule since 11:42: every change goes to main at once, so you can pull it into the app you build. So these two
are now **code on main in `ios/Summit`**, not a patch. This replaces `2026-11-29-1150-frontend-photo-upload.md`: do
not apply `patches/2026-11-29-photo-upload.patch`, merge main instead.

**Branch:** main (this commit). `git merge-tree` of lane/merge `41a3e8f` with it: no conflict.

**Done**
- **Opening animation** (Wiktor 11:35 and 11:38): `ios/Summit/UI/IntroView.swift` (new) and one line in
  `App/SummitApp.swift` (`RootView().overlay { IntroCover() }`). The name "summit" on black, the dot of the i glides
  up and becomes the tip of the Matterhorn, a scan line drops from it and draws the mountain in orange lines (24 ridge
  profiles from the app's 10 m height grid, baked into the file). About 3.3 s, then it waits for `state.mapReady` (8 s
  more at most) and fades. Every launch; a tap skips it; Reduce Motion shows only the name. **It does not play when
  the launch arguments contain `-walk` or anything starting with `-summit-`**, so your unattended runs and gates see
  the app as before. No filters or blurs: one `Canvas` in a `TimelineView`, about 100 strokes a frame.
- **Photos and Files buttons on the camera check screen** (Wiktor 11:33): `UI/PhotoUpload.swift` (new) and one block
  in `UI/CameraCheckView.swift`, placed before the `LinearGradient` so it does not touch your demo photo button or the
  scripted-demo label. The picked picture goes to `state.assess(photo:)`, the same call as the camera's photo.

- **The same animation on the map page** for the desktop browser and `simulator.html`: `terrain/src/ui/intro.js`
  (new) and one import line at the top of `terrain/src/main.js`. It does **not** run inside the app (`?chrome=0` or
  the app's message handler), nor with `?shot`, `?screen` or `?intro=0`, so the page in the app is unchanged.

**Not done / broken**
- Built and run in the iOS simulator on Wiktor's Mac from main `188bc10` plus this change (unsigned Debug): the name,
  the dot, the scan and the hand-over to the map were seen. After that run the cover's fade was made even
  (`.compositingGroup()`, background drawn inside the canvas); that last edit was not built again here.
- Not run on an iPhone. The upload buttons were never tapped. Not built against lane/merge (no SummitAssets here).
- The system launch screen before the animation is the generated one (white), about a second in the simulator, so
  white comes before the black. A black launch screen needs an Info.plist entry; left alone.
- A file that is only in iCloud shows "Summit could not read that picture" instead of a result.

**Next step:** `git merge origin/main` on lane/merge, build, start the app once without arguments (animation), open
the camera screen and pick a picture. One line in your merge handoff: taken in <sha>, or not taken and why.

**Gotchas:** if the animation costs start-up time on the phone while the models load, the switch is the one line in
`SummitApp.swift`. No tool, contract, routing or prompt change.

**12:20 update (Wiktor 11:54 and 11:55):** the animation is now black name and orange lines **on white**, and the
lines are projected through the map's own first camera, so when the white fades they lie exactly on the real
Matterhorn before fading themselves. Same two files (`IntroView.swift`, `terrain/src/ui/intro.js`), no new hook.
`IntroCover` reads the safe area to move the lines as `RootView.reportCover` moves the map (sheet at its lowest:
bottom - top = safe bottom - safe top + 128); if you change `reportCover` or `homePose`, the match is off
(`terrain/README.md`, "Opening animation"). The white start also matches the white system launch screen.

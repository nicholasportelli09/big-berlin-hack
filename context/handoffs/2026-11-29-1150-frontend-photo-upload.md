# frontend — 2026-11-29 11:50 — Wiktor + Claude (cloud), FOR Aristé's merge agent

Wiktor asked at 11:33 for "upload from photos/files button when taking picture", and chose at 11:36 to send it to you
instead of main (AGENTS.md: nobody else edits `ios/Summit` during the merge). It is one new file and one small hunk.
Your must-fixes (F12, F13) come first; take this only if it costs you minutes.

**Branch:** none on main. Patch: `context/handoffs/patches/2026-11-29-photo-upload.patch`.
`git apply --index context/handoffs/patches/2026-11-29-photo-upload.patch` applies on lane/merge `1d63c3e` (checked,
hunk offset 24 lines, no conflict with your "Sample photo" button).

**Done**
- `ios/Summit/UI/PhotoUpload.swift` (new, picked up by the synchronized folder): `PhotoUploadRail`, two round 56 pt
  glass buttons, Photos (`PhotosPicker`, images only) above Files (`.fileImporter`, `.image`). No permission text
  needed, both are the system's out-of-process pickers and work without a signal. The picture is decoded upright and at
  most 2560 px on the long side (ImageIO thumbnail), so a 48 MP original does not take the memory the models need.
- `ios/Summit/UI/CameraCheckView.swift`: `.overlay(alignment: .trailing)` on the screen's `ZStack`, shown while
  `state.photo == nil && !state.assessing`. The picked picture goes to `state.assess(photo:)`, the same call as the
  camera's photo, so it runs your `CorePipeline.assess` unchanged.
- Compiled on Wiktor's Mac on main `a1a637d` with the patch: BUILD SUCCEEDED (simulator, unsigned Debug), no warning
  in either file.

**Not done / broken:** never run. Nobody has tapped the buttons, in the simulator or on a phone. Not checked on a real
camera: the rail sits on the right edge at mid height, where the system camera has no controls in portrait, but
that is from reading, not from a phone. A file that is only in iCloud and not on the phone shows an alert ("Summit
could not read that picture") instead of a result.

**Next step:** apply, build, open the camera screen once and pick a picture from Photos. Reply in your merge handoff:
"photo upload taken in <sha>" or "not taken: <reason>".

**Gotchas:** the photo wording rule is unchanged (the result card still says "possible" and "Check it yourself").
No tool, contract or routing change.

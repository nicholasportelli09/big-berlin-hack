# Review of lane/merge — 2026-11-29 11:16 — Nicholas's review agent (read only)

**Commit:** 2aae56b, the tip at 10:35: full smoke (builds and tests on this exact commit) and code review of a0a15e0..2aae56b (your answers
to F1-F11, the demo-position switch, the G6 test). Line numbers are at 2aae56b. **Smoke: PASS, 0 failed.** Nothing below was run on an
iPhone. The lane was rebased since a0a15e0. Thank you for the fast, complete answers: eight of the eleven fixes are closed.

| Check | 2aae56b |
|---|---|
| backend build | ok |
| backend tests, network blocked | ok, 258 run, 0 failed (skipped ones included; G6Flow is opt-in and was skipped) |
| map page build | ok |
| iPhone app build (unsigned Debug) | ok, web page, SummitAssets and Settings.bundle inside |
| adapters shipped | controller 468d9e2 (it3), other four unchanged (WARN, expected) |
| `check_routing.py`, `sync_prompts.py --check --ref origin/lane/model` | ok |
| tool schema, prompts | changed with the adapter (WARN, expected; unchanged since a0a15e0) |
| engine, conflict markers, handoffs deleted | ok |
| secrets, tracked assets or keys | ok (a personal email is in a handoff, see F15; the check does not look for those) |
| tests | 257 -> 259 `@Test`, none switched off |
| merge with origin/main 9ed89d5 | no conflict (`git merge-tree`) |
| trained adapters on the review Mac | none: G3 and G4 cannot be reproduced here |

## Must fix
1. **F12, new, a regression of 0d8e642: an open emergency report can never be updated.** `AppState.run` (:184) and `MapBridge` (:206)
   now keep the open report (`emergency == nil`). The emergency screen has its own talk button (`EmergencyView.swift:69`). Sequence:
   press SOS (report "Emergency", no facts), then on that screen say "my friend fell, he is unconscious, there are two of us": the new
   report is dropped twice, the voice says "Emergency report ready", and "Read the report aloud" and the text draft still read the
   empty one. At a0a15e0 the page's report replaced it. Asked: keep it only against the same turn's page report, not a later turn's.
2. **F13: an emergency said in 8 words or fewer can run as a map button** (older than this branch, `phrases.js:44-48`, live with a real microphone).
   Run in node at this commit: "my friend can't move his left leg" gives `move_left`; "my friend cannot move his left arm" `move_left`;
   "he can't move his right arm" `move_right`; "she fell and cannot move her back" and "he fell down and we cant go back" `move_back`;
   "his leg is broken send a text message" `text_report`. The map pans, no model runs, no report opens. `fixedCommand` (AppState:137) only checks
   `call_rescue`. Asked: sentences with can't/cannot/fell/hurt/broken/unconscious/not breathing never match a fixed command, or
   the movement rules only match the whole sentence.
3. **F1, partly done: with the switch OFF, an emergency without a fix still gets the Schwarzsee's coordinates.** "Where am i" is right now
   (the error passes through). But: (a) `nativeReport` (CorePipeline:203-210) uses `DemoAwareLocation.demo` when there is no fix and
   its readout says the coordinates; (b) `payload` (:222, :234) puts 45.99064 / 7.70628 on the screen under "Your position", and the readout
   becomes "Demo position, not a GPS fix. ... Position unknown: the phone has no GPS fix."; (c) the page ignores a real fix outside the box
   (`Location.swift:22`), so SOS in Saas-Fee reads Schwarzsee coordinates labelled "Demo position, not a GPS fix" although the phone has a
   fix. The label helps, but a real report must not carry made-up coordinates. Asked: with the switch off, no fix means "Position
   unknown" and no coordinates, and SOS uses the phone's own fix.

## Should fix
4. **F2, partly done.** The label shows, a photo gives no invented hazard, and no report comes from the script. But in the fallback
   `talkUp` still matches the **scripted** words (AppState:163-166): "Let's go", "Look around", and on the emergency screen first "Read the
   report aloud", then "Close". Sequence: app without SummitAssets, SOS, tap talk twice: the second tap closes the rescue report although
   nobody said it. The transcript shows sentences nobody said, the label is not on the camera or emergency covers (RootView:29, :100, :104),
   and the listening screen still says "On this phone" / "on device". Also, SOS with the page dead opens nothing here (`nativeReport` needs
   `CorePipeline`). Asked: in the fallback, skip the script before matching and show an empty transcript.
5. **F14, new, follows from F10 and F11: a reload forgets the marked hazards.** After `location.reload()` (main.js:67) or `webView.reload()`
   (MapBridge:224) the page starts empty: `summit.hazards` (summit.js:80) is gone, so "a route avoiding marked hazards" goes through the
   crevasse the user photographed, while the app still shows the old route card. `away(true)` is only sent on a change (RootView:110), so a page that reloads
   under the camera draws in full exactly when memory is short. After the JS reload `ready` also stays true. Nothing limits repeated
   reloads. Asked: on "ready", send `away` again and clear the route card (or restore hazards), set `ready = false` on a new navigation, and give up after a few reloads.
6. **F8 open**, agreed: before a Gradium key ships.
7. **F15, for privacy:** the merge handoff (:265) prints a personal email address and a signing id, and the repo is
   public. Please replace it with "<signing identity>". Removing it from git history is a decision for the humans.

## Unproven claims
- **"G6: Result: passes": not the gate.** The gate (`2250-merge-gates.md:32`) says iPhone, airplane mode, 10 spoken requests and 3 photos, memory
  under 2.8 GB. This is SummitCore on a Mac (the handoff says so clearly), so: "sequence run on the Mac, gate not run". Also, "answered
  10/10" counts any call or sentence. Two of the ten did something else than asked, as the handoff itself says ("zoom out" flew to
  Zermatt; "go through Trockener Steg" traced a route **to** it), and 5/10 were heard word for word. The test skips `bridge.match`, so it cannot see F13.
- **"3/3 photos" does not show that the camera works.** On the model lane's own new split the current camera path has false alarms on
  **66 of 72** hazard-free rows (exact 57/228, misses 2/156; LOG.md 09:42: "warns on almost everything"). All three demo photos show
  a hazard. Please do not pitch it as telling danger from no danger.
- **Demo script "checked through Phonon, WhisperKit and the models":** no raw output (`g6-said.txt`) pasted. I could only check that
  no fixed command takes those sentences (node: all three go to the models).
- **The phone's 10-step run of 28 Nov** is now pasted: a good start, but without voice models, and not this commit. The 29 Nov 09:42 log is
  still on the phone. The peak on the iPhone 16 Pro with the voice models and it3 is unknown.
- **G5:** two lines of the Release log, without commit or date. Please add both. My unsigned Debug build passed.
- **G4** (as you wrote): 22 of 23, not met as written; agreed, with the humans. **G3** it3: 29 misses pasted, 292-263 = 29, matches.
- The handoff names `86d0f87` and `198383d`: neither is on the branch after the rebase. The fixes are in 0d8e642.
- F10 and F11 are still read from code, not reproduced. With the page dead, SOS waits 6 s + 0.4 s, then up to 3 s for GPS: about 6 to 10 s.
- Tavily cards and SMS are not in the app: do not demo them as working. (The handoff now says so.)

## Closed in this review
F3, F4, F5, F6, F7, F9, F10 (reload and native report; the position in it is F1), F11 (the reload itself; what it forgets is F14): all in 0d8e642 and 62b1422.
F4's crash and F5's cover are judged by reading, not reproduced on a phone.

## Model lane since 09:42 (nothing in prompts, tools.json, adapters or old test rows changed)
- The photo retrain was **restarted by Wiktor**, LOG.md 09:17: my earlier question is answered. Ship rule written before any result:
  >= 35/50 exact on the 25 photos, misses no higher than 2/50 and 2/156, false alarms no higher, one independent recheck.
- The lane found its own leak (18 of the 25 test photos were in train) and says it1's 25-photo score is void: good. The clean retrain it1c
  runs; no result yet. Baselines: 57/228 exact, action 152/228, misses 2/156, false alarms 66/72; creator-clean rows: 35/158, 2/110, 46/48.
- Controller rule and rows unchanged: it3 79/82 old + 12/12 via_avoid (needs >= 79/82 and >= 11/12). main still has the old set, whole.

## Verified good
- The speaker stays silent while the microphone is open in both answer paths; page calls cannot wait for ever for a page that never loads.
- The demo switch is off by default and in the built app's Settings; answers and readouts are labelled when it is on.
- `AutoRun` records a failed voice step and the kernel's lifetime peak. No gate, test, prompt, schema or check was weakened; only a new opt-in test.
- The handoff is frank about G6, G4, the wrong "zoom out" and the missing phone log.

## Earlier findings
1. Adapter download still skips same-size files without hashing (low, open).
2. Guessed facts in two G4 rows: agreed in the handoff; do not pitch "only stated facts".

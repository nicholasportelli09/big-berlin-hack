# SUMMIT for iPhone (`ios/Summit`)

SwiftUI app for the offline alpine assistant. The 3D Zermatt map is the terrain page (`terrain/`, built into
`Resources/TerrainWeb`) in a `WKWebView`, served from the bundle over `summit://terrain/` (no network). Every
control, card and screen on top of it is SwiftUI in the launch film's look: dark translucent panels, cyan
route line, SUMMIT wordmark, Offline badge. Works with Wi-Fi and cellular off.

## What works

| Flow | State |
|---|---|
| Home: map, Offline badge, avalanche bulletin card (level + issue time, "Expired" when out of date), SOS, Camera button, command bar | Simulator; UI test |
| Camera -> "Checking photo offline…" -> "Possible crevasse · possible hidden crevasse · snow bridge" -> **Go around** -> cyan detour around the marked area, "Suggested route" card | Simulator; UI test `testCameraHazardDrawsDetour` |
| Typed commands -> engine -> tool calls: `fly_to`, `set_layer`, `set_view`, `show_route`, `trace_route`, `get_terrain_info`, `get_avalanche_forecast` go to the map page; lookups read `Resources/Content`; `get_my_position` reads GPS (nearest place, LV95, heading); `create_emergency_report` opens the rescue report; `vision` opens the camera. Answers are shown under "what you said" and spoken (system voice) | Simulator; UI test `testCommandsAndRescueReport` |
| Push-to-talk: hold or tap the microphone; on-device `SFSpeechRecognizer` (`requiresOnDeviceRecognition`) | Builds; needs a device with on-device dictation for the language |
| Rescue report (CONTRACT section 4): LV95 + GPS + elevation + nearest place, every field editable, Rega's call script filled in and read aloud digit by digit, SMS draft to 112, 1414 / 112 / 144, the pack's cards for the incident, saved as JSON in Application Support | Simulator; UI test |
| Signed build for the iPhone 16 Pro | Archive signs; not installed yet |

## Build and test (Simulator)

```sh
cd ios/Summit
xcodegen generate                                  # after adding or removing files (project.yml is the source)
sh Scripts/simulator-walkthrough.sh "iPhone 16 Pro"  # UI tests; one screenshot per step in out/simulator/
```

The Simulator always runs the demo: position at Schwarzsee, the bundled glacier photo in the camera, the scripted
`DemoEngine`. Open `Summit.xcodeproj` in Xcode 26 to run it by hand. The build copies `terrain/public/data/` into
the app as `TerrainData/`.

## On the iPhone

```sh
sh Scripts/iphone.sh build                     # signed archive; needs no phone (team read from the keychain's
                                               # Apple Development certificate; SUMMIT_TEAM overrides)
sh Scripts/iphone.sh install                   # the only paired iPhone, or pass its name / identifier
sh Scripts/iphone.sh launch "" -summit-demo    # or: sh Scripts/iphone.sh run "" -summit-demo
```

- The team on this Mac is a free personal team: profiles last 7 days (run `build` again) and at most 3 of its
  apps fit on a phone. Keep the bundle id `app.summit.alpine`; the engine lane's benchmark uses the same one.
- Launch arguments are remembered, so the app keeps the mode when opened from the Home Screen:
  `-summit-demo` (Schwarzsee position instead of GPS), `-summit-demo-photo` (bundled photo instead of the
  camera), `-summit-live` (both off), `-summit-scripted` (scripted engine even when models are present).
  In the app: Map layers -> Demo.
- In demo mode the rescue report says DEMO POSITION, the SMS is a preview and the call buttons are off.

## The engine

The app codes against the engine API in `EngineShim/AssistantEngine.swift` (the same types as
`ios/SummitEngine`). Without the package the scripted `DemoEngine` answers.

On-device models (device builds only; llama.cpp ships no Simulator slice):

1. Link the engine package into the device build:
   `SUMMIT_ENGINE_PACKAGE=/path/to/ios/SummitEngine sh Scripts/iphone.sh build` (on this Mac:
   `/Users/aristeguillochet/orca/workspaces/big-berlin-hack/ios-engine/ios/SummitEngine`). After the package is
   merged to `ios/SummitEngine`, `xcodegen generate --spec project-engine.yml` links it permanently.
2. Models: the app takes the first model list it finds: `Documents/Models/model-stacks.json`
   (`sh Scripts/iphone.sh models <folder>` copies a folder there), the engine benchmark's
   `Documents/SummitBenchmark/benchmark.json` (`stacks`), or `Models/` in the bundle
   (`SUMMIT_MODEL_DIR=<folder>` at build time). Map layers -> Demo shows which engine answers.

Checked on 28 Nov: the app compiles for iOS devices against `ios-engine`'s package (`OnDeviceEngine` linked,
`llama.framework` embedded). It has not run models on the phone yet.

## Film plates

`sh Scripts/film-plates.sh <camera feed image> <folder>` makes the launch film's plates from the real app:
`-summit-film` hides demo-only labels, `-summit-camera-photo <path>` feeds the camera, `-summit-show-taps` draws
tap ripples in the recording.

## Rebuilding the terrain page

`Resources/TerrainWeb` is built from `terrain/` on `claude/project-thread-1ksvzn` (PR #6); `SOURCE.txt` says
which commit. With a checkout whose `node_modules` holds three 0.187.0 and camera-controls 3.1.2:

```sh
sh Scripts/stage-terrain.sh /path/to/terrain /path/to/esbuild <commit>
```

## What is mocked

- `DemoEngine`: canned tool calls for the demo sentences and a fixed camera answer ("Possible hidden crevasse ·
  snow bridge"); labelled "Demo assessment" on screen.
- Voice out is the system voice (`AVSpeechSynthesizer`); Gradium Phonon is not wired.
- Speech in is Apple's on-device recognizer; WhisperKit is not wired (download not approved yet).
- The demo position (Schwarzsee) and the bundled camera photo in demo mode.

## Rules that hold here

Never "safe", "safely" or "safety" in anything the app shows or says (`AppCopy.approved` filters it). Hazards are
"possible", followed by "Check conditions before proceeding." The bulletin always shows its issue time.
Nothing is fetched at runtime.

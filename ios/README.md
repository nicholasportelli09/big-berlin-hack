# Summit for iPhone (`ios/`)

SwiftUI app. The 3D map is the bundled page from `terrain/`, shown in a web view in map-only mode; every button,
card and screen on top of it is native SwiftUI in the brand kit's look (`brand/`). Works fully offline.

> **Builds and launches.** First compile on 28 Nov, 16:31 (Xcode 27, iPhone 17 simulator, iOS 27): build succeeded
> with no errors and the app started with the map and all controls. Not yet run on a real iPhone, and no screen
> beyond the home map has been exercised in the simulator.

## Open and run

1. Build the map page once (and again whenever `terrain/` changes):
   ```sh
   cd terrain && npm install && npm run build
   ```
2. Open `ios/Summit.xcodeproj` in Xcode 16 or newer.
3. Select the **Summit** target, then **Signing & Capabilities**, and pick your team.
4. Choose an iPhone (or a simulator) and press Run.

The build step "Copy the map page" copies `terrain/dist` into the app as the folder `web`. If it stops with
"terrain/dist is missing", do step 1.

If Xcode will not open the project file: create a new iOS App project named Summit (SwiftUI, iOS 17), delete its
generated Swift files, drag the `Summit/` folder in, and add a Run Script phase with the script from
`project.pbxproj` ("Copy the map page").

## How it fits together

| File | What it does |
|---|---|
| `App/SummitApp.swift`, `App/AppState.swift` | App entry; all screen state; runs a spoken turn (tool calls in order, last answer shown and spoken) |
| `Map/MapBridge.swift` | The web view. Serves `web/` from the bundle over `summit://app/…` (no network), sends tool calls with `window.summit.apply`, receives the page's events |
| `Map/Models.swift` | The page's payloads (bulletin, routes, report, hazard, tapped point) |
| `Map/Location.swift` | GPS and compass, passed to the map only inside the Zermatt map area |
| `Voice/Pipeline.swift` | `CommandPipeline`: where speech becomes tool calls. `ScriptedPipeline` steps through sample sentences until the real one is wired |
| `Voice/Speaker.swift` | Reads answers aloud with the system voice (offline) until Gradium Phonon is wired |
| `Theme/Theme.swift` | Brand tokens, glass, the round map button. Same values as `brand/tokens.css` |
| `UI/RootView.swift` | Top bar (avalanche level with issue time, SOS), compass, legend, scale, tapped-point chip, the rail (look around, navigation, zoom), the three floating buttons |
| `UI/AnswerSheet.swift` | The answer card that grows into the sheet: bulletin, routes (the "Where to?" picker, route options, Go / Change / End), layers |
| `UI/ListeningOverlay.swift` | Dark glass, live transcript, waveform |
| `UI/EmergencyView.swift` | The red emergency report: position, facts, 144 / 1414 / 112, read aloud, text draft |
| `UI/CameraCheckView.swift` | Camera hazard check and its result card |

## Wiring the models (iOS pipeline lane)

Implement `CommandPipeline` (WhisperKit, router, specialists in llama.cpp, the vision pair) and set it in
`AppState.pipeline`. Return the transcript and the specialists' tool calls; `AppState.run` sends them to the map
and shows and speaks the result. Replace `Speaker` with Phonon the same way.

## Rules that hold here too

Never say terrain is "safe". Hazard and route text says "possible" and tells the user to check it themselves.
Bulletin text always shows its issue time. Nothing is fetched at runtime.

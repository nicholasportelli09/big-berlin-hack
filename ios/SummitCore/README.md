# SummitCore: the backend Swift package

Everything below the SwiftUI app, running **on the iPhone**. It builds and tests on the Mac too, so every module
can be worked on without a phone. The app (Wiktor, Aristé) adds this folder as a local package and writes
`import SummitCore`.

```sh
cd ios/SummitCore
swift build                                   # Mac (needs the Metal toolchain once: xcodebuild -downloadComponent MetalToolchain)
swift run summit-models status                # which model files are here, per engine
swift run summit-models download llama.cpp    # or: download mlx  (sha256-checked, from Hugging Face)
swift test --no-parallel                      # 54 tests; real-model and Gradium ones skip when files / key are missing
xcodebuild -scheme SummitCore -destination 'generic/platform=iOS' -derivedDataPath .build/xcode build   # iPhone
```

Models live outside git in `$SUMMIT_MODELS_DIR` (Mac default `~/summit-assets/models/summit`; on the phone the
app's Application Support folder).

## Shipping to the iPhone: everything inside the app, nothing downloaded

The app carries a `SummitAssets/` folder with every model, voice and data file (about 2.5 GB for llama.cpp:
2B base, 0.8B vision + projector, WhisperKit, Phonon, any trained adapters, `shared/`, terrain data, knowledge
packs) and the API keys. The phone never downloads anything.

```sh
cd ios/SummitCore
swift run summit-models bundle llama.cpp --out ..              # -> ios/SummitAssets (APFS clones: no extra disk)
swift run summit-models bulletin --out ../SummitAssets         # today's SLF bulletin (run after every bundle)
swift run summit-models secrets --env ../../.env.local --out ../SummitAssets   # keys, names printed, never values
swift run summit-models check-keys --out ../SummitAssets       # do they work?
```

`ios/SummitAssets` stays outside `ios/Summit` on purpose: that folder is a synchronized group, and Xcode would
compile and flatten the model files in it. Copy it with a Run Script phase, like the existing "Copy the map page":
`rsync -a --delete "${SRCROOT}/SummitAssets/" "${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}/SummitAssets/"`.
Then in the app:

```swift
let summit = try SummitCore.SummitApp.fromBundle()            // the app has its own `SummitApp`, so name the module
let models = try summit.makeModels()                          // engine from the shipped config
let ears = try summit.makeSpeechToText()                      // WhisperKit, primed with places.json names
let voice = try summit.makeSpeech(connectivity: network)      // Gradium with the shipped key, Phonon offline
```

- Models are read straight from the read-only app bundle (llama.cpp and MLX map the files; WhisperKit's models are
  already compiled). **Phonon** is copied once into `Application Support/SummitModels` on first launch, because
  Core ML compiles next to it: a local copy (~160 MB, about 10 s on an iPhone 16 Pro the first time), no download.
- Files imported later into `Application Support/SummitModels` (e.g. a newer adapter) win over the bundled ones.
- **Keys** ship as `SummitAssets/secrets.json`, written from the build Mac's `.env.local`. Both `SummitAssets/` and
  `secrets.json` are gitignored everywhere in the repo, so the keys and gigabytes never reach GitHub. Teammates
  who build the app need their own `.env.local` (keys shared privately, not in git). Anyone with the app file can
  read the keys out of it: rotate them after the event.
- Tested: the bundle is built, made read-only, and the router, Phonon and WhisperKit run from it with the network
  blocked (`AppBundleTests`).

## One turn: `SummitPipeline` (what the app's `CommandPipeline` calls)

```swift
let pipeline = try summit.makePipeline(models: models, location: gps)   // gps = one shared CoreLocationProvider
let plan = await pipeline.handle(transcript: "fly to zermatt and whats the avalanche danger")
for call in plan.pageCalls { await bridge.apply(call) }   // the terrain page draws (and says its own sentence)
if let sentence = plan.sentence { voice.speak(sentence) }  // the backend's answer, when it has one
let photoPlan = await pipeline.assess(photo: jpeg, said: "is that a crevasse", goal: "Matterhorn", cameFrom: "Schwarzsee")
```

transcript -> router (labels in order; an emergency alone; `none` -> fixed sentence) -> specialist(s) -> calls
checked against `shared/tools.json` -> tools. Who answers which tool:

| Tool | Answered by | Spoken |
|---|---|---|
| `fly_to`, `set_layer`, `set_view`, `show_route`, `trace_route`, `get_terrain_info`, `analyze_camera` | the terrain page | the page's `say` |
| `get_avalanche_forecast` | page draws, **backend speaks** (`AvalancheTools`, follows `avalanche/README.md`: every level and problem, "as of", expired said as expired, Italian side not covered) | backend |
| `get_hazard_advice`, `get_first_aid`, `get_gear_fix`, `get_alpine_info` | backend (`KnowledgeTools`, `data/content` packs) | backend, + card |
| `get_my_position` | backend (`PositionTools`: GPS + compass, nearest place, LV95) | backend, + card |
| `create_emergency_report` | page shows the screen; backend builds the `EmergencyReport` (CONTRACT section 4: GPS, LV95, verbatim transcript, call-script readout, SMS, card ids) | the page / app |
| `assess_hazards` | page marks + reroutes; backend adds the hazard card (what a photo cannot show) and fills `reroute_to` (go around -> goal, turn back -> came from) | the page |

The photo path: describer (0.8B, as is) -> `InterpreterInput` (said / photo lines joined with " | " / near, goal,
came from / today's SLF level 1-5, or `unknown` when the bulletin is not current) -> vision interpreter -> page.

Measured end to end on the base 2B model (llama.cpp, Mac): 1-6 s per turn; with the trained adapters the router
picks better (the base model sent "twisted ankle, what do I do" to emergency).

**A failed emergency turn still opens the emergency screen.** When the router says emergency and the specialist
errors, answers without a call or breaks the schema, the plan is `create_emergency_report(incident_type: other)` with
the GPS fix, the time and the user's own words; nothing is guessed and nothing is sent. A router failure is not
covered: there is no label to act on, so the SOS button stays the way in.

## Online extras: Tavily briefing and Vonage sharing (only with signal)

```sh
swift run summit-models research --env ../../.env.local --out ../SummitAssets   # pre-trip briefing into the app
```

```swift
let briefing = summit.tripBriefing()                                  // shipped or refreshed; nil if none
let cards = briefing?.cards(now: .now) ?? []                          // dated, sourced, "not checked by the team"
try await summit.refreshTripBriefing(connectivity: net)               // with signal (Tavily key from the app)
let outbox = try summit.makeOutbox(connectivity: net)                 // Vonage key from the app
try await outbox.enqueue(report, contacts: summit.trustedContacts())  // only after the user confirms
net.start(); net.flushOnReconnect(outbox)                             // sends when signal returns, once per number
```

`net` is one `NetworkConnectivity` (NWPathMonitor). Tested live once (28 Nov): Tavily search parsed; one Vonage SMS
accepted (status 0 means Vonage took it; arrival on the phone was not confirmed). 
**What Tavily does:** `extract` reads nine official pages (Hörnli and Monte Rosa huts, SAC route portal, Gornergrat
Railway, zermatt.swiss; list and patterns in `Config/trip-research.json`), about 2-4 credits a run. Only sentences that match a
page's patterns are quoted, word for word, with the subject, source and date, "not checked by the team". No weather,
snow or news: what the web gives is undated, days old, or names victims. Avalanche danger stays the SLF bulletin.
Safeguards: no "safe", all-clear, avalanche or "now/today" wording; lines linking to other sites are dropped; timetable
rows show only on their days; closures come first; a closure that cannot be quoted becomes "This page has a closure or
warning notice. Read it before you go."; an unread page keeps its old quotes under the old date, a read one never does.

```swift
let briefing = summit.tripBriefing()               // the newer of shipped and refreshed
briefing?.cards(now: .now)                         // the briefing screen
briefing?.spokenSummary(now: .now)                 // "read my trip briefing": label, closures, first quote per subject
plan.webCards                                      // quotes about the places of a turn: show under the answer, never speak
let refresh = summit.makeBriefingAutoRefresh(connectivity: net); await refresh?.start(network: net)  // keep alive
```

**Keys:** `summit-models check-keys --env ../../.env.local` (or `--out ../SummitAssets` for the packed app) asks each
service with a free read-only request and prints works / MISSING / REJECTED, never a value. Requests carry a generic
client name (`WebIdentity`).

## Two inference engines, one interface

| | llama.cpp (`SummitLlama`) | MLX Swift (`SummitMLX`) |
|---|---|---|
| Model files | GGUF (`unsloth/Qwen3.5-2B-GGUF` Q4_K_M) | MLX safetensors (`mlx-community/Qwen3.5-2B-4bit`) |
| Adapters | GGUF LoRA (`convert_lora_to_gguf.py` on distil's adapter) | MLX-native, or distil's PEFT folder as is |
| Structured output | enforced while decoding (GBNF grammar from `tools.json`) + checked after | checked after |
| Vision | 0.8B Q8 + `mmproj` (mtmd) | 0.8B 4-bit (MLXVLM) |
| Library | b12816 xcframework (same as `spm-prefetch`) | `mlx-swift-lm` 3.33.0 |

**Choosing the engine is configuration only.** `Config/summit-models.json` -> `"engine": "llama.cpp"` or `"mlx"`,
or `SUMMIT_ENGINE=mlx` at run time. The app does:

```swift
let models = try SummitEngines.makeManager(configFile: configURL, modelsDirectory: modelsDir)
let router = TaskRouter(model: models, systemPrompt: routerPrompt)          // same code for both engines
let runner = SpecialistRunner(model: models, schema: schema, fixedReply: catalog.noneReply)
let description = try await models.describe(image: jpeg, instruction: describerPrompt)
let status = await models.status()                                          // loaded model, adapter, memory
```

`ModelManager` (both engines): one base model in memory, the role's LoRA adapter switched in per request (a missing
adapter = plain base model), the vision describer in a second engine instance (`unloadVision()` frees it),
requests strictly one at a time, and per-request `GenerationMetrics` (prompt / generated / reused tokens, prefill
and decode time, engine and process memory). Both engines send the exact same prompt text (`PromptBuilder`) and
return raw text, so `ToolCallParser` + `ToolSchema` check both the same way.

Both engines save the model state after each role's fixed prompt part (system prompt + tool list) and restore it
for the next request of that role, so only the user's sentence is read. Qwen3.5's recurrent layers cannot rewind a
cache, so this is a saved state, not a trimmed cache; tests prove the answer equals a fresh run.

### Measured on base models (no adapters yet), this Mac

MacBook Air M2, 8 GB, under memory pressure; **not measured on the iPhone yet**. Same five requests and
photo on both engines (`EngineCheck`, reports in `.build/engine-reports/`). All outputs valid against the schema.

| | llama.cpp | MLX |
|---|---|---|
| Load 2B / 0.8B vision | 1.2 s / 2.0 s | 3.0 s / 3.3 s |
| Router prefill, first / with saved prefix | 0.65 s / 0.06 s | 1.1 s / 0.13 s |
| Controller prefill (1,915 tok), first / saved prefix | 2.6 s / 0.08 s | 3.5 s / 0.23 s |
| Decode speed | ~20 tok/s (with grammar) | ~60 tok/s |
| Process memory, text + vision loaded / after unload | 0.72 GB / 0.10 GB | 2.0 GB (peak 2.9) / 0.30 GB |

llama.cpp maps the weights from the file, so iOS does not count them against the app's memory limit; MLX copies
them into GPU buffers, which count. On an 8 GB iPhone that makes llama.cpp the default; MLX decodes about 3x
faster. Decide on the phone with real numbers.

### Photos with a 6-bit MLX base: `swap_with_text`

Measured on the iPhone 16 Pro (iOS 27.0.1, Release; five trained adapters; harness on the local branch
`bench/summitcore-iphone`): MLX's weights count against the app's limit (about 3.41 GB here). The text-only 6-bit
base (the model lane's `Qwen3.5-2B-6bit-text`, end to end 0.911 vs 0.870 at 4-bit) with the 0.8B describer
resident peaks at 3,395 MB, within ~15 MB of being ended. With `"vision": {"model": ..., "swap_with_text": true}`
the manager unloads the text model before the describer runs and the describer right after; MLX then keeps each
role's saved prefix across the reload (`MLXEngine(keepSnapshotsOnUnload:)`, set by `SummitEngines` when the config
swaps). Peak 2,628 MB for the whole run; a photo takes 13.8 s end to end including both reloads (2B reload
0.9-1.0 s, describer load 0.85 s); right after a photo every role restores its saved prefix (router 579, controller
2,019, knowledge 3,237 tokens), so voice commands keep their speed (map command 6.5 s, emergency 7.6 s, bulletin
3.9 s, router alone 0.6 s) and the outputs are identical. Ten different requests from saved prefixes matched ten
fresh runs on the phone. The default config does not swap; the team decides.

## Voice: speech in and out

```
microphone -> WhisperSpeechToText (WhisperKit base, offline) -> transcript -> TaskRouter -> specialist -> tool
tool's stored text -> FallbackSpeech -> GradiumSpeech (online)  or  PhononSpeech (offline) -> audio chunks -> app plays them
```

| Module | What | Files |
|---|---|---|
| `SummitWhisper` | `WhisperSpeechToText(folder:settings:)`, `transcribe(AudioChunk) -> Transcript` (lowercased like the training data) | `voice/whisperkit` (`openai_whisper-base` + tokenizer), import from `~/summit-assets/ios/whisperkit` |
| `SummitPhonon` | `PhononSpeech(folder:)`, Phonon 31M on the Neural Engine, 24 kHz chunks | `voice/phonon-31m-en`, import from `~/summit-assets/ios/Models` |
| `SummitGradium` | `GradiumSpeech(apiKey:)`, Gradium API over a WebSocket; its 48 kHz is resampled, so chunks are 24 kHz like Phonon's | none; key from the app (Keychain) or `GRADIUM_API_KEY` |
| `SummitVoice` | `FallbackSpeech(online:offline:connectivity:)`: Gradium when online, Phonon on no signal, an error, or no audio within 1.5 s; after an online failure Phonon for the next 45 s; never repeats a half-spoken sentence; applies the no-"safe" rule | `AudioResampler`, `StreamingResampler` |

```sh
swift run summit-models import whisper-base-coreml ~/summit-assets/ios/whisperkit
swift run summit-models import phonon-31m-en ~/summit-assets/ios/Models
```

Play the chunks with `PhononPlayer` (from the `ptts` package) or AVAudioEngine; each chunk carries its sample rate.
WhisperKit is primed with place names (`Settings.vocabulary`), which makes it write "hörnli". Clips under 1.5 s are
padded with silence (WhisperKit skips the last second of every clip, so "Zermatt" alone came back empty), and an
empty result is retried once without the prompt (push-to-talk means the user did speak). Concurrent first calls
share one model load (WhisperKit and Phonon).

Measured on the MacBook Air M2 (not the iPhone): Phonon first audio 15-18 ms, about 20x real time; WhisperKit
0.26-0.31 s per command after a one-time 10 s Core ML compile; Gradium first audio 0.4-1.9 s over Wi-Fi. Round trip
Phonon -> WhisperKit on the four demo commands: 3 of 4 word-perfect, "thirty" comes back as "30". Gradium -> WhisperKit:
5 of 5 takes recognised, sometimes with a leading "the" or "we".

### Importing Aristé's trained models

distil labs exports a Hugging Face PEFT adapter folder (`adapter_config.json`, `adapter_model.safetensors`).

```sh
# MLX: import the folder as is (paths model.language_model.layers.N... are remapped to MLX's names)
swift run summit-models import router-adapter-mlx ~/Downloads/router/model-adapter
# llama.cpp: convert to GGUF first, against the base model it was trained on
python ~/summit-assets/tools/llama.cpp-src/convert_lora_to_gguf.py ~/Downloads/router/model-adapter \
    --base-model-id Qwen/Qwen3.5-2B --outfile router.gguf
swift run summit-models import router-adapter-gguf router.gguf
swift run summit-models status    # "trained adapters present: router-adapter-gguf"
```

Artifact ids per role: `<role>-adapter-gguf` / `<role>-adapter-mlx` with role = router, controller, emergency,
knowledge, vision. A role can instead run a merged model of its own: set `"model": "<artifact>"` for that role.

Test adapters without training: `scripts/make_test_adapters.py` writes a zero adapter (output must equal the base)
and a loud one (output must differ) for each engine.

## Modules and owners

Each agent edits **only its own folder** (plus its own test file). `SummitContract`, `SummitInference`'s
interfaces and `Package.swift` are shared: change them only through the integration session.

| Folder (`Sources/`) | What is in it | Owner | Status |
|---|---|---|---|
| `SummitContract` | Shared types: `ToolCall`, `ToolSchema` (loads + checks against `shared/tools.json`), `SpecialistCatalog`, `AppAction` / `TurnResult`, `Position`, `EmergencyReport`, `SummitResources`, `Wording` (no "safe") | integration | done |
| `SummitInference` | `InferenceEngine` interface, `ModelManager`, `ModelConfig`, `ModelStore`, `ModelDownloader`, `PromptBuilder`, `ToolCallParser`, `GrammarBuilder`, `TaskRouter`, `SpecialistRunner`, `EngineCheck`, metrics | Agent 1 | done |
| `SummitLlama` | `LlamaEngine` | Agent 1 | done, tested on base models |
| `SummitMLX` | `MLXEngine`, PEFT adapter remap | Agent 1 | done, tested on base models |
| `SummitVoice` | `SpeechToText`, `TextToSpeech`, `FallbackSpeech`, `AudioResampler` | Agent 2 | done |
| `SummitWhisper` / `SummitPhonon` / `SummitGradium` | WhisperKit in, Phonon out offline, Gradium out online | Agent 2 | done, tested on the Mac |
| `SummitTools` | `ToolRegistry.summit`, `PositionTools` + `CoreLocationProvider`, `KnowledgeTools`, `AvalancheTools` + `BulletinStore` + `BulletinRefresher` / `BulletinAutoRefresh` (the bulletin refreshes itself when online and due), `EmergencyTools`, `HazardTools`, `MapTools` / `PageTools`; foundation: `PlaceIndex`, `Geo` (LV95), `TerrainGrid`, `ContentPacks` | Agents 3, 4, 5 | done, 63 tests |
| `SummitVision` | `ImageDescriber`, `InterpreterInput` (the `shared/specialists.json` input format) | Agent 5 | done; `ManagerDescriber` runs the describer on either engine |
| `SummitPartners` | `TavilyClient`, `TripBriefing(Builder)`, `VonageSMSSender`, `ReportOutbox` (on disk, once per number), `TrustedContacts`, `NetworkConnectivity` | Agent 6 | done, 58 tests, live-tested |
| `SummitCore` | `SummitApp` (from the app bundle), `SummitPipeline` (one turn), `SummitEngines` (engine from config) | integration | done |
| `summit-models` | Mac tool: status, download, import, sha256 | Agent 1 | done |

## Facts every agent needs

- **The models only pick.** Each one answers a label (router) or enum tool calls (specialists). Anything spoken
  comes from a tool (stored text in `data/content/`, measured data, the SLF bulletin), never from model text.
- **Qwen3.5 writes tool calls as XML-like text**, not JSON:
  `<tool_call>\n<function=set_layer>\n<parameter=layer>\nslope\n</parameter>\n...</function>\n</tool_call>`.
  Booleans may come as `True` (the template's Jinja `string` filter); the parser accepts both.
- **The prompt must match the model's own template exactly** (the adapters were trained on it). `PromptBuilder`
  rebuilds it; tests compare it with prompts rendered by `llama-server --jinja` (`Tests/SummitCoreTests/Fixtures/`).
  Thinking is off (`<think>\n\n</think>\n\n`). If `shared/prompts/` or `shared/tools.json` changes, re-render them.
- Base models already pick sensible calls, but guess fields: MLX's base emergency call added `breathing: true`,
  which nobody said. That is what the trained adapters fix; it is why the eval vs base matters.
- The app needs `NSLocationWhenInUseUsageDescription` in Info.plist (GPS); share one `CoreLocationProvider`.

## Re-rendering the prompt fixtures

```sh
llama-server -m ~/summit-assets/models/base-gguf/Qwen3.5-2B-Q4_K_M.gguf --jinja -c 512 --no-warmup -ngl 0 --port 8089
# then POST each Fixtures/prompt_*.json case to /apply-template with "chat_template_kwargs": {"enable_thinking": false}
```

## Open questions and known limits

- Photos are decoded by ImageIO (HEIC, EXIF orientation) and scaled to 1024 px (~870 image tokens) for both
  engines. The base 0.8B describer still often repeats itself or lists the prompt's own examples: that is the
  untrained describer (model lane), not the engines.
- After re-importing an adapter that is in use, call `ModelManager.unloadAll()` (engines cache adapters by path).
- Call `unloadVision()` when the camera screen closes; on MLX the describer counts fully against app memory.
- Downloads run in the foreground and restart a file if interrupted: download on Wi-Fi before departure (or
  copy the models folder from the Mac). Background, resumable downloads are not built.

- Did distil train the adapters with thinking off (`<think>\n\n</think>`)? Ask Aristé; the prompts assume yes.
- Real iPhone 16 Pro numbers for both engines (load, tok/s, memory, the app's memory limit).
- distil's real adapter: which modules it targets, and that `convert_lora_to_gguf.py` accepts it for `qwen35`.

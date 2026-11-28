# SummitCore: the backend Swift package

Everything below the SwiftUI app, running **on the iPhone**. It builds and tests on the Mac too, so every module
can be worked on without a phone. The app (Wiktor, Aristé) adds this folder as a local package and writes
`import SummitCore`.

```sh
cd ios/SummitCore
swift build                     # Mac
swift test                      # 10 tests, under a second
xcodebuild -scheme SummitCore -destination 'generic/platform=iOS' -derivedDataPath .build/xcode build   # iPhone
```

## Modules and owners

Each agent edits **only its own folder** (plus its own test file in `Tests/SummitCoreTests/`). `SummitContract`
and `Package.swift` are shared: change them only through the integration session.

| Folder (`Sources/`) | What is in it | Owner | Status |
|---|---|---|---|
| `SummitContract` | Shared types: `ToolCall`, `ToolSchema` (loads + checks against `shared/tools.json`), `SpecialistCatalog` (`shared/specialists.json`), `AppAction` / `TurnResult` for the app, `Position`, `EmergencyReport`, `SummitResources` (file paths), `Wording` (no "safe") | integration | done |
| `SummitInference` | `PromptBuilder` (Qwen3.5 template, exact), `ToolCallParser` (Qwen3.5 tool-call format), `ModelManager` (one base + LoRA adapter per role), `TaskRouter`, `SpecialistRunner`, `ScriptedModel` (fake), `LlamaBackend` (**placeholder**) | Agent 1 | interfaces done; llama.cpp to build |
| `SummitVoice` | `SpeechToText`, `TextToSpeech`, `FallbackSpeech` (Gradium API online, Phonon offline) | Agent 2 | interfaces only |
| `SummitTools` | `ToolHandler`, `ToolRegistry`, `MapTools` (done: passes map calls to the terrain page), `LocationProvider`, `PlaceholderTools` | Agents 3, 4 | interfaces only |
| `SummitVision` | `ImageDescriber`, `InterpreterInput` | Agent 5 | interfaces only |
| `SummitPartners` | `ResearchClient` (Tavily), `ReportSender` (Vonage), `ReportOutbox` (sends when signal returns) | Agent 6 | interfaces only |
| `SummitCore` | Re-exports everything for the app. No orchestrator: the router and specialist models decide the flow | integration | done |

A tool module is done when it registers a real `ToolHandler` for its tool names, replacing the placeholder, which
answers "That part of the app is not ready yet." and names its owner.

## Facts every agent needs

- **The models only pick.** Each one answers a label (router) or enum tool calls (specialists). Anything spoken
  comes from a tool (stored text in `data/content/`, measured data, the SLF bulletin), never from model text.
- **Qwen3.5 writes tool calls as XML-like text**, not JSON:
  `<tool_call>\n<function=set_layer>\n<parameter=layer>\nslope\n</parameter>\n...</function>\n</tool_call>`.
  `ToolCallParser` reads it and `ToolSchema.typedCall` turns the text values into schema types and rejects
  anything off-schema (wrong enum, missing required, a tool the specialist may not call).
- **The prompt must match the model's own template exactly** (the adapters were trained on it). The iPhone
  llama.cpp library cannot run the Jinja template, so `PromptBuilder` rebuilds it; the tests compare it with
  prompts rendered by `llama-server --jinja` (`Tests/SummitCoreTests/Fixtures/`). Thinking is off
  (`<think>\n\n</think>\n\n`). If `shared/prompts/` or `shared/tools.json` changes, re-render the fixtures (below).
- **One base model in memory** (Qwen3.5-2B Q4_K_M, ~1.3 GB) with one LoRA adapter per role. A missing adapter
  file means the plain base model runs, so everything works before training ends.
- **Files**: `SummitResources(root:)` points at the repo on the Mac; the app copies `shared/`, `terrain/public/data/`
  and `data/content/` into its bundle with the same layout. Models live outside git (`models/`; on the Mac they
  are in `~/summit-assets/models/base-gguf/`).
- `data/content/` (knowledge packs) is still on `lane/content`, not on `main`.

## Assets already on this Mac (`~/summit-assets/`)

| What | Where |
|---|---|
| Base models | `models/base-gguf/Qwen3.5-2B-Q4_K_M.gguf`, `Qwen3.5-0.8B-Q8_0.gguf` |
| llama.cpp for iOS | `ios/llama-b12816-xcframework.zip` (same build as `ios/spm-prefetch/Package.swift`) |
| WhisperKit | `ios/whisperkit/`, package `argmax-oss-swift` 1.1.1 |
| Gradium Phonon | `ios/PhononCore.xcframework.zip`, `ios/phonon-31m-en-coreml.zip`, `ios/Models/`, package `xn-ptts` 0.7.1 |
| llama.cpp source | `tools/llama.cpp-src/` |

## Re-rendering the prompt fixtures

```sh
llama-server -m ~/summit-assets/models/base-gguf/Qwen3.5-2B-Q4_K_M.gguf --jinja -c 512 --no-warmup -ngl 0 --port 8089
# then POST each Fixtures/prompt_*.json case to /apply-template with "chat_template_kwargs": {"enable_thinking": false}
```

## Open questions

- Did distil train the adapters with thinking off (`<think>\n\n</think>`)? Ask Aristé; the prompts assume yes.
- Does a Qwen3.5 LoRA adapter load in llama.cpp `b12816`? Agent 1 tests this first (fallback: merged GGUFs).

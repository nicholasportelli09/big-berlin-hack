# SummitEngine

SwiftPM library for SUMMIT on iOS 17+ and macOS 14+. The app-facing types live in `Sources/SummitEngine/SummitEngineAPI.swift`. Use `MockEngine()` for canned UI data, or create an `OnDeviceEngine` with an ordered list of local model stacks.

```swift
import SummitEngine

let engine: any AssistantEngine = try OnDeviceEngine(
    modelDirectory: modelDirectory,
    stacks: [
        .init(
            mode: .shared2B,
            base: "Qwen3.5-2B-Q4_K_M.gguf",
            adapters: ["router": "router.gguf", "controller": "controller.gguf", "emergency": "emergency.gguf"],
            vision: .init(projector: "mmproj-2b-F16.gguf")
        )
    ]
)
try await engine.load()
```

The engine serializes requests so they cannot exchange KV cache or adapters. It loads the base and the configured adapters once, selects only the matching adapter for each pass, and runs roles missing an adapter on the plain base. The app receives validated calls in order. The app opens the camera when `reply.labels` contains `vision` and owns tool execution and rescue-report confirmation. Format validation checks types, enum values and call counts. Confirm facts such as injury, consciousness and counts with the user before using a rescue draft.

The photo describer applies the matching projector to a bounded image. Its three-line observation goes through the vision specialist. The returned `HazardAssessment` uses the contract's hazard ID, the observation in `seen`, and `low` confidence because the interpreter schema provides severity alone. Malformed output returns `other` with low confidence and is counted as a validation failure in the benchmark. The bundled preview interpreter prompt is used until the model lane supplies its exact prompt. Pass that prompt as `visionInterpreterPrompt` to the engine or name its file as `visionInterpreterPromptFile` in a benchmark manifest.

## Local build and assets

```sh
cd ios/SummitEngine
swift test
```

The test build has zero external dependencies. The tests cover contract validation, ordered dispatch, fallback, camera validation, reporting, and a byte-for-byte prompt fixture from llama-server b12359 with `enable_thinking=false`.

Stage files after the owner's itemized approval. Use a single copy of the model assets shared with the model lane.

| Item | Location or size |
| --- | --- |
| llama.cpp b12359 Apple XCFramework ZIP | 65,107,484 bytes. Extract `llama.xcframework` to `Vendor/llama.xcframework` in this package. [Official release](https://github.com/ggml-org/llama.cpp/releases/tag/b12359) |
| Qwen3.5-2B Q4_K_M base | 1,280,835,840 bytes. [Unsloth file and checksum](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/blob/main/Qwen3.5-2B-Q4_K_M.gguf) |
| Matching 2B F16 projector | 668,227,264 bytes. The published name is `mmproj-F16.gguf`. Name it `mmproj-2b-F16.gguf` in the example suite. [Unsloth file and checksum](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/blob/main/mmproj-F16.gguf) |
| Tuned model-lane GGUFs | `router.gguf`, `controller.gguf`, `emergency.gguf`, `knowledge.gguf`, `vision.gguf` for this base. The observed 2B PEFT files are 174,616,272 bytes each, with about 87 MB expected per F16 GGUF. Check the exact GGUF sizes when the model lane exports them. |
| Merged 2B fallback | One model-lane Q4_K_M GGUF per role, ~1.28 GB each before export. |
| 0.8B fallback | This Mac has the Q8_0 base (811,843,840 bytes) and its F16 projector (204,987,232 bytes) in `~/summit-assets/models/vision/`. Student exports come from the model lane, with about 812 MB per merged Q8_0 GGUF or tens of MB per adapter estimated. |

Verify the b12359 ZIP before extraction. Its GitHub release asset SHA-256 is
`25eebedbbdef004c2da2bf4fd8daa77324d6db91bbff24d19d9da0942cbfd1b9`.
The XCFramework provides the llama, Metal and mtmd symbols for the iPhone. The package detects it on the next build. The bundled `Resources/Contract` snapshot comes from `shared/specialists.json`, `shared/tools.json` and `shared/prompts/`. When those files change, copy the updated files into the snapshot and regenerate the prompt hash against the team runtime.

### Fallbacks

List `shared_2b`, `merged_2b` and `student_0.8b` in that order to enable automatic stack selection after model or adapter load errors. A merged stack maps `merged` role names to files and keeps one merged GGUF open at a time. Supply a shared `base` for unmerged roles if needed and an explicit `vision.model` if the projector uses a separate unsubstituted base. A student stack can use its own base plus adapters or its own merged role files. Use the correct projector for each describer. If the OS terminates the process for memory pressure, relaunch with the smaller stack selected.

For each benchmark, put only the intended stack in `stacks` so a run reports that exact combination. Use the 2B base without an `adapters` map for the baseline. Use the same quantization, runtime, inputs and prompt for the paired tuned run. Each stage identifies whether it used the base, an adapter, a merged model, or the describer.

The backend applies sparse LoRA tensors through llama.cpp. A macOS Metal smoke used two zero-weight rank-4 fixtures on the Qwen3.5-0.8B hybrid base, targeting one full-attention projection and one MLP projection. It exercised switching between the fixtures and clearing them for an unadapted role while the projector was loaded. The 2B training exports require separate verification.

## Benchmark the physical iPhone 16 Pro

1. Stage `Vendor/llama.xcframework`. Create a local suite directory with a `benchmark.json` copied from [Benchmarks/benchmark.example.json](Benchmarks/benchmark.example.json). Copy the GGUFs and one test photo into the suite as regular files under the names in the manifest. Remove an adapter entry if its export is pending and label the run as a partial stack. Keep `preloadVision` true for the full-stack run.
2. Connect and unlock the iPhone over USB. Trust the Mac and enable Developer Mode if prompted. Check that `xcrun devicectl list devices` shows the iPhone 16 Pro as connected. From the package directory, run `(cd Benchmarks/iOS && xcodegen generate)`. Open `Benchmarks/iOS/SummitEngineBench.xcodeproj`, select an available signing team, then build the **Release** scheme for the connected phone. The scheme builds a standalone bench app. Use its app path in the commands below.
3. Install and transfer the suite over USB. Set `DEVICE` to the identifier from `devicectl`, and set `BENCH_APP` and `SUITE` to the built app and suite paths. The harness expects the directory contents at `Documents/SummitBenchmark`.

   ```sh
   BUNDLE_ID=app.summit.alpine.enginebench
   xcrun devicectl device install app --device "$DEVICE" "$BENCH_APP"
   xcrun devicectl device copy to --device "$DEVICE" --domain-type appDataContainer \
     --domain-identifier "$BUNDLE_ID" --source "$SUITE" --destination Documents/SummitBenchmark
   xcrun devicectl device info files --device "$DEVICE" --domain-type appDataContainer \
     --domain-identifier "$BUNDLE_ID" --subdirectory Documents/SummitBenchmark
   ```

4. On the iPhone enable Airplane Mode and explicitly switch Wi-Fi off in Settings. Leave USB connected. Launch the app and tap **Run benchmark**, or start a fresh process with:

   ```sh
   xcrun devicectl device process launch --device "$DEVICE" --terminate-existing \
     "$BUNDLE_ID" -summit-benchmark
   ```

5. Wait for **Saved … requests** before copying the output. Run each paired suite in a fresh process and use a different output filename on the Mac for each run. Verify `machine` is `iPhone17,1`, `mode` matches the run, and inspect each request and `model_files` before appending.

   ```sh
   xcrun devicectl device copy from --device "$DEVICE" --domain-type appDataContainer \
     --domain-identifier "$BUNDLE_ID" --source Documents/SummitBenchmark/summit-iphone-benchmark.jsonl \
     --destination ./summit-iphone-benchmark.jsonl
   jq '{label, machine, mode, runtime, projector_preloaded, all_configured_models_loaded_together, model_files, total}' \
     ./summit-iphone-benchmark.jsonl
   ```

The model lane can append the resulting JSONL line to `model/results.jsonl`. Use an `iphone16pro-` label for benchmark rows. The pitch reader uses `base-` and `tuned-` prefixes for accuracy rows, which have a different schema. The standalone app measures the engine stack. To capture the app's overall process footprint, call `SummitBenchmark.runSuite(in:)` from the SUMMIT app while the other app components are loaded, keeping its normal inference engine unloaded to avoid a second set of weights.

The report includes file bytes, cold load time, per-request and per-stage time to first generated token, decode throughput, end-to-end latency, a sampled process `phys_footprint` peak at 10 ms intervals, and the process lifetime peak reported by Darwin. The total time to first token starts before loading. Decode throughput excludes first-token latency and is weighted by decoded tokens and time; it is absent for single-token output. In-process measurements include other allocations; the model sizes reflect file bytes.

### macOS smoke with the existing installation

If the XCFramework is unavailable and macOS already has the Homebrew build, opt into the local library and use the same file suite:

```sh
SUMMIT_USE_LOCAL_LLAMA=1 swift run -c release \
  -Xcc -I/opt/homebrew/opt/ggml/include -Xlinker -L/opt/homebrew/opt/ggml/lib \
  SummitBench "$SUITE" > summit-mac-benchmark.jsonl
```

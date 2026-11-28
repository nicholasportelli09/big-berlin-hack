# SummitEngine

SwiftPM library for SUMMIT on iOS 17+ and macOS 14+: the on-device model engine (llama.cpp b12359, Metal). The
app-facing types live in `Sources/SummitEngine/SummitEngineAPI.swift`. Use `MockEngine()` for canned UI data, or
create an `OnDeviceEngine` with an ordered list of local model stacks.

```swift
import SummitEngine

let engine = try OnDeviceEngine(
    modelDirectory: modelDirectory,
    stacks: [
        .init(
            mode: .shared2B,
            base: "Qwen3.5-2B-Q4_K_M.gguf",
            adapters: ["router": "router.gguf", "controller": "controller.gguf",
                       "emergency": "emergency.gguf", "knowledge": "knowledge.gguf"],
            vision: .init(projector: "mmproj-2b-F16.gguf")
        )
    ]
)
try await engine.load()
let reply = try await engine.handle(transcript: "zeig mir die lawinengefahr auf der karte")
// reply.labels == ["controller"], reply.calls == [set_layer(layer: avalanche, visible: true)]
```

`model-stacks.json` in the app decodes straight into `[SummitModelStack]` (keys `mode`, `base`, `adapters`,
`merged`, `vision`, optional `prompts`).

## What the engine does

- **One base in memory.** The 2B base and every configured LoRA adapter load once. Each request sets only its
  role's adapter (router, then each specialist the router picked); a role without an adapter runs on the plain
  base with its prompt. Requests are serialized, so they never share cache state or adapters.
- **The training prompts.** The adapters reach their measured lift only with the exact prompt they were trained
  on. `Resources/Contract/{router,controller,emergency,knowledge,vision}.txt` are the model lane's task
  descriptions (`TASK` in `model/specialists/build.py` and `vision/build_vision.py` on `lane/model`), which are
  newer than `shared/prompts/` on main; `PROMPTS.json` records their commit and SHA-256. Refresh with
  `python3 -I ios/SummitEngine/Scripts/sync_prompts.py lane/model`. A stack can instead name prompt files
  (`prompts: {"router": "router.txt"}`) for adapters trained on another prompt. Every report records the SHA-256
  of each prompt it sent.
- **Requests as llama-server renders them.** `QwenPrompt` reproduces the Qwen3.5 template with
  `enable_thinking=false` byte for byte: the test fixture `Tests/SummitEngineTests/Fixtures/rendered-prompts.json`
  holds every role's request rendered by llama-server b12359 `--jinja` on the 2B GGUF
  (`Scripts/render_fixture.py`), including the describer (prompt text, then the photo, no system turn, as
  `model/specialists/vision/describe.py` sends it).
- **Prompt-prefix cache.** Each role's system prompt and tools are the same for every request, so the backend
  keeps the model state after them (computed with that role's adapter) and restores it, decoding only the
  user's words. It is used only when the prompt's tokens start with the prefix's tokens. Outputs are identical
  with and without it (19 of 19 smoke requests on Mac Metal); `cachePromptPrefixes: false` turns it off for an
  A/B run.
- **Tool calls as llama-server reads them.** Text before the first `<tool_call>` is the model's optional
  reasoning, calls are `<function=…><parameter=…>` blocks, text after the last call is ignored. The app gets only
  validated calls: known tools of the role, schema types and enums, `max_calls`, the emergency counts and the
  `assess_hazards` rules. A specialist whose reply is invalid adds no call (the other specialist's calls still
  run) and shows up as an issue in the benchmark. `none`, or no valid call at all, returns the fixed sentence.
- **Vision.** `assessHazard(image:)` runs the describer (base + projector, `vision_describer.txt`) and then the
  interpreter (`vision` role) on the four-line message the model lane trains it on:
  `said: …` / `photo: ground: … | shapes: … | people: …` / `near: …; goal: …; came from: …` /
  `avalanche danger today: N`. The app passes those facts with `setHazardContext(_:)` (unknown places are
  `none`, an unknown danger level is 3). `interpretPhoto(_:context:)` returns the full validated
  `assess_hazards` call (`level`, `action`, `reroute_to`) for the reroute; `reroute_to` must be a place given in
  the message. `HazardAssessment.confidence` is always `low`: the interpreter gives a severity, not a confidence.
- **Fallbacks.** List `shared_2b`, `merged_2b` and `student_0.8b` stacks in that order; a missing file or a
  model, adapter or projector load error moves to the next stack and retries the whole request. A merged stack
  maps roles to merged GGUFs and keeps one open at a time.

## Build and test

```sh
cd ios/SummitEngine
swift test
```

20 tests with a mock backend, no model files needed. They cover the contract, routing order, partial results,
fallback, the byte-exact prompt fixture, the prompt-prefix boundary, the photo path and context, prompt files,
and scoring. The package builds without llama.cpp (the backend then reports `unavailableBackend`). For the real
backend, stage the official b12359 Apple XCFramework (65,107,484 bytes, SHA-256
`25eebedbbdef004c2da2bf4fd8daa77324d6db91bbff24d19d9da0942cbfd1b9`,
[release](https://github.com/ggml-org/llama.cpp/releases/tag/b12359)) at `Vendor/llama.xcframework`. It has the
iPhone and macOS slices with llama, Metal and mtmd. SwiftPM caches the manifest, so after staging it, build once
with `swift build --manifest-cache none` (or `swift package purge-cache`), otherwise the cached manifest still
builds without llama.cpp.

## Models (model lane, read-only, `~/summit-assets/models/`)

| File | Bytes |
| --- | --- |
| `base-2B/Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 |
| `base-2B/mmproj-F16.gguf` (2B projector) | 668,227,264 |
| `adapters-gguf/{router-it3,controller-it2,emergency-it1,knowledge-it1}-2B-f16.gguf` (PEFT r64 → GGUF LoRA) | 87,307,264 each |
| `vision/Qwen3.5-0.8B-Q8_0.gguf` + `vision/mmproj-F16.gguf` (0.8B describer, fallback) | 811,843,840 + 204,987,232 |

The vision interpreter adapter is still training; until it lands the `vision` role runs on the base.

## Benchmark on the iPhone 16 Pro: two commands

```sh
cd ios/SummitEngine
sh Benchmarks/make-suite.sh ~/summit-bench/suites/accuracy-2b          # clones the models, builds the cases
sh Benchmarks/run-iphone.sh ~/summit-bench/suites/accuracy-2b smoke.json
```

`run-iphone.sh` builds the Release bench app (`Benchmarks/iOS`, xcodegen) with automatic signing for team
`Z9GMQ54D7R`, installs it, sends the suite files whose SHA-256 changed to `Documents/SummitBenchmark`, runs the
manifest in a fresh process (`devicectl … launch --console -- -summit-benchmark …`), copies the JSONL back to
`Benchmarks/results/` and prints a summary (`Benchmarks/summarize.py`). Manifests (`Benchmarks/manifests/`):
`smoke.json` (8 requests + 3 photos), `smoke-cache.json` (each request twice: first and cached),
`smoke-nocache.json`, `accuracy-tuned.json` and `accuracy-base.json` (the model lane's held-out test sets, below).

Before a run: the phone is connected by USB, unlocked (Auto-Lock Never; a locked phone cannot mount the developer
disk image), Developer Mode on. Airplane Mode with Wi-Fi off is fine, USB keeps working; each result has a
`run-info.json` with the network interfaces the phone reported before the run. A free team may have three of
its apps on a device; the bench app uses the SUMMIT app's bundle id `app.summit.alpine` so both share one slot
(installing the SUMMIT app later replaces the bench app; the results are already on the Mac). DerivedData lives
in `~/Library/Developer/Xcode/DerivedData/SummitEngineBench-cli`: Xcode cannot load a local package that
contains its own DerivedData.

The report has, per request and per stage: model source (adapter, base, merged, describer), prompt tokens and
how many came from the cache, prefill time, time to first token, decode tokens and tokens per second, end-to-end
latency, the raw output, the validated calls and the score. In total: file bytes, cold load time with everything
loaded together (base + adapters + projector), phys_footprint after load and its peak (sampled every 10 ms and
the process lifetime peak), `os_proc_available_memory()` at start and end, the memory held by cached prefix
states, median TTFT and latency, decode and prefill speed, failures, and exact match per model and test group.
Use an `iphone16pro-` or `engine-` label for these rows in `model/results.jsonl`; the pitch reader's `base-` and
`tuned-` accuracy rows have another schema.

### Accuracy on the device (criterion 1 on the runtime of criterion 2)

`Scripts/make_accuracy_suite.py` turns the model lane's held-out test sets into case files: per model
(`model/specialists/<model>/upload/test.jsonl`, run with only that model) and end to end (every seed test row,
router then specialists). Each case is scored from the raw outputs with `eval_llama.py`'s rules: the router's
label text; a specialist's calls in order with arguments left at their schema default counted as given, or the
fixed sentence; end to end the calls of every label in order with the camera as `analyze_camera`, and `none`
alone for a row without calls. `accuracy-tuned.json` and `accuracy-base.json` use the same base GGUF, cases and
runtime, with and without the adapters.

One difference remains: llama-server constrains decoding with a lazy grammar once the model writes
`<tool_call>` (valid functions, parameter names, JSON-typed booleans and numbers). The engine decodes freely and
validates afterwards, so a malformed call that the grammar would have prevented counts as wrong here.

## Results

JSONL in `Benchmarks/results/`, one report per line (`python3 -I Benchmarks/summarize.py <file> --requests`).

**Lift on the engine's runtime** (Mac Metal, M5 Pro; 2B Q4_K_M; same cases, prompts and engine; tuned =
router-it3, controller-it2, emergency-it1, knowledge-it1 adapters, all loaded together with the 2B projector):

| Test set (model lane, held out) | Base | Tuned | Model lane's llama-server score |
| --- | --- | --- | --- |
| End to end, 292 seed rows | 122/292 = 0.418 | 264/292 = 0.904 | 0.449 base, 0.904 tuned |
| Router, 292 | 191/292 = 0.654 | 285/292 = 0.976 | 0.976 (it3) |
| Controller, 82 | 56/82 = 0.683 | 80/82 = 0.976 | |
| Emergency, 23 | 8/23 = 0.348 | 19/23 = 0.826 | |
| Knowledge, 192 | 110/192 = 0.573 | 174/192 = 0.906 | |

Files: `mac-m5pro-accuracy-tuned-knowledge.jsonl`, `mac-m5pro-accuracy-base.jsonl`. With the prompt cache a
tuned request takes 278 ms median on the Mac (37 ms to the first token).

**iPhone 16 Pro** (iPhone17,1, iOS 27.0.1, Release, `smoke-20261128-171214.jsonl`, before the prompt cache):
everything loaded together (2,210,984,896 bytes: base + router, controller and emergency adapters +
projector), cold load 12.4 s, phys_footprint 1,130 MB after load and 1,195 MB peak,
`os_proc_available_memory` 3,363 MB at start and 2,217 MB at the end. Prefill 122 tok/s, decode 12.1 tok/s.
Uncached, a request re-read its whole prompt: router 4.8 s, map command 23-25 s, emergency report 19 s,
bulletin 32 s, photo 31 s. All 8 transcripts gave valid calls; the untrained interpreter failed 1 of 3 photos.
Network before the run: cellular on, Wi-Fi off (the engine makes no network calls).

### macOS smoke with the Homebrew build

If the XCFramework is unavailable and macOS already has the Homebrew llama.cpp (b12359):

```sh
SUMMIT_USE_LOCAL_LLAMA=1 swift run -c release \
  -Xcc -I/opt/homebrew/opt/ggml/include -Xlinker -L/opt/homebrew/opt/ggml/lib \
  SummitBench "$SUITE" smoke.json > summit-mac-benchmark.jsonl
```

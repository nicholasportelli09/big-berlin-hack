# Setup and status (prepared night of 27 Nov; read before Saturday 10:00)

Big Berlin Hack: Sat 28 Nov doors 10:00, **Sun 29 Nov 14:00 submission deadline**, 15:30 finalist pitches.
Check on site: the track brief and judging, whether code may be written before the event (we wrote no app code,
only data, datasets and setup scripts), and the submission form (an earlier edition asked for a demo video of
at most 2 minutes, a public GitHub repo and an Aikido screenshot).

## What is ready and tested

| Area | State | Where |
|---|---|---|
| distil CLI 0.43.0 + agent skill | installed; **not logged in** (needs a browser, see below) | `~/.local/bin/distil`, `distil skill install` done |
| Training data | 100 train / 50 test rows, distil `chat-completion` format, validated against the schema, no overlap | `model/distil/` (built from `model/seed/` by `python3 model/build_distil.py`) |
| distil config | Qwen3.5-2B student, hackathon settings, 2 mutators, validator | `model/distil/config.yaml` |
| Tool schema | 8 tools, places/routes as enums | `shared/tools.json`, `context/CONTRACT.md` |
| Baseline (offline, llama.cpp) | base **Qwen3.5-2B Q4_K_M: 0.78** exact match (0.92 right tool, 0.77 s); base **0.8B Q8_0: 0.50**. Weakest: emergency reports (2B 4/9, 0.8B 0/9) and zoom/overview commands | `model/results.jsonl`, `python3 model/eval_local.py` |
| Fine-tune import path | rehearsed end to end with a dummy LoRA on 0.8B: merge -> GGUF f16 -> Q8_0 -> llama-server -> eval (same score as base, as expected). ~2 min | steps below |
| Speech in | WhisperKit `openai_whisper-base` (Core ML) + tokenizer stored locally; transcribed a Phonon clip word for word in 2 s on this Mac | `~/summit-assets/ios/whisperkit/` |
| Speech out | Phonon 31m (English, Apache 2.0): CLI on Mac 6.3 s audio in 0.57 s; iOS Swift package + Core ML model folder ready | `~/summit-assets/ios/` |
| Gradium online API | Python SDK `gradium` 0.6.5 installed; key in the main checkout's `.env.local` (28 Nov: 20,000 credits, one TTS call returned 5.5 s of 48 kHz audio in 2.9 s) | `~/summit-assets/tools/gradium-venv` |
| 3D terrain data | swissALTI3D 2 m -> 10 m grid 1800x1400 (14 x 18 km, Zermatt/Matterhorn, 1460-4476 m), Italian side filled from Copernicus GLO-30; SWISSIMAGE 4000 px; slope, trails, ski-touring overlays | `terrain/public/data/` |
| Offline 3D render | three.js 0.187.0 renders the grid + texture + slope overlay from local files (screenshots `context/img/`) | reference page `~/summit-assets/web/render-test/` |
| Avalanche data | SLF bulletin of 27 Nov 16:00 (valid to 28 Nov 16:00): Zermatt **considerable (3)**, wind slab + persistent weak layers; 149 region polygons | `terrain/public/data/slf_*` |
| iOS packages | Source packages resolved and cached: rive-ios 6.31.0, WhisperKit (argmax-oss-swift 1.1.1), Phonon `ptts` 0.7.1, swift-argument-parser 1.8.2. The binary frameworks did NOT finish downloading through SwiftPM (stalled), so they are stored as local zips, checksums verified: `RiveRuntime-6.31.0.xcframework.zip`, `PhononCore.xcframework.zip`, `llama-b12816-xcframework.zip` (checksum `eb389a5f...8e20`). If Xcode stalls on them, add them as local binary frameworks instead | `~/summit-assets/ios/` |
| Xcode | **not installed**: Xcode 27.2 needs macOS 26.6+, this Mac was on 26.0.1 (updating overnight) | App Store |

## Shared asset folder (`~/summit-assets`, ~3.3 GB, not in git)

```
models/base-gguf/   Qwen3.5-2B-Q4_K_M.gguf, Qwen3.5-0.8B-Q8_0.gguf      (baseline + smoke tests)
ios/                Models/ (Phonon Core ML, add to Xcode as folder ref "Models"), ptts-swift/, *.zip,
                    llama-b12816-xcframework.zip, whisperkit/openai_whisper-base + tokenizers/, spm-prefetch/
tools/              llama.cpp-src (tag b12774 = installed llama-server), ptts (Phonon CLI), gradium-venv,
                    make_dummy_adapter.py
web/                three-0.187.0/ (offline copy), render-test/ (reference page)
reference/          distil-hackathon (hackathon.md, examples/tools/merge.py, score_local.py)
rehearsal/          dummy adapter used to test the import path
```
HF cache (`~/.cache/huggingface`): full `Qwen/Qwen3.5-2B` and `Qwen/Qwen3.5-0.8B` weights for merging.
Teammates: `sh scripts/fetch-assets.sh` rebuilds the folder (add `--with-merge-weights` on the merging Mac),
or copy it from Nicholas by AirDrop / USB.

## Needs a human (could not be done unattended)

1. **distil labs accounts + credits ($50 signup + $150 hackathon top-up each):** DONE 2026-11-28: all members signed up, team form sent. Still to do: `distil auth` on the model laptop.
   - Every team member signs up at https://distillabs.ai/ first.
   - Then ONE person fills in this form for the whole team (distil adds $150 to each account):
     https://docs.google.com/forms/d/e/1FAIpQLSdDfW9XfNQ2c-JhXEwU8w2AXVawR_bIu6WqijEVVzDrCCgp7A/viewform
     (hackathon.md still says "post your email in #general on Slack"; the organisers' newer message says the form.
     If the credits don't show, ask in #general: https://join.slack.com/t/distil-labs-community/shared_invite/zt-36zqj87le-i3quWUn2bjErRq22xoE58g)
   - On the model laptop: `distil auth` (opens a browser), then `distil whoami` and `distil billing balance`.
2. **Xcode:** after the macOS update, App Store -> Xcode -> Get (~15 GB incl. iOS platform). Open it once, install
   the iOS platform, Settings -> Accounts -> add Apple ID.
3. **iPhone:** iOS 18+ (Phonon needs it), Settings -> Privacy & Security -> Developer Mode on, connect by cable,
   trust the Mac. iPhone 15 Pro or newer for the 2B model.
4. **Gradium API key:** sign up at https://gradium.ai (free plan: 20k credits/month), put the key in `.env.local`
   as `GRADIUM_API_KEY` (keys now start `gsk_`). Done 28 Nov. Test: `~/summit-assets/tools/gradium-venv/bin/python` with the SDK.
5. **Rive:** files from a free account play a short Rive splash; decide whether we use Rive or plain SwiftUI motion.

## Saturday morning, in this order

1. `cd big-berlin-hack && git pull && python3 data/fetch_slf.py` (fresh bulletin).
2. Model lane, first thing (training takes ~30 min for 2B; start before anything else):
   ```sh
   distil whoami                                   # logged in?
   # In Claude Code (hackathon.md auto-loads as the distil-hackathon skill): "Use the distil-cli skill. Upload model/distil as the root Dataset, run the teacher
   # evaluation, smoke 128 rows, then generate 1500 and train Qwen3.5-2B and Qwen3.5-0.8B in parallel."
   ```
   Read 15-20 generated rows before the full generation. Keep the test set frozen; label fixes go in a log.
3. Saturday evening, import the first trained model (rehearsed tonight with a dummy adapter):
   ```sh
   A=~/summit-assets; V=model/.venv/bin/python        # venv already has torch/transformers/peft/gguf
   distil slm download --destination my-model <slm-id> && tar -xf my-model/model.tar -C my-model
   $V model/tools/merge.py my-model my-model-merged
   $V $A/tools/llama.cpp-src/convert_hf_to_gguf.py my-model-merged --outfile my-model-f16.gguf --outtype f16
   llama-quantize my-model-f16.gguf my-model.gguf Q4_K_M          # Q8_0 for the 0.8B
   llama-server -m my-model.gguf --jinja --port 8080 --chat-template-kwargs '{"enable_thinking": false}'
   python3 model/eval_local.py --label tuned-2B-it1
   model/.venv/bin/python model/tools/score_local.py model/distil   # distil's own local check (exact match)             # compare with the base rows in results.jsonl
   rm -rf my-model-merged my-model-f16.gguf                     # frees ~5 GB
   ```
   The `model/.venv` is created by `uv venv --python 3.12 model/.venv && uv pip install --python model/.venv/bin/python torch transformers peft accelerate openai gguf`.
4. iOS lane, after Xcode: new SwiftUI app (iOS 18), add packages (they resolve from cache): `ptts` from
   `https://github.com/gradium-ai/xn-ptts.git` 0.7.1, `WhisperKit` from `https://github.com/argmaxinc/argmax-oss-swift`
   1.1.1, `RiveRuntime` from `https://github.com/rive-app/rive-ios` 6.31.0, and llama.cpp as a local binary target
   from `~/summit-assets/ios/llama-b12816-xcframework.zip` (wrapper: `examples/llama.swiftui/llama.cpp.swift/LibLlama.swift`
   in `~/summit-assets/tools/llama.cpp-src`). Bundle: `ios/Models` (Phonon), the WhisperKit model folder, the GGUF,
   and `terrain/` built page. Set Excluded Architectures = x86_64 (Phonon is arm64 only).

## Findings that change how we build

- distil scores tool calls by exact equivalence, so places/routes/injuries are enums, not free text.
- distil's own demo advice: run the model on a laptop with the network off. Plan B for us if iOS slips.
- The base model invents emergency details the user never said (e.g. `casualties: 0`, `breathing: true`). That is
  the fine-tune's clearest win to show.
- Browsers decode 16-bit PNG to 8 bit; load `heightmap_u16.bin` instead (tested).
- WKWebView: `fetch()` of `file://` URLs is blocked; serve the bundled page through a `WKURLSchemeHandler`
  (e.g. `summit://`) or inline the data. Not tested yet (no Xcode).
- SLF asks apps not to poll and to show "SLF" + link + valid time, and mark expired data (CC BY 4.0).
  swisstopo: show "© swisstopo".
- Free Apple ID: apps signed for 7 days, enough for the weekend. The "increased memory limit" entitlement may
  need a paid account; the 2B Q4 model (1.3 GB) should fit without it on an 8 GB iPhone (not measured).

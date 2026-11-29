<img src="assets/icon.svg" width="64" height="64" alt="">

# SUMMIT: a mountain assistant that needs no signal

In the mountains there is no signal exactly when you need terrain, avalanche and rescue information, and you cannot type
with gloves on. **SUMMIT is an iPhone app you talk to, and everything it needs runs on the phone.** Say "show me the
slopes steeper than thirty degrees", "what is the avalanche danger here?" or "emergency, my friend fell". Five small
language models, each fine-tuned for one narrow job, turn the sentence into an action on a 3D map of Zermatt, an answer
read from stored and sourced text, or a structured rescue report.

Built at Big Berlin Hack (28 and 29 November 2026) for the distil labs track **Going Offline**, by Wiktor, Nicholas and
Aristé.

![Four screens: the 3D map, the slope layer, the avalanche bulletin, the emergency report](context/img/app-screens.jpg)

*The real app screens, in the iPhone simulator with scripted requests. The bulletin is the official SLF bulletin of 28
November 2026, 17:00; the position is a labelled demo position.*

**Contents:** [Results](#results-fine-tuned-against-the-same-model-untrained) · [What you can say](#what-you-can-say) ·
[How it works](#how-it-works) · [Setup](#setup-and-installation) · [APIs, frameworks and tools](#apis-frameworks-and-tools) ·
[Data and licences](#data-and-licences) · [Limits](#limits-said-plainly) · [Where to read more](#where-to-read-more)

## Results: fine-tuned against the same model untrained

Same base model (Qwen3.5-2B Q4_K_M), same prompts, same engine as the phone (llama.cpp), temperature 0. A row counts only if
**every tool call and every argument is exactly right and in order**; there is no partial credit.

| Model | Its one job | Untrained | **Fine-tuned** | Teacher (GLM-5.3) | Test rows |
|---|---|---|---|---|---|
| Router | picks the specialist or specialists for a sentence | 0.654 | **0.976** | 0.99 | 292 |
| Controller | map actions: fly, layers, views, known routes, new walking routes | 0.670 | **0.968** | 0.98 | 94 |
| Emergency | turns what you said into a structured rescue report | 0.348 | **0.826** | 0.83 | 23 |
| Knowledge | picks the stored answer: bulletin, terrain, hazards, first aid, gear | 0.589 | **0.906** | 0.97 | 192 |
| Vision interpreter | photo description to hazard, level and action | 0.282 | **0.867** | 0.86 | 241 |
| **End to end** | sentence → router → specialist → app actions | **0.418** | **0.901** | | 292 |

| Requests, end to end | Untrained | Fine-tuned |
|---|---|---|
| The team's hand-written commands | 33/50 | **49/50** |
| Two commands in one sentence | 5/16 | **16/16** |
| German, French and Italian | 17/33 | **32/33** |
| Position and alpine knowledge | 12/20 | **19/20** |
| New walking routes | 4/10 | **9/10** |
| Lookups: hazards, first aid, gear | 51/163 | **138/163** |
| *Vision, descriptions written by the teacher* | 62/191 | **188/191** |
| *Vision, real photos (25, in two situations each)* | 6/50 | **21/50** |

**The recipe.** Per model, 20 to 419 seed rows written by us; the teacher writes about 1,400 to 2,600 more; rows that break the
schema are dropped; LoRA rank 64, 3 epochs, all on distil labs. The small students reach their teacher on emergency and
vision. The same recipe on Qwen3.5-**0.8B** lifts the router from 0.216 to 0.942 and the controller from 0.390 to 0.927
(distil's own evaluation). With the previous controller, the same stack goes from 0.432 to 0.911 end
to end on MLX at 6 bit, and from 0.449 to 0.904 on llama.cpp.

**How held out is it?** No test sentence appears in any training file. We did look at test errors to aim extra training data
and to choose between iterations, and there was no second held-out set, so read the third decimal with care.

**Checked by two programs.** The model lane scores with its own script on llama-server (build b12359; there the router runs
without a grammar). The app's backend (SummitCore) on the shipped build (b12816) then ran the same 292 sentences through its whole
turn with the adapters and got the same result, 263 of 292 (the app's fixed-phrase check, which comes first, is not part of it). Every run, price and decision is on branch
[`lane/model`](https://github.com/nicholasportelli09/big-berlin-hack/tree/lane/model/model/specialists): start with
[`RESULTS.md`](https://github.com/nicholasportelli09/big-berlin-hack/blob/lane/model/model/specialists/RESULTS.md). Measured on a
MacBook Pro (M5 Pro). (`model/results.jsonl` on this branch is an earlier plan with one model and 50 rows.)

## What you can say

| You say | What happens | Who decides | Where the answer comes from |
|---|---|---|---|
| "Fly to the Hörnli hut" | the camera flies there | Controller | swisstopo terrain |
| "Show me the slopes steeper than thirty degrees" | slope layer | Controller | slopes computed from swissALTI3D |
| "Find a route to the Gandegg hut through Trockener Steg" | up to three possible lines with distance, climb and steepest slope | Controller picks the goal and limits, the app computes the path | A* search on the height grid |
| "What is the avalanche danger here?" | the official bulletin, spoken and drawn on the map | Knowledge | stored SLF bulletin with its issue time |
| "What do I do about a crevasse ahead?" | stored advice, spoken | Knowledge | [`data/content/`](data/content), sourced entry by entry |
| "Emergency. My friend fell, his leg is broken, he is conscious. There are two of us." | a rescue report to check, then read to 144, 1414 (Rega) or 112 | Emergency | what the model understood from your words, plus the position |
| a photo of the ground ahead | "possible hazard", marked on the map | Vision | a describer model and the vision interpreter |
| "North up", "option two", "close", "call rescue" | the button is pressed | no model: fixed phrases | [`terrain/src/phrases.js`](terrain/src/phrases.js) |

## How it works

```mermaid
flowchart TD
    V["Voice: WhisperKit, on the phone"] --> F{"Fixed phrase?"}
    F -- yes --> T
    F -- no --> R["Task router (trained)"]
    R --> C["Controller (trained)"]
    R --> E["Emergency (trained)"]
    R --> K["Knowledge (trained)"]
    R -- vision --> CAM["Camera opens"]
    R -- none --> N["Fixed sentence"]
    CAM --> P["Photo"]
    P --> D["Describer: Qwen3.5-0.8B, as is"]
    D --> VI["Vision interpreter (trained)"]
    X["Place, goal, today's danger level"] --> VI
    C --> G["Grammar and schema check: shared/tools.json"]
    E --> G
    K --> G
    VI --> G
    G --> T["Local tools: 3D map, SLF bulletin, GPS and compass, knowledge packs, rescue report"]
    SOS["SOS button, no model"] --> T
    T --> O["Screen, and Phonon's voice"]
    N --> O
```

Five design decisions carry the project:

1. **Models pick; they never write the answer.** A model may only return a label or a tool call with arguments from a fixed
   schema (enums, yes/no, small numbers). What you hear is a bulletin field, a measured value or a stored, sourced text, so a
   model cannot invent a danger level or a piece of advice. The one place where a model fills in facts is the rescue report,
   from your own words; it can be wrong, so you check it before you read it out.
2. **Several narrow models instead of one broad one.** One Qwen3.5-2B base is in memory. Each specialist is an 87 MB LoRA
   adapter, switched per request, so five models cost little more than one. Each is scored against its own base.
3. **Malformed output cannot reach the app.** llama.cpp decodes under a grammar generated from
   [`shared/tools.json`](shared/tools.json); the result is parsed and checked again against the schema and against the tools
   that specialist may use. (A well-formed wrong answer can: that is what the scores measure.)
4. **The long prompt is read once.** A specialist's system prompt and tool list is up to about 2,500 tokens. The app saves the
   model's state after it, per role, and restores it, so only your sentence is read. Measured on a MacBook Air M2 without
   adapters, for a 1,915-token prompt: 2.6 s the first time, 0.08 s after that.
5. **A failed emergency model still opens the emergency screen.** The backend then builds a minimal report instead of an
   error, and fills in nothing about the casualty. No model can send or call anything: a call starts
   from your tap or from spoken words like "call rescue", which open the phone's dialler. The SOS button needs no model.

The backend's answers pass a wording check in code (the word "safe" never appears), and a photo without a finding always
gets "No hazard recognised in this photo. The camera can miss things; check it yourself." The full picture is in
[`context/ARCHITECTURE.md`](context/ARCHITECTURE.md); every tool, its handler and who speaks is in
[`shared/tool-routing.json`](shared/tool-routing.json), enforced by `scripts/check_routing.py`.

### Also built this weekend

- **A 3D terrain engine** in the app: 2 m heights and 0.5 m aerial photos along the demo walk, 2,179 real 3D buildings with
  photographed roofs in one draw call (about 236,000 triangles), a 100 × 100 km horizon with the earth's curvature, and a
  look-around mode driven by the phone's motion sensors.
- **The route search shown live:** the planner's own A* searches replayed on the map in the order the cells were examined.
- **Fixed phrases in four languages** (EN, DE, FR, IT) that press the app's buttons without a language model.
- **257 backend tests** in a run with the network blocked, 0 failures (tests without their model files or keys skip). Two inference engines, llama.cpp and MLX, behind one
  interface; our own JSON-schema to GBNF grammar generator; a per-role state cache for a recurrent model that cannot rewind.
- **An SLF bulletin that knows its age:** expired, not yet valid, the Italian side and "no rating" are each said as what they
  are, and the phone refreshes the bulletin by itself when there is signal.
- **321 openly licensed hazard photos**, each checked by eye, split by author and place so near-duplicates never cross. Built
  for a photo model that we did not train this weekend.

### On the iPhone 16 Pro

| | Measured |
|---|---|
| Memory, peak of the app's process | 1.2 GB with all language and vision models in a bench app (no map, no voice models); 1.3 GB in the real app with the map, still without voice models (the map's own web process is not counted) |
| Decode speed | about 12 tokens per second |
| Seconds per request, prompts already read at launch | slope layer 3.8 · fly to + bulletin 6.7 · small talk 0.4 · emergency report 9.6 · photo 29.5 (first photo, loads the describer) |

Measured on 28 November by the iOS team, on an earlier build. A run of the finished app in airplane mode, with the voice
models, had not been recorded when this was written (29 November, 09:30).

## Setup and installation

You need a Mac with Apple silicon. Steps 1, 2 and 3 are independent of each other. **Every block starts in the repository
root.** Steps 2 to 4 need Xcode with Swift 6.3 or newer (built with Xcode 27); steps 3 and 4 also need its Metal toolchain
once: `xcodebuild -downloadComponent MetalToolchain`.

```sh
git clone https://github.com/nicholasportelli09/big-berlin-hack.git
cd big-berlin-hack
```

### 1. The 3D map in a browser (Node 22.12 or newer, about a minute)

```sh
(cd terrain && npm ci && npm run sim)
```

An iPhone frame with the app's map opens at `http://localhost:5173/simulator.html`. No models and no keys. Requests are scripted here; the map, routes, layers and bulletin are real.

### 2. The app's screens in the iPhone simulator

```sh
(cd terrain && npm ci && npm run build)
open ios/Summit.xcodeproj
```

The first line builds the map page the app bundles. In Xcode choose the scheme **SummitPreview**, any iPhone simulator, Run.
`SummitPreview` runs the real SwiftUI screens with scripted requests. The full app cannot run in the simulator: the
llama.cpp framework it links has no simulator build. The first open downloads the Swift packages.

### 3. The backend and its tests, on the Mac

```sh
(cd ios/SummitCore && xcodebuild test -scheme SummitCore-Package -destination 'platform=macOS' -parallel-testing-enabled NO)
```

Tests that need model files or API keys skip themselves. `swift test --no-parallel` is quicker and also works where SwiftPM
compiles MLX's Metal shaders; where it does not, it stops with "Failed to load the default metallib".

### 4. The full app on an iPhone (iOS 18; measured on an iPhone 16 Pro)

The voice models:

```sh
brew install uv && uv tool install "huggingface_hub[cli]"
export PATH="$HOME/.local/bin:$PATH"
mkdir -p ~/summit-assets/ios && (cd ~/summit-assets/ios \
  && curl -fLO https://github.com/gradium-ai/xn-ptts/releases/download/v0.7.1/phonon-31m-en-coreml.zip \
  && unzip -q phonon-31m-en-coreml.zip && mv phonon-31m-en Models \
  && hf download argmaxinc/whisperkit-coreml --include "openai_whisper-base/*" --local-dir whisperkit \
  && hf download openai/whisper-base tokenizer.json tokenizer_config.json vocab.json merges.txt special_tokens_map.json \
     added_tokens.json normalizer.json config.json generation_config.json \
     --local-dir whisperkit/tokenizers/models/openai/whisper-base)
```

The language models, and everything packed into one folder for the phone (about 3 GB, `ios/SummitAssets`). With access to the
private adapters, set `HF_TOKEN` to your Hugging Face token first. `status` must say "ready offline" for llama.cpp, and the
last line stores today's SLF bulletin.

```sh
cd ios/SummitCore
swift run summit-models import whisper-base-coreml ~/summit-assets/ios/whisperkit
swift run summit-models import phonon-31m-en ~/summit-assets/ios/Models
swift run summit-models download llama.cpp
swift run summit-models status
swift run summit-models bundle llama.cpp --out ..
swift run summit-models bulletin --out ../SummitAssets
cd ../..
```

Then build the map (step 2), open `ios/Summit.xcodeproj`, choose the scheme **Summit**, your team and **your own bundle
identifier** under Signing, your iPhone, and Run. **Open the app once with signal** (iOS verifies a newly installed app
online), then switch to airplane mode. The first launch prepares the models; give it a minute.

**Without access to the adapters** the download stops with an error at the first one, after the base models. Continue with
`status`: the app then runs every role on the untrained base model. It works, with far lower accuracy.

### 5. Optional: the online extras

Put what you have into `.env.local` in the repository root (git ignores it). Nothing in the offline core reads it.

| Variable | For | Without it |
|---|---|---|
| `GRADIUM_API_KEY` (optional `GRADIUM_VOICE_ID`) | Gradium's online voice | Phonon speaks, as it does offline |
| `TAVILY_API_KEY` | the trip briefing | no briefing |
| `VONAGE_API_KEY`, `VONAGE_API_SECRET` | sending a report by SMS | the Messages app draft remains |

```sh
cd ios/SummitCore
swift run summit-models check-keys --env ../../.env.local
swift run summit-models secrets --env ../../.env.local --out ../SummitAssets
swift run summit-models research --env ../../.env.local --out ../SummitAssets
cd ../..
```

`check-keys` says whether each key works and prints names, never values. `secrets` puts them into the app folder (never into
git), `research` fetches the Tavily briefing. Then press Run in Xcode again.

### Reproduce the scores

Test sets, training configurations, results and the scorer are on branch `lane/model`; the exact commands are at the top of
`model/specialists/eval_llama.py` (one `llama-server` with the base and the adapters, then the script). The untrained column
needs only the public base model. The fine-tuned column needs the adapters, which are in a private Hugging Face repository.

## APIs, frameworks and tools

### Partner technology

| Partner | What it does here | State on 29 November |
|---|---|---|
| **distil labs** | trained all five specialists: teacher evaluation, synthetic data, fine-tuning, scoring | used for every model |
| **Gradium** | **Phonon** (31M parameters, Core ML) speaks every answer on the phone with no signal; the **Gradium API** speaks instead when there is signal, with Phonon as the fallback within 1.5 s | in the app; the online voice needs a key at build time |
| **Tavily** | before the trip, `extract` reads ten official pages (huts, SAC route portal, railway, tourism office) and keeps word-for-word quotes with source and date, labelled "not checked by the team" | backend and tests done; the app refreshes the stored briefing when there is signal and a key; no screen shows it yet |
| **Vonage** | SMS of a rescue report to trusted contacts when signal returns, from an outbox that survives a restart, only after the user confirms | backend and tests done, one SMS accepted by the API (arrival not confirmed); no button in the app yet |

### On the phone

| Component | Version | Used for | Licence |
|---|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | b12816 | language models, LoRA adapters, grammar-constrained decoding, images (mtmd) | MIT |
| [Qwen3.5-2B](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) Q4_K_M | | shared base of the five specialists | see model card |
| [Qwen3.5-0.8B](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF) Q8_0 + projector | | describes photos, used as is | see model card |
| [WhisperKit](https://github.com/argmaxinc/argmax-oss-swift), `openai_whisper-base` | 1.1.1 | speech recognition | MIT |
| [Phonon](https://github.com/gradium-ai/xn-ptts) | 0.7.1 | speech output | Apache 2.0 |
| [MLX Swift LM](https://github.com/ml-explore/mlx-swift-lm), [swift-transformers](https://github.com/huggingface/swift-transformers) | 3.33.0, 1.3 | a second inference engine behind the same interface, compared and not shipped | MIT, Apache 2.0 |
| SwiftUI, WKWebView, AVFoundation, Core ML, Core Location, Network | iOS 18 | the app itself | Apple |
| [three.js](https://threejs.org), [camera-controls](https://github.com/yomotsu/camera-controls), [Vite](https://vite.dev) | 0.187.0, 3.1.2, 8.4.0 | the 3D map, bundled, nothing fetched at run time | MIT |
| Geist, Geist Mono | | type | SIL OFL |

### Services

| API | Called from | When |
|---|---|---|
| [SLF avalanche bulletin](https://www.slf.ch/en/avalanche-bulletin-and-snow-situation/) (CAAML) | build step, and the phone when the stored bulletin has passed its next update | with signal only |
| [Gradium](https://gradium.ai) text to speech, WebSocket | `SummitGradium` | with signal and a key |
| [Tavily](https://tavily.com) extract | `SummitPartners/Tavily` | before the trip, or with signal |
| [Vonage](https://www.vonage.com) SMS | `SummitPartners/Vonage` | backend only, see above |
| [distil labs](https://www.distillabs.ai) | training, on a laptop | never from the app |
| [Hugging Face](https://huggingface.co) | `summit-models download` | build only |

Tools: Xcode, Swift Package Manager, Node, Python 3 for the data and scoring scripts, Git worktrees, and coding agents
(Claude Code), whose rules are in [`AGENTS.md`](AGENTS.md).

## Data and licences

The code is under the [MIT licence](LICENSE). Third-party data, photos, fonts, models and the distil labs playbook
(`hackathon.md`, `.claude/skills/distil-hackathon`) are not part of it and keep their own terms.

| Data | Source | Licence and credit |
|---|---|---|
| Heights, aerial photos, national map, trails, ski tours, 3D buildings | swisstopo (swissALTI3D, SWISSIMAGE, national map, swissTLM3D, swissBUILDINGS3D) | open data, © swisstopo |
| Italian side, far skyline | Copernicus DEM GLO-30 | © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA |
| Avalanche bulletin | WSL Institute for Snow and Avalanche Research SLF, [slf.ch](https://www.slf.ch) | CC BY 4.0 |
| The four stored routes, fallback building outlines | © OpenStreetMap contributors, [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright); route heights from swisstopo | ODbL |
| Ground textures | Poly Haven | CC0 |
| Hazard photos | 321 from Wikimedia Commons, resized to at most 1024 px, most of them CC BY-SA | author, licence and page per photo in [`vision/hazard-photos/manifest.csv`](vision/hazard-photos/manifest.csv) |
| Sample photo on the camera screen | "Crevasse in the Gorner Glacier, Switzerland", Thomas Guthruf | CC BY-SA 4.0 |
| Test photo | "Mountaineer Crevasse 2.jpg", Loïc Perrin | CC BY 3.0 |
| Fonts | Geist, Geist Mono | SIL OFL 1.1 |
| Knowledge packs | written by the team from public sources | each entry lists its sources in [`data/content/`](data/content); **not reviewed by an expert** |

## Limits, said plainly

- **An aid, not a guide, and not for a real emergency in this state.** Avalanche information is the official SLF bulletin with
  its issue time. The app does not replace training, a guide or the bulletin.
- **Demo position.** Without a GPS fix inside the Zermatt map the app uses a fixed position near the Schwarzsee. The emergency
  screen labels it; the read-aloud text and the message draft do not yet.
- **The rescue report can be wrong.** 4 of 23 test reports have an error: one misheard "isn't breathing" became breathing,
  one gained "conscious", one changed the kind of accident, and one (a seizure) never reached the emergency model. Check the
  report on screen before reading it out. The set is small: one row is 4 points.
- **Open faults around the emergency screen:** it needs the map page to have loaded. If the app's asset folder or voice
  models are missing, the app falls back to scripted answers without saying so. If the language model cannot load, a spoken
  emergency opens no screen (the SOS button still does). A sentence with "call ... help" or "call ... rescue" opens the
  dialler and makes no report, even inside a longer sentence.
- **Speech is English in this build:** recognition is set to English and Phonon's voice is English. The German, French and
  Italian scores are for written sentences.
- **Photos are the weak part:** exactly right on 21 of 50 real-photo rows (untrained: 6). The small describer names the right
  shape in 9 of 25 photos; the interpreter gets 188 of 191 right on clear descriptions.
- **One region:** 18 × 14 km around Zermatt and the Matterhorn. South of the border the Swiss bulletin does not apply, and the
  app says so.
- **Scores are from a MacBook** with the phone's engine and files. Speed and memory are from the phone.
- **"Through" and "away from" a place:** teaching the controller these cost one row net on the 292 (264 to 263) for 12 of 12 on
  the new requests; the version before, with the new prompt, already got 11.
- **Credits inside the app are incomplete:** the full list is above.
- **Keys inside an app can be extracted.** They are injected at build time for the demo and are never in git.

## Where to read more

| You want to know | Read |
|---|---|
| the brief and the demo | [`context/BRIEF.md`](context/BRIEF.md) |
| how the models and the app fit together | [`context/ARCHITECTURE.md`](context/ARCHITECTURE.md) |
| the interfaces: tools, bridge between app and map, data formats | [`context/CONTRACT.md`](context/CONTRACT.md) |
| every request and the call it should become | [`context/USE_CASES.md`](context/USE_CASES.md) |
| why things are the way they are | [`context/DECISIONS.md`](context/DECISIONS.md) |
| the backend: engines, voice, tools, partners, tests | [`ios/SummitCore/README.md`](ios/SummitCore/README.md) |
| the app (written before the backend was linked) | [`ios/README.md`](ios/README.md) |
| the 3D map | [`terrain/README.md`](terrain/README.md), [`terrain/DESIGN.md`](terrain/DESIGN.md) |
| how the models were trained | [`model/specialists/` on `lane/model`](https://github.com/nicholasportelli09/big-berlin-hack/tree/lane/model/model/specialists); [`context/MODEL-TRAINING.md`](context/MODEL-TRAINING.md) is the early plan |
| the photo set | [`vision/README.md`](vision/README.md) |
| the avalanche answers, rule by rule | [`data/content/avalanche/README.md`](data/content/avalanche/README.md) |
| how the team and its coding agents worked | [`AGENTS.md`](AGENTS.md), [`context/TEAM.md`](context/TEAM.md), [`context/handoffs/`](context/handoffs) |

### Repository map

```
ios/Summit        SwiftUI app                         shared/   tool schema, prompts, routing (one source for all)
ios/SummitCore    backend Swift package + tests       data/     knowledge packs, routes, data build scripts
terrain/          3D map (three.js)                   vision/   hazard photo set
model/            datasets and scoring                context/  architecture, contract, decisions, handoffs
pitch/            pitch plan and preview              scripts/  setup and consistency checks
```

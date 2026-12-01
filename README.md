<img src="assets/icon.svg" width="64" height="64" alt="SUMMIT logo">

# SUMMIT: a mountain assistant that needs no signal

In the mountains there is no signal exactly when you need terrain, avalanche and rescue information, and you cannot type
with gloves on. **SUMMIT is an iPhone app you talk to, and everything it needs runs on the phone.** Say "show me the
slopes steeper than thirty degrees", "what is the avalanche danger here?" or "emergency, my friend fell". Five small
language models, each fine-tuned for one narrow job, turn the sentence into an action on a 3D map of Zermatt, an answer
read from stored and sourced text, or a structured rescue report.

Built at Big Berlin Hack (28 and 29 November 2026) for the distil labs track **Going Offline**, by Wiktor, Nicholas and
Aristé.

[![The SUMMIT film: click to watch, 50 seconds](docs/video/film-preview.gif)](docs/video/summit-film-1080p.mp4)

**[Watch the film (50 seconds, with sound)](docs/video/summit-film-1080p.mp4)** · [4K original](https://github.com/nicholasportelli09/big-berlin-hack/releases/tag/film)
· *the real map page with scripted voice and answers, filmed in a browser; not an iPhone recording* · [credits](docs/video/README.md)

![Four screens: the 3D map, the slope layer, the avalanche bulletin, the emergency report](context/img/app-screens.jpg)

*The real app screens, in the iPhone simulator with scripted requests. The bulletin is the official SLF bulletin of 28
November 2026, 17:00; the position is a labelled demo position.*

**Partner technology:** [distil labs](PARTNERS.md#1-distil-labs-the-five-models) trained the five models,
[Gradium](PARTNERS.md#2-gradium-the-voice) is the voice, [Tavily](PARTNERS.md#3-tavily-what-the-huts-lifts-and-trails-say) reads the official pages before
the tour, [Vonage](PARTNERS.md#4-vonage-the-message-that-leaves-the-mountain) carries the rescue report by SMS,
[Aikido](PARTNERS.md#5-aikido-security-of-the-code) scanned the code.

**Contents:** [Partner technologies](#partner-technologies) · [Results](#results-fine-tuned-against-the-same-model-untrained) · [What you can say](#what-you-can-say) ·
[How it works](#how-it-works) · [Setup](#setup-and-installation) · [APIs, frameworks and tools](#apis-frameworks-and-tools) ·
[Data and licences](#data-and-licences) · [Limits](#limits-said-plainly) · [Where to read more](#where-to-read-more)

## Partner technologies

Five partners, each with one job. **[PARTNERS.md](PARTNERS.md) has a section for each:** what it does, where to see it in the app,
the code, how we checked it, and its limits.

| Partner | What it does in SUMMIT | See it in the app | Code and proof |
|---|---|---|---|
| **[distil labs](PARTNERS.md#1-distil-labs-the-five-models)** | trained five specialist models: **0.418 → 0.901** exact, end to end, on 292 held-out requests | every spoken request | [`model/specialists` on `lane/model`](https://github.com/nicholasportelli09/big-berlin-hack/tree/lane/model/model/specialists), [results](#results-fine-tuned-against-the-same-model-untrained) |
| **[Gradium](PARTNERS.md#2-gradium-the-voice)** | **Phonon** speaks every answer with no signal; the **Gradium API** takes over with signal, with Phonon as the fallback within 1.5 s | every spoken answer, "Read the report aloud" | [`SummitPhonon`](ios/SummitCore/Sources/SummitPhonon), [`SummitGradium`](ios/SummitCore/Sources/SummitGradium), [`SummitVoice`](ios/SummitCore/Sources/SummitVoice) |
| **[Tavily](PARTNERS.md#3-tavily-what-the-huts-lifts-and-trails-say)** | reads ten official pages (dated word-for-word quotes) and searches the weather, kept on the phone for when there is no signal | bulletin panel, "Live conditions" | [`SummitPartners/Tavily`](ios/SummitCore/Sources/SummitPartners/Tavily), 71 tests |
| **[Vonage](PARTNERS.md#4-vonage-the-message-that-leaves-the-mountain)** | sends the rescue report or a check-in by SMS; without signal it waits on the phone and goes out by itself once there is signal and the app is open | emergency screen, "Text my contacts"; bulletin panel, "Check in" | [`SummitPartners/Vonage`](ios/SummitCore/Sources/SummitPartners/Vonage), [`Outbox`](ios/SummitCore/Sources/SummitPartners/Outbox), 25 tests, [the SMS that arrived](docs/partners/vonage-sms-arrived.jpg) |
| **[Aikido](PARTNERS.md#5-aikido-security-of-the-code)** | scanned this repository. Real findings from the code scan are fixed on `main`; what is still open is listed, not hidden | – | [`SECURITY.md`](SECURITY.md), [screenshot](docs/partners/aikido-findings-before.png) |

**Aikido, 29 November, 13:25: 26 issues solved that day, 0 critical and 0 high open.** Every open one is listed in [`SECURITY.md`](SECURITY.md).
By [13:58](docs/partners/aikido-1358.png) both "exposed secret" entries (false alarms) had left the visible list.

<img src="docs/partners/aikido-1325-top.png" width="720" alt="Aikido's list for this repository on 29 November at 13:25: 26 issues solved today, only medium and low findings left">

## Results: fine-tuned against the same model untrained

**The five adapters are open weights:** [huggingface.co/riripatate/summit-adapters](https://huggingface.co/riripatate/summit-adapters),
with sizes, sha256 and licence in [`MODELS.md`](MODELS.md).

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
| *Vision, real photos, described in words (25, in two situations each)* | 6/50 | **21/50** |

**Photos, 29 November.** The app now asks the 0.8B model nine short yes/no questions about a photo instead of describing it, and the
fine-tuned interpreter decides. On 114 held-out photos (two situations each, so 228 rows): exact answers **57 → 150**, missed
hazards 2 → **0** of 156, false alarms 66 → **38** of 72. A distil-trained describer was more accurate (178 exact, 8 false alarms)
but missed 16 real hazards, and the rule fixed before the results forbids shipping that.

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
| a photo of the ground ahead | "possible hazard", marked on the map | Vision | yes/no questions to a small vision model, then the vision interpreter |
| "North up", "option two", "close", "call rescue" | the button is pressed | no model: fixed phrases | [`terrain/src/phrases.js`](terrain/src/phrases.js) |

## How it works

[![How SUMMIT works: voice, buttons and camera go through fixed phrases, the router, the specialists and the photo check to local tools and data, then to the voice and the screen](docs/architecture/architecture.png)](docs/architecture/architecture.svg)

*Drawn by [`docs/architecture/make.py`](docs/architecture/make.py). Scores: share of test rows exactly right, untrained → fine-tuned.*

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
- **271 backend tests**, run with the network blocked, 0 failures on 29 November (tests without their model files or keys skip). Two inference engines, llama.cpp and MLX, behind one
  interface; our own JSON-schema to GBNF grammar generator; a per-role state cache for a recurrent model that cannot rewind.
- **An SLF bulletin that knows its age:** expired, not yet valid, the Italian side and "no rating" are each said as what they
  are, and the phone refreshes the bulletin by itself when there is signal.
- **321 openly licensed hazard photos**, each checked by eye, split by author and place so near-duplicates never cross. The photo
  model trained on distil labs was more accurate but missed more real hazards, so it does not ship (see Photos above).

### On the iPhone 16 Pro, in airplane mode

29 November, 12:12, the app with every model, the map and both voice directions, Wi-Fi off: **10 of 10 spoken requests and 3 of 3
photos answered, no crash, memory peak 1.4 GB** (the map's own web process not counted). Each request was spoken by Phonon, heard by
WhisperKit and run by the models on the phone; the log records "offline" before the first request and after the last.

| Measured on the phone | Seconds |
|---|---|
| speech recognition (WhisperKit) | 0.4 to 0.5 |
| "how high is the Matterhorn", "where am I" | 3 |
| slope layer | 4 |
| fly to a hut and read the avalanche bulletin | 7 |
| a walking route, with the search replayed on the map | 10 |
| small talk, answered with the fixed sentence | 0.3 |
| a photo, checked and answered | 18 |
| once after launch: models and prompts ready / voice ready | 73 / 96 |

The requests were played by the app, not by a person at the microphone, and WhisperKit heard 5 of them word for word ("slope layer"
became "slope player" and still worked; "zoom out" became "Zermatt" and flew there). The three photos were all warned about;
one hazard was named right (the cornice). Full log: [`context/handoffs/2026-11-29-0000-merge.md`](context/handoffs/2026-11-29-0000-merge.md).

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

The language models, and everything packed into one folder for the phone (about 3 GB, `ios/SummitAssets`). For the
adapters no token is needed: they are public ([`MODELS.md`](MODELS.md)). `status` must say "ready offline" for llama.cpp, and the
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

**If the adapter download fails** (no network to Hugging Face), it stops with an error at the first adapter, after the base models. Continue with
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
needs only the public base model. The fine-tuned column needs the adapters, which are public on Hugging Face ([`MODELS.md`](MODELS.md)).

## APIs, frameworks and tools

Partner technology (distil labs, Gradium, Tavily, Vonage, Aikido): see [PARTNERS.md](PARTNERS.md).

### On the phone

| Component | Version | Used for | Licence |
|---|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | b12816 | language models, LoRA adapters, grammar-constrained decoding, images (mtmd) | MIT |
| [Qwen3.5-2B](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) Q4_K_M | | shared base of the five specialists | see model card |
| [Qwen3.5-0.8B](https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF) Q8_0 + projector | | answers nine yes/no questions about a photo, used as is | see model card |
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
| [Tavily](https://tavily.com) extract (ten official pages) and search (weather) | `SummitPartners/Tavily`, shown by `ios/Summit/Online` | before the trip, and with signal |
| [Vonage](https://www.vonage.com) SMS | `SummitPartners/Vonage` and `Outbox`, used by `ios/Summit/Online` | only after your tap, with signal |
| [distil labs](https://www.distillabs.ai) | training, on a laptop | never from the app |
| [Hugging Face](https://huggingface.co) | `summit-models download` | build only |

Tools: Xcode, Swift Package Manager, Node, Python 3 for the data and scoring scripts, Git worktrees, and coding agents
(Claude Code), whose rules are in [`AGENTS.md`](AGENTS.md).

## Data and licences

The code is under the [MIT licence](LICENSE). Third-party data, photos, fonts, models and the distil labs playbook
(`hackathon.md`, `.claude/skills/distil-hackathon`) are not part of it and keep their own terms. The five fine-tuned adapters are
public under the distil labs R&D License (non-commercial) on top of Qwen3.5-2B (Apache-2.0): [`MODELS.md`](MODELS.md).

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
- **Demo position.** A switch in the phone's settings (Settings > Summit) puts you at a spot near the Schwarzsee, for showing the
  app away from Zermatt. The screen, the read-out and the messages then say "demo position". Without the switch and without a
  GPS fix the screen, the read-out and the SMS to contacts say "Position unknown" (no coordinates, no map link).
- **With signal and a key, text leaves the phone:** spoken answers go to Gradium, which can include your position and the rescue
  report; an SMS you send goes to Vonage. In airplane mode nothing leaves it.
- **The rescue report can be wrong.** 4 of 23 test reports have an error: one misheard "isn't breathing" became breathing,
  one gained "conscious", one changed the kind of accident, and one (a seizure) never reached the emergency model. Check the
  report on screen before reading it out. The set is small: one row is 4 points.
- **If the language model cannot load**, a spoken emergency is answered "Sorry, I did not get that"; the SOS button still works.
  If the app was built without its models it says "Scripted demo" on screen.
- **Speech is English in this build:** recognition is set to English and Phonon's voice is English. The German, French and
  Italian scores are for written sentences.
- **Photos are the weak part:** exactly right on 150 of 228 held-out rows. It missed none of the 156 hazard rows there, but warns on
  about half of the hazard-free ones, and it often names the wrong hazard. It never says that the ground is all right.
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
| security: what was scanned, fixed and is still open | [`SECURITY.md`](SECURITY.md) |
| how the team and its coding agents worked | [`AGENTS.md`](AGENTS.md), [`context/`](context/README.md) |

### Repository map

```
ios/Summit        SwiftUI app                         shared/   tool schema, prompts, routing (one source for all)
ios/SummitCore    backend Swift package + tests       data/     knowledge packs, routes, data build scripts
terrain/          3D map (three.js)                   vision/   hazard photo set
model/            datasets and scoring                context/  architecture, contract, decisions, handoffs
pitch/            pitch preview                       scripts/  setup and consistency checks
docs/             film, architecture diagram, partner screenshots
```

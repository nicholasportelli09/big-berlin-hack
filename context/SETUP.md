# Setup checklist (finish before Saturday 10:00)

Big Berlin Hack: Sat 28 Nov doors 10:00, **Sun 29 Nov 14:00 submission deadline**, 15:30 finalist pitches.
Check on site: the track brief and judging, whether code may be written before the event, and the submission form
(an earlier edition asked for a demo video of 2 minutes at most, a public GitHub repo and an Aikido screenshot).

## Everyone
- [ ] GitHub access to this repo (send your username to Nicholas), `git clone`, `sh scripts/new-lane.sh <lane>`.
- [ ] Claude Code / Codex logged in. Tell your agent: "Read AGENTS.md and follow it."
- [ ] Join the distil labs Slack: https://join.slack.com/t/distil-labs-community/shared_invite/zt-36zqj87le-i3quWUn2bjErRq22xoE58g

## Model lane (the track prize depends on this)
- [ ] `curl -fsSL https://cli-assets.distillabs.ai/install.sh | sh`, then `distil signup` (browser), `distil whoami`.
- [ ] Post the account email in #general on the distil Slack to get the extra $150 of credits. `distil billing balance`.
- [ ] `distil skill install` (Claude Code then knows the whole distil workflow), `brew install llama.cpp`.
- [ ] ~15 GB free disk for merging a 2B model. An 8 GB Mac can merge 2B; do not try 4B.
- [ ] Read https://github.com/distil-labs/hackathon `hackathon.md` (20 min). Saturday: upload the Dataset first thing,
      train 2B and 0.8B at once, merge + run the first model on the laptop on Saturday evening.

## iOS lane
- [ ] **Xcode** from the App Store (~15 GB with the iOS platform, slow on venue Wi-Fi), opened once, iOS platform installed.
- [ ] Xcode > Settings > Accounts: sign in with your Apple ID (a free account can run on your own phone for 7 days).
- [ ] iPhone: Settings > Privacy & Security > Developer Mode on, then connect it by cable and trust the Mac.
- [ ] iPhone on iOS 18 or newer (Phonon needs it); iPhone 15 Pro or newer for the 2B model (8 GB RAM).
- [ ] Gradium API key from https://gradium.ai (free plan) into `.env.local` as `GRADIUM_API_KEY`; never in git.
- [ ] Rive: a free account adds a short Rive splash to every animation. Decide whether we use Rive at all.

## Offline assets already downloaded on Nicholas's Mac (`~/summit-models/`)
| What | File |
|---|---|
| Base models for the baseline score | `base-gguf/Qwen3.5-2B-Q4_K_M.gguf`, `base-gguf/Qwen3.5-0.8B-Q8_0.gguf` |
| Base weights for merging (HF cache) | `Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-0.8B` |
| Speech recognition (WhisperKit, Core ML) | `ios/whisperkit/openai_whisper-base/` |
| Offline voice (Gradium Phonon) | `ios/phonon-31m-en-coreml.zip`, `ios/PhononCore.xcframework.zip`, `ios/ptts-swift-0.7.1.zip` |
| On-device LLM runtime | `ios/llama-b12816-xcframework.zip` |

AirDrop or USB-stick these to teammates rather than downloading them again at the venue.

## Data sources (open, verified 27 Nov)
- SLF bulletin, CC BY 4.0, credit "SLF" + link + valid time: `https://aws.slf.ch/api/bulletin/caaml/en/json`
- SLF warning regions: `https://aws.slf.ch/api/warningregion/warnregionDefinition/current/geojson`
- swissALTI3D tiles (STAC): `https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissalti3d/items?bbox=...`
- swisstopo WMTS (slope > 30°, ski routes, imagery): `https://wmts.geo.admin.ch/1.0.0/{layer}/default/current/3857/{z}/{x}/{y}.{ext}`
- Credit "© swisstopo" on screen.

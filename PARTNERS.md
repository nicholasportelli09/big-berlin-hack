# Partner technologies in SUMMIT

Five partners, each with one job in the product. For each: what it does, where to see it in the app, where the code is, how we
checked it, and what it does not do.

| Partner | Its job in SUMMIT | Needs signal? | Section |
|---|---|---|---|
| **distil labs** | trained the five small models that run on the phone | no (training only) | [1](#1-distil-labs-the-five-models) |
| **Gradium** | the voice: Phonon on the phone, the Gradium API with signal | Phonon: no. API: yes | [2](#2-gradium-the-voice) |
| **Tavily** | official web pages for the trip, stored on the phone, with date and source | to refresh; reading: no | [3](#3-tavily-what-the-huts-lifts-and-trails-say) |
| **Vonage** | the rescue report and a check-in by SMS, waiting on the phone until there is signal | to send; writing: no | [4](#4-vonage-the-message-that-leaves-the-mountain) |
| **Aikido** | scanned the code; we fixed or explained every finding | no (development only) | [5](#5-aikido-security-of-the-code) |

**The rule that shapes all five:** the core works in airplane mode. Nothing a person needs on the mountain waits for a partner's
server. Every online feature has an offline behaviour, and says which one is running.

---

## 1. distil labs: the five models

**What it does.** Untrained, Qwen3.5-2B gets 41.8 % of our requests exactly right, end to end. After fine-tuning on distil labs it
gets **90.1 %** (122 → 263 of 292 held-out requests, same prompts, same engine as the phone). Five specialists, one shared base
on the phone, one 87 MB LoRA adapter each:

| Model | Untrained | **Fine-tuned on distil labs** | Teacher (GLM-5.3) | Test rows |
|---|---|---|---|---|
| Router | 0.654 | **0.976** | 0.99 | 292 |
| Controller | 0.670 | **0.968** | 0.98 | 94 |
| Emergency | 0.348 | **0.826** | 0.83 | 23 |
| Knowledge | 0.589 | **0.906** | 0.97 | 192 |
| Vision interpreter | 0.282 | **0.867** | 0.86 | 241 |

**How we used the platform.** For each model: a job description, 20 to 419 hand-written seed rows, two teacher evaluations to
know the ceiling before spending, synthetic data aimed at the measured mistakes (about 1,400 to 2,600 rows per model), a filter for
rows that break our tool schema, fine-tuning, then distil's own evaluation. We trained 0.8B students as a fallback too (router
0.216 → 0.942), and rejected trained models that did not beat the shipped one. The last word was always our own score on
the phone's engine (llama.cpp), with the pass rule written down before the result.

**Where.** Data, configurations, job ids, prices and every decision:
[`model/specialists/` on `lane/model`](https://github.com/nicholasportelli09/big-berlin-hack/tree/lane/model/model/specialists)
(`RESULTS.md`, `LOG.md`). The prompts the models were trained with: [`shared/prompts/`](shared/prompts). On the phone:
[`ModelManager.swift`](ios/SummitCore/Sources/SummitInference/ModelManager.swift) switches the adapters,
[`LlamaEngine.swift`](ios/SummitCore/Sources/SummitLlama/LlamaEngine.swift) runs them.

**In the app.** Every spoken request: the router picks a specialist, the specialist picks the tool call.

**What it does not do.** The models never write an answer, and a rescue report they fill in can be wrong (19 of 23 exactly
right), so the app asks you to check it. No test sentence is in any training file; we did look at test errors between iterations.

---

## 2. Gradium: the voice

**What it does.** SUMMIT answers aloud, because you cannot read a screen on a ridge with gloves on.
- **Phonon** (31 million parameters, Core ML) speaks every answer **on the phone, in airplane mode**.
- **The Gradium API** speaks instead when there is signal and a key, streamed over a WebSocket.
- **The hand-over is ours:** if the online voice sends no audio within 1.5 seconds, or fails, Phonon speaks the whole sentence.
  Once online audio has started it is never mixed with Phonon, so no half sentence is said twice. After a failure the offline
  voice is used for 45 seconds, so weak signal does not cost a pause at every sentence.

There is no Apple voice in the app.

**Where.** [`PhononSpeech.swift`](ios/SummitCore/Sources/SummitPhonon/PhononSpeech.swift),
[`GradiumSpeech.swift`](ios/SummitCore/Sources/SummitGradium/GradiumSpeech.swift), the hand-over in
[`Voice.swift`](ios/SummitCore/Sources/SummitVoice/Voice.swift) (`FallbackSpeech`), the player in
[`CorePipeline.swift`](ios/Summit/Voice/CorePipeline.swift) (`CoreVoice`).

**In the app.** Every spoken answer, and "Read the report aloud" on the emergency screen. The log names the voice of each sentence.

**How we checked it** (29 November, MacBook Air M2, not the phone): first Phonon audio after 14 to 22 ms, about 20
times faster than real time once loaded; Phonon's four demo sentences, heard back by WhisperKit, 3 of 4 word for word ("thirty" came back as
"30"); Gradium API first audio after 0.6 s; with a wrong key the same sentence came from Phonon. Tests:
[`VoiceTests.swift`](ios/SummitCore/Tests/SummitVoiceTests/VoiceTests.swift).

**What it does not do.** The voice is English. With signal and a key, the text of a spoken answer goes to Gradium's server.

---

## 3. Tavily: what the huts, lifts and trails say

**What it does.** Before a tour you look up whether the hut is open and the train runs. On the mountain you cannot. SUMMIT uses
Tavily's **extract** on ten official pages (Hörnli and Monte Rosa huts, SAC route portal, Gornergrat Railway, zermatt.swiss) and
**search** for the weather, then stores the result on the phone, where it stays readable with no signal.

**What makes it more than a search box:**
- **Quotes, not summaries.** Only sentences that match a page's patterns are kept, word for word, with subject, date and source,
  and always labelled "not checked by the team". No language model rewrites them.
- **Closures come first.** A closure that cannot be quoted cleanly becomes "This page has a closure or warning notice. Read it
  before you go."
- **Timetable rows show only on the days they apply.** A page that could not be read keeps its old quotes under the old date.
- **Never avalanche danger.** That stays with the official SLF bulletin; lines about it, all-clears and links to other sites
  are dropped.

A real run on 28 November kept 37 quotes. One of them: *"02.11.2026 – 14.11.2026 Service suspended due to construction work. No
trains are running"* (Gornergrat Railway).

**Where.** [`SummitPartners/Tavily/`](ios/SummitCore/Sources/SummitPartners/Tavily) (client, extract, page patterns, briefing,
refresh when signal returns), topics and pages in
[`trip-research.json`](ios/SummitCore/Config/trip-research.json), the screen in
[`OnlineViews.swift`](ios/Summit/Online/OnlineViews.swift) (`LiveConditionsCard`, "Powered by Tavily").

**In the app.** Open the bulletin panel: **Live conditions**, with each card's date and sources, and "Update now".

**How we checked it.** 71 tests for the client, the page patterns and the briefing ([`TavilyTests`](ios/SummitCore/Tests/SummitPartnersTests/TavilyTests.swift),
[`TavilyPagesTests`](ios/SummitCore/Tests/SummitPartnersTests/TavilyPagesTests.swift),
[`BriefingTests`](ios/SummitCore/Tests/SummitPartnersTests/BriefingTests.swift)), and live runs against the API.

**What it does not do.** It refreshes only with signal and a key in the build; without, the stored briefing is shown with its date.

---

## 4. Vonage: the message that leaves the mountain

**What it does.** You have an accident where there is no signal. SUMMIT writes the rescue report offline; with one tap it is
queued as an **SMS to your own contacts** and goes out **by itself when the first bar of signal comes back**. The same works for a
check-in ("I'm on my way, at ...").

**What makes it reliable:**
- **An outbox on disk.** The text survives closing the app, is retried every minute while the signal is weak, and goes to each number once.
- **Only on your tap.** No model can send a message, and nothing is queued without your tap.
- **The text says what it knows:** position, altitude, Swiss grid, what happened. A position that is not a GPS fix is marked
  "DEMO POSITION, not a GPS fix".
- **Rescue numbers are refused** (144, 1414, 112 take no SMS): you call those from the same screen.

**Where.** [`VonageSMSSender.swift`](ios/SummitCore/Sources/SummitPartners/Vonage/VonageSMSSender.swift),
[`ReportOutbox.swift`](ios/SummitCore/Sources/SummitPartners/Outbox/ReportOutbox.swift),
[`TrustedContacts.swift`](ios/SummitCore/Sources/SummitPartners/Vonage/TrustedContacts.swift), the screens in
[`OnlineViews.swift`](ios/Summit/Online/OnlineViews.swift) (`EmergencySMSPanel`, `CheckInCard`, "Powered by Vonage").

**In the app.** Emergency screen: **Text my contacts**. Bulletin panel: **Check in**.

**How we checked it.** 25 tests for the sender and the outbox
([`VonageTests`](ios/SummitCore/Tests/SummitPartnersTests/VonageTests.swift),
[`OutboxTests`](ios/SummitCore/Tests/SummitPartnersTests/OutboxTests.swift)), and one real SMS accepted by the Vonage API
(28 November).

**What it does not do.** "Sent" means Vonage accepted the message; we have no delivery receipt yet. It needs a Vonage key in the build.

---

## 5. Aikido: security of the code

**What it does.** We connected this repository to Aikido, went through every finding, fixed what was real and wrote down why the
rest is not. Opengrep, OSV-Scanner and Gitleaks were used to reproduce the findings before touching code.

![Aikido's findings in this repository, 29 November 2026, before the fixes](docs/partners/aikido-findings-before.png)

*Aikido's list for this repository on 29 November 2026 at 09:16, before the fixes: eight open findings, three ignored by Aikido itself.*

| Aikido finding | Real? | What we did |
|---|---|---|
| `sharp`, vulnerable dependency (High) | yes, a build tool, not in the app | updated 0.33.5 → 0.35.5; all 47 map images decode identically |
| Document write methods, XSS (High) | one path: bulletin dates reached the map page unescaped | escaped, attack reproduced before and gone after; branch `lane/security-map` (a further commit there escapes every inserted value) |
| Dangerous use of `assert` (Low) | yes | explicit error in `data/build_horizon.py` |
| SSRF in Python scripts (Medium) | no: developer tools run by hand, fixed official hosts | a host allow-list is written and tested, not merged before the deadline |
| SSRF in `geo.js`, `buildings.js` (Medium) | no: the page loads its own files | explained |
| File inclusion in Python scripts (Low) | no: build scripts read the repository or a folder the developer names | explained |
| Exposed secret in `TASKS.md` (High) | no | it is a file name |
| Exposed secret in `VonageTests.swift` (Low) | no | a made-up test value |

We also searched all 397 commits for our real keys and for key patterns: none (one made-up test value).

**Where.** [`SECURITY.md`](SECURITY.md) has the findings, the fixes with evidence, what is accepted and the known limits. Fixes on
`main`: `002666b` (sharp), `a19c49d` (assert). On `lane/security-map`: `4b7a12b`, `ddbc576`.

**What it does not do.** No penetration test, and no independent audit of the Swift code.

---

## Keys

Gradium, Tavily and Vonage keys come from `.env.local` at build time (`summit-models secrets`), are packed into the app and are
never in git. `summit-models check-keys` asks each service with a free request whether the key works and prints names, never
values. Without a key that feature is off, says so, and everything offline still works. Keys inside an app can be extracted, so
they are for the demo and get rotated after the event.

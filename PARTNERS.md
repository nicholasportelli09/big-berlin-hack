# Partner technologies in SUMMIT

Five partners, each with one job in the product. For each: what it does, where to see it in the app, where the code is, how we
checked it, and what it does not do.

| Partner | Its job in SUMMIT | Needs signal? | Section |
|---|---|---|---|
| **distil labs** | trained the five small models that run on the phone | no (training only) | [1](#1-distil-labs-the-five-models) |
| **Gradium** | the voice: Phonon on the phone, the Gradium API with signal | Phonon: no. API: yes | [2](#2-gradium-the-voice) |
| **Tavily** | official web pages for the trip, stored on the phone, with date and source | to refresh; reading: no | [3](#3-tavily-what-the-huts-lifts-and-trails-say) |
| **Vonage** | the rescue report and a check-in by SMS, waiting on the phone until there is signal | to send; writing: no | [4](#4-vonage-the-message-that-leaves-the-mountain) |
| **Aikido** | scanned the code; what was real in the code scan is fixed, the AI scan is partly open | no (development only) | [5](#5-aikido-security-of-the-code) |

**The rule that shapes all five:** the core works in airplane mode. Nothing a person needs on the mountain waits for a partner's
server. Every online feature has an offline behaviour; the screen shows whether there is signal and how old stored web research is.

[![Where each partner sits in the architecture](docs/architecture/architecture.png)](docs/architecture/architecture.svg)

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

That rule cost us better-looking numbers. A distil-trained photo describer was more accurate (178 of 228 exact, against 150 for
the check that ships) but missed 16 real hazards where the shipped check misses none, so it does not ship.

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
- **Our own streaming client in Swift, no SDK:** the API's 48 kHz audio is resampled to Phonon's 24 kHz chunk by chunk, so both
  voices play through one player. One lock decides whether the first online chunk or the 1.5 s deadline wins. If you stop a
  sentence, the offline voice does not start it again. Phonon is warmed up at launch.

There is no Apple voice in the app.

**Where.** [`PhononSpeech.swift`](ios/SummitCore/Sources/SummitPhonon/PhononSpeech.swift),
[`GradiumSpeech.swift`](ios/SummitCore/Sources/SummitGradium/GradiumSpeech.swift), the hand-over in
[`Voice.swift`](ios/SummitCore/Sources/SummitVoice/Voice.swift) (`FallbackSpeech`), the player in
[`CorePipeline.swift`](ios/Summit/Voice/CorePipeline.swift) (`CoreVoice`).

**In the app.** Every spoken answer, and "Read the report aloud" on the emergency screen. The app's console log names the voice of each sentence.

**How we checked it.** On the iPhone 16 Pro in airplane mode (29 November, 12:12) Phonon spoke every answer of the ten requests and
three photos. On a MacBook Air M2: first Phonon audio after 14 to 22 ms, about 20
times faster than real time once loaded; Phonon's four demo sentences, heard back by WhisperKit, 3 of 4 word for word ("thirty" came back as
"30"); Gradium API first audio after 0.4 to 1.9 s over Wi-Fi (slower than 1.5 s means Phonon speaks); with a wrong
key the same sentence came from Phonon. Tests:
[`VoiceTests.swift`](ios/SummitCore/Tests/SummitVoiceTests/VoiceTests.swift).

**What it does not do.** The voice is English. With signal and a key, the text of a spoken answer goes to Gradium's server. If the connection drops in
the middle of an online sentence, the rest is not spoken; the answer stays on screen.

---

## 3. Tavily: what the huts, lifts and trails say

**What it does.** Before a tour you look up whether the hut is open and the train runs. On the mountain you cannot. SUMMIT uses
Tavily's **extract** on ten official pages (Hörnli and Monte Rosa huts, SAC route portal, Gornergrat Railway, zermatt.swiss) and
**search** for the weather, then stores the result on the phone, where it stays readable with no signal.

**What makes it more than a search box:**
- **Quotes, not summaries.** From the ten pages only sentences that match that page's patterns are kept, word for word (a very
  long one is cut), with subject, date and source. The weather is the one search topic, with looser rules: last day only, five named
  sites, and an excerpt must mention the region and a weather word. Everything is labelled "not checked by the team", and no
  language model of ours rewrites it.
- **Closures come first.** A closure that cannot be quoted cleanly becomes "This page has a closure or warning notice. Read it
  before you go."
- **Timetable rows show only on the days they apply.** A page that could not be read keeps its old quotes for up to 72 hours,
  under the old date.
- **It refreshes itself** when signal returns and the stored briefing is older than 12 hours; after 72 hours it is marked out of date.
- **Never avalanche danger.** That stays with the official SLF bulletin; lines about it, all-clears and links to other sites
  are dropped.

A real run on 28 November (nine pages then, before the weather search) kept 37 quotes. Two of them: *"Open from 25th June to 20th
September 2027."* (Hörnli hut) and *"The Europaweg between Grächen and Zermatt is partly passable."* (zermatt.swiss).

**Where.** [`SummitPartners/Tavily/`](ios/SummitCore/Sources/SummitPartners/Tavily) (client, extract, page patterns, briefing,
refresh when signal returns), topics and pages in
[`trip-research.json`](ios/SummitCore/Config/trip-research.json), the screen in
[`OnlineViews.swift`](ios/Summit/Online/OnlineViews.swift) (`LiveConditionsCard`, "Powered by Tavily").

**In the app.** Open the bulletin panel: **Live conditions**, with each card's date and sources, and "Update now".

<p><img src="docs/partners/tavily-live-conditions-iphone.jpg" width="280" alt="Live conditions on the iPhone, powered by Tavily"> <img src="docs/partners/tavily-quotes-iphone.jpg" width="280" alt="The quotes of one card, each with its source"></p>

*On the iPhone, 29 November 2026, 13:30: the stored web research with its date, each quote with its source, "not checked by the team".*

**How we checked it.** 71 tests for the client, the page patterns and the briefing ([`TavilyTests`](ios/SummitCore/Tests/SummitPartnersTests/TavilyTests.swift),
[`TavilyPagesTests`](ios/SummitCore/Tests/SummitPartnersTests/TavilyPagesTests.swift),
[`BriefingTests`](ios/SummitCore/Tests/SummitPartnersTests/BriefingTests.swift)), and live runs against the API.

**What it does not do.** It refreshes only with signal and a key in the build; without, the stored briefing is shown with its date.
Weather excerpts can be undated; they are orientation, not a forecast. Tavily `include_answer` is off on purpose.

---

## 4. Vonage: the message that leaves the mountain

**What it does.** You have an accident where there is no signal. SUMMIT writes the rescue report offline; with one tap it is
queued as an **SMS to your own contacts** and goes out **by itself when signal comes back while SUMMIT is open**, or the next time
you open it. The same works for a check-in ("I'm on my way, at ...").

**What makes it reliable:**
- **An outbox on disk.** Every change is written at once, number by number, so a lost signal or a closed app loses nothing. While the app
  runs it is tried again every minute, because weak mountain signal can look connected while every request times out. A
  number that Vonage accepted is never sent the same queued message again.
- **A direct Vonage SMS client in Swift, no SDK:** one request per contact, unicode only when the text needs it, Vonage's status codes in
  plain words, and the key and secret removed from every error text.
- **Only verified numbers get the emergency SMS** ([Vonage Verify](ios/SummitCore/Sources/SummitPartners/Vonage)): the app sends the contact a code by SMS, you type the
  code they read to you, and the number is marked verified on this phone. A wrong digit cannot send your emergency to a stranger.
- **Only on your tap.** No model can send a message, and nothing is queued without your tap.
- **The text says what it knows:** position, altitude, Swiss grid, what happened. With the demo switch on, the position is marked "DEMO
  POSITION, not a GPS fix".
- **Rescue numbers are refused** (144, 1414, 112 take no SMS): you call those from the same screen.

**Where.** [`VonageSMSSender.swift`](ios/SummitCore/Sources/SummitPartners/Vonage/VonageSMSSender.swift),
[`ReportOutbox.swift`](ios/SummitCore/Sources/SummitPartners/Outbox/ReportOutbox.swift),
[`TrustedContacts.swift`](ios/SummitCore/Sources/SummitPartners/Vonage/TrustedContacts.swift), the screens in
[`OnlineViews.swift`](ios/Summit/Online/OnlineViews.swift) (`EmergencySMSPanel`, `CheckInCard`, "Powered by Vonage").

**In the app.** Emergency screen: **Text my contacts**. Bulletin panel: **Check in**.

<p><img src="docs/partners/vonage-emergency-iphone.jpg" width="280" alt="Emergency screen on the iPhone: text my contacts, powered by Vonage"> <img src="docs/partners/vonage-contacts-iphone.jpg" width="280" alt="Contacts with Verify number, powered by Vonage"></p>

<p><img src="docs/partners/vonage-sms-arrived.jpg" width="420" alt="The SMS on the contact's phone: verification code and the emergency report with position, marked as a demo position"></p>

***It arrived.*** *The contact's phone, 29 November 2026, 13:34: the number check and the rescue report, sent from the app through Vonage. The
position is the demo position and says so. (The code is painted over.)*

*On the iPhone, 29 November 2026, 13:34: the rescue report with "Text my contacts", and the contacts with the number check (contact hidden).*

**How we checked it.** 25 tests for the sender and the outbox
([`VonageTests`](ios/SummitCore/Tests/SummitPartnersTests/VonageTests.swift),
[`OutboxTests`](ios/SummitCore/Tests/SummitPartnersTests/OutboxTests.swift)), and live on the iPhone on 29
November: the number check (code sent from the app, received, typed in, accepted) and then the rescue report, which arrived on the contact's phone
the same minute. A first test text on 28 November arrived too.

**What it does not do.** "Sent" in the app means Vonage accepted the message; the app shows no delivery receipt yet. It needs a Vonage key in
the build, and iOS does not let it send while the app is suspended. A second tap queues a second message, and a timeout after Vonage
accepted can send one twice.

---

## 5. Aikido: security of the code

**What it does.** We connected this repository to Aikido, went through its code scan, fixed what was real and wrote down why the
rest is not. Its AI scan came later and is only partly worked through (below). Opengrep, OSV-Scanner and Gitleaks were used to reproduce the findings before touching code.

![Aikido's findings in this repository, 29 November 2026, before the fixes](docs/partners/aikido-findings-before.png)

*Aikido's list for this repository on 29 November 2026 at 09:16, before the fixes: eight open findings, three ignored by Aikido itself.*

| Aikido finding | Real? | What we did |
|---|---|---|
| `sharp`, vulnerable dependency (High) | yes, a build tool, not in the app | updated 0.33.5 → 0.35.5; all 47 map images decode identically |
| Document write methods, XSS (High) | one path: bulletin dates reached the map page unescaped | fixed on `main`: the attack was run in Chrome before and is gone after; every other inserted value is escaped too, and the interface files no longer use `innerHTML` |
| Dangerous use of `assert` (Low) | yes | explicit error in `data/build_horizon.py` |
| SSRF in Python scripts (Medium) | no: developer tools run by hand, fixed official hosts | fixed anyway on `main`: they only reach a list of official hosts, redirects included |
| SSRF in `geo.js`, `buildings.js` (Medium) | no: the page loads its own files | the addresses are fixed names on `main` now |
| File inclusion in Python scripts (Low) | no: build scripts read the repository or a folder the developer names | explained |
| Exposed secret in `TASKS.md` (High) | no: it was a file name | reworded on `main` |
| Exposed secret in `VonageTests.swift` (Low) | no: a made-up test value | the value says so on `main` |

**Status at 13:25 on 29 November, before the last fixes:** 0 critical, 0 high, 9 medium, 5 low. Aikido counts 26 issues solved that day.

![Aikido's list at 13:25, first part](docs/partners/aikido-1325-top.png)
![Aikido's list at 13:25, second part](docs/partners/aikido-1325-rest.png)

**At 13:58** the two "exposed secret" entries (`TASKS.md`, `VonageTests.swift`) are no longer where they stood in the list.
The other findings shown are the same and still open in Aikido, including ones our code already fixes but that its AI scan may not
have looked at again. The picture ends at `trees.js`; what comes below it is not shown.

![Aikido's list for big-berlin-hack at 13:58: 8 medium and 3 low findings visible, no exposed secrets among them](docs/partners/aikido-1358.png)

| Open at 13:25 | State |
|---|---|
| Path traversal and input validation, `vision/build_split.py` | fixed on `main` after this scan: known classes, plain ids, no path outside its folder |
| Access control and information exposure, `model/tools/agent_loop.py` (sample script, not in the app) | fixed on `main` after this scan: sending asks a person, only offered tools, private file, local server only |
| SSRF, `fetch_photo10.py`, `fetch_trees.py` | fixed on `main` after this scan: official hosts only |
| XSS, `terrain/src/ui/sheet.js` | reworked on `main` at 12:35 (every value escaped); to be confirmed by a new AI scan |
| Secrets, `TASKS.md` and `VonageTests.swift` | not secrets: a file name and a made-up value, reworded; the scanner may still see the old text in git history |
| `EmergencyTools.swift` (two), `AppAssets.swift`, `ModelDownloader.swift`, `JSONValue.swift`, `PhotoUpload.swift`, `markers.js`, `main.js`, `trees.js` | app code, left unchanged before the deadline so that the source matches the tested app. Each one is assessed in [`SECURITY.md`](SECURITY.md): accepted or open |

We also searched the whole git history for our real keys and for key patterns: none (only made-up test values).

**Where.** [`SECURITY.md`](SECURITY.md) has the findings, the fixes with evidence, what is accepted and the known limits. Fixes on
`main`: `002666b` (sharp), `a19c49d` (assert), `4b7a12b`, `ddbc576`, `0956b7a` (map page), `616c40d`, `b1df31c` (scripts).

**What it does not do.** No penetration test, and no independent audit of the Swift code.

---

## Keys

Gradium, Tavily and Vonage keys come from `.env.local` at build time (`summit-models secrets`), are packed into the app and are
never in git. `summit-models check-keys` asks each service with a free request whether the key works and prints names, never
values. Without a key that feature is off and everything offline still works: the emergency screen says that SMS is off, "Send
check-in" and "Update now" are not shown, and Phonon speaks. Keys inside an app can be extracted, so
they are for the demo and get rotated after the event.

# Real-speech test (evaluation only)

This test proves Summit works on **real mountain speech**, not only on typed text. Teammates read the 41 lines in
`prompts.csv` (18 English, 10 German, 8 French, 5 Italian; every tool, two-command sentences, emergencies). A multilingual whisper model transcribes the recordings,
errors and all, and the fine-tuned model is scored on those transcripts.

- It is **never uploaded to distil and never trained on.**
- No prompt is identical to a seed row (checked).

## 1. Record (about 10 minutes per person)

- **Who:** each teammate, in the languages they can speak naturally. Accents are welcome.
- **Where:** at least half of the lines **outside**: wind, traffic, walking, gloves on if you have them. Hold the
  phone the way you would in the mountains.
- **How:** iPhone Voice Memos, or any app. Say each line once, naturally. Don't read it like a robot, and add an
  "um" if it comes.
- **Files:** `model/real_speech/audio/<name>_<id>.m4a`, e.g. `nicholas_de04.m4a`. One file per line.
- **Privacy:** `audio/` is gitignored. Voices are personal data and this repo is public. Commit only the
  transcripts, and use initials or first names as the speaker.

## 2. Transcribe and build the test file

Use a **multilingual** model (`ggml-base.bin`, not `ggml-base.en.bin`), the same size as WhisperKit's
`openai_whisper-base` in the app:

```sh
python3 model/real_speech/make_test.py \
  --whisper-cli <whisper.cpp>/build/bin/whisper-cli --whisper-model <whisper.cpp>/models/ggml-base.bin
```

If the iOS app already produced the transcripts with WhisperKit, pass a CSV with the columns `file,transcript`:

```sh
python3 model/real_speech/make_test.py --transcripts transcripts.csv
```

This writes `model/seed/recorded_test.jsonl` (group `recorded`: transcript, expected call(s), language,
speaker, the original line). Then `python3 model/build_distil.py` adds it to the local test file and
`model/test_groups.json`. Optional `--prompt "Zermatt, Matterhorn, Hörnli hut, …"`: only if the app uses the same
vocabulary prompt.

## 3. Score

```sh
python3 model/build_distil.py
python3 model/eval_local.py --label base-2B-v2       # base model served with llama-server
python3 model/eval_local.py --label tuned-2B-it1     # tuned model
```

`eval_local.py` reports each test group separately, so `recorded` and `lang` get their own scores. Record before
you score the base model, so base and tuned are measured on the same transcripts. The recorded rows only change the
local test file: the test set already uploaded to distil stays as it was. Put "real speech" next to "typed test set" on the slide, using
measured numbers only.

## What the smoke test showed (macOS voices, 28 Nov, not real people)

The pipeline ran end to end on 8 synthetic clips with whisper base, multilingual. Place names are where speech
recognition breaks:

| Said | Whisper heard |
|---|---|
| fly to the hörnli hut | fly to the hunley heart |
| bring mich zur hörnli hütte | bring mich zur wörn-lehwütte |
| emmène moi à la cabane du hörnli | dans mes voies à la cabane de horneux |
| portami alla capanna hörnli | porta mia la capanna orli |
| urgence avalanche mon ami est enseveli | j'en s'avallant je vous l'avoue à temps de se remer |

With a vocabulary prompt listing the place names (`--prompt "Zermatt, Matterhorn, Cervin, Hörnli hut,
Hörnlihütte, cabane du Hörnli, …"`), French improved clearly. It returned "voile à la cabane du Hörnli" and
"J'en avalanche, mon ami est encegné". English and German improved a little ("Hunley hut", "Hirnlihütte").

**Suggestion for the iOS lane:** give WhisperKit the same vocabulary prompt (prompt tokens).

**Suggestion for the model lane:** keep the "garbled place name" speech mutator, so the model learns that
"hunley heart" means Hörnli hut.

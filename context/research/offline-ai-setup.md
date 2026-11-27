# Offline AI setup: what is installed and tested (2026-11-27, Wiktor's Mac)

TL;DR
- whisper.cpp (Metal) works offline. base.en is about 0.3 s per short clip and small.en about 0.6 s on an M-series Mac, both including model load.
- Speech-to-text errors cluster on place names ("Hörnli hut" → "Hunley heart", "Breithorn" → "bright or"). The model's seed data copies names as spoken, so the app's fuzzy place matcher matters.
- llama.cpp (prebuilt b12818) is ready to run the distil labs GGUF: `llama-server -m model.gguf -ngl 99`.
- Ollama with `qwen2.5vl:3b` (3.2 GB) runs a vision prompt in about 15 s on the Mac. It has not been tested on hazard photos yet; on an unrelated picture it still "saw" crevasses, so expect over-flagging.

## Speech-to-text test

- 36 phrases (the 30 held-out model test commands plus 6 demo lines) spoken by two macOS voices (Daniel, Samantha).
- Each clip was tested clean and with synthetic gusty wind noise at about 5 dB SNR. That makes 144 clips per model.
- WER: lowercased, punctuation stripped, digits as words. Seconds = one `whisper-cli` process per clip (includes load).

| Model | Noise | Mean WER | Mean s/clip |
|---|---|---|---|
| base.en | clean | 0.090 | 0.34 |
| base.en | wind | 0.082 | 0.25 |
| small.en | clean | 0.088 | 0.58 |
| small.en | wind | 0.082 | 0.58 |

Caveats:
- Synthetic voices are cleaner than real people outdoors.
- The noise mix was too gentle to change the scores. Repeat the test with real recordings at the event.

Raw rows: `model/stt-test/transcripts.csv` (id, voice, noise, model, reference, transcript, wer, seconds).

## Where things live on Wiktor's Mac

| Tool | Path / start command |
|---|---|
| whisper.cpp | `~/Desktop/alpine-router/tools/whisper.cpp/build/bin/whisper-cli -m models/ggml-small.en.bin -f clip.wav -nt` (16 kHz mono WAV) |
| Whisper models | `tools/whisper.cpp/models/ggml-base.en.bin` (148 MB), `ggml-small.en.bin` (488 MB) |
| llama.cpp | `~/Desktop/alpine-router/tools/llama.cpp/llama-b12818/llama-server -m model.gguf --port 8080 -ngl 99` |
| Ollama | `~/Applications/Ollama.app/Contents/Resources/ollama serve` (127.0.0.1:11434), model `qwen2.5vl:3b` |
| distil CLI | `~/.local/bin/distil` (logged in) |

On the iPhone the equivalents are WhisperKit or whisper.cpp's iOS build and llama.cpp's Swift package; none of those were tested tonight.

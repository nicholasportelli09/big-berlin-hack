# Speech recognition helpers (proposals, not decisions)

Small files for the iOS lane and the whisper test on the Mac.

- `whisper_prompt.txt`: an initial prompt for whisper with Summit's place names and mountain words. Whisper tends to
  copy the spelling of words it sees in the prompt, and often its style too, so this lower-case prompt may also nudge
  the output towards lower case. Test it before relying on it.
- `misheard_aliases.json`: the mis-hearings whisper actually produced in the laptop test
  (`model/stt-test/transcripts.csv` on `lane/prep`), for example "Hörnli hut" heard as "Hunley heart" and
  "Breithorn" as "bright horn". Add them to the aliases in `terrain/public/data/places.json` and `routes.geojson` so
  the fuzzy matcher finds them.

## Match the model's seed data

The model's seed rows (`model/distil/` on `lane/prep`) are mostly lower case without punctuation, but whisper prints
sentence case with full stops and digits ("Show me the slope steeper than 30 degrees."). Lower-casing the transcript
and stripping punctuation other than apostrophes before it goes to the model is a one-line change that makes the
input look like the training data. The extension rows in `data/content/router-extension/` also include a few rows in
whisper's own format, so the model sees both.

## Test the prompt on the Mac (a few minutes)

```bash
cd ~/Desktop/alpine-router/tools/whisper.cpp
P="$(cat <repo>/data/content/stt/whisper_prompt.txt)"
./build/bin/whisper-cli -m models/ggml-small.en.bin -f clip.wav -nt --prompt "$P"
```

Run the clips from the overnight test with and without `--prompt` and compare the place names and the word error rate.

## Using it in the app

- whisper.cpp: set `initial_prompt` in `whisper_full_params`.
- WhisperKit: pass the prompt as prompt tokens in its decoding options (check the docs for the version you use).

## Caveats

- On silence or a very short clip, whisper can echo words from the prompt. Ignore near-empty push-to-talk clips.
- Whisper reads at most the last 224 tokens of a prompt. This one is well under that.
- The prompt is English only, like the `.en` models tested on the Mac.

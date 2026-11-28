# Speech recognition helpers (proposals, not decisions)

Small files for the iOS lane. The team decided on WhisperKit `openai_whisper-base` (see `context/DECISIONS.md`).

- `whisper_prompt.txt`: a prompt with Summit's place names and mountain words. Whisper tends to copy the spelling of
  words it sees in the prompt, and often its style too, so this lower-case prompt may also nudge the output towards
  lower case. Test it before relying on it.
- `misheard_aliases.json`: the mis-hearings Whisper actually produced in the overnight laptop test (whisper.cpp
  `base.en` and `small.en`, two macOS voices, clean and with wind noise), for example "Hörnli hut" heard as
  "Hunley heart" and "Breithorn" as "bright horn". The model maps what was said to the canonical place enum, so
  these help in two places: as training rows (dataset B in `data/content/router-extension/` has some), and as
  extra `aliases` in `terrain/public/data/places.json` for any fuzzy fallback in the app.

## Match the model's training data

The seed rows in `model/seed/` are lower case without punctuation, but Whisper prints sentence case with full stops
and digits ("Show me the slope steeper than 30 degrees."). Lower-casing the transcript and stripping punctuation
other than apostrophes before it goes to the model makes the input look like the training data. Dataset B also has
some rows in Whisper's own format, so the model sees both.

## Using the prompt

- WhisperKit: encode the prompt text with the model's tokenizer and pass the tokens as the prompt tokens in its
  decoding options (check the exact field name in the WhisperKit version you use).
- whisper.cpp, if it is ever used: `--prompt "$(cat whisper_prompt.txt)"` on the CLI, or `initial_prompt` in
  `whisper_full_params`.

Run a few test clips with and without the prompt and compare the place names before keeping it.

## Caveats

- On silence or a very short clip, Whisper can echo words from the prompt. Ignore near-empty push-to-talk clips.
- Whisper reads at most the last 224 tokens of a prompt. This one is well under that.
- The prompt is English only, like the English models tested on the Mac.

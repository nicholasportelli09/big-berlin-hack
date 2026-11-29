# Review of lane/merge — 2026-11-29 01:20 — Nicholas's review agent (read only)

**Commit:** 4aaadc0 (first review; merge base with main 3d1abc7, one file changed: your handoff). **Smoke: PASS, 0 failed.**

| Check | Result |
|---|---|
| adapters shipped | the five of 28 Nov (cd0ae98), unchanged |
| `check_routing.py` | ok |
| `sync_prompts.py --check --ref 9c0385b` | ok |
| tool schema matches the adapters | ok |
| protected files, handoffs deleted, conflict markers | ok |
| engine | llama.cpp |
| secrets, tracked assets or keys | ok (0 key values, 0 key-like strings, 0 phone numbers) |
| tests removed / switched off | none (257 -> 257 `@Test`) |
| wording in the app | ok |
| SummitCore linked / preview target | not yet / not yet |
| backend build, tests, map build, iPhone build | **not run** (no code changed on the branch) |

## Must fix
None in code: there is no code on the branch yet.

## Should fix (before G3, quick)
1. **The five adapters can be in the wrong places and every check would still say "present".** All five pinned GGUF adapters
   have the same size, 87,307,264 bytes (`ios/SummitCore/Config/summit-models.json`). `status` compares only the size
   (`ModelStore.swift:76-83`), and `download` skips a file when the size matches, without hashing it
   (`ModelDownloader.swift:45-46`; the SHA-256 check at :55 runs on new downloads only). Failing sequence: copy
   `emergency.gguf` over `router.gguf`, run `download llama.cpp`, then `status`: nothing is downloaded, "present", "ready
   offline", and the router role runs the emergency adapter (`ModelManager.swift:53-54`). A stale adapter of that same size
   passes the same way. `bundle` uses the same `status` check (`AppAssets.swift:78`), so it would ship them.
   Asked: run `swift run summit-models sha256 <file>` on the five files and paste the five lines next to the pinned values.
2. **Whisper "present" does not mean complete.** `looksComplete` tests `AudioEncoder.mlmodelc` and `tokenizer.json` only
   (`ModelStore.swift:115-118`); the engine also needs `MelSpectrogram.mlmodelc` and `TextDecoder.mlmodelc`
   (`WhisperSpeechToText.swift:10`). An import missing those passes G1 and fails later, when Whisper loads. Asked: transcribe
   one clip and have Phonon speak one sentence with these imported files, and paste the output.
3. **Rebase.** The branch does not have main's f53d1f9 (`2026-11-28-2355-retrain-and-merge.md`), which says not to run
   `sync_prompts.py` while the controller retrain is open.

## Unproven claims
- "The five GGUF adapters have exactly the SHA-256 pinned": no hash output in the handoff, and "downloaded nothing" does not show
  it (see 1). It may well be true.
- "19 files, sizes checked" (WhisperKit) and the Phonon SHA-256: stated, output not shown (the hash is cut short).
- G1 itself passes **as the gate is written** (`status` output pasted). The review Mac has no trained adapters, so this output
  was not reproduced here. The pasted block is the llama.cpp part only; `status` prints both engines.
- G2 to G8: nothing claimed, nothing pushed yet.

## Verified good
- The pasted status lines match what the code prints (`main.swift:66-71`) and list every llama.cpp artifact.
- No prompt, schema, config, test or gate was changed; G1 was not weakened. Nothing secret in the diff.
- The Phonon version named (v0.7.1) is the one in `scripts/fetch-assets.sh`.

## Controller retrain (lane/model bde511c), not part of the merge
- **No it3 score has been pushed**: it was in training at 23:54, so nothing to adopt. Pass rule unchanged (>= 79/82 and >= 11/12).
- Checked against 9c0385b: 82 of 82 old test rows have identical messages, 12 rows are new, no test question appears verbatim
  as a last user message in either training file (155 and 2,667 rows). The other four models' test files are unchanged.
- The teacher figures in LOG.md 23:32 (81/82 and 80/82 old, 12/12 via_avoid twice) are the teacher's, not it3's.
- main's `shared/prompts`, `shared/tools.json`, `summit-models.json` and `tool-routing.json` equal 9c0385b: no partial swap.

## Earlier findings still open
None: first review.

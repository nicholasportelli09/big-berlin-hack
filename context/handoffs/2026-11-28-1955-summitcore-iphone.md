# summitcore-iphone — 2026-11-28 19:55 — Aristé's Mac / Claude Code (paused by Wiktor)

**Branches (local only, not pushed):**
- `bench/summitcore-iphone` @ e1b6444 in the `team-core` worktree: the iPhone harness `ios/SummitCore/Bench/`
  (app, `run-iphone.sh`, `summarize.py`, configs, all reports in `Bench/results/`) plus LOCAL PROTOTYPES in
  SummitMLX (grammar decoding, kept prefixes) and `Tests/SummitMLXTests/AccuracyTests.swift`. Not for main.
- `mlx-photo-swap` @ 677beb8 (from origin/main 59f6118): the clean patch for the team to review: opt-in
  `"swap_with_text": true` in a vision config (ModelManager unloads the text model before the describer and the
  describer after it), `MLXEngine(keepSnapshotsOnUnload:)`, SummitEngines wiring, a unit test, a README note.
  `swift test --filter SummitCoreTests` passes (24 tests).

**Done (iPhone 16 Pro, iOS 27.0.1, Release, the five final adapters router-it3, controller-it2, emergency-it1,
knowledge-it1, vision-it1):**
- MLX 4-bit + 0.8B describer resident: peak 2,880 MB; map command 4.4 s, emergency 5.0 s, bulletin 2.8 s, photo
  8.3 s with saved prefixes; decode 20-24 tok/s. llama.cpp: peak 1,229 MB; 6.5 / 7.5 / 3.5 / 13.4 s; 11.7 tok/s.
- MLX 6-bit text-only (`~/summit-assets/models/mlx/Qwen3.5-2B-6bit-text`, end to end 0.911) with the describer
  resident: peak 3,395 MB of a ~3.41 GB limit: not safe. With the photo swap + kept prefixes: peak 2,628 MB,
  photo 13.8 s including both reloads, prefixes reused right after the reload, outputs identical; map 6.5 s,
  emergency 7.6 s, bulletin 3.9 s, router alone 0.6 s. Snapshot check (10 different requests from saved prefixes
  vs fresh managers): 10/10 identical on the 6-bit base.
- MLX accuracy on the Mac through SummitCore's router and specialists, scored like eval_llama.py: 4-bit 254/292 =
  0.870 (= the model lane's number), 4-bit + grammar prototype also 0.870 (no schema errors to fix at 4-bit).
- All runs so far had Wi-Fi and cellular on (recorded in each report); the engines make no network calls.

**Not done:** the final Airplane Mode run with the demo config (6-bit text-only + swap + kept prefixes).

**Next step (resume):** once Wiktor has Airplane Mode on with Wi-Fi off and the phone unlocked on USB:
```sh
cd ios/SummitCore   # in the team-core worktree, branch bench/summitcore-iphone
SUMMIT_SKIP_BUILD=1 SUMMIT_SKIP_INSTALL=1 SUMMIT_CONFIG=Bench/configs/mlx-6bit-text.json \
  SUMMIT_MODE="-swap-photos -keep-snapshots" sh Bench/run-iphone.sh mlx
```
The installed bench app (built 19:38, verified online) is the right one; do not reinstall while offline.

**Gotchas:**
- A free team's app must be verified online after every install: install with network, then run offline with
  `SUMMIT_SKIP_INSTALL=1`. Free team: three app slots; the bench uses `app.summit.alpine` (the SUMMIT app's slot).
- devicectl reads app arguments as its own flags unless they follow `--` (the script does this).
- Never edit `run-iphone.sh` while it runs: `sh` reads scripts as it goes.
- llama.cpp's `models/ggml-vocab-qwen35.gguf` has other token ids than Qwen3.5-2B; a vocab-only GGUF made from
  the 2B GGUF matches the MLX tokenizer.
- The model files on the phone live in the bench app's container: `Documents/SummitCoreModels` (gguf/ and mlx/
  incl. `Qwen3.5-2B-6bit-text`) and `Documents/SummitBenchmark` (the earlier SummitEngine suite).

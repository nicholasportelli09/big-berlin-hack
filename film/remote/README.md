# Cloud renders on Verda (formerly DataCrunch)

Final SUMMIT shots render on rented NVIDIA GPUs, not on the Mac (decision 17:45, `film/PRODUCTION.md` §0).
Everything here is Python 3.9 stdlib (`/usr/bin/python3`), so it runs on the Mac as is.

| File | Runs where | Does |
| --- | --- | --- |
| `verda_run.py` | Mac | the runner: `keys`, `check`, `estimate`, `run`, `cleanup`, `status` |
| `render_shot.py` | inside Blender on the instance | OptiX (CUDA fallback) render of a frame range, `--probe` package report |
| `instance_driver.py` | instance | one Blender per GPU (`CUDA_VISIBLE_DEVICES`), chunk queue, retry, progress |
| `instance_setup.sh` | instance | shutdown guard, `nvidia-smi`, Blender 5.2.1 (SHA-256 pinned), GPU check |
| `pngcheck.py` | everywhere | PNG validation (complete file, size, CRCs, full decode) |
| `make_smoke.py` | Mac (Blender) | builds the 10-frame smoke package `~/summit-assets/film/remote/smoke/` |
| `tests/` | Mac | offline tests: mock Verda API + local sshd + fake Blender |

## Setup (once per Mac)

1. Credentials: `~/.config/verda/credentials.env` (mode 600), `VERDA_CLIENT_ID=...` and `VERDA_CLIENT_SECRET=...`
   (JSON and `CLIENT_ID` / `DATACRUNCH_*` names work too; `--creds PATH` picks another file). The runner parses
   the file itself, keeps the values in memory, redacts them from every message and never sends them to an
   instance. Never commit or print the file.
2. `python3 film/remote/verda_run.py keys`: creates `~/.ssh/summit_film_verda` (ed25519, no passphrase, 600) and
   registers its public key as `summit-film-verda` (does nothing if already registered).
3. `python3 film/remote/verda_run.py check`: auth, balance, spend ledger, GPU types with USD prices, benchmark
   score per $ and live availability, instances in the project (`**` marks ours), packages.

## Shot packages (input)

One folder per shot, `~/summit-assets/film/remote/shot-XX/`: `shot-XX.blend` (contract in `PRODUCTION.md` §0)
plus `shot.json`, e.g.

```json
{"frames": 36, "samples": 1024, "est_vram_gb": 12, "est_s_per_frame": 90, "est_gpu": "RTX6000ADA", "notes": "..."}
```

`frames` is required (frames 1..N). `est_s_per_frame` (seconds per 1080p frame, on `est_gpu`, default RTX 6000
Ada) feeds the estimate; without it the runner assumes 120 s on an RTX 6000 Ada. After a cloud run the measured
s/frame is stored in `remote/_runs/measured.json` and used for later estimates. Image sequences live next to the
blend (`//seq/...`) and are uploaded with it. `check --probe` opens every package in local Blender (through
`film/scripts/bl`, no render) and reports frame-range mismatches, missing files and linked libraries.

## Commands

```sh
R="python3 film/remote/verda_run.py"
$R check                                            # what is available right now, at what price
$R estimate --shots 10 14 --gpu 8RTX6000ADA.80V     # wall time + USD for those shots (+ other sizes)
$R estimate --frames 700 --spf 120 --gpu 4RTXPRO6000.120V   # hypothetical
$R run --shots 10 14 --gpu 4RTXPRO6000.120V --count 1 --budget-usd 20
$R run --shots 10 14 --gpu auto --gpus 4 --budget-usd 20    # best Cycles score per $ among available RTX types
$R run --shots smoke --gpu 1RTX6000ADA.10V --budget-usd 3   # 10-frame end-to-end test
$R status                                           # live summit-film instances + the spend ledger
$R cleanup                                          # delete every summit-film-* instance + volume, confirmed
```

Delivered frames are JPEG by default: the instance writes `####.jpg` (quality 95, 4:4:4 chroma, made with
OpenImageIO from the final PNG, about 1/10 of the PNG size; visually lossless, mean error about 0.5/255) and only
the JPEGs travel over the slow venue link. The PNGs stay on the instance until it is deleted. `--png 08` downloads
shot 08 as `####.png` instead (one format per shot folder; the cut reads either).

`run` options worth knowing: `--count N` instances (shots are spread over them, long shots are split),
`--png SHOT ...` (PNG delivery for those shots), `--jpeg-quality Q` (default 95),
`--samples N` override, `--max-hours H` (default 1.6 x the estimate + 0.5 h), `--location FIN-0x`,
`--dry-run` (plans and checks everything, creates nothing), `--yes` (no confirmation prompt; needed when not in
a terminal), `--spot` (half price, can be evicted: re-run the same command to finish the missing frames),
`--no-projection-abort`, `--note TEXT` (stored in the ledger). Shots are `10` -> `shot-10`, or folder names.

What `run` does: checks the ledger and the packages, picks the cheapest location with capacity and the newest
Ubuntu 24.04 + CUDA image, prints the plan and the estimate, then deploys `summit-film-<run>-N` with our SSH key
and an on-instance `shutdown -h` guard, waits for SSH, installs Blender 5.2.1 linux-x64 from
download.blender.org (checksum pinned, 3 mirrors as fallback), checks that Cycles sees the OptiX GPUs, uploads
the packages smallest first (rsync, tar fallback) and starts rendering as soon as the first one is there (the
others upload meanwhile; a GPU only takes frames of a fully uploaded package), renders on every GPU (OIDN
denoising is moved to the GPU: 9.1 s -> 1.6 s per smoke frame), streams one line per frame, downloads frames
every 45 s into `~/summit-assets/film/renders/cloud/<shot>/####.jpg` (or `.png` with `--png`; never
`renders/final/`: the lead promotes), checks every expected frame (count, size, complete file; PNGs fully
decoded), saves the instance's Blender logs to `remote/_runs/<run>/instance-N/`,
deletes the instances and prints a summary with a timing breakdown and the spend. Frames already valid locally
are skipped, so re-running a command resumes.

Measured on 2026-11-28 (1x RTX 6000 Ada, FIN-01): deploy -> running 20-24 s, -> SSH 44-47 s, setup 21-27 s
(Blender 5.2.1 download 1-7 s from download.blender.org, verify + extract ~20 s), teardown 7-9 s. The venue
network to FIN-01 does about 12 Mbit/s each way, so uploads and downloads, not the GPUs, are the slow part for
big packages: keep packages lean (no unused textures, no previous renders inside).

## Money

- Spend ledger `~/summit-assets/film/remote/spend.json`: every run, every instance, elapsed time x hourly USD
  price from the deploy request to the confirmed delete (boot, setup and upload included), updated every 15 s
  while a run is live. `cap_usd` (default 50) is the film's hard cap across all runs. Against the cap the
  runner counts every started 10-minute block in full, because Verda takes prepaid blocks from the balance up
  front and refunds unused time later (the three smoke runs: $0.17 by elapsed time, $0.54 in full blocks,
  EUR 0.39 gone from the balance right after). `status` shows both numbers and the live balance.
- `run` refuses without `--budget-usd`, and when the estimate is above 90 % of
  `min(--budget-usd, cap - already spent)`. While running, a watchdog stops and deletes at 90 % of that limit
  (counting every started 10-minute block in full), and at `--max-hours`. After the first measured frames the
  runner projects the total and stops early if it would pass the limit (frames so far are kept).
- Verda bills pay-as-you-go in prepaid 10-minute blocks and refunds unused time, so the real charge is about
  elapsed x price. A shut-down instance keeps billing; only delete stops it (the runner always deletes,
  with every volume, permanently).

Prices seen 2026-11-28 (USD/h, on demand; spot is half), Cycles = Blender Open Data OptiX median
(Blender 4.5): RTX 6000 Ada 1x $1.62 / 8x $12.98 (score 10655, 6569 per $/h) · RTX PRO 6000 1x $2.86 /
8x $22.91 (15519, 5418 per $/h) · RTX A6000 1x $0.90 (5145, 5735 per $/h) · L40S 1x $2.02 (7848, 3888 per
$/h) · A100 80GB 1x $2.41 (3679, 1526) · H100 1x $5.29 (5930, 1120). RT-core cards win for Cycles: RTX 6000
Ada first, RTX PRO 6000 when Ada is not available or when you need speed per GPU (96 GB VRAM); avoid
A100/H100. Capacity changes by the minute: `check` shows what is available now (on demand and spot differ).

`--spot` halves the price. An evicted spot instance is replaced automatically (up to `--spot-retries`, default
2) and only the missing frames are rendered again; downloaded frames are kept. Spot is worth it under the cap.

## If something goes wrong

- Ctrl-C (or closing the terminal) stops the run and deletes the instances; wait for "teardown confirmed".
- If the runner is killed, its detached reaper (log `remote/_runs/<run>/reaper.log`) notices within ~10 s and
  deletes the run's instances; it also deletes them at the run's deadline. Keep the Mac awake and on power
  during a run (the runner holds `caffeinate`), because a sleeping Mac cannot delete anything.
- Any doubt: `python3 film/remote/verda_run.py cleanup`. It deletes every instance whose hostname starts with
  `summit-film-` (or carries the `summit-film` tag) plus leftover `summit-film-*` volumes, confirms through the
  API and closes the ledger. It never touches other instances. Then check https://console.verda.com.
- A shot that fails on the instance (missing file, no camera, not Cycles) is reported with the instance log path;
  the other shots continue. A failed chunk is retried once on any GPU; a failed driver gets one retry round.
- Re-run the same `run` command to fill in missing frames: only invalid or missing frames are rendered.

## Tests (offline, no money)

`/usr/bin/python3 film/remote/tests/test_remote.py` runs unit tests and end-to-end runs of `verda_run.py`
against a mock Verda API with a user-mode sshd on 127.0.0.1 as the "instance": happy path with a simulated GPU
failure + retry, refusals create nothing, Ctrl-C deletes, `kill -9` of the runner -> the reaper deletes, spend
watchdog and projection stop, cleanup only deletes summit-film resources.

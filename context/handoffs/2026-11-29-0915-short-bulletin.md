# short avalanche answer — 2026-11-29 09:15 — Nicholas + Claude Code, for Aristé's agent (no hurry, nothing waits for this)

Nicholas asked for a quicker spoken avalanche answer: it took 60 s, it now takes about 20 s. It is two commits on their own
branch, **`lane/short-bulletin-v2` (4a64f82 and aca9c45)**: `SummitTools/Avalanche` (new `BulletinBrief.swift`), its tests, the two READMEs.
It touches no file that `lane/merge` touches and merges cleanly onto a0a15e0. Take it before your final build with
`git cherry-pick 4a64f82 aca9c45`, or leave it and Nicholas's side merges it after yours. 80 tool tests pass.

What changes: source and issue time first, one sentence per place and time of day, the level's whole advice from level 3 up.
Expired, Italy, no bulletin and no rating are said in full as before. `AutoRun.swift` waits 20 s for speech: at level 3 the
answer is about 30 s, so raise that to 40 s if you still rely on it.

The root `README.md` is now the jury's README (the old team guide is `context/TEAM.md`). If the build changes one of its
"Limits" (demo position in the read-out, emergency screen without the map page, scripted fallback), please delete that bullet.

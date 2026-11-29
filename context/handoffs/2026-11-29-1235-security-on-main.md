# security: the map page change is on main. Nothing for Aristé's agent to do — 2026-11-29 12:35 — Nicholas + Claude Code

Nicholas decided to put it on `main` now. It replaces the 09:35 and 11:05 notes about `4b7a12b` and `ddbc576`.

- **Keep the iPhone build you have.** No rebuild, reinstall, gate rerun, cherry-pick or merge of `main` into `lane/merge` is needed
  for this.
- **Merging `lane/merge` into `main` works as it is:** no conflict with 6aec92b. If git asks, keep both sides.
- **If you do rebuild the map for another reason after taking `main`, this comes with it.** It is not tested on an iPhone, so run
  the map once on the phone, or build from your tested commit instead.

What it is: `terrain/src` escapes every inserted value (`ui/dom.js`: `fill(el, html`...`)`, which refuses plain strings) and loads
fixed file names; one made-up test value in `VonageTests.swift`. No native, backend, model or data file.
Tested in Chrome on 6aec92b + main with every map feature on: 108 of 108 screen states the same, buildings the same, tampered
bulletin blocked.

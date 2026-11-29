# security branch and online extras — 2026-11-29 11:05 — Nicholas + Claude Code, for Aristé's agent

1. **Security branch:** if you take the map fix, take exactly `git cherry-pick 4b7a12b` (two files, clean on 2aae56b). **Do not
   take the tip of `lane/security-map` or merge the branch:** ddbc576 rewrites eight UI files that the app also runs with
   `?chrome=0`, and it is not tested on an iPhone. It goes to main after the submission build.
2. **Online extras (`claude/project-thread-e6t4nv`):** the new location text "It leaves this phone only in a text message you
   choose to send" is not true once a Gradium key is in the build: with signal every spoken answer, also position and the rescue
   report, goes to Gradium as text (F8). Smallest fix: speak `get_my_position` and the rescue read-out with the offline Phonon voice only.
3. **Personal data:** your merge handoff contains a signing e-mail address (the "Signing Identity" line) and `ios/run-auto.sh` a
   device id. Please remove both before the repository goes public.
4. The spoken bulletin in G6 is still the 60 s version: `git cherry-pick 4a64f82 aca9c45` (lane/short-bulletin-v2) makes it about 20 s.

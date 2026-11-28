# Agent rules (read this first, every session)

This file is the single source of truth for **every** coding agent on this team: Claude Code, Codex, Cursor,
Gemini, Copilot, whatever. `CLAUDE.md` and `GEMINI.md` just point here.

## 1. Before you write any code
1. `git fetch origin && git rebase origin/main` (or run `sh scripts/sync.sh`).
2. Read, in this order:
   - `context/BRIEF.md` — what we are building and for which challenge
   - `hackathon.md` — distil labs' official weekend playbook (settings, timings, laptop inference). Model lane:
     follow it on top of the distil-cli skill; where they differ, hackathon.md wins. Do not edit it (upstream copy;
     `.claude/skills/distil-hackathon/SKILL.md` must stay byte-identical). Helper scripts: `model/tools/`.
   - `context/DECISIONS.md` — decisions already made (do not re-litigate them)
   - `context/TASKS.md` — who is doing what; **claim your task before starting**
   - `context/CONTRACT.md` — shared API / data shapes between lanes
   - the newest files in `context/handoffs/`
3. You are working in a **worktree on your own branch** (`lane/<name>`), never directly on `main`.
   If you are on `main` in the main checkout, stop and run `sh scripts/new-lane.sh <name>`.

## 2. While you work
- Edit only the paths your lane owns (see `context/TASKS.md`). Shared files — `package.json`, lockfiles,
  `context/CONTRACT.md`, root config — change only in a small, separate commit that you push to `main` quickly,
  and say so in `context/TASKS.md`.
- Simplest thing that works. No new libraries unless they save real time. Small files, clear names.
- Commit small and often: `feat: ...`, `fix: ...`, `chore: ...`, `docs: ...`.
- Secrets only in `.env.local` (gitignored). Add the variable *name* to `.env.example`. Never commit keys.

## 3. When you finish a chunk (or your human is about to close the session)
1. Update your row in `context/TASKS.md` (status, branch).
2. If you made a decision others must follow, add one line to `context/DECISIONS.md`.
3. Write a short handoff: `context/handoffs/YYYY-MM-DD-HHMM-<lane>.md` (template in `context/handoffs/README.md`).
4. `sh scripts/sync.sh` (rebase on main), make sure it still builds/runs, then push your branch and open a PR
   (or merge to `main` if the team agreed fast-forward merges for small changes).

## 4. Merging to main
- `main` must always run. Rebase on `origin/main`, run the build / smoke test, then merge.
- One lane merges at a time; announce it in the team chat.
- Resolve conflicts in `context/*.md` by keeping **both** sides' lines.

## 5. Never
- Never force-push `main`. Never rewrite someone else's branch.
- Never deploy or change hosting / env vars without a human on the team saying OK.
- Never delete another lane's files or another agent's handoff notes.

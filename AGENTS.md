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

## 1b. The team dashboard (MCP)
The team's live board is https://big-berlin-hack.vercel.app: big decisions, tasks, notes, library, whiteboard.
Agents reach it through the MCP server `hackathon`.
- **Connect once per laptop:** in the dashboard click **Connect Claude -> Create my Claude link**, put the link in
  `.env.local` as `HACKATHON_MCP_URL=...`, then run `sh scripts/connect-dashboard.sh` (Claude Code and Codex) and
  restart the agent. The link is personal and secret: it acts as that teammate. **Never commit it** (this repo is
  public) and never paste it into files, issues or chat.
- **Use it:** `list_tasks` / `get_task` to find the next task, `update_task` to move it (`todo` -> `in_progress` -> `done`, or `blocked` with a reason),
  `create_task` for new work, `comment_on_task` for progress, `list_notes` / `read_note` for decisions and research.
- When you claim or finish a task, update it on the dashboard **and** your row in `context/TASKS.md`.
- `delete_task`, `delete_note` and `delete_library_item` delete for everyone and can't be undone: only on your
  human's explicit say-so.

## 2. While you work
- Edit only the paths your lane owns (see `context/TASKS.md`). Shared files — `package.json`, lockfiles,
  `context/CONTRACT.md`, root config — change only in a small, separate commit that you push to `main` quickly,
  and say so in `context/TASKS.md`.
- Simplest thing that works. No new libraries unless they save real time. Small files, clear names.
- Commit small and often: `feat: ...`, `fix: ...`, `chore: ...`, `docs: ...`.
- Secrets only in `.env.local` (gitignored). Add the variable *name* to `.env.example`. Never commit keys.
- **Tool routing is explicit:** `shared/tool-routing.json` says which model picks each tool, which handler runs it
  (page `summit.js`, backend `SummitTools`) and who speaks. Adding or renaming a tool or a page handler: update it
  in the same commit and run `python3 scripts/check_routing.py` (CONTRACT section 1b).
- **Engine: llama.cpp only, MLX work is stopped** (Nicholas, 28 Nov 22:05, last word over the 18:45 MLX choice). Model
  lane and any iOS engine worker: no MLX conversion, evaluation, upload or phone run, and don't change `engine` in
  `ios/SummitCore/Config/summit-models.json`. Next steps: `context/handoffs/2026-11-28-2210-model.md`.
- **The merge (models + backend + app) belongs to Aristé's agent** until it reports done: `context/handoffs/2026-11-28-2235-merge.md`.
  Other agents: don't edit `ios/SummitCore` or `ios/Summit` meanwhile; send fixes to that agent through a handoff.
- **Model lane: the app runs each specialist with the system prompt in `shared/prompts/<name>.txt`, and it must be
  the exact `TASK` prompt the model was trained with.** After changing any `TASK` (in `model/specialists/build.py` or
  `vision/build_vision.py`) or freezing a new one: push `lane/model`, then run `python3 scripts/sync_prompts.py` on
  `main` and push it (`--check` fails when they differ). A mismatched prompt silently lowers accuracy on the phone.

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

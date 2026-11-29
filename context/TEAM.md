<!-- Moved from the repository's first README on 29 Nov 2026: how the team and its coding agents work together. -->
# Big Berlin Hack

Team starter repo: every teammate runs their own coding agents, each in its **own git worktree**, all reading the
**same shared context** in `context/`.

## Join in 60 seconds

```sh
git clone https://github.com/nicholasportelli09/big-berlin-hack.git
cd big-berlin-hack
sh scripts/new-lane.sh <your-lane>      # e.g. frontend, backend, ai, pitch
cd ../big-berlin-hack-<your-lane>
claude                                   # or codex / cursor . / gemini
```

Tell your agent: **"Read AGENTS.md and follow it."** (Claude Code, Codex and Cursor load it automatically.)

Need push access? Ask the repo owner to add your GitHub username as a collaborator.

## How it fits together

```
big-berlin-hack/                 main checkout (main branch, always runs)
big-berlin-hack-frontend/        worktree → branch lane/frontend   (agent 1)
big-berlin-hack-backend/         worktree → branch lane/backend    (agent 2)
big-berlin-hack-ai/              worktree → branch lane/ai         (agent 3)
```

| File | What it is |
|---|---|
| `AGENTS.md` | Rules every agent follows (`CLAUDE.md`, `GEMINI.md` point to it) |
| `context/BRIEF.md` | The challenge, the demo, the stack |
| `context/TASKS.md` | Lanes, path ownership, task board — claim before you start |
| `context/DECISIONS.md` | Append-only decision log |
| `context/CONTRACT.md` | Shared types, API routes, env var names between lanes |
| `context/handoffs/` | Short notes when a session ends, so the next agent picks up instantly |
| `scripts/new-lane.sh` | Make a worktree + branch for a lane, copy `.env.local`, install deps |
| `scripts/sync.sh` | Rebase your lane on `origin/main` to pick up everyone's context |

## The loop

1. `sh scripts/sync.sh` → read `context/` → claim a task.
2. Build on your `lane/<name>` branch, commit small.
3. Update `TASKS.md`, add a handoff, `sync.sh`, push, PR / merge to `main` (one at a time, `main` must run).

## Secrets

Put them in `.env.local` (gitignored, copied into new worktrees automatically). Only variable **names** go in
`.env.example` and `context/CONTRACT.md`. Share values through a password manager or DM, never git.

## Clean up a lane

```sh
git worktree remove ../big-berlin-hack-<lane>
```

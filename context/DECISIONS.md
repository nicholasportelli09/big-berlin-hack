# Decisions

Append-only. One line each, newest at the bottom. Agents: follow these, don't reopen them; if you think one is
wrong, ask a human.

| When | Who | Decision | Why |
|---|---|---|---|
| setup | team | Every agent works in its own git worktree on a `lane/<name>` branch; `main` always runs | Parallel agents without stepping on each other |
| setup | team | Shared context lives in `context/` and is committed, so every agent and clone sees it | One source of truth |

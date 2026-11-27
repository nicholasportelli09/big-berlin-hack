#!/bin/sh
# Create a git worktree for one agent/lane, next to this repo, on branch lane/<name>.
# Usage: sh scripts/new-lane.sh <name>        e.g. sh scripts/new-lane.sh frontend
# Then:  cd ../<repo>-<name> && claude   (or codex, cursor ., ...)
set -eu

NAME="${1:-}"
if [ -z "$NAME" ]; then
  echo "usage: sh scripts/new-lane.sh <name>" >&2
  exit 1
fi
case "$NAME" in *[!a-zA-Z0-9_-]*) echo "lane name: letters, digits, - and _ only" >&2; exit 1;; esac

ROOT="$(git rev-parse --show-toplevel)"
REPO="$(basename "$ROOT")"
DEST="$(dirname "$ROOT")/$REPO-$NAME"
BRANCH="lane/$NAME"

cd "$ROOT"
git fetch origin --quiet 2>/dev/null || true
BASE="origin/main"
git rev-parse --verify --quiet "$BASE" >/dev/null || BASE="main"

if [ -e "$DEST" ]; then
  echo "already exists: $DEST" >&2
  exit 1
fi

if git show-ref --verify --quiet "refs/heads/$BRANCH"; then
  git worktree add "$DEST" "$BRANCH"
elif git show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
  git worktree add --track -b "$BRANCH" "$DEST" "origin/$BRANCH"
else
  git worktree add -b "$BRANCH" "$DEST" "$BASE"
fi

# Copy gitignored local files (e.g. .env.local) listed in .worktreeinclude.
if [ -f .worktreeinclude ]; then
  grep -vE '^[[:space:]]*(#|$)' .worktreeinclude | while IFS= read -r rel; do
    if [ -f "$ROOT/$rel" ] && [ ! -e "$DEST/$rel" ]; then
      mkdir -p "$(dirname "$DEST/$rel")"
      cp -p "$ROOT/$rel" "$DEST/$rel"
      echo "copied $rel"
    fi
  done
fi

cd "$DEST"
if [ -f package.json ]; then
  if [ -f package-lock.json ]; then npm ci --no-audit --no-fund
  elif [ -f pnpm-lock.yaml ]; then pnpm install --frozen-lockfile
  elif [ -f bun.lockb ] || [ -f bun.lock ]; then bun install
  else npm install --no-audit --no-fund; fi
fi

echo
echo "Lane ready: $DEST  (branch $BRANCH)"
echo "Next: cd \"$DEST\" and start your agent. Claim your task in context/TASKS.md first."

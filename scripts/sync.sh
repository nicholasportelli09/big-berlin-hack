#!/bin/sh
# Bring your lane up to date with main (shared context + other lanes' merged work).
# Usage: sh scripts/sync.sh
set -eu

if [ -n "$(git status --porcelain)" ]; then
  echo "You have uncommitted changes. Commit them first (small commits are fine), then re-run." >&2
  exit 1
fi

git fetch origin
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "$BRANCH" = "main" ]; then
  git pull --rebase origin main
else
  git rebase origin/main
fi
echo "Synced $BRANCH with origin/main."

#!/bin/sh
# T3 Code runs this after creating a worktree for a new thread (see t3.json).
# Copies gitignored files listed in .worktreeinclude from the main checkout, then installs deps.
set -eu

SRC="${T3CODE_PROJECT_ROOT:-}"
DST="${T3CODE_WORKTREE_PATH:-$(pwd)}"

if [ -n "$SRC" ] && [ "$SRC" != "$DST" ] && [ -f "$DST/.worktreeinclude" ]; then
  grep -vE '^[[:space:]]*(#|$)' "$DST/.worktreeinclude" | while IFS= read -r rel; do
    if [ -f "$SRC/$rel" ] && [ ! -e "$DST/$rel" ]; then
      mkdir -p "$(dirname "$DST/$rel")"
      cp -p "$SRC/$rel" "$DST/$rel"
      echo "t3-setup-worktree: copied $rel"
    fi
  done
fi

cd "$DST"
if [ -f package.json ] && [ ! -d node_modules ]; then
  if [ -f package-lock.json ]; then npm ci --prefer-offline --no-audit --no-fund
  else npm install --prefer-offline --no-audit --no-fund; fi
fi
echo "t3-setup-worktree: done"

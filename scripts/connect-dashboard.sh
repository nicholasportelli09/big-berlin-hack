#!/bin/sh
# Connect your coding agents (Claude Code, Codex) to the team dashboard's MCP server, as you.
# Usage: sh scripts/connect-dashboard.sh
# Needs HACKATHON_MCP_URL in .env.local (your personal link: dashboard -> Connect Claude -> Create my Claude link).
# The link is personal and secret: it acts as you until it expires. Never commit it (this repo is public).
set -eu

ROOT="$(git rev-parse --show-toplevel)"
MAIN="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
URL="${HACKATHON_MCP_URL:-}"
for f in "$ROOT/.env.local" "$MAIN/.env.local"; do
  if [ -z "$URL" ] && [ -f "$f" ]; then
    URL="$(sed -n 's/^HACKATHON_MCP_URL=//p' "$f" | tail -1 | tr -d '"'"'"' \r')"
  fi
done
case "$URL" in
  https://big-berlin-hack.vercel.app/api/mcp/?*) ;;
  *) echo "Put your personal link in .env.local as HACKATHON_MCP_URL=https://big-berlin-hack.vercel.app/api/mcp/<token>" >&2; exit 1;;
esac

# User scope, so every worktree (each is its own folder) sees the server.
if command -v claude >/dev/null 2>&1; then
  claude mcp remove --scope user hackathon >/dev/null 2>&1 || true
  claude mcp add --scope user --transport http hackathon "$URL" >/dev/null && echo "Claude Code: added MCP server 'hackathon'"
fi
if command -v codex >/dev/null 2>&1; then
  codex mcp remove hackathon >/dev/null 2>&1 || true
  codex mcp add hackathon --url "$URL" >/dev/null && echo "Codex: added MCP server 'hackathon'"
fi
echo "Restart your agent session to load it."

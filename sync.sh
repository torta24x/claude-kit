#!/usr/bin/env bash
# Replaced by the kit-sync cron; kept for one-off local use.
# Copy the live standards from ~/.claude into this kit. Never copies CLAUDE.md or private hooks.
# Usage: bash sync.sh
set -euo pipefail
K="$(cd "$(dirname "$0")" && pwd)"
C="$HOME/.claude"
mkdir -p "$K/global" "$K/hooks" "$K/skills"
for f in information-output.md artifact-pages.md pstack-models.md; do
  [ -f "$C/$f" ] && cp "$C/$f" "$K/global/$f"
done
for n in git-guard.py agent-chain-guard.py careful-scratch.py gstack-off.py migrate-chain-ledger.py mutant-check.sh; do
  [ -f "$C/hooks/$n" ] && cp "$C/hooks/$n" "$K/hooks/"
done
for d in "$C"/skills/hem-*; do
  [ -d "$d" ] || continue
  n="$(basename "$d")"; mkdir -p "$K/skills/$n"
  cp "$d"/*.md "$K/skills/$n/" 2>/dev/null || true
  for s in bin tests; do if [ -d "$d/$s" ]; then cp -R "$d/$s" "$K/skills/$n/"; fi; done
  if [ -f "$d/config.json" ]; then cp "$d/config.json" "$K/skills/$n/"; fi
  rm -f "$K/skills/$n/"*.bak* 2>/dev/null || true
  find "$K/skills/$n" -name '*.bak*' -type f -delete 2>/dev/null || true
done
# Refresh the rule copies in each installed repo named in repos.txt (one path per line).
if [ -f "$K/repos.txt" ]; then
  while IFS= read -r r; do
    r="${r/#\~/$HOME}"; [ -n "$r" ] || continue
    if [ ! -d "$r" ]; then echo "skip $r: missing"; continue; fi
    [ -f "$r/docs/standards/artifact-pages.md" ] || { echo "skip $r: not installed"; continue; }
    cp "$K/global/artifact-pages.md" "$r/docs/standards/artifact-pages.md"
    cp "$K/artifact-page/template.html" "$r/docs/artifact-page/template.html"
    [ -f "$K/grid/grid.css" ] && cp "$K/grid/grid.css" "$r/docs/standards/grid.css"
    echo "repo copies refreshed: $r"
  done < "$K/repos.txt"
fi
if [ ! -e "$K/.git" ]; then date '+%Y-%m-%d %H:%M' > "$K/SYNCED"; fi
echo "kit synced from $C at $(date '+%Y-%m-%d %H:%M')"

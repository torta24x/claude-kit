#!/usr/bin/env bash
# SY-T1..T3: sync.sh refreshes the rule copies in the repos named in repos.txt.
# Runs on a copy of the kit with a fake HOME, so the real kit and repos stay as they are.
set -uo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/home/.claude" "$T/kit"
cp -R "$SRC/sync.sh" "$SRC/install.sh" "$SRC/artifact-page" "$SRC/grid" "$SRC/repo-starter" "$SRC/global" "$T/kit/"
printf 'old rule\n' > "$T/home/.claude/artifact-pages.md"
pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }

R="$T/repo"; mkdir -p "$R"; printf '# my repo\n' > "$R/CLAUDE.md"
HOME="$T/home" bash "$T/kit/sync.sh" >/dev/null
bash "$T/kit/install.sh" repo "$R" >/dev/null
N="$T/not-installed"; mkdir -p "$N"
printf '%s\n%s\n%s\n' "$R" "$T/missing-repo" "$N" > "$T/kit/repos.txt"

printf 'new rule 12-17\n' > "$T/home/.claude/artifact-pages.md"
out="$(HOME="$T/home" bash "$T/kit/sync.sh" 2>&1)"; rc=$?

ok SY-T1-refresh 'cmp -s "$T/home/.claude/artifact-pages.md" "$R/docs/standards/artifact-pages.md"'
ok SY-T2-missing-skipped '[ $rc -eq 0 ] && grep -q "skip.*missing-repo" <<<"$out"'
ok SY-T3-not-installed-untouched '[ ! -e "$N/docs" ]'

# SY-T4: in a git checkout sync.sh never writes SYNCED, never copies CLAUDE.md, never copies private hooks
G="$T/gitkit"; mkdir -p "$G" "$T/home4/.claude/hooks"
cp -R "$SRC/sync.sh" "$SRC/install.sh" "$SRC/artifact-page" "$SRC/grid" "$SRC/repo-starter" "$SRC/global" "$G/"
rm -f "$G/global/CLAUDE.md"; git init -q "$G"
printf 'private rules\n' > "$T/home4/.claude/CLAUDE.md"
printf 'x\n' > "$T/home4/.claude/artifact-pages.md"
printf 'x\n' > "$T/home4/.claude/hooks/desk-sync.py"
printf 'flow\n' > "$T/home4/.claude/hooks/chain-flow"
printf 'x\n' > "$T/home4/.claude/hooks/git-guard.py"
HOME="$T/home4" bash "$G/sync.sh" >/dev/null 2>&1
ok SY-T4a '[ ! -e "$G/SYNCED" ]'
ok SY-T4b '[ ! -e "$G/global/CLAUDE.md" ]'
ok SY-T4c '[ ! -e "$G/hooks/desk-sync.py" ] && [ ! -e "$G/hooks/chain-flow" ] && [ -f "$G/hooks/git-guard.py" ]'
ok SY-T4d 'head -4 "$G/sync.sh" | grep -q "Replaced by the kit-sync cron"'
echo "pass $pass fail $fail"; [ $fail -eq 0 ]

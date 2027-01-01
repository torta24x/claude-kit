#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T9
mk_sandbox
mkdir -p "$SB/repoC"
printf '%s\n' "$REPOA" "$SB/missing" "# skip foo: no clone" "" "# note" "$REPOB" > "$KIT_SYNC_REPOS"
run; has "SKIP $SB/missing: not found"; has "SKIP foo: no clone"
run
[ ! -e "$SB/repoC/.claude" ] || fail "unlisted repo touched"
[ "$(grep -Fxc '.claude/skills/hem-*/' "$REPOA/.git/info/exclude")" = 1 ] || fail "exclude line count"
[ -f "$REPOB/.claude/skills/hem-slice-pr/SKILL.md" ] || fail "repoB not synced"
pass

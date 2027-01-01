#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T8
mk_sandbox
run
LOCK=$STATE/lock
if command -v flock >/dev/null 2>&1; then
  ( exec 8>"$LOCK"; flock 8; sleep 15 ) 8>&- &
  BG=$!; sleep 1
else
  mkdir "$LOCK.d"; BG=""
fi
push_kit skills/hem-slice-pr/SKILL.md "demo v2"
run
[ -n "$BG" ] && kill "$BG" 2>/dev/null; [ -z "$BG" ] && rmdir "$LOCK.d"
has "BUSY kit-sync already running"
[ $RC = 0 ] || fail "rc $RC"
same_text "$H/skills/hem-slice-pr/SKILL.md" "demo v1" || fail "wrote while locked"
pass

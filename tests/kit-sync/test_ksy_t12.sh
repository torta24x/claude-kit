#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T12
mk_sandbox
run
A=$REPOA/.claude/skills/hem-slice-pr/SKILL.md; B=$REPOB/.claude/skills/hem-slice-pr/SKILL.md
txt "$A" "local A"; txt "$B" "keep me"
push_kit skills/hem-slice-pr/SKILL.md "demo v2"
S1=$(snap "$H" "$REPOA" "$REPOB" "$MANIFEST")
run --dry-run
has "DRY UPDATED"
[ "$S1" = "$(snap "$H" "$REPOA" "$REPOB" "$MANIFEST")" ] || fail "dry-run wrote"
run; case $LAST in *"conflicts=2"*) ;; *) fail "last: $LAST";; esac
run --adopt "$A"; [ $RC = 0 ] || fail "adopt rc $RC: $OUT"
same_text "$A" "demo v2" || fail "adopt did not take upstream"
run --keep "$B"; [ $RC = 0 ] || fail "keep rc $RC: $OUT"
run
case $LAST in *"conflicts=0"*) ;; *) fail "after: $LAST";; esac
hasnot "CONFLICT"
same_text "$B" "keep me" || fail "pinned file changed"
pass

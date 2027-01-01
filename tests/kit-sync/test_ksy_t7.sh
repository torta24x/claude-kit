#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T7
mk_sandbox
run
S1=$(snap "$H" "$REPOA" "$REPOB" "$MANIFEST")
mv "$SB/kit.git" "$SB/kit.gone"
run
[ $RC = 1 ] || fail "rc $RC"
has "ERROR fetch kit"
case $LAST in FAILED\ KIT-SYNC*) ;; *) fail "last: $LAST";; esac
[ "$S1" = "$(snap "$H" "$REPOA" "$REPOB" "$MANIFEST")" ] || fail "tree changed on fetch fail"
mv "$SB/kit.gone" "$SB/kit.git"
mv "$SB/atlas.git" "$SB/atlas.gone"
push_kit skills/hem-slice-pr/SKILL.md "demo v2"
run
[ $RC = 1 ] || fail "rc2 $RC"
has "ERROR fetch atlas"
same_text "$H/skills/hem-slice-pr/SKILL.md" "demo v2" || fail "kit did not sync"
same_text "$H/atlas/ATLAS.md" "atlas v1" || fail "atlas files lost"
pass

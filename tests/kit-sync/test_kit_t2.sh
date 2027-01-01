#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KIT-T2
mk_sandbox
run
P=$REPOA/.claude/skills/hem-slice-pr/SKILL.md
before=$(mrow "$P")
txt "$P" "local edit"
cp "$P" "$SB/local.copy"
push_kit skills/hem-slice-pr/SKILL.md "demo v2"
push_kit hooks/guard.py "print(2)"
run
[ $RC = 0 ] || fail "rc $RC"
cmp -s "$P" "$SB/local.copy" || fail "local file changed"
has "CONFLICT $P"
same_text "$H/hooks/guard.py" "print(2)" || fail "guard.py not updated"
same_text "$H/skills/hem-slice-pr/SKILL.md" "demo v2" || fail "HOME copy not updated"
same_text "$REPOB/.claude/skills/hem-slice-pr/SKILL.md" "demo v2" || fail "repoB copy not updated"
[ "$(mrow "$P")" = "$before" ] || fail "manifest row changed"
case $LAST in *"conflicts=1"*) ;; *) fail "last line: $LAST";; esac
pass

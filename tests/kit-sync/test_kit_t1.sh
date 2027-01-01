#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KIT-T1
mk_sandbox
run; [ $RC = 0 ] || fail "run1 rc $RC: $OUT"
push_kit skills/hem-slice-pr/SKILL.md "demo v2"
run; [ $RC = 0 ] || fail "run2 rc $RC"
for d in "$H" "$REPOA/.claude" "$REPOB/.claude"; do
  same_text "$d/skills/hem-slice-pr/SKILL.md" "demo v2" || fail "no v2 in $d"
  [ -x "$d/skills/hem-slice-pr/bin/run.sh" ] || fail "exec bit lost in $d"
  [ "$(mrow "$d/skills/hem-slice-pr/SKILL.md")" = "$(shaf "$d/skills/hem-slice-pr/SKILL.md")" ] || fail "manifest sha $d"
done
[ "$(count_lines '^UPDATED ')" = 3 ] || fail "UPDATED lines: $(count_lines '^UPDATED ')"
same_text "$REPOA/.claude/skills/project-skill/SKILL.md" "project v1" || fail "project-skill touched"
[ -f "$H/skills/other-skill/SKILL.md" ] || fail "other-skill not in HOME"
[ ! -e "$REPOA/.claude/skills/other-skill" ] && [ ! -e "$REPOB/.claude/skills/other-skill" ] || fail "other-skill in repo"
pass

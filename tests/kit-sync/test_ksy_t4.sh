#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T4
mk_sandbox
txt "$H/skills/other-skill/SKILL.md" "other v1"
txt "$H/skills/hem-slice-pr/SKILL.md" "mine"
run
hasnot "UPDATED $H/skills/other-skill/SKILL.md"
has "CONFLICT $H/skills/hem-slice-pr/SKILL.md"
same_text "$H/skills/hem-slice-pr/SKILL.md" "mine" || fail "differing file changed"
[ -n "$(mrow "$H/skills/other-skill/SKILL.md")" ] || fail "equal file not recorded"
[ -z "$(mrow "$H/skills/hem-slice-pr/SKILL.md")" ] || fail "row for conflicting file"
pass

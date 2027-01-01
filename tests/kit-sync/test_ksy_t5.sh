#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T5
mk_sandbox
run
txt "$H/skills/hem-slice-pr/bin/run.sh" "local change"
rm_kit skills/other-skill/SKILL.md
git -C "$SB/kitwork" rm -q skills/hem-slice-pr/bin/run.sh; commit_push kit "rm run.sh"
run
has "REMOVED $H/skills/other-skill/SKILL.md"
[ ! -e "$H/skills/other-skill/SKILL.md" ] || fail "untouched copy kept"
[ -z "$(mrow "$H/skills/other-skill/SKILL.md")" ] || fail "row not dropped"
has "CONFLICT $H/skills/hem-slice-pr/bin/run.sh (gone upstream)"
same_text "$H/skills/hem-slice-pr/bin/run.sh" "local change" || fail "edited copy lost"
[ -n "$(mrow "$H/skills/hem-slice-pr/bin/run.sh")" ] || fail "row of kept copy dropped"
pass

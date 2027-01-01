#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T13
mk_sandbox
mkdir -p "$HOME/.config/kit-sync"
printf '%s\n' '# comment' 'BUILD_HOST=box1' > "$HOME/.config/kit-sync/overlay.env"; chmod 600 "$HOME/.config/kit-sync/overlay.env"
push_kit skills/hem-slice-pr/SKILL.md "__BUILD_HOST__ and __OWNER__"
push_kit global/CLAUDE.template.md "tmpl"
push_kit global/information-output.md "info"
txt "$H/CLAUDE.md" "my claude"; cp "$H/CLAUDE.md" "$SB/claude.copy"
txt "$REPOB/.claude/skills/hem-slice-pr/SKILL.md" "box1 and __OWNER__"
run
for d in "$H" "$REPOA/.claude"; do same_text "$d/skills/hem-slice-pr/SKILL.md" "box1 and __OWNER__" || fail "render $d"; done
hasnot "$REPOB/.claude/skills/hem-slice-pr/SKILL.md"
cmp -s "$H/CLAUDE.md" "$SB/claude.copy" || fail "CLAUDE.md changed"
same_text "$H/information-output.md" "info" || fail "information-output.md"
[ ! -e "$H/CLAUDE.template.md" ] && [ ! -e "$H/global" ] || fail "template copied"
! grep -q box1 "$STATE/log" || fail "overlay value in log"
pass

#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T14
mk_sandbox
mkdir -p "$HOME/.config/kit-sync"
printf '%s\n' 'OPS_DIR=/srv/a & b\c d' > "$HOME/.config/kit-sync/overlay.env"; chmod 600 "$HOME/.config/kit-sync/overlay.env"
push_kit skills/hem-slice-pr/SKILL.md "x __OPS_DIR__ y"
push_kit skills/other-skill/SKILL.md "needs __BUILD_HOST__"
run
same_text "$H/skills/hem-slice-pr/SKILL.md" 'x /srv/a & b\c d y' || fail "odd value: $(cat "$H/skills/hem-slice-pr/SKILL.md")"
[ ! -e "$H/skills/other-skill/SKILL.md" ] || fail "held file written"
has "HOLD "; has "missing key BUILD_HOST"
case $LAST in *"held=1"*) ;; *) fail "last: $LAST";; esac
pass

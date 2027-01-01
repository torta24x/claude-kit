#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T11
mk_sandbox
mkdir -p "$HOME/.claude-extra"
txt "$H/atlas/names.json" "mine"
export KIT_SYNC_EXTRA_DIRS=.claude-extra
run
same_text "$H/atlas/ATLAS.md" "atlas v1" || fail "ATLAS.md"
same_text "$H/atlas/team-dev.md" "team v1" || fail "team-dev.md"
[ ! -e "$H/atlas/README.md" ] || fail "README copied"
same_text "$H/atlas/names.json" "mine" || fail "names.json touched"
[ -L "$HOME/.claude-extra/atlas" ] || fail "no link"
[ "$(count_lines '^LINK')" = 1 ] || fail "LINK lines"
run; hasnot "LINK"
pass

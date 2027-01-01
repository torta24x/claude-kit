#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T6
mk_sandbox
txt "$H/hooks/chain-flow" "local"
txt "$H/hooks/desk-sync.py" "mine"
run; run
same_text "$H/hooks/chain-flow" "local" || fail "chain-flow changed"
[ ! -e "$H/hooks/state.json" ] || fail "state.json synced"
[ ! -e "$H/hooks/tests" ] || fail "hooks/tests copied"
same_text "$H/hooks/desk-sync.py" "mine" || fail "local-only hook touched"
hasnot "REMOVED"
[ -f "$H/hooks/guard.py" ] || fail "guard.py missing"
pass

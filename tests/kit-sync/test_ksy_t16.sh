#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T16
mk_sandbox
run
same_text "$H/hooks/guard.py" "print(1)" || fail "seed guard"
git -C "$SB/kitwork" rm -q hooks/tests/test_ok.py
txt "$SB/kitwork/hooks/guard.py" "print(2)"; commit_push kit "empty tests dir"
run
has "HOOKS-SKIPPED no tests"
same_text "$H/hooks/guard.py" "print(1)" || fail "0-test gate wrote hook"
case $LAST in *"hooks=skipped"*) ;; *) fail "last: $LAST";; esac
pass

#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T23
mk_sandbox
txt "$SB/kitwork/hooks/sub/b.py" "print('b1')"
commit_push kit "sub hook"
run
same_text "$H/hooks/sub/b.py" "print('b1')" || fail "seed b"
txt "$SB/kitwork/hooks/guard.py" "print(2)"
txt "$SB/kitwork/hooks/sub/b.py" "print('b2')"
commit_push kit "two hooks change"
chmod 555 "$H/hooks/sub"
run
chmod 755 "$H/hooks/sub"
has "HOOKS-HELD"
same_text "$H/hooks/guard.py" "print(1)" || fail "guard changed"
same_text "$H/hooks/sub/b.py" "print('b1')" || fail "b changed"
[ -z "$(find "$H/hooks" -name '.kit-sync.*')" ] || fail "tmp left"
pass

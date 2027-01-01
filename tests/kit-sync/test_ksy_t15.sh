#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T15
mk_sandbox
run
case $LAST in *"hooks=ok"*) ;; *) fail "run1: $LAST";; esac
push_kit hooks/guard.py "print(2)"; run
same_text "$H/hooks/guard.py" "print(2)" || fail "green gate: guard not installed"
case $LAST in *"hooks=ok"*) ;; *) fail "ok: $LAST";; esac
write_test_ok 'self.fail("red")'
txt "$SB/kitwork/hooks/guard.py" "print(3)"; txt "$SB/kitwork/skills/hem-slice-pr/SKILL.md" "demo v3"
commit_push kit "red"
run; has "HOOKS-SKIPPED red"
same_text "$H/hooks/guard.py" "print(2)" || fail "red gate wrote hook"
same_text "$H/skills/hem-slice-pr/SKILL.md" "demo v3" || fail "skill not updated"
[ $RC = 0 ] || fail "rc $RC"
case $LAST in *"hooks=skipped"*) ;; *) fail "skipped: $LAST";; esac
git -C "$SB/kitwork" rm -q -r hooks/tests; txt "$SB/kitwork/hooks/guard.py" "print(4)"; commit_push kit "no tests"
run; has "HOOKS-SKIPPED"
same_text "$H/hooks/guard.py" "print(2)" || fail "no-tests gate wrote hook"
# cache: same commit twice, one test run
S2=$SB/second; mkdir -p "$S2"
write_test_ok 'self.fail("red")'
export KS_COUNTER=$SB/counter
txt "$SB/kitwork/hooks/guard.py" "print(5)"; commit_push kit "again red"
run; run
[ "$(wc -l < "$KS_COUNTER" | tr -d ' ')" = 1 ] || fail "tests ran $(wc -l < "$KS_COUNTER") times"
# no scanner needed
OUT=$(cd "$SB" && PATH=/usr/bin:/bin bash "$KIT" 2>&1 </dev/null); LAST=$(printf '%s\n' "$OUT" | tail -n 1)
case $LAST in READY\ KIT-SYNC*) ;; *) fail "last: $LAST";; esac
pass

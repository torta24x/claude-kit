#!/usr/bin/env bash
# Tests for: tests/test_page_ack.mjs without PLAYWRIGHT_DIR skips cleanly (PAS-T1..T2; seam: exit code, output).
K="$(cd "$(dirname "$0")/.." && pwd)"; pass=0; fail=0
ok(){ if eval "$2"; then pass=$((pass+1)); echo "PASS $1"; else fail=$((fail+1)); echo "FAIL $1"; fi; }
D="$(mktemp -d /tmp/kit-test.XXXX)"   # a folder with no @playwright/test, so nothing can be found by accident
out=$(cd "$D" && env -u PLAYWRIGHT_DIR node "$K/tests/test_page_ack.mjs" 2>&1); rc=$?
ok PAS-T1 '[ $rc = 0 ]'
ok PAS-T2 'printf "%s" "$out" | grep -qi "^skip" && ! printf "%s" "$out" | grep -q "Error"'
rm -rf "$D"
echo "pass=$pass fail=$fail"; [ $fail = 0 ]

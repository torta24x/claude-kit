#!/usr/bin/env bash
# Runs every kit-sync test. Prints "kit-sync tests: <pass> pass, <fail> fail".
D=$(cd "$(dirname "$0")" && pwd)
pass=0; fail=0
for t in "$D"/test_*.sh; do
  out=$(bash "$t" 2>&1); rc=$?
  printf '%s\n' "$out" | tail -n 1
  if [ $rc = 0 ]; then pass=$((pass+1)); else fail=$((fail+1)); fi
done
echo "kit-sync tests: $pass pass, $fail fail"
S=${KIT_SYNC_BIN:-$D/../../bin/kit-sync.sh}
port=0
if [ -f "$S" ]; then
  bash -n "$S" || { echo "PORTABILITY FAIL: bash -n"; port=1; }
  for w in 'declare -A' 'mapfile' 'readlink -f' 'sed -i' 'stat -c'; do
    if grep -n -- "$w" "$S" | grep -v '^[0-9]*:[[:space:]]*#' | grep -q .; then echo "PORTABILITY FAIL: $w"; port=1; fi
  done
fi
[ $fail = 0 ] && [ $port = 0 ]

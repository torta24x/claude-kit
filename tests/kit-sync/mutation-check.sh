#!/usr/bin/env bash
# Seven mutations of bin/kit-sync.sh; each named test must turn red. Never edits the real script.
D=$(cd "$(dirname "$0")" && pwd); S=$D/../../bin/kit-sync.sh
T=$(mktemp -d "${TMPDIR:-/tmp}/kitmut.XXXXXX"); bad=0
mut() { # marker replacement tests...
  local mk=$1 rep=$2; shift 2
  awk -v m="$mk" -v r="$rep" 'index($0,m){print r; next} {print}' "$S" > "$T/m.sh"
  cmp -s "$S" "$T/m.sh" && { echo "mutation $mk: marker not found"; bad=1; return; }
  for t in "$@"; do
    if KIT_SYNC_BIN="$T/m.sh" bash "$D/test_$t.sh" >/dev/null 2>&1; then echo "mutation $mk: test $t still GREEN (bad)"; bad=1
    else echo "mutation $mk: test $t red (good)"; fi
  done
}
mut '#MUT-CASE4' '    write_target "$t" "$class"' kit_t2 ksy_t4
mut '#MUT-EXCL' '        :' ksy_t6
mut '#MUT-LOCK' '  mkdir -p "$STATE"' ksy_t8
mut '#MUT-RAW' '    SRCF="$cl/$rel"' ksy_t13
mut '#MUT-GATE' '  true' ksy_t15
mut '#MUT-LS' '    :' ksy_t18
mut '#MUT-ZERO' '  elif false; then' ksy_t16
mut '#MUT-HELD' '        :' ksy_t24
rm -rf "$T"; exit $bad

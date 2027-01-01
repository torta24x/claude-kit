#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T18
mk_sandbox
run
case $LAST in READY*) ;; *) fail "seed: $LAST";; esac
mkdir -p "$SB/wb"; REALGIT=$(command -v git)
cat > "$SB/wb/git" <<W
#!/bin/bash
for a in "\$@"; do [ "\$a" = ls-files ] && exit 128; done
exec $REALGIT "\$@"
W
chmod +x "$SB/wb/git"
S1=$(snap "$H")
OUT=$(cd "$SB" && PATH=$SB/wb:$PATH bash "$KIT" 2>&1 </dev/null); RC=$?; LAST=$(printf '%s\n' "$OUT" | tail -n 1)
has "ERROR list kit"
[ "$(count_lines '^REMOVED')" = 0 ] || fail "removed files"
case $LAST in FAILED*) ;; *) fail "last: $LAST";; esac
[ "$S1" = "$(snap "$H")" ] || fail "files changed"
pass

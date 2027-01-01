#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T19
mk_sandbox
run
mkdir -p "$SB/wb"; REALGIT=$(command -v git)
cat > "$SB/wb/git" <<W
#!/bin/bash
for a in "\$@"; do [ "\$a" = fetch ] && { sleep 30; exit 0; }; done
exec $REALGIT "\$@"
W
chmod +x "$SB/wb/git"
t0=$(date +%s)
OUT=$(cd "$SB" && PATH=$SB/wb:$PATH KIT_SYNC_FETCH_TIMEOUT=2 bash "$KIT" 2>&1 </dev/null); RC=$?; LAST=$(printf '%s\n' "$OUT" | tail -n 1)
t1=$(date +%s)
[ $((t1-t0)) -lt 20 ] || fail "run took $((t1-t0))s"
has "ERROR fetch kit"
case $LAST in FAILED*) ;; *) fail "last: $LAST";; esac
run
hasnot "BUSY"
case $LAST in READY*) ;; *) fail "after: $LAST";; esac
pass

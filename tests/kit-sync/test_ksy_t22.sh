#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T22
mk_sandbox
CTFILE=$SB/crontab.txt; : > "$CTFILE"
mkdir -p "$SB/bin"
cat > "$SB/bin/ct" <<W
#!/bin/sh
if [ "\$1" = "-l" ]; then cat "$CTFILE"; else cat > "$CTFILE"; fi
W
chmod +x "$SB/bin/ct"
export KIT_SYNC_CRONTAB=$SB/bin/ct
run --install; [ $RC = 0 ] || fail "install rc $RC: $OUT"
INST=$HOME/.local/libexec/kit-sync/kit-sync.sh
C0=$(cksum < "$INST")
# upstream pushes a new script whose test suite fails
{ cat "$KIT"; echo "# upstream change 1"; } > "$SB/kitwork/newbin.sh"
mkdir -p "$SB/kitwork/bin" "$SB/kitwork/tests/kit-sync"
mv "$SB/kitwork/newbin.sh" "$SB/kitwork/bin/kit-sync.sh"
printf '#!/bin/sh\necho "kit-sync tests: 0 pass, 1 fail"; exit 1\n' > "$SB/kitwork/tests/kit-sync/run-all.sh"
commit_push kit "bad script"
OUT=$(cd "$SB" && bash "$INST" 2>&1 </dev/null); RC=$?
case $OUT in *"SELF-HELD"*) ;; *) fail "no SELF-HELD: $OUT";; esac
[ "$C0" = "$(cksum < "$INST")" ] || fail "installed copy changed"
# upstream fixes the suite: installed copy is replaced
printf '#!/bin/sh\necho "kit-sync tests: 1 pass, 0 fail"; exit 0\n' > "$SB/kitwork/tests/kit-sync/run-all.sh"
commit_push kit "good script"
OUT=$(cd "$SB" && bash "$INST" 2>&1 </dev/null); RC=$?
case $OUT in *"SELF-UPDATED"*) ;; *) fail "no SELF-UPDATED: $OUT";; esac
cmp -s "$INST" "$SB/kitwork/bin/kit-sync.sh" || fail "installed copy not replaced"
[ -x "$INST" ] || fail "not executable"
pass

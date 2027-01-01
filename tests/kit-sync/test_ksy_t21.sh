#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T21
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
L=$(grep '^23 ' "$CTFILE")
case $L in *"$HOME/.local/libexec/kit-sync/kit-sync.sh"*) ;; *) fail "cron line: $L";; esac
case $L in *"/.cache/kit-sync/claude-kit/"*) fail "cron points at clone: $L";; esac
[ -x "$HOME/.local/libexec/kit-sync/kit-sync.sh" ] || fail "no installed copy"
cmp -s "$HOME/.local/libexec/kit-sync/kit-sync.sh" "$KIT" || fail "installed copy differs"
pass

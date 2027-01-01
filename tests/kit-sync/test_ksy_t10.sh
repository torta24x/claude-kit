#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T10
mk_sandbox
CT=$SB/fakecron
cat > "$CT" <<'SH'
#!/bin/sh
case "$1" in -l) [ -f "$CTFILE" ] && cat "$CTFILE" || exit 1;; -) cat > "$CTFILE";; esac
SH
chmod +x "$CT"
export CTFILE=$SB/crontab.txt KIT_SYNC_CRONTAB=$CT
printf '5 4 * * * echo other\n' > "$CTFILE"
S1=$(snap "$H" "$REPOA" "$REPOB")
run --install; [ $RC = 0 ] || fail "install rc $RC: $OUT"
run --install; [ $RC = 0 ] || fail "install2 rc $RC"
[ "$(grep -c '^23 \* \* \* \* ' "$CTFILE")" = 1 ] || fail "cron lines: $(cat "$CTFILE")"
case $(grep '^23 ' "$CTFILE") in *"# kit-sync") ;; *) fail "tag missing";; esac
grep -q '^5 4 \* \* \* echo other$' "$CTFILE" || fail "other line lost"
[ "$S1" = "$(snap "$H" "$REPOA" "$REPOB")" ] || fail "install changed targets"
[ -d "$HOME/.cache/kit-sync/claude-kit/.git" ] || fail "no clone"
run --uninstall
! grep -q '# kit-sync' "$CTFILE" && grep -q 'echo other' "$CTFILE" || fail "uninstall"
# Migration: a cron line with the old tag "# kit-sync T-0411" is kept once by install, removed by uninstall.
printf '5 4 * * * echo other\n23 * * * * bash old/kit-sync.sh # kit-sync T-0411\n' > "$CTFILE"
run --install; [ $RC = 0 ] || fail "install over old tag rc $RC: $OUT"
[ "$(grep -c '^23 ' "$CTFILE")" = 1 ] || fail "old tag duplicated: $(cat "$CTFILE")"
run --uninstall
! grep -q 'kit-sync' "$CTFILE" && grep -q 'echo other' "$CTFILE" || fail "old tag not removed: $(cat "$CTFILE")"
pass

#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T25
mk_sandbox
export KIT_SYNC_NO_FLOCK=1
mkdir -p "$STATE/lock.d"; echo 999999 > "$STATE/lock.d/pid"
touch -t 200001010000 "$STATE/lock.d" "$STATE/lock.d/pid"
sleep 60 & LIVE=$!
# a faster waiter takes the lock between the pid read and the rename: the pid file now holds a live pid
KIT_SYNC_TEST=1 KIT_SYNC_TEST_OWNER_PID=$LIVE run
kill $LIVE 2>/dev/null
has "BUSY"
[ -d "$STATE/lock.d" ] || fail "live lock was removed"
[ "$(cat "$STATE/lock.d/pid")" = "$LIVE" ] || fail "pid lost"
pass

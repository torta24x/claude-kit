#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T20
mk_sandbox
export KIT_SYNC_NO_FLOCK=1
mkdir -p "$STATE/lock.d"
sleep 60 & LIVE=$!
echo $LIVE > "$STATE/lock.d/pid"
touch -t 200001010000 "$STATE/lock.d" "$STATE/lock.d/pid"
run
kill $LIVE 2>/dev/null
has "BUSY"
# dead owner: taken over
rm -rf "$STATE/lock.d"; mkdir -p "$STATE/lock.d"; echo 999999 > "$STATE/lock.d/pid"
touch -t 200001010000 "$STATE/lock.d" "$STATE/lock.d/pid"
run
hasnot "BUSY"
case $LAST in READY*) ;; *) fail "dead owner: $LAST";; esac
[ ! -d "$STATE/lock.d" ] || fail "lock left"
pass

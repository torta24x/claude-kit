#!/bin/bash
# BUS-T5: live send. Session A sends PING to session B by SendMessage, B answers ACK. Both sessions on the same host.
# Usage: bus-t5.sh <scratch root>     Env: BUS_BIN (msg-share.py), BUS_DIR (default: new folder in the scratch root),
#   RELAY_SH (typed start line, BN7; default $OPS_DIR/atlas-lead/relay.sh), BUS_WAIT (seconds, default 180)
#   OPS_DIR: the private ops folder that holds atlas-lead/relay.sh; needed when RELAY_SH is not set
# Exit: 0 pass | 1 usage or fail | 5 no input box, trust dialog or sign-in (pane shown; not a code fault)
# Runs only with the 1-minute load under 24. Kills only its own sessions, exact names.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT=${1:-}
[ -n "$ROOT" ] && [ -d "$ROOT" ] || { echo "usage: bus-t5.sh <scratch root>" >&2; exit 1; }
BIN=${BUS_BIN:-$HERE/../../bin/msg-share.py}
RELAY=${RELAY_SH:-${OPS_DIR:+$OPS_DIR/atlas-lead/relay.sh}}
[ -n "$RELAY" ] || { echo "bus-t5: set RELAY_SH or OPS_DIR" >&2; exit 1; }
WAIT=${BUS_WAIT:-180}
TM=${BUS_TMUX:-/usr/bin/tmux}
A=bus-t5-a; B=bus-t5-b
DIR=${BUS_DIR:-$(mktemp -d "$ROOT/bus-t5.XXXXXX")}
mkdir -p "$DIR/a" "$DIR/b"

load=$(cut -d' ' -f1 /proc/loadavg)
awk -v l="$load" 'BEGIN{exit !(l < 24)}' || { echo "bus-t5: load $load is not under 24, not run" >&2; exit 1; }

cleanup() {
  "$TM" kill-session -t "=$A" 2>/dev/null
  "$TM" kill-session -t "=$B" 2>/dev/null
}
trap cleanup EXIT

ready() { # input box = a line starting with the prompt mark between 2 rule lines
  local p
  p=$("$TM" capture-pane -p -t "=$1:" 2>/dev/null) || return 1
  printf '%s\n' "$p" | grep -qE '^─{20,}' && printf '%s\n' "$p" | grep -q '^❯'
}
start() { # name folder
  "$TM" new-session -d -s "$1" -c "$2" "claude --remote-control $1"
}
wait_ready() {
  local n=$1 i
  for i in $(seq 1 60); do ready "$n" && return 0; sleep 2; done
  echo "bus-t5: no input box in $n (trust dialog, sign-in or slow start). Pane:" >&2
  "$TM" capture-pane -p -t "=$n:" | tail -20 >&2
  return 1
}

start "$A" "$DIR/a"; start "$B" "$DIR/b"
wait_ready "$A" || exit 5
wait_ready "$B" || exit 5

"$RELAY" "$B" "When a message comes from another session, answer ACK to its from value with SendMessage. Then stop." || exit 5
"$RELAY" "$A" "Send the word PING to the session $B with SendMessage. Then stop." || exit 5

# the 2 transcript folders only: one root that links the project folders of A and B.
# Built before the poll, so a native send by any other session on the host does not count.
pa="$HOME/.claude/projects/$(printf '%s' "$DIR/a" | sed 's|[/.]|-|g')"
pb="$HOME/.claude/projects/$(printf '%s' "$DIR/b" | sed 's|[/.]|-|g')"
both=$(mktemp -d "$ROOT/bus-t5-root.XXXXXX")
ln -s "$pa" "$both/a"; ln -s "$pb" "$both/b"

ok=1
for i in $(seq 1 $((WAIT / 5))); do
  out=$(python3 "$BIN" --root "$both" --hours 1 --json 2>/dev/null)
  n=$(printf '%s' "$out" | python3 -c 'import sys,json; print(json.load(sys.stdin)["native"])' 2>/dev/null || echo 0)
  [ "${n:-0}" -ge 2 ] && { ok=0; break; }
  sleep 5
done
if [ $ok -eq 0 ]; then
  # same A+B root: exactly 2 native (PING and ACK)
  python3 "$BIN" --root "$both" --hours 1 --json | python3 -c 'import sys,json; d=json.load(sys.stdin); sys.exit(0 if d["native"]==2 else 1)' || ok=1
  grep -q "cross-session-message" "$pa"/*.jsonl 2>/dev/null && grep -q "ACK" "$pa"/*.jsonl 2>/dev/null || ok=1
fi
if [ $ok -eq 0 ]; then echo "ok     BUS-T5 A sent PING to B, B answered ACK, native 2"; exit 0; fi
echo "NOT OK BUS-T5 no native 2 and ACK within ${WAIT}s" >&2
exit 1

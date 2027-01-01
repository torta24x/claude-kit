#!/bin/bash
# Tests for bin/relay (SET-T21, T22, T23, T35). Bash 3.2 safe. RELAY_BIN replaces the tool path.
# Output: "ok SET-Tn what" / "NOT OK SET-Tn what" lines; exit 1 on any failure.
HERE="$(cd "$(dirname "$0")" && pwd)"
BIN="${RELAY_BIN:-$HERE/../bin/relay}"
FAKES="$HERE/fakes"
T="$(mktemp -d "${TMPDIR:-/tmp}/relay-test.XXXXXX")"
trap 'rm -rf "$T"' EXIT
BAD=0
pass() { echo "ok     $1 $2"; }
fail() { echo "NOT OK $1 $2 | $3"; BAD=$((BAD + 1)); }
check() { # id what condition-result(0=ok) detail
  if [ "$3" -eq 0 ]; then pass "$1" "$2"; else fail "$1" "$2" "$4"; fi
}
has() { grep -q -- "$2" "$1" 2>/dev/null; }

newcase() { # makes a fresh case folder; sets C, ENVF, LOG
  C="$(mktemp -d "$T/case.XXXXXX")"
  LOG="$C/calls.log"; : > "$LOG"
  mkdir -p "$C/drop" "$C/out"
  ENVF="$C/relay.env"
  MODE="${1:-ssh}"
  if [ "$MODE" = local ]; then
    printf 'RELAY_SSH=local\nRELAY_DROP=%s\nRELAY_SEND=%s\nRELAY_OUT=%s\n' "$C/drop" "$FAKES/sender" "$C/out" > "$ENVF"
  else
    printf 'RELAY_SSH=fakehost\nRELAY_DROP=/far/drop\nRELAY_SEND=/far/send.sh\nRELAY_OUT=%s\n' "$C/out" > "$ENVF"
  fi
}
relay() { # relay args...; sets RC, OUT (stdout+stderr)
  OUT="$(RELAY_ENV="$ENVF" RELAY_SSH_BIN="$FAKES/ssh" RELAY_SCP_BIN="$FAKES/scp" FAKE_LOG="$LOG" \
    HOME="$C" "$BIN" "$@" 2>&1)"
  RC=$?
}
lastline() { printf '%s\n' "$OUT" | tail -n 1; }
linenum() { grep -n -- "$2" "$1" 2>/dev/null | head -n 1 | cut -d: -f1; }

[ -f "$BIN" ] && pass SET-T21 "tool file exists" || fail SET-T21 "tool file exists" "$BIN"

# ---- T21: order write, copy, send; exit 0; one verdict line
newcase ssh
relay sess1 mark1 "hello there"
check SET-T21 "ssh mode exits 0" "$([ "$RC" -eq 0 ] && echo 0 || echo 1)" "rc=$RC out=$OUT"
check SET-T21 "writes RELAY_OUT/<marker>.md with the text" "$([ "$(cat "$C/out/mark1.md" 2>/dev/null)" = "hello there" ] && echo 0 || echo 1)" "file: $(cat "$C/out/mark1.md" 2>/dev/null)"
S="$(linenum "$LOG" '^scp ')"; H="$(linenum "$LOG" '^ssh ')"
check SET-T21 "scp runs, then ssh (copy before send)" "$([ -n "$S" ] && [ -n "$H" ] && [ "$S" -lt "$H" ] && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "the file existed when scp ran" "$(has "$LOG" 'FILE-EXISTS:mark1.md' && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "scp target is host:drop/<marker>.md" "$(has "$LOG" 'fakehost:/far/drop/mark1.md' && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "ssh call names host, sender, session and the read line" "$( (has "$LOG" 'fakehost' && has "$LOG" '/far/send.sh' && has "$LOG" 'sess1' && has "$LOG" 'RELAY' && has "$LOG" 'mark1' && has "$LOG" '/far/drop/mark1.md') && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "exactly one scp and one ssh call" "$([ "$(grep -c '^scp ' "$LOG")" = 1 ] && [ "$(grep -c '^ssh ' "$LOG")" = 1 ] && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "last line is the sent verdict" "$([ "$(lastline)" = "RELAY mark1 -> sess1: sent" ] && echo 0 || echo 1)" "last: $(lastline)"
check SET-T21 "one verdict line only" "$([ "$(printf '%s\n' "$OUT" | grep -c '^RELAY mark1 -> ')" = 1 ] && echo 0 || echo 1)" "out: $OUT"
check SET-T21 "sender output is passed through" "$(printf '%s' "$OUT" | grep -q 'fake-ssh-output' && echo 0 || echo 1)" "out: $OUT"

# text from a file, and nothing else sent
newcase local
printf 'line one\nline two\n' > "$C/in.txt"
relay sess2 mark2 -f "$C/in.txt"
check SET-T21 "local mode with -f exits 0" "$([ "$RC" -eq 0 ] && echo 0 || echo 1)" "rc=$RC out=$OUT"
check SET-T21 "local: file copied into RELAY_DROP" "$(cmp -s "$C/in.txt" "$C/drop/mark2.md" && echo 0 || echo 1)" "drop: $(ls "$C/drop")"
check SET-T21 "local: sender called once with 2 arguments (session, message)" "$([ "$(grep -c '^sender ' "$LOG")" = 1 ] && has "$LOG" 'sender argc=2 sess2' && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "local: message names the marker and the drop file" "$( (has "$LOG" "RELAY mark2: read $C/drop/mark2.md") && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T21 "local: last line is the sent verdict" "$([ "$(lastline)" = "RELAY mark2 -> sess2: sent" ] && echo 0 || echo 1)" "last: $(lastline)"

# text is data: no shell effect, file holds it byte for byte
newcase ssh
relay sess3 mark3 'quote " and $(touch '"$C"'/pwned) and `id` done'
check SET-T21 "text with shell characters is written as is" "$([ "$(cat "$C/out/mark3.md")" = 'quote " and $(touch '"$C"'/pwned) and `id` done' ] && echo 0 || echo 1)" "file: $(cat "$C/out/mark3.md" 2>/dev/null)"
check SET-T21 "text with shell characters runs nothing" "$([ ! -e "$C/pwned" ] && echo 0 || echo 1)" "pwned exists"

# ---- T22: copy fails -> no send, exit 11, names the step
newcase ssh
OUT="$(FAKE_SCP_RC=1 RELAY_ENV="$ENVF" RELAY_SSH_BIN="$FAKES/ssh" RELAY_SCP_BIN="$FAKES/scp" FAKE_LOG="$LOG" HOME="$C" "$BIN" sess1 mark4 "x" 2>&1)"; RC=$?
check SET-T22 "scp failure exits 11" "$([ "$RC" -eq 11 ] && echo 0 || echo 1)" "rc=$RC out=$OUT"
check SET-T22 "scp failure: ssh never called" "$([ "$(grep -c '^ssh ' "$LOG")" = 0 ] && echo 0 || echo 1)" "log: $(cat "$LOG")"
check SET-T22 "scp failure: output says copy failed" "$(printf '%s' "$OUT" | grep -qi 'copy failed' && echo 0 || echo 1)" "out: $OUT"
check SET-T22 "scp failure: last line is NOT sent (rc 11, step)" "$(lastline | grep -Eq '^RELAY mark4 -> sess1: NOT sent \(rc 11, .+\)$' && echo 0 || echo 1)" "last: $(lastline)"
newcase local
echo "i am a file" > "$C/blocker"
printf 'RELAY_SSH=local\nRELAY_DROP=%s\nRELAY_SEND=%s\nRELAY_OUT=%s\n' "$C/blocker/sub" "$FAKES/sender" "$C/out" > "$ENVF"
relay sess1 mark5 "x"
check SET-T22 "local: drop folder cannot be made = exit 11, sender not called" "$([ "$RC" -eq 11 ] && [ "$(grep -c '^sender ' "$LOG")" = 0 ] && echo 0 || echo 1)" "rc=$RC log: $(cat "$LOG")"
newcase ssh
printf 'RELAY_SSH=fakehost\nRELAY_DROP=/far/drop\nRELAY_SEND=/far/send.sh\nRELAY_OUT=%s\n' "$C/blocker/none" > "$ENVF"
echo f > "$C/blocker"
relay sess1 mark6 "x"
check SET-T22 "write failure exits 10 and copies nothing" "$([ "$RC" -eq 10 ] && [ "$(grep -c '^scp ' "$LOG")" = 0 ] && echo 0 || echo 1)" "rc=$RC log: $(cat "$LOG")"

# ---- T23: sender codes pass through; ssh 255 = 12
for CODE in 1 2 3 4 5 6 7 9; do
  newcase ssh
  OUT="$(FAKE_SSH_RC=$CODE RELAY_ENV="$ENVF" RELAY_SSH_BIN="$FAKES/ssh" RELAY_SCP_BIN="$FAKES/scp" FAKE_LOG="$LOG" HOME="$C" "$BIN" sess1 markc "x" 2>&1)"; RC=$?
  check SET-T23 "ssh mode: sender code $CODE passes through" "$([ "$RC" -eq "$CODE" ] && echo 0 || echo 1)" "rc=$RC"
  check SET-T23 "ssh mode: code $CODE last line NOT sent (rc $CODE, ...)" "$(lastline | grep -Eq "^RELAY markc -> sess1: NOT sent \(rc $CODE, .+\)\$" && echo 0 || echo 1)" "last: $(lastline)"
done
for CODE in 2 5 6; do
  newcase local
  OUT="$(FAKE_SENDER_RC=$CODE RELAY_ENV="$ENVF" RELAY_SSH_BIN="$FAKES/ssh" RELAY_SCP_BIN="$FAKES/scp" FAKE_LOG="$LOG" HOME="$C" "$BIN" sess1 markd "x" 2>&1)"; RC=$?
  check SET-T23 "local mode: sender code $CODE passes through" "$([ "$RC" -eq "$CODE" ] && echo 0 || echo 1)" "rc=$RC"
done
newcase ssh
OUT="$(FAKE_SSH_RC=255 RELAY_ENV="$ENVF" RELAY_SSH_BIN="$FAKES/ssh" RELAY_SCP_BIN="$FAKES/scp" FAKE_LOG="$LOG" HOME="$C" "$BIN" sess1 marke "x" 2>&1)"; RC=$?
check SET-T23 "ssh 255 exits 12" "$([ "$RC" -eq 12 ] && echo 0 || echo 1)" "rc=$RC"
check SET-T23 "ssh 255: last line NOT sent (rc 12, ...)" "$(lastline | grep -Eq '^RELAY marke -> sess1: NOT sent \(rc 12, .+\)$' && echo 0 || echo 1)" "last: $(lastline)"

# ---- T35: never list and bad input stop before any write
for NAME in llm-desk desk-tunnel keeper; do
  newcase ssh
  relay "$NAME" marker7 "x"
  check SET-T35 "session $NAME exits 2" "$([ "$RC" -eq 2 ] && echo 0 || echo 1)" "rc=$RC out=$OUT"
  check SET-T35 "session $NAME: no scp, no ssh, no file written" "$([ ! -s "$LOG" ] && [ -z "$(ls -A "$C/out")" ] && echo 0 || echo 1)" "log: $(cat "$LOG") out: $(ls "$C/out")"
done
newcase local
relay llm-desk marker8 "x"
check SET-T35 "local mode: never-list session: sender not called, drop empty" "$([ "$RC" -eq 2 ] && [ ! -s "$LOG" ] && [ -z "$(ls -A "$C/drop")" ] && echo 0 || echo 1)" "rc=$RC log: $(cat "$LOG")"
for BADM in "a b" "../x" "m;rm" 'm$(x)' "" ; do
  newcase ssh
  relay sess1 "$BADM" "x"
  check SET-T35 "bad marker '$BADM' exits 1, nothing written" "$([ "$RC" -eq 1 ] && [ ! -s "$LOG" ] && [ -z "$(ls -A "$C/out")" ] && echo 0 || echo 1)" "rc=$RC log: $(cat "$LOG")"
done
for BADS in "a b" "x;y" '$(id)' "" ; do
  newcase ssh
  relay "$BADS" marker9 "x"
  check SET-T35 "bad session '$BADS' exits 1, nothing written" "$([ "$RC" -eq 1 ] && [ ! -s "$LOG" ] && [ -z "$(ls -A "$C/out")" ] && echo 0 || echo 1)" "rc=$RC log: $(cat "$LOG")"
done
newcase ssh
relay sess1 marker10 ""
check SET-T35 "empty text exits 1, nothing written" "$([ "$RC" -eq 1 ] && [ ! -s "$LOG" ] && echo 0 || echo 1)" "rc=$RC"
: > "$C/empty.txt"
relay sess1 marker10 -f "$C/empty.txt"
check SET-T35 "empty file exits 1, nothing written" "$([ "$RC" -eq 1 ] && [ ! -s "$LOG" ] && echo 0 || echo 1)" "rc=$RC"
# config
for KEY in RELAY_SSH RELAY_DROP RELAY_SEND; do
  newcase ssh
  grep -v "^$KEY=" "$ENVF" > "$ENVF.new"; mv "$ENVF.new" "$ENVF"
  relay sess1 markerk "x"
  check SET-T35 "missing $KEY = exit 1 naming the key" "$([ "$RC" -eq 1 ] && printf '%s' "$OUT" | grep -q "$KEY" && [ ! -s "$LOG" ] && echo 0 || echo 1)" "rc=$RC out=$OUT"
done
newcase ssh
rm -f "$ENVF"
relay sess1 markerk "x"
check SET-T35 "missing env file = exit 1, nothing sent" "$([ "$RC" -eq 1 ] && [ ! -s "$LOG" ] && echo 0 || echo 1)" "rc=$RC out=$OUT"

if [ "$BAD" -eq 0 ]; then echo "ALL OK"; exit 0; else echo "FAILED $BAD"; exit 1; fi

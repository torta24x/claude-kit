#!/bin/bash
# BUS-T5-root: dry check of tests/live/bus-t5.sh with stubs (no claude, no real tmux, no real relay).
# The script must poll only the A+B root (project folders of session A and B), never all of
# ~/.claude/projects. Stub BUS_BIN logs each --root and answers "native" by root.
# Output: "ok BUS-T5-root what" / "NOT OK BUS-T5-root what"; exit 1 on any failure.
# BUS_T5_SCRIPT replaces the script path. Runs only with the 1-minute load under 24 (the script checks it).
HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="${BUS_T5_SCRIPT:-$HERE/live/bus-t5.sh}"
T="$(mktemp -d "${TMPDIR:-/tmp}/bus-t5-root.XXXXXX")"
trap 'rm -rf "$T"' EXIT
BAD=0
pass() { echo "ok     BUS-T5-root $1"; }
fail() { echo "NOT OK BUS-T5-root $1 | $2"; BAD=$((BAD + 1)); }

bash -n "$SCRIPT" && pass "bash -n" || fail "bash -n" "$SCRIPT"

mkdir -p "$T/bin"
cat > "$T/bin/tmux" <<'EOF'
#!/bin/bash
case "$1" in
  capture-pane) printf '%s\n' "────────────────────────" "❯ " "────────────────────────";;
esac
exit 0
EOF
cat > "$T/bin/relay" <<'EOF'
#!/bin/bash
exit 0
EOF
cat > "$T/bin/msg-share" <<'EOF'
#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
root = a[a.index("--root") + 1] if "--root" in a else ""
with open(os.environ["STUB_LOG"], "a") as f:
    f.write(root + "\n")
glob_root = os.path.join(os.environ["HOME"], ".claude", "projects")
n = int(os.environ["STUB_GLOBAL"] if os.path.realpath(root) == os.path.realpath(glob_root) else os.environ["STUB_AB"])
print(json.dumps({"native": n}))
EOF
chmod +x "$T/bin/tmux" "$T/bin/relay" "$T/bin/msg-share"

runcase() { # name global_native ab_native; sets RC, C, LOGF
  C="$T/$1"; LOGF="$C/bin.log"
  mkdir -p "$C/home/.claude/projects" "$C/root"; : > "$LOGF"
  local dir="$C/root/dir"
  local pa="$C/home/.claude/projects/$(printf '%s' "$dir/a" | sed 's|[/.]|-|g')"
  mkdir -p "$pa"
  printf '%s\n' '{"type":"user","origin":"cross-session-message","text":"ACK"}' > "$pa/s.jsonl"
  HOME="$C/home" STUB_LOG="$LOGF" STUB_GLOBAL="$2" STUB_AB="$3" \
    BUS_BIN="$T/bin/msg-share" BUS_TMUX="$T/bin/tmux" RELAY_SH="$T/bin/relay" \
    BUS_DIR="$dir" BUS_WAIT=5 bash "$SCRIPT" "$C/root" > "$C/out.txt" 2>&1
  RC=$?
}
global_polled() { grep -qx "$C/home/.claude/projects" "$LOGF"; }

# global root native 2, A+B root native 0: must not pass, and the global root is never read
runcase global-only 2 0
[ -s "$LOGF" ] && pass "script polled (not stopped early)" \
  || fail "script polled (not stopped early)" "$(tail -n 1 "$C/out.txt")"
[ "$RC" -ne 0 ] && pass "global native 2, A+B 0: not pass (rc $RC)" || fail "global native 2, A+B 0: not pass" "rc 0"
global_polled && fail "global root never polled" "bin called with --root $C/home/.claude/projects" \
  || pass "global root never polled"

# global root native 0, A+B root native 2: pass, on the A+B root only
runcase ab-only 0 2
[ "$RC" -eq 0 ] && pass "A+B native 2: pass" || fail "A+B native 2: pass" "rc $RC: $(tail -n 1 "$C/out.txt")"
global_polled && fail "A+B pass uses no global poll" "global root polled" || pass "A+B pass uses no global poll"
[ "$(sort -u "$LOGF" | wc -l)" -eq 1 ] && pass "one root for poll and final check" \
  || fail "one root for poll and final check" "$(sort -u "$LOGF" | tr '\n' ' ')"

[ "$BAD" -eq 0 ] || exit 1
exit 0

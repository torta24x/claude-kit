#!/usr/bin/env bash
# Tests for: bash install.sh machine renders __NAME__ tokens from overlay.env, and README lists the hook entries
#   (IM-T1..T6; seam: the files that land in a fake HOME, and the README JSON block). Never touches the real ~/.claude.
K="$(cd "$(dirname "$0")/.." && pwd)"; pass=0; fail=0
ok(){ if eval "$2"; then pass=$((pass+1)); echo "PASS $1"; else fail=$((fail+1)); echo "FAIL $1"; fi; }
KEYS="OPS_DIR BUILD_HOST BUILD_HOST_IP LAPTOP_HOST PRODUCT_REPO DESK_URL TICKET_EXCEPTIONS COMPANY_ROOTS"
box(){ M="$(mktemp -d /tmp/kit-test.XXXX)"; mkdir -p "$M/home/.config/kit-sync" "$M/kit"
  cp -R "$K/install.sh" "$K/global" "$K/hooks" "$K/skills" "$K/tools" "$M/kit/"; }
raw(){ grep -rlE "__($(echo $KEYS HOME | tr ' ' '|'))__" "$M/home/.claude" 2>/dev/null; }
# IM-T1: a full overlay: tokens become the values, no render-key token lands in ~/.claude
box; for k in $KEYS; do echo "$k=v-$k"; done > "$M/home/.config/kit-sync/overlay.env"
echo 'OPS_DIR=/srv/fake-ops' >> "$M/home/.config/kit-sync/overlay.env"
before=$(cd "$M/kit" && find . -type f -exec cksum {} + | sort)
out=$(HOME="$M/home" bash "$M/kit/install.sh" machine 2>&1)
ok IM-T1a 'grep -q "/srv/fake-ops/scratch" "$M/home/.claude/hooks/careful-scratch.py"'
ok IM-T1b 'grep -q "v-DESK_URL" "$M/home/.claude/skills/hem-fable-chain/SKILL.md"'
ok IM-T1c '[ -z "$(raw)" ]'
ok IM-T1d '! printf "%s" "$out" | grep -q "^HOLD "'
# IM-T2: the kit source is not changed by the render
ok IM-T2 '[ "$before" = "$(cd "$M/kit" && find . -type f -exec cksum {} + | sort)" ]'
# IM-T3: hooks keep their run bit
ok IM-T3 '[ -x "$M/home/.claude/hooks/mutant-check.sh" ] || [ ! -x "$M/kit/hooks/mutant-check.sh" ]'
rm -rf "$M"
# IM-T4: a missing key: that file stays out, HOLD names file and key, no literal token in ~/.claude
box; for k in $KEYS; do [ $k = OPS_DIR ] || echo "$k=v-$k"; done > "$M/home/.config/kit-sync/overlay.env"
out=$(HOME="$M/home" bash "$M/kit/install.sh" machine 2>&1)
ok IM-T4a '[ ! -e "$M/home/.claude/hooks/careful-scratch.py" ]'
ok IM-T4b 'printf "%s" "$out" | grep -q "HOLD hooks/careful-scratch.py: missing key OPS_DIR"'
ok IM-T4c '[ -z "$(raw)" ]'
ok IM-T4d '[ -f "$M/home/.claude/hooks/git-guard.py" ]'
# IM-T5: a held file that is already installed keeps its old copy
printf 'old copy\n' > "$M/home/.claude/hooks/careful-scratch.py"
HOME="$M/home" bash "$M/kit/install.sh" machine >/dev/null 2>&1
ok IM-T5 'grep -q "old copy" "$M/home/.claude/hooks/careful-scratch.py"'
rm -rf "$M"
# IM-T6: README step 3 gives a valid JSON block with event, matcher and command for each kit hook
ok IM-T6 'python3 - "$K/README.md" <<'"'"'PY'"'"'
import json, re, sys
t = open(sys.argv[1]).read()
sec = t.split("### Set up a machine", 1)[1].split("\n### ", 1)[0]
blocks = re.findall(r"```json\n(.*?)```", sec, re.S)
assert blocks, "no json block"
h = json.loads(blocks[0])["hooks"]
want = {("PreToolUse", "Bash", "git-guard.py"), ("PreToolUse", "Bash", "careful-scratch.py"),
        ("PreToolUse", "Agent", "agent-chain-guard.py"), ("Stop", None, "mutant-check.sh")}
got = set()
for ev, groups in h.items():
    for g in groups:
        for x in g["hooks"]:
            assert x["type"] == "command"
            got.add((ev, g.get("matcher"), x["command"].rsplit("/", 1)[-1]))
assert want <= got, (want - got)
PY'
echo "pass=$pass fail=$fail"; [ $fail = 0 ]

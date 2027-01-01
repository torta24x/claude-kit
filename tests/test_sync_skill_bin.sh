#!/usr/bin/env bash
# SKB-T1..T6: sync.sh copies bin/, tests/ and config.json of hem-* skills.
# SYNC_SH = the sync.sh under test (default: the kit file). Red proof: SYNC_SH=<kit-before>/sync.sh.
# Runs on a temp kit with a fake HOME, so the real ~/.claude, kit and repos stay as they are.
set -uo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
SYNC_SH="${SYNC_SH:-$SRC/sync.sh}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
H="$T/home"; C="$H/.claude"; K="$T/kit"
mkdir -p "$C/hooks" "$K"
cp "$SYNC_SH" "$K/sync.sh"

# Skill with bin/, tests/ (nested), config.json, a .md and .bak files.
S="$C/skills/hem-slice-pr"
mkdir -p "$S/bin" "$S/tests/fixtures"
printf '# demo\n' > "$S/SKILL.md"
printf 'old\n' > "$S/SKILL.md.bak1"
printf '#!/usr/bin/env node\nconsole.log(1)\n' > "$S/bin/tool.mjs"; chmod +x "$S/bin/tool.mjs"
printf 'stale\n' > "$S/bin/tool.mjs.bak2"
printf 'echo t\n' > "$S/tests/test_demo.sh"
printf 'line\n' > "$S/tests/fixtures/p01.txt"
printf '{"on":true}\n' > "$S/config.json"
# Skill with only a .md: no bin/, tests/ or config.json may appear.
P="$C/skills/hem-portfolio"; mkdir -p "$P"; printf '# plain\n' > "$P/SKILL.md"
# Non hem-* skill: never copied.
mkdir -p "$C/skills/other/bin"; printf 'x\n' > "$C/skills/other/bin/x.sh"

pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }

out="$(HOME="$H" bash "$K/sync.sh" 2>&1)"; rc=$?
D="$K/skills/hem-slice-pr"

ok SKB-T1-bin-copied 'cmp -s "$S/bin/tool.mjs" "$D/bin/tool.mjs" && [ -x "$D/bin/tool.mjs" ]'
ok SKB-T2-tests-copied 'cmp -s "$S/tests/test_demo.sh" "$D/tests/test_demo.sh" && cmp -s "$S/tests/fixtures/p01.txt" "$D/tests/fixtures/p01.txt"'
ok SKB-T3-config-copied 'cmp -s "$S/config.json" "$D/config.json"'
ok SKB-T4-md-kept-bak-removed '[ $rc -eq 0 ] && cmp -s "$S/SKILL.md" "$D/SKILL.md" && [ -z "$(find "$K/skills" -name "*.bak*")" ]'
ok SKB-T5-plain-skill-only-md '[ -f "$K/skills/hem-portfolio/SKILL.md" ] && [ ! -e "$K/skills/hem-portfolio/bin" ] && [ ! -e "$K/skills/hem-portfolio/tests" ] && [ ! -e "$K/skills/hem-portfolio/config.json" ] && [ ! -e "$K/skills/other" ]'

# Second run: an edited bin file reaches the kit.
printf 'console.log(2)\n' > "$S/bin/tool.mjs"
HOME="$H" bash "$K/sync.sh" >/dev/null 2>&1; rc2=$?
ok SKB-T6-rerun-refreshes '[ $rc2 -eq 0 ] && cmp -s "$S/bin/tool.mjs" "$D/bin/tool.mjs"'

echo "pass $pass fail $fail"; [ $fail -eq 0 ]

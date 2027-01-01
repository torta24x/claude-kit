#!/usr/bin/env bash
# Tests for: bash install.sh repo and machine   (IR-T1..T5; seam: the files that land)
K="$(cd "$(dirname "$0")/.." && pwd)"; pass=0; fail=0
ok(){ if eval "$2"; then pass=$((pass+1)); echo "PASS $1"; else fail=$((fail+1)); echo "FAIL $1"; fi; }
new(){ d="$(mktemp -d /tmp/kit-test.XXXX)"; printf '# My repo\n\n- own rule\n' > "$d/CLAUDE.md"; echo "$d"; }
# IR-T1: an existing CLAUDE.md gets the pointer block; its own text stays
R=$(new); bash "$K/install.sh" repo "$R" >/dev/null
ok IR-T1 'grep -q "docs/standards/artifact-pages.md" "$R/CLAUDE.md" && grep -q "own rule" "$R/CLAUDE.md"'
# IR-T2: the rule file is copied into the repo, same bytes as the kit copy
ok IR-T2 'cmp -s "$K/global/artifact-pages.md" "$R/docs/standards/artifact-pages.md"'
# IR-T3: a second run does not add the block twice
bash "$K/install.sh" repo "$R" >/dev/null
ok IR-T3 '[ "$(grep -c "claude-kit standards" "$R/CLAUDE.md")" = 1 ]'
# IR-T4: no stray CLAUDE.starter.md (nothing loads it)
ok IR-T4 '[ ! -f "$R/CLAUDE.starter.md" ]'
# IR-T5: machine install keeps ~/.claude/CLAUDE.md, seeds it from the template only when absent
M="$(mktemp -d /tmp/kit-test.XXXX)"; mkdir -p "$M/home/.claude" "$M/kit"
cp -R "$K/install.sh" "$K/global" "$K/hooks" "$K/skills" "$K/tools" "$M/kit/"
# setup (KIT-T39): machine install now renders from overlay.env and holds files with a missing key
mkdir -p "$M/home/.config/kit-sync"; printf 'OPS_DIR=/srv/ops\n' > "$M/home/.config/kit-sync/overlay.env"
printf 'template rule\n' > "$M/kit/global/CLAUDE.template.md"
printf 'my private rules\n' > "$M/home/.claude/CLAUDE.md"
HOME="$M/home" bash "$M/kit/install.sh" machine >/dev/null 2>&1
ok IR-T5a 'grep -q "my private rules" "$M/home/.claude/CLAUDE.md" && [ ! -e "$M/home/.claude/CLAUDE.template.md" ]'
rm -f "$M/home/.claude/CLAUDE.md"
HOME="$M/home" bash "$M/kit/install.sh" machine >/dev/null 2>&1
ok IR-T5b 'grep -q "template rule" "$M/home/.claude/CLAUDE.md"'
ok IR-T5c '[ -f "$M/home/.claude/artifact-pages.md" ] && [ -d "$M/home/.claude/skills" ]'
rm -rf "$M"
echo "pass=$pass fail=$fail"; [ $fail = 0 ]

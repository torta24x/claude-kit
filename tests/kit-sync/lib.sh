#!/usr/bin/env bash
# Shared helpers for the kit-sync tests. Every path lives in a temp sandbox.
TDIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
KIT=${KIT_SYNC_BIN:-$TDIR/../../bin/kit-sync.sh}
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.invalid
export GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.invalid
unset XDG_CONFIG_HOME GH_CONFIG_DIR KIT_SYNC_OVERLAY KIT_SYNC_CRONTAB

fail() { echo "$TID FAIL: $*"; exit 1; }
pass() { echo "$TID PASS"; }

guard() {
  case "${HOME:-}" in "$SB"/*) ;; *) echo "$TID FAIL: HOME escapes sandbox"; exit 1;; esac
}
cleanup_sb() {
  case "${SB:-}" in "${TMPDIR:-/tmp}"/kitsync.*) rm -rf "$SB";; esac
}

shaf() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
txt() { mkdir -p "$(dirname "$1")"; printf '%s\n' "$2" > "$1"; }
same_text() { cmp -s "$1" <(printf '%s\n' "$2"); }
snap() { find "$@" -type f 2>/dev/null | LC_ALL=C sort | while IFS= read -r f; do printf '%s %s\n' "$f" "$(cksum < "$f")"; done; }

mk_remote() { # name
  git init -q --bare "$SB/$1.git"
  git -C "$SB/$1.git" symbolic-ref HEAD refs/heads/main
  git init -q "$SB/$1work"
  git -C "$SB/$1work" symbolic-ref HEAD refs/heads/main
  git -C "$SB/$1work" remote add origin "$SB/$1.git"
}
commit_push() { # work-name msg
  git -C "$SB/$1work" add -A
  git -C "$SB/$1work" commit -q -m "$2"
  git -C "$SB/$1work" push -q origin main
}
push_kit() { txt "$SB/kitwork/$1" "$2"; commit_push kit "change $1"; }
push_atlas() { txt "$SB/atlaswork/$1" "$2"; commit_push atlas "change $1"; }
rm_kit() { git -C "$SB/kitwork" rm -q -r "$1"; commit_push kit "remove $1"; }

write_test_ok() { # python body line for the hook test
  mkdir -p "$SB/kitwork/hooks/tests"
  cat > "$SB/kitwork/hooks/tests/test_ok.py" <<PY
import os, unittest
class T(unittest.TestCase):
    def test_a(self):
        p = os.environ.get("KS_COUNTER")
        if p:
            open(p, "a").write("x\n")
        $1
PY
}

mk_sandbox() {
  SB=$(mktemp -d "${TMPDIR:-/tmp}/kitsync.XXXXXX")
  trap cleanup_sb EXIT
  export HOME=$SB/home
  mkdir -p "$HOME"
  export KIT_SYNC_REMOTE_KIT=$SB/kit.git KIT_SYNC_REMOTE_ATLAS=$SB/atlas.git
  export KIT_SYNC_REPOS=$SB/repos.txt KIT_SYNC_HOST=testhost
  H=$HOME/.claude
  guard
  mk_remote kit
  mk_remote atlas
  txt "$SB/kitwork/skills/hem-slice-pr/SKILL.md" "demo v1"
  txt "$SB/kitwork/skills/hem-slice-pr/bin/run.sh" "#!/bin/sh"
  chmod +x "$SB/kitwork/skills/hem-slice-pr/bin/run.sh"
  txt "$SB/kitwork/skills/other-skill/SKILL.md" "other v1"
  txt "$SB/kitwork/hooks/guard.py" "print(1)"
  txt "$SB/kitwork/hooks/chain-flow" "upstream flow"
  txt "$SB/kitwork/hooks/state.json" "{}"
  txt "$SB/kitwork/hooks/tests/fix.json" "{}"
  write_test_ok "self.assertTrue(True)"
  commit_push kit seed
  txt "$SB/atlaswork/ATLAS.md" "atlas v1"
  txt "$SB/atlaswork/team-dev.md" "team v1"
  txt "$SB/atlaswork/README.md" "readme"
  commit_push atlas seed
  REPOA=$SB/repoA; REPOB=$SB/repoB
  git init -q "$REPOA"
  txt "$REPOA/.claude/skills/project-skill/SKILL.md" "project v1"
  mkdir -p "$REPOB"
  printf '%s\n%s\n' "$REPOA" "$REPOB" > "$KIT_SYNC_REPOS"
  STATE=$HOME/.local/state/kit-sync
  MANIFEST=$STATE/manifest.tsv
}

run() { OUT=$(cd "$SB" && bash "$KIT" "$@" 2>&1 </dev/null); RC=$?; LAST=$(printf '%s\n' "$OUT" | tail -n 1); guard; }
has() { case $OUT in *"$1"*) ;; *) fail "output lacks: $1";; esac; }
hasnot() { case $OUT in *"$1"*) fail "output has: $1";; esac; }
mrow() { awk -F'\t' -v p="$1" '$1==p{print $2}' "$MANIFEST" 2>/dev/null; }
count_lines() { printf '%s\n' "$OUT" | grep -c "$1"; }

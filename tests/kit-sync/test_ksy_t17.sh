#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T17
mk_sandbox
run
push_kit skills/hem-slice-pr/newf.md "v"
mkdir -p "$H/skills/hem-slice-pr/newf.md"; echo mine > "$H/skills/hem-slice-pr/newf.md/keep"
run
has "CONFLICT $H/skills/hem-slice-pr/newf.md (not a file)"
hasnot "UPDATED $H/skills/hem-slice-pr/newf.md"
[ -d "$H/skills/hem-slice-pr/newf.md" ] || fail "dir gone"
[ "$(ls -A "$H/skills/hem-slice-pr/newf.md")" = keep ] || fail "dir content changed: $(ls -A "$H/skills/hem-slice-pr/newf.md")"
[ -z "$(mrow "$H/skills/hem-slice-pr/newf.md")" ] || fail "manifest has a sha for a dir"
pass

#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T24
mk_sandbox
txt "$SB/kitwork/hooks/a.py" "import helper"; txt "$SB/kitwork/hooks/helper.py" "X=1"; txt "$SB/kitwork/hooks/b.py" "b1"
commit_push kit two
run
txt "$SB/kitwork/hooks/a.py" "a2 no helper"; txt "$SB/kitwork/hooks/b.py" "b2"; git -C "$SB/kitwork" rm -q hooks/helper.py; commit_push kit v2
echo mine > "$H/hooks/b.py"
run
has "HOOKS-HELD"
has "CONFLICT $H/hooks/helper.py (hook set held)"
same_text "$H/hooks/helper.py" "X=1" || fail "helper removed"
same_text "$H/hooks/a.py" "import helper" || fail "a changed"
same_text "$H/hooks/b.py" "mine" || fail "b changed"
hasnot "REMOVED"
pass

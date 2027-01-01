#!/bin/bash
# Stop hook: warns when a changed file still carries a mutation-check marker. Warns, never blocks.
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0
hits=$(git diff --name-only -z --diff-filter=M 2>/dev/null | xargs -0 grep -lE '(//|#) *MUTANT\b' 2>/dev/null | head -5)
[ -n "$hits" ] || exit 0
python3 -c 'import json,sys; print(json.dumps({"systemMessage": "Leftover MUTANT marker in: " + sys.argv[1].replace("\n", ", ")}))' "$hits"

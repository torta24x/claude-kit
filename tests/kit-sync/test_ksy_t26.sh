#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
TID=KSY-T26
if grep -nw eval "$KIT" | grep -v '^[0-9]*:[[:space:]]*#' | grep -q .; then fail "script contains eval"; fi
pass

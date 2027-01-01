#!/usr/bin/env bash
# Put the kit into use.
#   bash install.sh repo <path>    new repo: CLAUDE.md starter + docs/artifact-page template
#   bash install.sh grid <path>    copy the shared background grid (grid/grid.css) into <path>/docs/standards
#   bash install.sh machine        new machine or account: global rules, hooks, skills into ~/.claude
#                                  (~/.claude/CLAUDE.md is seeded from global/CLAUDE.template.md only when absent)
set -euo pipefail
K="$(cd "$(dirname "$0")" && pwd)"
case "${1:-}" in
  repo)
    R="${2:?give the repo path}"; mkdir -p "$R/docs/artifact-page" "$R/docs/standards"
    [ -f "$R/CLAUDE.md" ] || { cp "$K/repo-starter/CLAUDE.md" "$R/CLAUDE.md"; echo "new $R/CLAUDE.md: fill the __PLACEHOLDERS__"; }
    # repo copies, so cloud sessions (no ~/.claude) see the rules too
    cp "$K/global/artifact-pages.md" "$R/docs/standards/artifact-pages.md"
    cp "$K/artifact-page/template.html" "$R/docs/artifact-page/template.html"
    cp "$K/grid/grid.css" "$R/docs/standards/grid.css"
    if ! grep -q "claude-kit standards" "$R/CLAUDE.md"; then
      printf '\n%s\n%s\n%s\n%s\n' \
        "## Pages and artifacts (claude-kit standards)" \
        "- Before you make an artifact, document or report page: read docs/standards/artifact-pages.md." \
        "- Start from docs/artifact-page/template.html. Keep only the parts the page needs." \
        "- Copies of ~/.claude/artifact-pages.md; claude-kit install.sh repo refreshes them." >> "$R/CLAUDE.md"
    fi
    echo "done: $R";;
  grid)
    R="${2:?give the repo path}"; mkdir -p "$R/docs/standards"
    cp "$K/grid/grid.css" "$R/docs/standards/grid.css"; echo "done: $R/docs/standards/grid.css";;
  machine)
    C="$HOME/.claude"; S="$(date +%Y%m%d-%H%M)"; mkdir -p "$C/hooks" "$C/skills"
    # render __NAME__ tokens from overlay.env (as kit-sync does); a file with a missing key is held, never
    # written with a literal token. Keys: PLACEHOLDERS.md.
    O="$HOME/.config/kit-sync/overlay.env"; [ -f "$O" ] || { echo "NOTE no overlay.env at $O"; O=/dev/null; }
    KEYS="HOME OPS_DIR BUILD_HOST BUILD_HOST_IP LAPTOP_HOST PRODUCT_REPO DESK_URL TICKET_EXCEPTIONS COMPANY_ROOTS"
    T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; HELD=0
    for d in global hooks skills; do python3 "$K/tools/render-placeholders" "$O" "$K/$d" "$T/$d"; done
    put() { # rel dst [backup]: copy the rendered file unless a render key is still raw
      local k; for k in $KEYS; do
        if grep -q "__${k}__" "$T/$1"; then echo "HOLD $1: missing key $k"; HELD=$((HELD+1)); return; fi
      done
      mkdir -p "$(dirname "$2")"; [ -n "${3:-}" ] && [ -f "$2" ] && cp "$2" "$2.bak-$S"; cp -p "$T/$1" "$2"
    }
    for f in "$T"/global/*.md; do
      n="$(basename "$f")"; [ "$n" = "CLAUDE.template.md" ] && continue; put "global/$n" "$C/$n" bak
    done
    # CLAUDE.md is yours: seed it from the template only when it is absent, never overwrite it
    if [ ! -f "$C/CLAUDE.md" ] && [ -f "$T/global/CLAUDE.template.md" ]; then
      put global/CLAUDE.template.md "$C/CLAUDE.md"
      [ -f "$C/CLAUDE.md" ] && echo "new $C/CLAUDE.md from the template: fill the __PLACEHOLDERS__"
    fi
    for f in "$T"/hooks/*; do [ -f "$f" ] && put "hooks/$(basename "$f")" "$C/hooks/$(basename "$f")"; done
    while IFS= read -r f; do put "${f#"$T"/}" "$C/${f#"$T"/}"; done < <(find "$T/skills" -type f)
    [ $HELD = 0 ] || echo "held: $HELD file(s); add the keys to $O and run again"
    echo "done: backups end in .bak-$S. Hooks also need settings.json entries (see README).";;
  *) echo "usage: bash install.sh repo <path> | grid <path> | machine"; exit 1;;
esac

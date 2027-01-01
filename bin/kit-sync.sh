#!/usr/bin/env bash
# kit-sync: pull the kit and atlas repos into ~/.claude and each listed repo's .claude/skills.
# A locally changed file is kept and reported as CONFLICT. Run hourly by cron (see --install).
# The whole program sits in functions; main runs on the last line, so a file replaced by the
# fetch mid-run cannot change the running code.
set -u

KS_TAG="# kit-sync"
RENDER_KEYS="HOME OPS_DIR BUILD_HOST BUILD_HOST_IP LAPTOP_HOST PRODUCT_REPO DESK_URL TICKET_EXCEPTIONS COMPANY_ROOTS"

ks_init() {
  CLAUDE="$HOME/.claude"
  CACHE="$HOME/.cache/kit-sync"
  CL_KIT="$CACHE/claude-kit"; CL_ATLAS="$CACHE/atlas"; STAGE="$CACHE/render"
  STATE="$HOME/.local/state/kit-sync"
  MANIFEST="$STATE/manifest.tsv"; LOG="$STATE/log"; LOCK="$STATE/lock"; GATEFILE="$STATE/hookgate"
  REPOS_FILE="${KIT_SYNC_REPOS:-$HOME/.config/kit-sync/repos.txt}"
  OVERLAY="${KIT_SYNC_OVERLAY:-$HOME/.config/kit-sync/overlay.env}"
  REMOTE_KIT="${KIT_SYNC_REMOTE_KIT:-https://github.com/torta24x/claude-kit.git}"
  REMOTE_ATLAS="${KIT_SYNC_REMOTE_ATLAS:-https://github.com/torta24x/atlas.git}"
  export GH_CONFIG_DIR="$HOME/.config/gh-torta24x"
  export GIT_TERMINAL_PROMPT=0
  shopt -u patsub_replacement 2>/dev/null
  if command -v sha256sum >/dev/null 2>&1; then SHA_CMD="sha256sum"; else SHA_CMD="shasum -a 256"; fi
  UPD=0; CONF=0; HELD=0; SAME=0; ERRS=0; HOOKS=none; GATE=""; KIT_COMMIT=""
  REPO_DIRS=(); TG_CLASS=(); TG_PATH=(); TG_ROOT=(); TGN=0
  OK_KIT=0; OK_ATLAS=0; LOCKDIR=0; WORK=""; AUTH=0
  LIBEXEC="$HOME/.local/libexec/kit-sync"
  PH_T=(); PH_SRC=(); PH_PERM=(); PH_ROW=(); PHN=0; HOOK_BAD=0
}

sha_of() { $SHA_CMD "$1" | cut -d' ' -f1; }
now_iso() { local z; z=$(date +%z); printf '%s%s:%s' "$(date +%Y-%m-%dT%H:%M:%S)" "${z:0:3}" "${z:3:2}"; }
ks_host() {
  local h
  if [ -n "${KIT_SYNC_HOST:-}" ]; then printf '%s' "$KIT_SYNC_HOST"; return; fi
  h=$(hostname 2>/dev/null | cut -d. -f1 | tr 'A-Z' 'a-z')
  [ "$(uname)" = Darwin ] && h=mac
  printf '%s' "$h"
}

emit() {
  local l="$*"
  [ "$DRY" = 1 ] && l="DRY $l"
  printf '%s\n' "$l"
  [ "$DRY" = 1 ] || printf '%s %s\n' "$TS" "$l" >> "$LOG"
}

kgit() {
  if [ "$AUTH" = 1 ]; then git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"
  else git "$@"; fi
}

run_timed() { # seconds outfile cmd... ; stdin closed, lock fd closed; rc 124 on timeout
  local secs=$1 out=$2 pid wd rc
  shift 2
  "$@" >"$out" 2>&1 </dev/null 9>&- &
  pid=$!
  ( i=0
    while [ $i -lt "$secs" ] && kill -0 $pid 2>/dev/null; do sleep 1; i=$((i+1)); done
    if kill -0 $pid 2>/dev/null; then
      : > "$out.timeout"
      command -v pkill >/dev/null 2>&1 && pkill -P $pid 2>/dev/null
      kill $pid 2>/dev/null
    fi
  ) >/dev/null 2>&1 </dev/null 9>&- &
  wd=$!
  wait $pid; rc=$?
  kill $wd 2>/dev/null; wait $wd 2>/dev/null
  if [ -f "$out.timeout" ]; then rm -f "$out.timeout"; return 124; fi
  return $rc
}

acquire_lock() {
  local op
  mkdir -p "$STATE" || return 1
  if [ -z "${KIT_SYNC_NO_FLOCK:-}" ] && command -v flock >/dev/null 2>&1; then
    exec 9>"$LOCK" || return 1
    flock -n 9 || return 1
    return 0
  fi
  if mkdir "$LOCK.d" 2>/dev/null; then echo $$ > "$LOCK.d/pid"; LOCKDIR=1; return 0; fi
  op=$(cat "$LOCK.d/pid" 2>/dev/null)
  if [ -n "$op" ]; then
    kill -0 "$op" 2>/dev/null && return 1     # live owner keeps the lock
  elif [ -z "$(find "$LOCK.d" -maxdepth 0 -mmin +60 2>/dev/null)" ]; then
    return 1                                  # owner has not written its pid yet
  fi
  [ "${KIT_SYNC_TEST:-}" = 1 ] && [ -n "${KIT_SYNC_TEST_OWNER_PID:-}" ] && echo "$KIT_SYNC_TEST_OWNER_PID" > "$LOCK.d/pid"
  # dead or unknown old owner: the rename is atomic, only one waiter wins it
  if mv "$LOCK.d" "$LOCK.dead.$$" 2>/dev/null; then
    if [ "$(cat "$LOCK.dead.$$/pid" 2>/dev/null)" != "$op" ]; then # the owner changed: give it back
      mv "$LOCK.dead.$$" "$LOCK.d" 2>/dev/null || rm -rf "$LOCK.dead.$$"
      return 1
    fi
    rm -rf "$LOCK.dead.$$"
    if mkdir "$LOCK.d" 2>/dev/null; then echo $$ > "$LOCK.d/pid"; LOCKDIR=1; return 0; fi
  fi
  return 1
}

cleanup() {
  [ "$LOCKDIR" = 1 ] && rm -rf "$LOCK.d"
  [ -n "$WORK" ] && [ -d "$WORK" ] && rm -rf "$WORK"
  return 0
}

is_excluded() { # <relpath from the repo root>
  local p=${1#hooks/} b
  b=${p##*/}
  case $p in tests/*) return 0;; esac
  case $b in chain-flow|chain-flow-until|chain-no-fable|chain-ledger.json|chain-namespaces.json) return 0;; esac
  case $b in *.log|*.lock|*.json|*.bak*|*.pyc|.DS_Store) return 0;; esac
  case $p in __pycache__/*|*/__pycache__/*) return 0;; esac
  return 1
}

load_overlay() {
  local l key val perm
  if [ ! -f "$OVERLAY" ]; then
    emit "NOTE no overlay.env"
  else
    perm=$(ls -ld "$OVERLAY" | cut -c1-10)
    case ${perm:4:6} in ------) ;; *) emit "WARN overlay.env mode $perm";; esac
    while IFS= read -r l || [ -n "$l" ]; do
      l=${l%$'\r'}
      case $l in "#"*|"") continue;; esac
      key=${l%%=*}; val=${l#*=}
      [ "$key" = "$l" ] && continue
      case " $RENDER_KEYS " in *" $key "*) ;; *) continue;; esac
      case $val in \"*\") if [ ${#val} -ge 2 ]; then val=${val#\"}; val=${val%\"}; fi;; esac
      [ -n "$val" ] || continue
      printf -v "OV_$key" '%s' "$val"
      printf -v "OVS_$key" '%s' 1
    done < "$OVERLAY"
  fi
  if [ -z "${OVS_HOME:-}" ]; then OV_HOME=$HOME; OVS_HOME=1; fi
}

render_file() { # src dst ; sets HOLD_KEY
  local content k name val
  HOLD_KEY=""
  mkdir -p "$(dirname "$2")"
  if ! tr -d '\0' < "$1" | cmp -s - "$1"; then cp "$1" "$2"; return; fi
  content=$(cat "$1"; printf x); content=${content%x}
  for k in $RENDER_KEYS; do
    name=OVS_$k
    case $content in
      *"__${k}__"*)
        if [ -n "${!name:-}" ]; then
          name=OV_$k; val=${!name}
          content=${content//"__${k}__"/"$val"}
        elif [ -z "$HOLD_KEY" ]; then HOLD_KEY=$k; fi;;
    esac
  done
  printf '%s' "$content" > "$2"
}

read_repos() {
  local l rest
  if [ ! -f "$REPOS_FILE" ]; then emit "NOTE no repos.txt"; return 0; fi
  while IFS= read -r l || [ -n "$l" ]; do
    l=${l%$'\r'}
    l=${l%"${l##*[![:space:]]}"}
    case $l in
      "# skip "*) rest=${l#"# skip "}; emit "SKIP $rest"; continue;;
      "#"*|"") continue;;
    esac
    case $l in "~"|"~/"*) l="$HOME${l#"~"}";; esac
    if [ ! -d "$l" ]; then emit "SKIP $l: not found"; continue; fi
    REPO_DIRS+=("$l")
  done < "$REPOS_FILE"
}

prep_repos() {
  local i=0 r ex
  [ "$DRY" = 1 ] && return 0
  [ -n "$ONLY" ] && return 0
  while [ $i -lt ${#REPO_DIRS[@]} ]; do
    r=${REPO_DIRS[$i]}; i=$((i+1))
    mkdir -p "$r/.claude/skills"
    if [ -e "$r/.git" ]; then
      ex=$(git -C "$r" rev-parse --git-path info/exclude 2>/dev/null) || continue
      case $ex in /*) ;; *) ex="$r/$ex";; esac
      mkdir -p "$(dirname "$ex")"
      grep -Fxq '.claude/skills/hem-*/' "$ex" 2>/dev/null || printf '%s\n' '.claude/skills/hem-*/' >> "$ex"
    fi
  done
}

fetch_source() { # name url dir
  local name=$1 url=$2 dir=$3 err first
  case $url in http://*|https://*) AUTH=1;; *) AUTH=0;; esac
  mkdir -p "$(dirname "$dir")"
  local to=${KIT_SYNC_FETCH_TIMEOUT:-300} of rc
  of=$(mktemp "${TMPDIR:-/tmp}/kitsync-fetch.XXXXXX")
  if [ -d "$dir/.git" ]; then
    kgit -C "$dir" remote set-url origin "$url" >/dev/null 2>&1
    run_timed "$to" "$of" kgit -C "$dir" -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=60 fetch -q origin main; rc=$?
    [ $rc -eq 0 ] && { run_timed "$to" "$of" kgit -C "$dir" reset -q --hard origin/main; rc=$?; }
  else
    run_timed "$to" "$of" kgit -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=60 clone -q -b main "$url" "$dir"; rc=$?
  fi
  err=$(cat "$of" 2>/dev/null); rm -f "$of" "$of.timeout"
  [ $rc -eq 124 ] && err="timeout after ${to}s"
  if [ $rc -ne 0 ]; then
    first=$(printf '%s\n' "$err" | head -n 1)
    emit "ERROR fetch $name: $first"
    ERRS=$((ERRS+1))
    return 1
  fi
  return 0
}

mark_seen() { printf '%s\n' "$1" >> "$WORK/seen"; }
add_row() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$CUR_SOURCE" "$CUR_REL" "$CUR_COMMIT" >> "$WORK/new.tsv"; }
keep_old_row() { [ -f "$MANIFEST" ] && awk -F'\t' -v p="$1" '$1==p' "$MANIFEST" >> "$WORK/new.tsv"; return 0; }
old_sha() { # prints manifest sha or none
  local s=""
  [ -f "$MANIFEST" ] && s=$(awk -F'\t' -v p="$1" '$1==p{print $2; exit}' "$MANIFEST")
  [ -n "$s" ] && printf '%s' "$s" || printf 'none'
}

path_has_symlink() { # target root
  local d
  [ -L "$1" ] && return 0
  d=$(dirname "$1")
  while [ "$d" != "$2" ] && [ "$d" != / ] && [ "$d" != . ]; do
    [ -L "$d" ] && return 0
    d=$(dirname "$d")
  done
  return 1
}

gate_hooks() {
  local short cached th pid wd to rc
  [ -n "$GATE" ] && return 0
  short=${KIT_COMMIT:0:7}
  cached=""
  [ -f "$GATEFILE" ] && cached=$(awk -F'\t' -v c="$KIT_COMMIT" '$1==c{r=$2} END{print r}' "$GATEFILE")
  case $cached in
    green) GATE=green; HOOKS=ok; return 0;;
    red) GATE=red; HOOKS=skipped; emit "HOOKS-SKIPPED red commit=$short"; return 0;;
  esac
  if [ ! -d "$CL_KIT/hooks/tests" ]; then
    GATE=red; HOOKS=skipped; emit "HOOKS-SKIPPED no hooks/tests commit=$short"; return 0
  fi
  if ! command -v python3 >/dev/null 2>&1; then
    GATE=red; HOOKS=skipped; emit "HOOKS-SKIPPED no python3 commit=$short"; return 0
  fi
  to=${KIT_SYNC_GATE_TIMEOUT:-600}
  th=$(mktemp -d "$STATE/gatehome.XXXXXX")
  ( cd "$CL_KIT" && HOME="$th" PYTHONDONTWRITEBYTECODE=1 exec python3 -m unittest discover -s hooks/tests -p 'test_*.py' ) >"$th/log" 2>&1 </dev/null 9>&- &
  pid=$!
  ( i=0
    while [ $i -lt "$to" ] && kill -0 $pid 2>/dev/null; do sleep 1; i=$((i+1)); done
    if kill -0 $pid 2>/dev/null; then : > "$th/timeout"; kill $pid 2>/dev/null; fi
  ) >/dev/null 2>&1 </dev/null 9>&- &
  wd=$!
  wait $pid; rc=$?
  wait $wd 2>/dev/null
  if [ -f "$th/timeout" ]; then
    GATE=red; HOOKS=skipped; emit "HOOKS-SKIPPED timeout commit=$short"
  elif [ $rc -eq 0 ] && ! grep -Eq '^Ran [1-9][0-9]* tests?' "$th/log" 2>/dev/null; then   #MUT-ZERO
    GATE=red; HOOKS=skipped; emit "HOOKS-SKIPPED no tests commit=$short"
  elif [ $rc -eq 0 ]; then
    GATE=green; HOOKS=ok
    [ "$DRY" = 1 ] || printf '%s\t%s\n' "$KIT_COMMIT" green >> "$GATEFILE"
  else
    GATE=red; HOOKS=skipped; emit "HOOKS-SKIPPED red commit=$short"
    [ "$DRY" = 1 ] || printf '%s\t%s\n' "$KIT_COMMIT" red >> "$GATEFILE"
  fi
  rm -rf "$th"
  return 0
}

hook_allowed() {
  gate_hooks
  [ "$GATE" = green ] #MUT-GATE
}

write_target() { # target class
  local t=$1 class=$2 d tmp perm=644
  if [ "$class" = hook ]; then
    hook_allowed || { keep_old_row "$t"; return 0; }
  fi
  [ "$CUR_MODE" = 100755 ] && perm=755
  if [ "$class" = hook ]; then # staged now, swapped as one set by flush_hooks
    PH_T[$PHN]=$t; PH_SRC[$PHN]=$SRCF; PH_PERM[$PHN]=$perm
    PH_ROW[$PHN]=$(printf '%s\t%s\t%s\t%s\t%s' "$t" "$CUR_U" "$CUR_SOURCE" "$CUR_REL" "$CUR_COMMIT")
    PHN=$((PHN+1)); return 0
  fi
  if [ "$DRY" != 1 ]; then
    d=$(dirname "$t"); tmp="$d/.kit-sync.$$.tmp"
    if [ -d "$t" ]; then emit "CONFLICT $t (not a file)"; CONF=$((CONF+1)); keep_old_row "$t"; return 0; fi
    if ! { mkdir -p "$d" && cp "$SRCF" "$tmp" && chmod "$perm" "$tmp" && mv -f "$tmp" "$t"; }; then
      rm -f "$tmp"
      emit "ERROR write $t"; ERRS=$((ERRS+1)); keep_old_row "$t"; return 0
    fi
  fi
  add_row "$t" "$CUR_U"
  emit "UPDATED $t"; UPD=$((UPD+1))
}

flush_hooks() {
  local i=0 d tmps=() bad=0 t
  [ $PHN -gt 0 ] || { HOOK_BAD=0; return 0; }
  if [ $HOOK_BAD -gt 0 ]; then bad=1; fi
  if [ $bad = 0 ] && [ "$DRY" != 1 ]; then
    while [ $i -lt $PHN ]; do
      t=${PH_T[$i]}; d=$(dirname "$t"); tmps[$i]="$d/.kit-sync.$$.h$i.tmp"
      if [ -d "$t" ] || ! { mkdir -p "$d" && cp "${PH_SRC[$i]}" "${tmps[$i]}" && chmod "${PH_PERM[$i]}" "${tmps[$i]}"; }; then
        emit "ERROR write $t"; ERRS=$((ERRS+1)); bad=1; break
      fi
      i=$((i+1))
    done
    if [ $bad = 1 ]; then i=0; while [ $i -lt $PHN ]; do rm -f "${tmps[$i]:-}"; i=$((i+1)); done; fi
  fi
  i=0
  if [ $bad = 1 ]; then
    emit "HOOKS-HELD old hook set kept"; HELD=$((HELD+1)); HOOKS=held
    while [ $i -lt $PHN ]; do keep_old_row "${PH_T[$i]}"; i=$((i+1)); done
  else
    while [ $i -lt $PHN ]; do
      if [ "$DRY" != 1 ] && ! mv -f "${tmps[$i]}" "${PH_T[$i]}"; then
        rm -f "${tmps[$i]}"; emit "ERROR write ${PH_T[$i]}"; ERRS=$((ERRS+1)); keep_old_row "${PH_T[$i]}"
      else
        printf '%s\n' "${PH_ROW[$i]}" >> "$WORK/new.tsv"; emit "UPDATED ${PH_T[$i]}"; UPD=$((UPD+1))
      fi
      i=$((i+1))
    done
  fi
  PHN=0; PH_T=(); PH_SRC=(); PH_PERM=(); PH_ROW=(); HOOK_BAD=0
}

do_conflict() { # target suffix
  [ "${CUR_CLASS:-}" = hook ] && HOOK_BAD=$((HOOK_BAD+1))
  emit "CONFLICT $1$2"; CONF=$((CONF+1)); keep_old_row "$1"
}

decide() { # target class root
  local t=$1 class=$2 root=$3 L M
  if [ -n "$ONLY" ] && [ "$ONLY" != "$t" ]; then return 0; fi
  mark_seen "$t"; ONLY_FOUND=1
  if path_has_symlink "$t" "$root"; then emit "SKIP symlink $t"; keep_old_row "$t"; return 0; fi
  CUR_CLASS=$class
  if [ -e "$t" ] && [ ! -f "$t" ]; then do_conflict "$t" " (not a file)"; return 0; fi
  if [ -f "$t" ]; then L=$(sha_of "$t"); else L=absent; fi
  M=$(old_sha "$t")
  if [ "$L" = "$CUR_U" ]; then add_row "$t" "$CUR_U"; SAME=$((SAME+1)); return 0; fi
  if [ "$FORCE" = 1 ]; then write_target "$t" "$class"; return 0; fi
  if [ "$M" = PIN ]; then keep_old_row "$t"; SAME=$((SAME+1)); return 0; fi
  if [ "$L" = absent ]; then
    if [ "$M" = none ]; then write_target "$t" "$class"; else do_conflict "$t" " (deleted locally)"; fi
  elif [ "$M" != none ] && [ "$L" = "$M" ]; then
    write_target "$t" "$class"
  else
    do_conflict "$t" ""   #MUT-CASE4
  fi
  return 0
}

add_tg() { TG_CLASS[$TGN]=$1; TG_PATH[$TGN]=$2; TG_ROOT[$TGN]=$3; TGN=$((TGN+1)); }

map_targets() { # source rel
  local n sn i
  TGN=0
  if [ "$1" = kit ]; then
    case $2 in
      skills/*/*)
        n=${2#skills/}; sn=${n%%/*}
        add_tg skill "$CLAUDE/skills/$n" "$CLAUDE"
        case $sn in hem-*)
          i=0
          while [ $i -lt ${#REPO_DIRS[@]} ]; do add_tg repo "${REPO_DIRS[$i]}/.claude/skills/$n" "${REPO_DIRS[$i]}"; i=$((i+1)); done;;
        esac;;
      hooks/*)
        is_excluded "$2" && return 0   #MUT-EXCL
        add_tg hook "$CLAUDE/hooks/${2#hooks/}" "$CLAUDE";;
      global/information-output.md|global/artifact-pages.md)
        add_tg global "$CLAUDE/${2#global/}" "$CLAUDE";;
    esac
  else
    case $2 in */*) return 0;; esac
    case $2 in ATLAS.md|manage.md|persona-sections.json|team-*.md) add_tg atlas "$CLAUDE/atlas/$2" "$CLAUDE";; esac
  fi
  return 0
}

process_source() { # name clonedir
  local name=$1 cl=$2 commit line mode rel i any held stage
  commit=$(git -C "$cl" rev-parse HEAD 2>/dev/null)
  if ! git -c core.quotepath=off -C "$cl" ls-files -s > "$WORK/ls.$name" 2>/dev/null \
     || { [ ! -s "$WORK/ls.$name" ] && [ -f "$MANIFEST" ] && awk -F'\t' -v s="$name" '$3==s{f=1} END{exit !f}' "$MANIFEST"; }; then
    emit "ERROR list $name"; ERRS=$((ERRS+1))
    OK_SOURCES=$(printf ' %s ' "$OK_SOURCES" | sed "s/ $name / /")   #MUT-LS
    return 0
  fi
  while IFS= read -r line; do
    mode=${line%% *}; rel=${line#*$'\t'}
    case $mode in 100644|100755) ;; *) continue;; esac
    map_targets "$name" "$rel"
    [ "$TGN" -gt 0 ] || continue
    any=0; i=0
    while [ $i -lt $TGN ]; do
      if [ -z "$ONLY" ] || [ "$ONLY" = "${TG_PATH[$i]}" ]; then any=1; fi
      i=$((i+1))
    done
    [ $any = 1 ] || continue
    stage="$STAGE/$name/$rel"
    render_file "$cl/$rel" "$stage"
    SRCF="$stage"   #MUT-RAW
    CUR_U=$(sha_of "$SRCF"); CUR_SOURCE=$name; CUR_REL=$rel; CUR_COMMIT=$commit; CUR_MODE=$mode
    held=0; i=0
    while [ $i -lt $TGN ]; do
      if [ -n "$ONLY" ] && [ "$ONLY" != "${TG_PATH[$i]}" ]; then i=$((i+1)); continue; fi
      if [ -n "$HOLD_KEY" ]; then
        if [ $held = 0 ]; then emit "HOLD $name:$rel: missing key $HOLD_KEY"; HELD=$((HELD+1)); held=1; fi
        mark_seen "${TG_PATH[$i]}"; keep_old_row "${TG_PATH[$i]}"
      else
        decide "${TG_PATH[$i]}" "${TG_CLASS[$i]}" "${TG_ROOT[$i]}"
      fi
      i=$((i+1))
    done
  done < "$WORK/ls.$name"
  flush_hooks
}

in_scope() { # path
  local i=0
  case $1 in "$CLAUDE"/*) return 0;; esac
  while [ $i -lt ${#REPO_DIRS[@]} ]; do
    case $1 in "${REPO_DIRS[$i]}"/.claude/skills/*) return 0;; esac
    i=$((i+1))
  done
  return 1
}

rmdir_up() { # path of a removed file
  local d
  d=$(dirname "$1")
  while [ "$d" != "$CLAUDE" ] && [ "$d" != / ]; do
    case ${d##*/} in skills|hooks|atlas) break;; esac
    rmdir "$d" 2>/dev/null || break
    d=$(dirname "$d")
  done
}

gone_pass() {
  local p sha src rel commit L class
  [ -f "$MANIFEST" ] || return 0
  while IFS=$'\t' read -r p sha src rel commit; do
    case " $OK_SOURCES " in *" $src "*) ;; *) continue;; esac
    [ "$sha" = PIN ] && continue
    grep -Fxq "$p" "$WORK/seen" 2>/dev/null && continue
    in_scope "$p" || continue
    if [ -f "$p" ]; then L=$(sha_of "$p"); else L=absent; fi
    if [ "$L" = absent ]; then mark_seen "$p"; continue; fi
    if [ "$L" = "$sha" ]; then
      class=other
      case $p in "$CLAUDE/hooks/"*) class=hook;; esac
      if [ $class = hook ]; then
        hook_allowed || continue
        if [ "$HOOKS" = held ]; then emit "CONFLICT $p (hook set held)"; CONF=$((CONF+1)); continue; fi   #MUT-HELD
      fi
      if [ "$DRY" != 1 ]; then rm -f "$p"; rmdir_up "$p"; fi
      mark_seen "$p"; emit "REMOVED $p"; UPD=$((UPD+1))
    else
      emit "CONFLICT $p (gone upstream)"; CONF=$((CONF+1))
    fi
  done < "$MANIFEST"
}

# KIT_SYNC_EXTRA_DIRS: space-separated folders under $HOME (extra Claude config dirs) that get an atlas link
link_extra_dirs() {
  local x l
  for x in ${KIT_SYNC_EXTRA_DIRS:-}; do
    l="$HOME/$x/atlas"
    [ -d "$HOME/$x" ] && [ -d "$CLAUDE/atlas" ] || continue
    if [ -e "$l" ] || [ -L "$l" ]; then continue; fi
    [ "$DRY" = 1 ] && { emit "LINK $l -> $CLAUDE/atlas"; continue; }
    ln -s "$CLAUDE/atlas" "$l" && emit "LINK $l -> $CLAUDE/atlas"
  done
  return 0
}

write_manifest() {
  local tmp="$STATE/manifest.new.$$"
  { cat "$WORK/new.tsv"
    if [ -f "$MANIFEST" ]; then
      awk -F'\t' 'NR==FNR{s[$0]=1;next} !($1 in s)' "$WORK/seen" "$MANIFEST"
    fi
  } | LC_ALL=C sort -u > "$tmp" && mv -f "$tmp" "$MANIFEST"
}

summary() {
  local host t
  host=$(ks_host); t=$(now_iso)
  if [ $ERRS -gt 0 ]; then
    emit "FAILED KIT-SYNC $host $t updated=$UPD conflicts=$CONF held=$HELD same=$SAME hooks=$HOOKS errors=$ERRS"
    return 1
  fi
  emit "READY KIT-SYNC $host $t updated=$UPD conflicts=$CONF held=$HELD same=$SAME hooks=$HOOKS"
  return 0
}

begin_run() { # takes the lock, sets up the work dir; returns 1 when busy
  acquire_lock || { printf 'BUSY kit-sync already running\n'; return 1; }   #MUT-LOCK
  TS=$(now_iso)
  mkdir -p "$STATE"
  if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 2097152 ]; then
    tail -c 1048576 "$LOG" > "$LOG.trim" && mv -f "$LOG.trim" "$LOG"
  fi
  WORK=$(mktemp -d "$STATE/work.XXXXXX")
  : > "$WORK/seen"; : > "$WORK/new.tsv"
  return 0
}

run_sync() {
  OK_SOURCES=""
  ONLY_FOUND=0
  begin_run || return 0
  load_overlay
  read_repos
  rm -rf "$STAGE"
  if fetch_source kit "$REMOTE_KIT" "$CL_KIT"; then OK_SOURCES="$OK_SOURCES kit"; KIT_COMMIT=$(git -C "$CL_KIT" rev-parse HEAD); fi
  if fetch_source atlas "$REMOTE_ATLAS" "$CL_ATLAS"; then OK_SOURCES="$OK_SOURCES atlas"; fi
  prep_repos
  case " $OK_SOURCES " in *" kit "*) process_source kit "$CL_KIT";; esac
  case " $OK_SOURCES " in *" atlas "*) process_source atlas "$CL_ATLAS";; esac
  if [ -z "$ONLY" ]; then gone_pass; link_extra_dirs
  elif [ $ONLY_FOUND = 0 ]; then emit "ERROR adopt: no source for $ONLY"; ERRS=$((ERRS+1)); fi
  [ "$DRY" = 1 ] || write_manifest
  self_update
  summary
}

self_update() { # replace the installed copy only when the gate and the new clone's tests pass
  local short cached th of rc to new
  [ "$DRY" = 1 ] || [ -n "$ONLY" ] || [ $ERRS -gt 0 ] && return 0
  [ -f "$LIBEXEC/kit-sync.sh" ] || return 0
  case " $OK_SOURCES " in *" kit "*) ;; *) return 0;; esac
  [ -f "$CL_KIT/bin/kit-sync.sh" ] || return 0
  short=${KIT_COMMIT:0:7}
  cmp -s "$CL_KIT/bin/kit-sync.sh" "$LIBEXEC/kit-sync.sh" && { printf '%s\n' "$KIT_COMMIT" > "$LIBEXEC/VERSION"; return 0; }
  cached=""
  [ -f "$GATEFILE" ] && cached=$(awk -F'\t' -v c="self-$KIT_COMMIT" '$1==c{r=$2} END{print r}' "$GATEFILE")
  case $cached in
    red) emit "SELF-HELD $short cached red"; return 0;;
  esac
  gate_hooks
  if [ "$GATE" != green ]; then emit "SELF-HELD $short hook gate not green"; return 0; fi
  if [ ! -f "$CL_KIT/tests/kit-sync/run-all.sh" ]; then emit "SELF-HELD $short no tests"; return 0; fi
  to=${KIT_SYNC_GATE_TIMEOUT:-600}
  th=$(mktemp -d "$STATE/selfhome.XXXXXX"); of="$th/out"
  run_timed "$to" "$of" env -i HOME="$th" PATH="$PATH" TMPDIR="$th" KIT_SYNC_BIN="$CL_KIT/bin/kit-sync.sh" bash "$CL_KIT/tests/kit-sync/run-all.sh"; rc=$?
  rm -rf "$th"
  if [ $rc -ne 0 ]; then
    emit "SELF-HELD $short run-all rc=$rc"
    printf '%s\t%s\n' "self-$KIT_COMMIT" red >> "$GATEFILE"
    return 0
  fi
  new="$LIBEXEC/kit-sync.sh.new.$$"
  if cp "$CL_KIT/bin/kit-sync.sh" "$new" && chmod 755 "$new" && bash -n "$new" && mv -f "$new" "$LIBEXEC/kit-sync.sh"; then
    printf '%s\n' "$KIT_COMMIT" > "$LIBEXEC/VERSION"
    emit "SELF-UPDATED $short"
  else
    rm -f "$new"; emit "SELF-HELD $short copy failed"
  fi
}

do_keep() { # path
  local p=$1 tmp
  [ -f "$p" ] || { printf 'ERROR keep: no file %s\n' "$p"; return 2; }
  begin_run || return 0
  tmp="$STATE/manifest.new.$$"
  { [ -f "$MANIFEST" ] && awk -F'\t' -v p="$p" '$1!=p' "$MANIFEST"
    printf '%s\tPIN\t-\t-\t-\n' "$p"; } | LC_ALL=C sort -u > "$tmp" && mv -f "$tmp" "$MANIFEST"
  emit "PINNED $p"
  return 0
}

do_install() {
  local ct cur line last
  command -v git >/dev/null 2>&1 || { echo "ERROR install: git missing"; return 1; }
  command -v ${SHA_CMD%% *} >/dev/null 2>&1 || { echo "ERROR install: no sha tool"; return 1; }
  case "$REMOTE_KIT$REMOTE_ATLAS" in
    *https://*|*http://*)
      command -v gh >/dev/null 2>&1 || { echo "ERROR install: gh missing"; return 1; }
      gh auth status 2>&1 | grep -q torta24x || { echo "ERROR install: gh not logged in as torta24x (GH_CONFIG_DIR=$GH_CONFIG_DIR)"; return 1; };;
  esac
  DRY=0; TS=$(now_iso)
  mkdir -p "$STATE" "$CACHE" "$HOME/.config/kit-sync"
  WORK=""
  fetch_source kit "$REMOTE_KIT" "$CL_KIT" || return 1
  fetch_source atlas "$REMOTE_ATLAS" "$CL_ATLAS" || return 1
  ct=${KIT_SYNC_CRONTAB:-crontab}
  cur=$($ct -l 2>/dev/null)
  mkdir -p "$LIBEXEC" && cp "${BASH_SOURCE[0]}" "$LIBEXEC/kit-sync.sh.new.$$" && chmod 755 "$LIBEXEC/kit-sync.sh.new.$$" \
    && mv -f "$LIBEXEC/kit-sync.sh.new.$$" "$LIBEXEC/kit-sync.sh" \
    && git -C "$CL_KIT" rev-parse HEAD > "$LIBEXEC/VERSION" || { echo "ERROR install: copy to $LIBEXEC"; return 1; }
  line="23 * * * * PATH=$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin bash $LIBEXEC/kit-sync.sh >/dev/null 2>&1 $KS_TAG"
  case $cur in
    *"$KS_TAG"*) echo "NOTE cron line already present";;
    *) { [ -n "$cur" ] && printf '%s\n' "$cur"; printf '%s\n' "$line"; } | $ct - && echo "NOTE cron line added";;
  esac
  last=$(bash "${BASH_SOURCE[0]}" --dry-run | tail -n 1)
  printf '%s\n' "$last"
  return 0
}

do_uninstall() {
  local ct cur
  ct=${KIT_SYNC_CRONTAB:-crontab}
  cur=$($ct -l 2>/dev/null)
  printf '%s\n' "$cur" | grep -vF "$KS_TAG" | $ct -
  echo "NOTE cron line removed"
}

main() {
  DRY=0; ONLY=""; FORCE=0
  local mode=sync arg=""
  while [ $# -gt 0 ]; do
    case $1 in
      --dry-run) DRY=1;;
      --install) mode=install;;
      --uninstall) mode=uninstall;;
      --version) mode=version;;
      --adopt|--keep)
        [ $# -ge 2 ] || { echo "usage: kit-sync.sh --adopt|--keep <abs path>"; return 2; }
        mode=${1#--}; arg=$2; shift;;
      *) echo "usage: kit-sync.sh [--dry-run|--install|--uninstall|--version|--adopt <path>|--keep <path>]"; return 2;;
    esac
    shift
  done
  ks_init
  trap cleanup EXIT
  case $mode in
    version)
      [ -f "$LIBEXEC/VERSION" ] && printf 'installed %s\n' "$(cat "$LIBEXEC/VERSION")"
      printf 'clone '; git -C "$CL_KIT" rev-parse HEAD; return $?;;
    install) do_install; return $?;;
    uninstall) do_uninstall; return $?;;
    keep) do_keep "$arg"; return $?;;
    adopt) ONLY=$arg; FORCE=1;;
  esac
  run_sync
}

main "$@"; exit $?

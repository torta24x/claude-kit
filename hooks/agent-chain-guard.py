#!/usr/bin/env python3
# Agent chain guard (skill hem-fable-chain): an Agent call whose description carries a chain role prefix
# must use that role's model for the flow in force (~/.claude/hooks/chain-flow: medium | advanced | advanced2 |
# advanced3; the retired word fable still counts until the epoch in chain-flow-until).
# Every ticket starts with rewrite (Opus, effort medium; Fable at advanced3) before plan r1.
#   advanced (level 1): rewrite opus medium, then plan/check fable · context/build/review/final/rework opus · test sonnet · run haiku (opus test and sonnet run still pass).
#   advanced2 (level 2): level 1, but review/final/context must be fable · advanced3 (level 3): every role fable.
#   medium (default): rewrite opus medium, then plan r1 fable · plan r2+/check/review/final opus · build/rework sonnet@medium · test sonnet · context sonnet · run haiku.
# Unprefixed calls (skills' own reviewers, forks) pass with a reminder, so other skills keep working.
# Site values (rendered from the overlay; a value still starting "__" counts as empty = feature off):
#   __TICKET_EXCEPTIONS__  comma list of kind:number. opus-max:N = every role on Opus for ticket N (build/test at
#                          effort max) when the cwd sits under a company root. sonnet-build:N = builders of ticket N
#                          may run on Sonnet at advanced and advanced2.
#   __COMPANY_ROOTS__      comma list of folder names; a cwd under one uses its own ledger namespace (the folder name).
import json, re, sys

# The flow in force is read from ~/.claude/hooks/chain-flow ("medium" default, or "advanced"); a missing file = medium.
def _site(v):
    return "" if (not v or v.startswith("__")) else v


def _tickets(kind):
    out = set()
    for e in _site("__TICKET_EXCEPTIONS__").split(","):
        k, _, n = e.strip().partition(":")
        if k == kind and n.isdigit():
            out.add(int(n))
    return out


OPUS_MAX_TICKETS = _tickets("opus-max")
SONNET_BUILD_TICKETS = _tickets("sonnet-build")
ROOTS = [r.strip() for r in _site("__COMPANY_ROOTS__").split(",") if r.strip()]


def ticket_numbers(desc):
    return {int(n) for n in re.findall(r"T-0*(\d+)\b", desc)}


ADVANCED = {"rewrite": "opus", "plan": "fable", "check": "fable", "context": "opus", "build": "opus",
            "test": "sonnet", "review": "opus", "run": "haiku", "final": "opus", "rework": "opus"}
# Word advanced2 = level 1 with Fable required on review, final and context; word advanced3 = every role on Fable.
ADVANCED2 = {**ADVANCED, "review": "fable", "final": "fable", "context": "fable"}
# medium: Fable writes plan r1 only; Opus does every later plan round, checks and gives the detailed build prompt;
# Sonnet (effort medium) builds and reworks; Sonnet writes the tests; Haiku runs them; Opus reviews and consolidates.
MEDIUM = {"rewrite": "opus", "plan": "opus", "check": "opus", "context": "sonnet", "build": "sonnet",
          "test": "sonnet", "review": "opus", "run": "haiku", "final": "opus", "rework": "sonnet"}
MEDIUM_EFFORT = {"build": "medium", "rework": "medium"}
import os as _os
try:
    FLOW = open(_os.path.expanduser("~/.claude/hooks/chain-flow")).read().strip().lower() or "medium"
except Exception:
    FLOW = "medium"
# Flow "fable" (retired word) = every role on Fable, no effort rule, only until the epoch in chain-flow-until.
# Past it (or with no until file) the word file goes back to "advanced" and the guard uses advanced.
FABLE = {r: "fable" for r in ADVANCED}
if FLOW == "fable":
    import time as _t
    try:
        _until = float(open(_os.path.expanduser("~/.claude/hooks/chain-flow-until")).read().strip())
    except Exception:
        _until = 0
    if _t.time() >= _until:
        FLOW = "advanced"
        try:
            open(_os.path.expanduser("~/.claude/hooks/chain-flow"), "w").write("advanced\n")
        except Exception:
            pass
ROLE_MODEL = {"advanced": ADVANCED, "advanced2": ADVANCED2, "advanced3": FABLE, "fable": FABLE}.get(FLOW, MEDIUM)
PREFIX = re.compile(r"^\s*(rewrite|plan|check|context|build|test|review|run|final|rework)\s+T-\d+(\s+r\d+)?\s*:", re.I)
FREE = re.compile(r"^\s*(ops|explore)\s*:", re.I)


# The Fable boost window ends at a fixed date; env CHAIN_BOOST_UNTIL (epoch seconds) may only shorten it or switch
# it off ("0"), never extend it. Pure, no clock, so the test execs this def alone.
def boost_end(owner_epoch, env_value):
    try:
        v = float(str(env_value).strip())
    except Exception:
        return owner_epoch
    if not v >= 0:
        return owner_epoch
    return min(owner_epoch, v)


try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if data.get("tool_name") != "Agent":
    sys.exit(0)
ti = data.get("tool_input") or {}
if ti.get("subagent_type") == "fork":
    sys.exit(0)
desc = str(ti.get("description") or "")
model = str(ti.get("model") or "").lower()

def ledger_key(tid, cwd):
    """Ledger key: bare "n" for the desk board, "ns:n" when cwd sits under a path in chain-namespaces.json."""
    import os
    ns_map = {r: r.rstrip("/").split("/")[-1] for r in ROOTS}
    try:
        with open(os.path.expanduser("~/.claude/hooks/chain-namespaces.json")) as f:
            m = json.load(f)
        if isinstance(m, dict):
            ns_map = m
    except Exception:
        pass
    ns, best = "", ""
    for path, name in ns_map.items():
        if not (isinstance(path, str) and path and isinstance(name, str) and name):
            continue
        if (path.rstrip("/") + "/") in (cwd.rstrip("/") + "/") and len(path) > len(best):
            best, ns = path, name
    return f"{ns}:{tid}" if ns else tid


def out(obj):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **obj}}))
    sys.exit(0)

m = PREFIX.match(desc)
if m:
    role = m.group(1).lower()
    want = ROLE_MODEL[role]
    rnd = int(m.group(2).strip()[1:]) if m.group(2) else 1
    if FLOW == "medium" and role == "plan" and rnd == 1:
        want = "fable"  # medium: the first prompt is still Fable's
    # opus-max exception: a ticket listed in __TICKET_EXCEPTIONS__ with a cwd under a company root. Every role on
    # Opus (build/test at effort max), run on Haiku, context may be Sonnet, no Fable. Other cwd: untouched.
    opus_max_ticket = any(r in str(data.get("cwd") or "") for r in ROOTS) and bool(ticket_numbers(desc) & OPUS_MAX_TICKETS)
    if opus_max_ticket:
        want = "haiku" if role == "run" else ("sonnet" if role == "context" and model.startswith("sonnet") else "opus")
        if role in ("build", "test") and str(ti.get("effort") or "").lower() != "max":
            out({"permissionDecision": "deny",
                 "permissionDecisionReason": f"opus-max exception: role '{role}' runs on opus with effort 'max'. Set effort: \"max\" and retry."})
    # Rewrite role (opus, effort medium, both flows); plan r1 needs a rewrite unless the ticket already has a plan.
    if role == "rewrite" and want == "opus" and model.startswith("opus") and str(ti.get("effort") or "").lower() != "medium":
        out({"permissionDecision": "deny",
             "permissionDecisionReason": f"hem-fable-chain ({FLOW} flow): role 'rewrite' runs on opus with effort 'medium'. Set effort: \"medium\" and retry."})
    # sonnet-build tickets: build agents may run on Sonnet; contract, tests and reviews stay on Opus.
    alt = "sonnet" if FLOW in ("advanced", "advanced2") and role == "build" and (ticket_numbers(desc) & SONNET_BUILD_TICKETS) else None
    # At advanced and advanced2 test = sonnet, run = haiku. The models of before (opus test, sonnet run) still pass
    # there so no running session stops. Never for an opus-max ticket (run haiku only, test opus max).
    if not alt and not opus_max_ticket and FLOW in ("advanced", "advanced2"):
        alt = {"test": "opus", "run": "sonnet"}.get(role)
    # Until the boost window end (_owner below), review, final and context may also run on Fable (now past).
    import datetime as _dt, time as _tm
    _owner = _dt.datetime(2026, 12, 22, 3, 0, tzinfo=_dt.timezone(_dt.timedelta(hours=5, minutes=30))).timestamp()
    if not alt and role in ("review", "final", "context") and _tm.time() < boost_end(_owner, _os.environ.get("CHAIN_BOOST_UNTIL")):
        alt = "fable"
    # While ~/.claude/hooks/chain-no-fable exists, a role that would run on Fable runs on opus with effort high instead.
    if want == "fable" and _os.path.exists(_os.path.expanduser("~/.claude/hooks/chain-no-fable")):
        want, alt = "opus", None
        if model.startswith("opus") and str(ti.get("effort") or "").lower() != "high":
            out({"permissionDecision": "deny",
                 "permissionDecisionReason": f"hem-fable-chain ({FLOW} flow, Fable off): role '{role}' runs on opus with effort 'high'. Set effort: \"high\" and retry."})
    if not model.startswith(want) and not (alt and model.startswith(alt)):
        out({"permissionDecision": "deny",
             "permissionDecisionReason": f"hem-fable-chain ({FLOW} flow): role '{role}' r{rnd} must run on model '{want}' (got '{model or 'inherit'}'). Set model: \"{want}\" and retry."})
    eff = MEDIUM_EFFORT.get(role) if FLOW == "medium" and not opus_max_ticket else None
    if eff and str(ti.get("effort") or "").lower() != eff:
        out({"permissionDecision": "deny",
             "permissionDecisionReason": f"hem-fable-chain (medium flow): role '{role}' runs on sonnet with effort '{eff}'. Set effort: \"{eff}\" and retry."})
    # Order gate: no stage is skipped. Every stage after plan needs a plan for the same ticket; build/test/run/review
    # also need a check. Ledger keyed by board namespace + ticket number (bare "n", own-board repos "ns:n"; T-07 == T-7).
    import os
    tid = str(int(re.search(r"T-(\d+)", desc).group(1)))
    # Two boards never share one ledger entry: own-board repos (path map in chain-namespaces.json, longest path wins)
    # get "ns:n", the main board stays bare "n" from any cwd. Map paths match whole path pieces only.
    key = ledger_key(tid, str(data.get("cwd") or ""))
    led_p = os.path.expanduser("~/.claude/hooks/chain-ledger.json")
    # Parallel Agent calls raced on the ledger (a reader saw the file mid-truncate -> led={} ->
    # false deny, and writers lost entries). One flock on a side lock file covers the whole read-modify-write; the lock
    # drops when this process exits (every out() exits). The write goes to a temp file, then os.replace (atomic).
    try:
        import fcntl
        _lock = open(led_p + ".lock", "a")
        fcntl.flock(_lock.fileno(), fcntl.LOCK_EX)
    except Exception:
        _lock = None
    try:
        with open(led_p) as f:
            led = json.load(f)
    except Exception:
        led = {}
    seen = set(led.get(key, []))
    # final needs build+run, rework needs final.
    need = {"rewrite": [], "plan": [], "check": ["plan"], "context": ["plan"], "final": ["plan", "check", "build", "run"],
            "rework": ["plan", "check", "final"]}.get(role, ["plan", "check"])
    if role == "plan" and rnd == 1 and "rewrite" not in seen and "plan" not in seen:
        first = "Fable rewrite" if ROLE_MODEL["rewrite"] == "fable" and not opus_max_ticket else "Opus rewrite (effort medium)"
        out({"permissionDecision": "deny",
             "permissionDecisionReason": f"hem-fable-chain: 'plan T-{tid} r1' before rewrite T-{tid}. Run the {first} first; no stage is skipped."})
    miss = [r for r in need if r not in seen]
    if miss:
        out({"permissionDecision": "deny",
             "permissionDecisionReason": f"hem-fable-chain: '{role} T-{tid}' before {', '.join(miss)} T-{tid}. Run the Fable {miss[0]} first; no stage is skipped."})
    seen.add(role); led[key] = sorted(seen)
    try:
        import tempfile
        fd, tmp = tempfile.mkstemp(prefix=".chain-ledger.", dir=os.path.dirname(led_p))
        try:
            try:
                os.fchmod(fd, os.stat(led_p).st_mode & 0o7777)  # keep the ledger's mode
            except FileNotFoundError:
                _um = os.umask(0); os.umask(_um)
                os.fchmod(fd, 0o666 & ~_um)  # same mode open(led_p, "w") gave a new file
            with os.fdopen(fd, "w") as f:
                json.dump(led, f)
            os.replace(tmp, led_p)
        except Exception:
            try:
                os.unlink(tmp)
            except Exception:
                pass
    except Exception:
        pass
    sys.exit(0)
if FREE.match(desc):
    sys.exit(0)
out({"additionalContext": f"hem-fable-chain reminder ({FLOW} flow): owner tasks go through the hem-fable-chain skill. "
     + ("every role on Fable (rewrite first) until the timer ends, then advanced." if FLOW == "fable" else
        "rewrite on Opus effort medium, then plan/check on Fable, build on Opus, test on Sonnet, run on Haiku." if FLOW == "advanced" else
        "level 2: rewrite on Opus effort medium, then plan/check on Fable, build on Opus, test on Sonnet, run on Haiku; review, final and context on Fable." if FLOW == "advanced2" else
        "level 3: every role on Fable (rewrite first)." if FLOW == "advanced3" else
        "rewrite on Opus effort medium, then plan r1 on Fable; later plan rounds, check, review, final on Opus; build/rework on Sonnet effort medium; test on Sonnet; run on Haiku.")
     + " Descriptions like 'plan T-12 r1: ...'. Ad hoc helpers use 'ops:' or 'explore:'."})

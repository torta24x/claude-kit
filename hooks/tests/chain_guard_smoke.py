#!/usr/bin/env python3
"""Smoke check of agent-chain-guard.py right after a swap. It starts no agent: it feeds made-up calls on stdin.

  chain_guard_smoke.py --guard <file> [--sha <sha256>] [--expect new|old] [--real]

--guard   the hook file to check (default ~/.claude/hooks/agent-chain-guard.py)
--sha     the sha256 the file must have
--expect  new = test on Sonnet, run on Haiku at advanced and advanced2 (default); old = the hook before the change
--real    two more refusals with the real HOME, at the word in force (medium too); chain-flow and chain-ledger.json must not move
Each other call runs in its own temp HOME. Prints one line per check, OK, FAIL or NOTE. Exit 0 only with no FAIL.

A hook that is empty lets every call through with no output, a broken one exits 1 (Claude Code then lets the call
through too), a missing one exits 2 (every call is refused). So a pass counts only when the ledger gained the role.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, time

# The opus-max ticket and the company root of the site (see the hook header). Given by --opus-ticket and --root,
# or by env SMOKE_OPUS_TICKET and SMOKE_ROOT. Without both, check 5 skips the exception part and says so.
OT, NS, XCWD = None, None, None

FULL = ["build", "check", "plan", "rewrite"]
ORDER = ["check", "plan", "rewrite"]
SETS = {
    "new": {"test": "sonnet", "run": "haiku", "test2": "opus", "words": "build on Opus, test on Sonnet, run on Haiku"},
    "old": {"test": "opus", "run": "sonnet", "test2": None, "words": "build/test on Opus, run on Sonnet"},
}


def ask(guard, home, desc, model=None, cwd="/tmp/x"):
    """One made-up Agent call. Returns (exit code, answer of the hook or None, raw text)."""
    ti = {"description": desc, "prompt": "smoke"}
    if model:
        ti["model"] = model
    env = {"HOME": home, "PATH": os.environ.get("PATH", ""), "CHAIN_BOOST_UNTIL": "0"}
    p = subprocess.run([sys.executable, guard], capture_output=True, text=True, env=env, timeout=30,
                       input=json.dumps({"tool_name": "Agent", "cwd": cwd, "tool_input": ti}))
    try:
        res = json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None
    except Exception:
        res = {"unreadable": p.stdout[:200]}
    return p.returncode, res, (p.stdout + p.stderr).strip()[-200:]


class Smoke:
    def __init__(self, guard, word):
        self.guard, self.word, self.failed = guard, word, False

    def say(self, n, ok, text, why=""):
        self.failed |= not ok
        print(f"{'OK  ' if ok else 'FAIL'} {n} {text}" + ("" if ok else f" | got: {why or 'nothing'}"))

    def home(self, tmp, ledger):
        hooks = os.path.join(tmp, ".claude", "hooks")
        os.makedirs(hooks)
        with open(os.path.join(hooks, "chain-flow"), "w") as f:
            f.write(self.word + "\n")
        with open(os.path.join(hooks, "chain-ledger.json"), "w") as f:
            json.dump(ledger, f)
        return os.path.join(hooks, "chain-ledger.json")

    def refused(self, desc, model, needle, cwd="/tmp/x"):
        with tempfile.TemporaryDirectory() as tmp:
            self.home(tmp, dict({"9": FULL}, **({f"{NS}:{OT}": FULL} if OT else {})))
            code, res, raw = ask(self.guard, tmp, desc, model, cwd)
        res = res or {}
        ok = code == 0 and res.get("permissionDecision") == "deny" and needle in res.get("permissionDecisionReason", "")
        return ok, f"exit {code}, {raw}"

    def passed(self, desc, model, role):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.home(tmp, {"9": ORDER})
            code, res, raw = ask(self.guard, tmp, desc, model)
            try:
                with open(path) as f:
                    gained = role in json.load(f).get("9", [])
            except Exception:
                gained = False
        ok = code == 0 and res is None and gained
        return ok, f"exit {code}, ledger {'has' if gained else 'has no'} '{role}', {raw}"

    def reminder(self, words):
        with tempfile.TemporaryDirectory() as tmp:
            self.home(tmp, {})
            code, res, raw = ask(self.guard, tmp, "do a thing")
        return code == 0 and words in (res or {}).get("additionalContext", ""), f"exit {code}, {raw}"


def sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return "no file"


def real_check(s, e):
    """Two calls that must be refused, with the real HOME: a refusal writes nothing, and its text names the word it read."""
    hooks = os.path.expanduser("~/.claude/hooks")
    files = [os.path.join(hooks, n) for n in ("chain-flow", "chain-ledger.json")]
    try:
        with open(files[0]) as f:
            word = f.read().strip().lower() or "medium"
    except OSError:
        word = "medium"  # the hook's own default
    calls = [("test T-9: smoke", "fable", "sonnet"), ("run T-9 r1: smoke", "fable", "haiku")]  # medium: the same in both hooks
    if word in ("advanced", "advanced2"):
        calls = [("test T-9: smoke", "fable", e["test"]), ("run T-9 r1: smoke", "fable", e["run"])]
    elif word == "advanced3":
        want = "opus" if os.path.exists(os.path.join(hooks, "chain-no-fable")) else "fable"
        calls = [("test T-9: smoke", "haiku", want), ("run T-9 r1: smoke", "sonnet", want)]
    elif word == "fable":
        print("NOTE 7 real HOME: skipped, the retired word 'fable' may make the hook write the word file")
        return
    # Other sessions may start an agent (and so write the ledger) in the same moment: one quiet try of 5 is the proof.
    for _ in range(5):
        before, ok, why = [sha(p) for p in files], True, ""
        for desc, bad, want in calls:
            code, res, raw = ask(s.guard, os.path.expanduser("~"), desc, bad)
            text = (res or {}).get("permissionDecisionReason", "")
            if not (code == 0 and (res or {}).get("permissionDecision") == "deny" and f"({word} flow)" in text
                    and f"must run on model '{want}'" in text):
                ok, why = False, f"exit {code}, {raw}"
        still = before == [sha(p) for p in files]
        if still or not ok:
            break
        time.sleep(1)
    wants = " and ".join(f"{d.split()[0]} on {m} is refused, wants {w}" for d, m, w in calls)
    s.say(7, ok and still, f"real HOME ({word}): {wants}; chain-flow and chain-ledger.json did not move",
          why or "a file moved in each of 5 tries")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guard", default=os.path.expanduser("~/.claude/hooks/agent-chain-guard.py"))
    ap.add_argument("--sha")
    ap.add_argument("--expect", choices=sorted(SETS), default="new")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--opus-ticket", default=os.environ.get("SMOKE_OPUS_TICKET"))
    ap.add_argument("--root", default=os.environ.get("SMOKE_ROOT"))
    a = ap.parse_args()
    global OT, NS, XCWD
    if a.opus_ticket and a.root and a.opus_ticket.isdigit():
        OT, NS, XCWD = int(a.opus_ticket), a.root.rstrip("/").split("/")[-1], "/tmp/" + a.root.strip("/")
    guard, e = os.path.abspath(a.guard), SETS[a.expect]
    s = Smoke(guard, "advanced2")
    got = sha(guard)
    if a.sha:
        s.say(1, got == a.sha.lower(), f"sha256 is {a.sha[:12]}", got[:12])
    else:
        s.say(1, got != "no file", f"file is there, sha256 {got[:12]} (no --sha given, not compared)", got)
    need = f"must run on model '{e['test']}'"
    s.say(2, *_join(f"test on fable is refused with \"{need}\"", s.refused("test T-9: smoke", "fable", need)))
    s.say(3, *_join(f"test on {e['test']} passes and the ledger gains it", s.passed("test T-9: smoke", e["test"], "test")))
    s.say(4, *_join(f"run on {e['run']} passes and the ledger gains it", s.passed("run T-9 r1: smoke", e["run"], "run")))
    if e["test2"]:
        former = s.passed("test T-9: smoke", e["test2"], "test")
        what = f"test on {e['test2']} still passes"
    else:
        former = s.refused("test T-9: smoke", "sonnet", need)
        what = "test on sonnet is refused"
    if OT:
        opus_max_ticket = s.refused(f"run T-{OT} r1: smoke", "sonnet", "must run on model 'haiku'", cwd=XCWD)
        s.say(5, former[0] and opus_max_ticket[0], f"{what}; opus-max ticket run on sonnet is refused", f"{former[1]} / {opus_max_ticket[1]}")
    else:
        s.say(5, former[0], f"{what} (no --opus-ticket and --root: exception not checked)", former[1])
    s.say(6, *_join(f"reminder says \"{e['words']}\"", s.reminder(e["words"])))
    if a.real:
        real_check(s, e)
    print("SMOKE FAILED: go back to the old hook now" if s.failed else "SMOKE OK")
    return 1 if s.failed else 0


def _join(text, result):
    return result[0], text, result[1]


if __name__ == "__main__":
    sys.exit(main())

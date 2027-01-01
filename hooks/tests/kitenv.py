"""Shared test setup for the kit hook tests (python 3.8, standard library only).

HOOKS    folder that holds the hook files under test.
CFG      the values the hooks were rendered with.
Default  render hooks/ with tools/render-placeholders and a fixture env made at run time.
Env      KIT_HOOKS_DIR  use this folder as it is (for example a live hooks folder), no rendering.
         KIT_OVERLAY    render with this env file instead of the fixture (parity runs).
The tests read every private-looking value (company root, exception tickets, ops folder) from CFG,
never from a literal, so one suite runs with the fixture and with a real overlay.
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
RENDER = os.path.join(KIT, "tools", "render-placeholders")
SRC = os.path.join(KIT, "hooks")

FIXTURE = {
    "HOME": "/home/x",
    "OPS_DIR": "/srv/fixture-ops",
    "TICKET_EXCEPTIONS": "opus-max:71,sonnet-build:72,sonnet-build:73",
    "COMPANY_ROOTS": "/acmeapp",
}


def read_env(path):
    vals = {}
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    for line in text.split("\n"):
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, _, v = s.partition("=")
            vals[k.strip()] = v.strip().strip("\"'")
    return vals


def fixture_env_file(directory, values=None):
    p = os.path.join(directory, "overlay.env")
    with open(p, "w") as f:
        for k, v in sorted((values or FIXTURE).items()):
            f.write("%s=%s\n" % (k, v))
    return p


def _tmp():
    d = tempfile.mkdtemp(prefix="kit-hooks-")
    atexit.register(shutil.rmtree, d, True)
    return d


def render(env_file, dst=None):
    """Render the kit hooks (no tests) into dst with env_file; return dst."""
    dst = dst or os.path.join(_tmp(), "hooks")
    stage = os.path.join(_tmp(), "src")
    os.makedirs(stage)
    for n in os.listdir(SRC):
        p = os.path.join(SRC, n)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(stage, n))
    r = subprocess.run([sys.executable, RENDER, env_file, stage, dst], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("render failed: " + r.stderr[-200:])
    return dst


if os.environ.get("KIT_HOOKS_DIR"):
    HOOKS = os.environ["KIT_HOOKS_DIR"]
    CFG = read_env(os.environ["KIT_OVERLAY"]) if os.environ.get("KIT_OVERLAY") else dict(FIXTURE)
else:
    _env = os.environ.get("KIT_OVERLAY") or fixture_env_file(_tmp())
    CFG = read_env(_env)
    HOOKS = render(_env)

OPS = os.path.expanduser(CFG.get("OPS_DIR", FIXTURE["OPS_DIR"]))
ROOT = CFG.get("COMPANY_ROOTS", FIXTURE["COMPANY_ROOTS"]).split(",")[0].strip()  # e.g. /acmeapp
NS = ROOT.strip("/").split("/")[-1]  # ledger namespace name


def _tickets(kind):
    out = []
    for e in CFG.get("TICKET_EXCEPTIONS", FIXTURE["TICKET_EXCEPTIONS"]).split(","):
        k, _, n = e.strip().partition(":")
        if k == kind and n.isdigit():
            out.append(int(n))
    return out


OPUS_T = _tickets("opus-max")[0]          # ticket with the all-Opus exception
SONNET_T = _tickets("sonnet-build")        # tickets whose builders may run on Sonnet


def hook(name):
    return os.path.join(HOOKS, name)


def skill_path():
    """The hem-fable-chain skill: env SKILL, else the export's own copy, else the live one."""
    for p in (os.environ.get("SKILL"),
              os.path.join(KIT, "skills", "hem-fable-chain", "SKILL.md"),
              os.path.expanduser("~/.claude/skills/hem-fable-chain/SKILL.md")):
        if p and os.path.exists(p):
            return p
    return os.path.join(KIT, "skills", "hem-fable-chain", "SKILL.md")


FAKE_GUARD_SRC = '''#!/usr/bin/env python3
# Stand-in for the destructive-command guard: asks for the commands the real guard asks for, passes the rest.
import json, re, sys
try:
    cmd = (json.load(sys.stdin).get("tool_input") or {}).get("command") or ""
except Exception:
    cmd = ""
BAD = re.compile(r"\\brm\\b|reset\\s+--hard|\\bgit\\b[^;&|]*\\b(checkout|restore|clean|stash)\\b|\\bdrop\\s+(database|table)\\b"
                 r"|worktree\\s+remove|branch\\s+-D|push\\s+(-f|--force)|\\bsudo\\b", re.I)
if BAD.search(cmd):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                             "permissionDecisionReason": "destructive command"}}))
'''
_fake = [None]


def fake_guard():
    """Path of an executable fake guard, written at run time."""
    if _fake[0] is None:
        d = _tmp()
        p = os.path.join(d, "fake-guard")
        with open(p, "w") as f:
            f.write(FAKE_GUARD_SRC)
        os.chmod(p, 0o755)
        _fake[0] = p
    return _fake[0]


def careful_decide(cmd, cwd=None, tool="Bash"):
    """Run careful-scratch with the fake guard; 'ask' when the guard was asked and said ask or deny, else 'pass'."""
    import json
    cwd = cwd or os.path.expanduser("~") + "/code/proj"
    p = json.dumps({"tool_name": tool, "tool_input": {"command": cmd}, "cwd": cwd})
    env = dict(os.environ)
    env["CAREFUL_GUARD"] = fake_guard()
    r = subprocess.run([sys.executable, hook("careful-scratch.py")], input=p, capture_output=True, text=True, env=env)
    out = r.stdout.strip()
    return "ask" if '"ask"' in out or '"deny"' in out else "pass"

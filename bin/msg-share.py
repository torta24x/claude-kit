#!/usr/bin/env python3
"""msg-share: the share of session-to-session messages that go by native SendMessage.

Reads Claude Code transcripts (read-only) and counts, in the last N hours:
  native  = SendMessage to another session (recipient_kind session or name)
  typed   = Bash calls that type into a session or relay by script
            (relay.sh, send.sh, the relay wrapper, tmux send-keys)
  own-agent SendMessage (to a subagent of the same session) is left out.

Weak points:
  1. A tool call is counted, not a delivery.
  2. A typed call that fails and runs again counts twice.
  3. A send-keys may be a key press, not a message.

Exit 0 on a count; 2 when the root is absent or not readable.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import time

OWN_AGENT_ID = re.compile(r"^a[0-9a-f]{16}$")
TYPED_KINDS = ("relay_sh", "send_sh", "relay_wrapper", "send_keys")
READ_CMDS = ("grep", "tail", "cat", "sed", "head")


HEREDOC_RE = re.compile(r"""<<(-?)\s*(?:'([^']*)'|"([^"]*)"|\\?([A-Za-z_][A-Za-z0-9_]*))""")


def heredoc_tags(line):
    """The heredoc tags opened on one line, in order: [(tag, dash)]. Quote-aware; <<< is skipped."""
    tags, q, i = [], None, 0
    while i < len(line):
        c = line[i]
        if q:
            if c == q:
                q = None
            elif c == "\\" and q == '"':
                i += 1
        elif c in "'\"":
            q = c
        elif c == "\\":
            i += 1
        elif line.startswith("<<<", i):
            i += 3
            continue
        elif line.startswith("<<", i):
            m = HEREDOC_RE.match(line, i)
            if m:
                tag = m.group(2) if m.group(2) is not None else (
                    m.group(3) if m.group(3) is not None else m.group(4))
                tags.append((tag, m.group(1) == "-"))
                i = m.end()
                continue
        i += 1
    return tags


def drop_heredocs(cmd):
    """Remove heredoc bodies (<<TAG, <<-TAG, <<'TAG', <<"TAG") and their end lines: a body is data."""
    if "<<" not in cmd:
        return cmd
    out, pending = [], []
    for line in cmd.split("\n"):
        if pending:
            tag, dash = pending[0]
            if (line.lstrip("\t") if dash else line) == tag:
                pending.pop(0)
            continue
        out.append(line)
        pending = heredoc_tags(line)
    return "\n".join(out)


def split_simple(cmd):
    """Split a shell command into simple commands at ; && || | ( and newlines, quote-aware.
    Heredoc bodies are dropped first."""
    cmd = drop_heredocs(cmd)
    parts, cur, q, i = [], [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if q:
            cur.append(c)
            if c == q:
                q = None
            elif c == "\\" and q == '"' and i + 1 < len(cmd):
                cur.append(cmd[i + 1])
                i += 1
        elif c in "'\"":
            q = c
            cur.append(c)
        elif c == "\\" and i + 1 < len(cmd):
            cur.append(c + cmd[i + 1])
            i += 1
        elif c in ";|(\n&" or c == ")":
            if c == "&" and not (i + 1 < len(cmd) and cmd[i + 1] == "&"):
                # a lone & ends a command too (background); >& and 2>&1 stay in the word
                if cur and cur[-1] in "<>" or (i + 1 < len(cmd) and (cmd[i + 1].isdigit() or cmd[i + 1] == ">")):
                    cur.append(c)
                    i += 1
                    continue
            parts.append("".join(cur))
            cur = []
            if c in "&|" and i + 1 < len(cmd) and cmd[i + 1] == c:
                i += 1
        else:
            cur.append(c)
        i += 1
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def words(simple):
    return re.findall(r"""'[^']*'|"(?:\\.|[^"\\])*"|\S+""", simple)


SHELL_WORDS = ("do", "then", "else", "elif", "if", "while", "until", "{", "!")


def command_words(simple):
    """The words from the command position on: skips bash, sh, timeout <n>, env assignments,
    env and its options, and the shell words do then else elif if while until { !."""
    w = words(simple)
    i = 0
    while i < len(w):
        t = w[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            i += 1
        elif t in ("bash", "sh", "exec", "nohup") or t in SHELL_WORDS:
            i += 1
        elif t == "env":
            i += 1
            while i < len(w) and w[i].startswith("-"):
                i += 1
        elif t == "timeout":
            i += 1
            while i < len(w) and w[i].startswith("-"):
                i += 2 if w[i] in ("-k", "-s", "--kill-after", "--signal") else 1
            if i < len(w):
                i += 1  # the duration
        else:
            break
    return w[i:]


def base(word):
    return os.path.basename(word.strip("'\""))


def classify_bash(cmd):
    """Return the typed kind for a Bash command, or None. First match wins."""
    simples = [command_words(s) for s in split_simple(cmd)]
    simples = [s for s in simples if s]
    for s in simples:
        if base(s[0]) == "relay.sh":
            return "relay_sh"
    for s in simples:
        if base(s[0]) == "send.sh":
            return "send_sh"
    for s in simples:
        if base(s[0]) == "relay" and len(s) >= 3:
            return "relay_wrapper"
    for s in simples:
        if base(s[0]) == "tmux" and "send-keys" in s[1:]:
            return "send_keys"
    return None


def log_use(cmd, name):
    """Return (append, read) flags for a Bash command and a log file name."""
    if not name or name not in cmd:
        return False, False
    append = re.search(r">>\s*\S*" + re.escape(name), cmd) is not None
    read = False
    for s in split_simple(cmd):
        cw = command_words(s)
        if cw and base(cw[0]) in READ_CMDS and name in s:
            read = True
    return append, read


def parse_ts(s):
    if not isinstance(s, str):
        return None
    try:
        s = s.replace("Z", "+00:00")
        m = re.match(r"^(.*T\d\d:\d\d:\d\d)(\.\d+)?(.*)$", s)
        if m and m.group(2):
            frac = (m.group(2)[1:] + "000000")[:6]
            s = m.group(1) + "." + frac + m.group(3)
        return datetime.datetime.fromisoformat(s).timestamp()
    except ValueError:
        return None


def transcript_files(root):
    a = glob.glob(os.path.join(root, "*", "*.jsonl"))
    b = glob.glob(os.path.join(root, "*", "*", "subagents", "*.jsonl"))
    return sorted(a + b)


def project_of(root, path):
    rel = os.path.relpath(path, root)
    return rel.split(os.sep)[0]


def count(root, hours, now, log_name):
    start = now - hours * 3600
    r = {"hours": hours, "native": 0, "typed": 0, "share": None,
         "typed_by": {k: 0 for k in TYPED_KINDS}, "own_agent": 0,
         "log_appends": 0, "log_reads": 0, "files": 0, "bad_lines": 0}
    senders = {}
    for path in transcript_files(root):
        try:
            if os.path.getmtime(path) < start:
                continue
        except OSError:
            continue
        r["files"] += 1
        proj = project_of(root, path)
        try:
            fh = open(path, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for raw in fh:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except ValueError:
                    r["bad_lines"] += 1
                    continue
                if not isinstance(obj, dict) or obj.get("type") != "assistant":
                    continue
                ts = parse_ts(obj.get("timestamp"))
                if ts is None or ts < start or ts > now:
                    continue
                msg = obj.get("message")
                content = msg.get("content") if isinstance(msg, dict) else None
                if not isinstance(content, list):
                    continue
                for blk in content:
                    if not isinstance(blk, dict) or blk.get("type") != "tool_use":
                        continue
                    inp = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                    name = blk.get("name")
                    if name == "SendMessage":
                        kind = inp.get("recipient_kind")
                        if kind in ("session", "name"):
                            r["native"] += 1
                        elif kind == "agent":
                            r["own_agent"] += 1
                        elif kind is None and OWN_AGENT_ID.match(str(inp.get("to", ""))):
                            r["own_agent"] += 1
                        else:
                            r["native"] += 1
                    elif name == "Bash":
                        cmd = inp.get("command")
                        if not isinstance(cmd, str):
                            continue
                        kind = classify_bash(cmd)
                        if kind:
                            r["typed"] += 1
                            r["typed_by"][kind] += 1
                            senders[proj] = senders.get(proj, 0) + 1
                        app, rd = log_use(cmd, log_name)
                        r["log_appends"] += int(app)
                        r["log_reads"] += int(rd)
    tot = r["native"] + r["typed"]
    if tot:
        r["share"] = round(r["native"] * 100.0 / tot, 1)
    top = sorted(senders.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    return r, dict(top)


def text_line(r):
    share = "n/a" if r["share"] is None else "%.1f%%" % r["share"]
    return ("msg-share %dh: native %d, typed %d, share %s | own-agent %d left out | "
            "log appends %d, reads %d | files %d, bad lines %d") % (
        r["hours"], r["native"], r["typed"], share, r["own_agent"],
        r["log_appends"], r["log_reads"], r["files"], r["bad_lines"])


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="msg-share.py", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--now", type=float, default=None, help="epoch seconds (default: now)")
    ap.add_argument("--log-name", default=None, help="log file name, e.g. the ship log")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--senders", action="store_true", help="typed count per project folder, top 10")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.root) or not os.access(a.root, os.R_OK | os.X_OK):
        sys.stderr.write("msg-share: root absent or not readable: %s\n" % a.root)
        return 2
    now = a.now if a.now is not None else time.time()
    r, senders = count(a.root, a.hours, now, a.log_name)
    if a.senders:
        r["senders"] = senders
    if a.json:
        print(json.dumps(r, sort_keys=True))
    else:
        print(text_line(r))
        if a.senders:
            for k, v in senders.items():
                print("  %s %d" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())

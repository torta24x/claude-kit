#!/usr/bin/env python3
"""reply-check: Stop hook that checks the shape of the last reply.

Input: hook JSON on stdin. Output: nothing (pass) or one JSON line
{"decision":"block","reason":"reply-check: ..."}. Always exit 0.

Rules (lines inside a fenced code block are out of every rule):
  R1  pointer words ("last reply", "see above", ...) outside code spans and quotes.
  R2a a blocked row whose Note holds no "Fix:", no link and no line that starts "Option".
  R2b a blocked row that needs "Steps for row n" or "Options for row n" after its table.
  R3  an HTML tag, the entity &nbsp; or a backtick inside a table row.

Off switch: REPLY_CHECK=off in the env, or a file reply-check.off beside this hook.
Fails open: any error = exit 0, no stdout.
Python 3.8 standard library only. No subprocess, no network.
"""
import datetime
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP_ENTRYPOINTS = {"sdk-cli", "sdk-ts", "sdk-py", "mcp", "claude-code-github-action", "bench"}
POINTER_WORDS = ["last reply", "see above", "as above", "earlier reply", "previous reply"]
POINTER_RE = re.compile(r"\b(" + "|".join(re.escape(p) for p in POINTER_WORDS) + r")\b", re.I)
TAGS = ("br b i p div span ul ol li a code pre strong em sub sup hr img u s font "
        "table tr td").split()
TAG_RE = re.compile(r"</?(?:" + "|".join(TAGS) + r")(?:\s[^<>]*)?/?>", re.I)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
ALIGN_RE = re.compile(r"^[\s|:\-]+$")
CODE_SPAN_RE = re.compile(r"`[^`]*`")
QUOTE_RE = re.compile(r"\"[^\"]*\"|“[^”]*”")
BLOCKED = "\U0001F6AB"
OWNER = "\U0001F477"
TAIL_BYTES = 2 * 1024 * 1024
MAX_FAULTS = 5


def log_line(verdict, rules, source, t0, sid):
    try:
        path = os.environ.get("REPLY_CHECK_LOG") or os.path.join(HERE, "reply-check.log")
        folder = os.path.dirname(os.path.abspath(path))
        os.makedirs(folder, exist_ok=True)
        ms = int((time.time() - t0) * 1000)
        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        line = "%s %s rules=%s source=%s ms=%d sid=%s\n" % (
            now, verdict, ",".join(rules) if rules else "-", source, ms, (sid or "-")[:8] or "-")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line)
    except Exception:
        pass


def is_prompt(entry):
    """A user entry is a real prompt when its content is a string or holds a text part.
    Only tool_result parts = not a prompt (same turn goes on)."""
    msg = entry.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        return any(isinstance(i, dict) and i.get("type") == "text" for i in content)
    return False


def text_from_transcript(path):
    if not path or not isinstance(path, str) or not os.path.isfile(path):
        return None
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        fh.seek(max(0, size - TAIL_BYTES))
        raw = fh.read()
    found = None
    for line in raw.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except Exception:
            continue
        if not isinstance(entry, dict):
            continue
        if entry.get("type") == "user":
            if is_prompt(entry):
                found = None
            continue
        if entry.get("type") != "assistant":
            continue
        msg = entry.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        parts = []
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(item.get("text") or "")
        text = "\n".join(p for p in parts if p)
        if text.strip():
            found = text
    return found


def split_cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def first_int(cell):
    m = re.search(r"\d+", cell)
    return int(m.group(0)) if m else None


def scan_lines(text):
    """Yield (index, line, is_table_row) for lines outside fenced code blocks."""
    out = []
    in_fence = False
    for i, line in enumerate(text.splitlines()):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        is_row = line.lstrip().startswith("|")
        if is_row and ALIGN_RE.match(line):
            continue
        out.append((i, line, is_row))
    return out


def row_label(line, is_row, idx):
    if is_row:
        n = first_int(split_cells(line)[0] if split_cells(line) else "")
        if n is not None:
            return "row %d" % n
    return "line %d" % (idx + 1)


def check_r1(lines):
    faults = []
    for idx, line, is_row in lines:
        bare = CODE_SPAN_RE.sub(" ", line)
        bare = QUOTE_RE.sub(" ", bare)
        m = POINTER_RE.search(bare)
        if m:
            faults.append(("R1", "R1 %s: pointer words \"%s\"; show the thing itself"
                           % (row_label(line, is_row, idx), m.group(1))))
    return faults


def check_r2(lines):
    faults = []
    for pos, (idx, line, is_row) in enumerate(lines):
        if not is_row:
            continue
        cells = split_cells(line)
        if BLOCKED not in cells:
            continue
        n = first_int(cells[0]) if cells else None
        label = "row %d" % n if n is not None else "line %d" % (idx + 1)
        who_owner = OWNER in cells
        notes = [cells[-1]]
        nxt = pos + 1
        while nxt < len(lines) and lines[nxt][2]:
            c2 = split_cells(lines[nxt][1])
            if c2 and c2[0] == "":
                notes.append(c2[-1])
                nxt += 1
            else:
                break
        has_fix = any("fix:" in n_.lower() for n_ in notes)
        has_link = any("http" in n_.lower() for n_ in notes)
        has_option = any(n_.lower().startswith("option") for n_ in notes)
        if not (has_fix or has_link or has_option):
            faults.append(("R2a", "R2a %s: blocked row with no Fix:, no link and no Option" % label))
        steps_below = any("steps below" in n_.lower() for n_ in notes)
        need = (who_owner and not has_link) or steps_below
        if need and n is not None:
            want = re.compile(r"\b(?:Steps|Options) for row %d\b" % n, re.I)
            later = [l for (_, l, _) in lines[pos + 1:]]
            if not any(want.search(l) for l in later):
                faults.append(("R2b", "R2b %s: no \"Steps for row %d\" or \"Options for row %d\" "
                               "table after its table" % (label, n, n)))
        elif need:
            faults.append(("R2b", "R2b %s: blocked row with no number needs a Steps table" % label))
    return faults


def check_r3(lines):
    faults = []
    for idx, line, is_row in lines:
        if not is_row:
            continue
        label = row_label(line, is_row, idx)
        what = []
        m = TAG_RE.search(line)
        if m:
            what.append("HTML tag %s" % m.group(0))
        if "&nbsp;" in line.lower():
            what.append("entity &nbsp;")
        if "`" in line:
            what.append("backtick")
        if what:
            faults.append(("R3", "R3 %s: %s in a table cell" % (label, ", ".join(what))))
    return faults


def check(text):
    lines = scan_lines(text)
    return check_r1(lines) + check_r2(lines) + check_r3(lines)


def main():
    t0 = time.time()
    sid = ""
    source = "none"
    try:
        if os.environ.get("REPLY_CHECK", "").lower() == "off" or \
                os.path.exists(os.path.join(HERE, "reply-check.off")):
            log_line("skip-off", [], source, t0, sid)
            return
        if os.environ.get("CLAUDE_CODE_ENTRYPOINT", "") in SKIP_ENTRYPOINTS:
            log_line("skip-entrypoint", [], source, t0, sid)
            return
        data = json.loads(sys.stdin.read())
        if not isinstance(data, dict):
            raise ValueError("hook input is not an object")
        sid = str(data.get("session_id") or "")
        event = data.get("hook_event_name")
        if event is not None and event != "Stop":
            log_line("skip-event", [], source, t0, sid)
            return
        text = data.get("last_assistant_message")
        if isinstance(text, str) and text.strip():
            source = "field"
        else:
            text = text_from_transcript(data.get("transcript_path"))
            source = "transcript" if text else "none"
        if not text:
            log_line("pass", [], source, t0, sid)
            return
        faults = check(text)
        rules = []
        for rule, _ in faults:
            if rule not in rules:
                rules.append(rule)
        if not faults:
            log_line("pass", [], source, t0, sid)
            return
        if data.get("stop_hook_active") is True:
            log_line("retry-pass", rules, source, t0, sid)
            return
        reason = "reply-check: " + "; ".join(f for _, f in faults[:MAX_FAULTS]) + \
            ". Write the corrected reply now, in full."
        sys.stdout.write(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False) + "\n")
        log_line("block", rules, source, t0, sid)
    except Exception:
        log_line("error", [], source, t0, sid)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)

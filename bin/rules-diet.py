#!/usr/bin/env python3
"""rules-diet.py: apply a list of line operations to a rules file, with a log and an undo.

Commands: check, build, diff, apply, undo, post, stamp, tick (see --help).
Every path comes from an argument. The env gives RULES_DIET_RELAY, RULES_DIET_SESSIONS
and RULES_DIET_SYNC to tick. Python 3.8 standard library only.

ops file = JSON list of {id, op, sha, head, group, new, after, why, target}
  op drop     the line goes to the log
  op shorten  the line becomes new; the old line goes to the log
  op pointer  as shorten; target must be a path that exists (~ allowed)
  op add      new goes after the line whose sha = after
sha = sha256 hex of the whole old line without its newline.
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

MOVE_OPS = ("drop", "shorten", "pointer")
ALL_OPS = MOVE_OPS + ("add",)
HOUR = 3600
BLANK_SHA = hashlib.sha256(b"").hexdigest()
DAY = 24 * HOUR


class Refused(Exception):
    pass


# ---------- small helpers ----------

def sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def split_lines(text):
    """List of (body, ending) pairs; body holds no newline."""
    out = []
    for raw in text.splitlines(True):
        if raw.endswith("\r\n"):
            out.append((raw[:-2], "\r\n"))
        elif raw.endswith("\n"):
            out.append((raw[:-1], "\n"))
        else:
            out.append((raw, ""))
    return out


def join_lines(pairs):
    return "".join(b + e for b, e in pairs)


def write_atomic(path, text, like=None):
    folder = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(folder, exist_ok=True)
    mode = None
    for ref in (path, like):
        if ref and os.path.exists(ref):
            mode = os.stat(ref).st_mode & 0o7777
            break
    fd, tmp = tempfile.mkstemp(prefix=".rules-diet-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write_json(path, data):
    write_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def load_ops(path):
    try:
        data = read_json_strict(path)
    except (OSError, ValueError) as exc:
        raise Refused("cannot read ops: %s" % exc)
    if not isinstance(data, list):
        raise Refused("ops file is not a JSON list")
    for i, op in enumerate(data):
        if not isinstance(op, dict):
            raise Refused("op %d is not an object" % i)
        if op.get("op") not in ALL_OPS:
            raise Refused("%s: unknown op %r" % (op.get("id", i), op.get("op")))
    return data


def read_json_strict(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def parse_iso(text):
    t = text.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    return datetime.datetime.fromisoformat(t)


def iso_epoch(text):
    return parse_iso(text).timestamp()


def epoch_iso(epoch):
    return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def today(args):
    return getattr(args, "date", None) or datetime.date.today().isoformat()


# ---------- the core: match, check, build ----------

def index_lines(pairs):
    by_sha = {}
    for i, (body, _) in enumerate(pairs):
        by_sha.setdefault(sha_text(body), []).append(i)
    return by_sha


def check_ops(ops, pairs):
    """Return (matched ops with line index, skipped ops). Raise Refused on a bad op."""
    by_sha = index_lines(pairs)
    faults = []
    seen = {}
    for op in ops:
        oid = op.get("id", "?")
        kind = op["op"]
        new = op.get("new")
        if kind != "add":
            sha = op.get("sha") or ""
            if sha in seen:
                faults.append("%s: same sha as %s" % (oid, seen[sha]))
            seen[sha] = oid
        if kind in ("shorten", "pointer", "add"):
            if not isinstance(new, str):
                faults.append("%s: no new text" % oid)
            elif "\n" in new or "\r" in new:
                faults.append("%s: new text is more than one line" % oid)
        if kind == "pointer":
            target = op.get("target")
            if not target or not os.path.exists(os.path.expanduser(target)):
                faults.append("%s: pointer target missing: %s" % (oid, target))
        key = op.get("after") if kind == "add" else op.get("sha")
        if key == BLANK_SHA:
            faults.append("%s: op on a blank line" % oid)
        hits = by_sha.get(key or "", [])
        if len(hits) > 1:
            faults.append("%s: sha is on %d lines" % (oid, len(hits)))
        if len(hits) == 1 and pairs[hits[0]][0].strip() == "":
            faults.append("%s: op on a blank line" % oid)
    if faults:
        raise Refused("; ".join(faults))
    matched, skipped = [], []
    for op in ops:
        key = op.get("after") if op["op"] == "add" else op.get("sha")
        hits = by_sha.get(key or "", [])
        if hits:
            matched.append((op, hits[0]))
        else:
            skipped.append(op)
    return matched, skipped


def log_entry(op, old_body, day):
    return "## %s (moved %s, group %s)\n%s\n\n" % (
        op.get("id", "?"), day, op.get("group", "-"), old_body)


def build(ops, text, day):
    """Return (new text, log fragment, matched, skipped, records)."""
    pairs = split_lines(text)
    matched, skipped = check_ops(ops, pairs)
    at = {}
    for op, idx in matched:
        at.setdefault(idx, []).append(op)
    out = []
    frag = []
    records = []
    prev_sha = None
    prev_nth = 0
    seen_count = {}
    for i, (body, end) in enumerate(pairs):
        line_ops = at.get(i, [])
        main = [o for o in line_ops if o["op"] != "add"]
        adds = [o for o in line_ops if o["op"] == "add"]
        if main:
            op = main[0]
            frag.append(log_entry(op, body, day))
            rec = {"id": op.get("id"), "op": op["op"], "old": body,
                   "prev_sha": prev_sha, "prev_nth": prev_nth,
                   "block": current_block(pairs, i)}
            if op["op"] == "drop":
                rec["new"] = None
            else:
                rec["new"] = op["new"]
                out.append((op["new"], end))
            records.append(rec)
        else:
            out.append((body, end))
        for op in adds:
            if out and out[-1][1] == "":
                out[-1] = (out[-1][0], "\n")
            out.append((op["new"], end or "\n"))
            records.append({"id": op.get("id"), "op": "add", "old": None,
                            "new": op["new"], "after_sha": op.get("after")})
        prev_sha = sha_text(body)
        seen_count[prev_sha] = seen_count.get(prev_sha, 0) + 1
        prev_nth = seen_count[prev_sha]
    return join_lines(out), "".join(frag), matched, skipped, records


def current_block(pairs, idx):
    for j in range(idx - 1, -1, -1):
        if pairs[j][0].startswith("#"):
            return pairs[j][0]
    return None


# ---------- apply checks ----------

def read_anchors(path):
    phrases, same = [], []
    if not path:
        return phrases, same
    mode = phrases
    for raw in read_text(path).splitlines():
        if raw.strip() == "# byte-same":
            mode = same
            continue
        if raw.strip() == "":
            continue
        mode.append(raw)
    return phrases, same


def apply_checks(old_text, new_text, frag, anchors_path):
    faults = []
    new_set = set(new_text.splitlines())
    log_set = set(frag.splitlines())
    lost = [ln for ln in old_text.splitlines()
            if ln.strip() and ln not in new_set and ln not in log_set]
    if lost:
        faults.append("lost %d" % len(lost))
    for ln in old_text.splitlines():
        if ln.startswith("@~/") and ln not in new_set:
            faults.append("import line gone: %s" % ln[:60])
    phrases, same = read_anchors(anchors_path)
    for ph in phrases:
        if ph not in new_text:
            faults.append("anchor missing: %s" % ph[:60])
    for ln in same:
        if ln not in new_set:
            faults.append("byte-same line changed: %s" % ln[:60])
    return faults


# ---------- commands ----------

def cmd_check(args):
    ops = load_ops(args.ops)
    text = read_text(args.file)
    new, frag, matched, skipped, _ = build(ops, text, today(args))
    if args.anchors:
        faults = apply_checks(text, new, frag, args.anchors)
        if faults:
            raise Refused("; ".join(faults))
    print("check: matched %d, skipped %d%s" % (len(matched), len(skipped), skipped_ids(skipped)))
    return 0


def cmd_build(args):
    ops = load_ops(args.ops)
    text = read_text(args.file)
    new, frag, matched, skipped, _ = build(ops, text, today(args))
    write_atomic(args.out, new, like=args.file)
    write_atomic(args.log_out, frag)
    print("build: matched %d, skipped %d, bytes %d -> %d" % (
        len(matched), len(skipped), len(text.encode("utf-8")), len(new.encode("utf-8"))))
    return 0


def cmd_diff(args):
    ops = load_ops(args.ops)
    text = read_text(args.file)
    pairs = split_lines(text)
    new, _, matched, skipped, _ = build(ops, text, today(args))
    found = {id(op): idx for op, idx in matched}
    rows = []
    for op in ops:
        idx = found.get(id(op))
        rows.append({
            "id": op.get("id"), "group": op.get("group"), "op": op["op"],
            "state": "match" if idx is not None else "skipped",
            "old": pairs[idx][0] if (idx is not None and op["op"] != "add") else None,
            "new": op.get("new") if op["op"] != "drop" else None,
        })
    out = {"ops": rows, "bytes_before": len(text.encode("utf-8")),
           "bytes_after": len(new.encode("utf-8")),
           "matched": len(matched), "skipped": len(skipped)}
    write_json(args.json, out)
    print("diff: matched %d, skipped %d, bytes %d -> %d" % (
        len(matched), len(skipped), out["bytes_before"], out["bytes_after"]))
    return 0


def do_apply(ops_path, file_path, log_path, anchors_path, state_dir, day):
    """Return (code, message)."""
    ops = load_ops(ops_path)
    text = read_text(file_path)
    new, frag, matched, skipped, records = build(ops, text, day)
    faults = apply_checks(text, new, frag, anchors_path)
    if faults:
        return 3, "apply refused: " + "; ".join(faults)
    file_bak = file_path + ".pre-diet-" + day
    log_bak = log_path + ".pre-diet-" + day
    log_existed = os.path.exists(log_path)
    old_log = read_text(log_path) if log_existed else ""
    write_atomic(file_bak, text, like=file_path)
    if log_existed:
        write_atomic(log_bak, old_log, like=log_path)
    new_log = old_log
    if frag:
        if new_log and not new_log.endswith("\n"):
            new_log += "\n"
        new_log += frag
    write_atomic(log_path, new_log, like=log_path if log_existed else None)
    write_atomic(file_path, new, like=file_path)
    if state_dir:
        os.makedirs(state_dir, exist_ok=True)
        write_json(os.path.join(state_dir, "applied.json"), {
            "applied": records,
            "skipped": [o.get("id") for o in skipped],
            "applied_sha": sha_file(file_path),
            "log_sha": sha_file(log_path),
            "file_backup": file_bak,
            "log_backup": log_bak if log_existed else None,
            "log_fragment": frag,
            "time": epoch_iso(time.time()),
        })
    return 0, "apply: applied %d, skipped %d%s, bytes %d -> %d" % (
        len(matched), len(skipped), skipped_ids(skipped),
        len(text.encode("utf-8")), len(new.encode("utf-8")))


def skipped_ids(skipped):
    if not skipped:
        return ""
    return " (" + ", ".join(str(o.get("id")) for o in skipped) + ")"


def cmd_apply(args):
    code, msg = do_apply(args.ops, args.file, args.log, args.anchors, args.state_dir, today(args))
    print(msg)
    return code


def reverse_ops(text, records):
    pairs = split_lines(text)
    if pairs and pairs[-1][1] == "":
        pairs[-1] = (pairs[-1][0], "\n")
        trail_fix = True
    else:
        trail_fix = False
    # 1. shortened or pointer lines back to the old line
    for rec in records:
        if rec["op"] in ("shorten", "pointer"):
            for i, (body, end) in enumerate(pairs):
                if body == rec["new"]:
                    pairs[i] = (rec["old"], end)
                    break
    # 2. added lines out
    for rec in records:
        if rec["op"] == "add":
            for i, (body, _) in enumerate(pairs):
                if body == rec["new"]:
                    del pairs[i]
                    break
    # 3. dropped lines back after their neighbour, in file order
    for rec in records:
        if rec["op"] != "drop":
            continue
        pos = None
        if rec.get("prev_sha") is None:
            pos = 0
        else:
            want = rec.get("prev_nth") or 1
            n = 0
            for i, (body, _) in enumerate(pairs):
                if sha_text(body) == rec["prev_sha"]:
                    n += 1
                    pos = i + 1
                    if n == want:
                        break
        if pos is None:
            pos = block_end(pairs, rec.get("block"))
        pairs.insert(pos, (rec["old"], "\n"))
    out = join_lines(pairs)
    if trail_fix and not text.endswith("\n") and out.endswith("\n"):
        out = out[:-1]
    return out


def block_end(pairs, heading):
    if heading is None:
        return len(pairs)
    start = None
    for i, (body, _) in enumerate(pairs):
        if body == heading:
            start = i
            break
    if start is None:
        return len(pairs)
    end = len(pairs)
    for j in range(start + 1, len(pairs)):
        if pairs[j][0].startswith("#"):
            end = j
            break
    while end > start + 1 and pairs[end - 1][0].strip() == "":
        end -= 1
    return end


def cmd_undo(args):
    applied = read_json(os.path.join(args.state_dir, "applied.json"))
    if not applied:
        print("undo: nothing applied")
        return 3
    if sha_file(args.file) == applied.get("applied_sha"):
        fb = applied.get("file_backup")
        if not fb or not os.path.exists(fb):
            print("undo: backup missing")
            return 3
        write_atomic(args.file, read_text(fb), like=args.file)
        lb = applied.get("log_backup")
        if lb and os.path.exists(lb):
            write_atomic(args.log, read_text(lb), like=args.log)
        elif lb is None and os.path.exists(args.log):
            os.unlink(args.log)
        how = "restored"
    else:
        text = read_text(args.file)
        write_atomic(args.file, reverse_ops(text, applied.get("applied", [])), like=args.file)
        frag = applied.get("log_fragment") or ""
        if frag and os.path.exists(args.log):
            log = read_text(args.log)
            if log.endswith(frag):
                write_atomic(args.log, log[:-len(frag)], like=args.log)
        how = "reversed"
    state_path = os.path.join(args.state_dir, "state.json")
    state = read_json(state_path)
    if isinstance(state, dict):
        state["state"] = "undone"
        state["undone_at"] = epoch_iso(time.time())
        write_json(state_path, state)
    print("undo: %s %d ops" % (how, len(applied.get("applied", []))))
    return 0


def cmd_post(args):
    ops = load_ops(args.ops)
    text = read_text(args.file)
    matched, skipped = check_ops(ops, split_lines(text))
    at = parse_iso(args.at)
    apply_at = at + datetime.timedelta(hours=24)
    apply_iso = apply_at.isoformat()
    if args.at.strip().endswith("Z"):
        apply_iso = apply_iso.replace("+00:00", "Z")
    os.makedirs(args.state_dir, exist_ok=True)
    state = {"state": "posted", "posted_at": args.at, "apply_at": apply_iso,
             "page_url": args.page, "old_sha": sha_file(args.file),
             "ops": len(ops), "skipped": len(skipped)}
    write_json(os.path.join(args.state_dir, "state.json"), state)
    print("post: posted, apply_at %s, ops %d, skipped %d" % (apply_iso, len(ops), len(skipped)))
    return 0


def cmd_stamp(args):
    os.makedirs(args.state_dir, exist_ok=True)
    at = args.at or epoch_iso(time.time())
    write_json(os.path.join(args.state_dir, "stamp.json"), {"read_at": at, "object": args.object})
    print("stamp: object %s, read_at %s" % (args.object, at))
    return 0


def sessions():
    raw = os.environ.get("RULES_DIET_SESSIONS", "")
    return [s for s in raw.replace(",", " ").split() if s]


def relay(state, word, text, now, once_an_hour):
    cmd = os.environ.get("RULES_DIET_RELAY")
    if not cmd:
        return
    sent = state.setdefault("relayed", {}).setdefault(word, {})
    for name in sessions():
        last = sent.get(name)
        if once_an_hour and last is not None and now - last < HOUR:
            continue
        try:
            subprocess.run([cmd, name, text], check=False, timeout=120)
        except (OSError, subprocess.SubprocessError):
            pass
        sent[name] = now


def write_row(path, state, stamp):
    if not path:
        return
    row = {
        "posted_at": state.get("posted_at"), "apply_at": state.get("apply_at"),
        "state": state.get("state"), "since": state.get("since"),
        "page_url": state.get("page_url"), "old_sha": state.get("old_sha"),
        "ops": state.get("ops"), "skipped": state.get("skipped"),
        "object": (stamp or {}).get("object"), "decided": state.get("decided"),
        "undo": state.get("undo"),
    }
    write_json(path, row)


def cmd_tick(args):
    sd = args.state_dir
    state_path = os.path.join(sd, "state.json")
    state = read_json(state_path)
    if not isinstance(state, dict):
        print("idle")
        return 0
    stamp = read_json(os.path.join(sd, "stamp.json")) or {}
    now = args.now if args.now is not None else time.time()
    word = state.get("state")
    before = json.dumps(state, sort_keys=True)
    note = ""
    if word in ("posted", "waiting-read"):
        held = os.path.exists(os.path.join(sd, "HELD")) or str(stamp.get("object")) == "yes"
        apply_at = iso_epoch(state["apply_at"])
        fresh = False
        if stamp.get("read_at"):
            try:
                fresh = iso_epoch(stamp["read_at"]) >= apply_at
            except ValueError:
                fresh = False
        if held:
            state["state"] = "held"
            state["since"] = epoch_iso(now)
            state["decided"] = "held"
        elif now < apply_at:
            pass
        elif fresh and str(stamp.get("object")) == "no":
            day = datetime.datetime.fromtimestamp(now).date().isoformat()
            try:
                code, note = do_apply(args.ops, args.file, args.log, args.anchors, sd, day)
            except (Refused, OSError) as exc:
                code, note = 3, "apply refused: %s" % exc
            if code == 0:
                sync = os.environ.get("RULES_DIET_SYNC")
                if sync:
                    try:
                        subprocess.run(["bash", "-c", sync], check=False, timeout=600)
                    except (OSError, subprocess.SubprocessError):
                        pass
                state["state"] = "applied"
                state["decided"] = epoch_iso(now)
                state["undo"] = "rules-diet.py undo"
                relay(state, "DIET-APPLIED", "DIET-APPLIED: %s" % note, now, False)
            else:
                state["state"] = "apply-failed"
                state["since"] = epoch_iso(now)
                state["fault"] = note
        else:
            if word != "waiting-read":
                state["state"] = "waiting-read"
                state["since"] = epoch_iso(now)
            relay(state, "DIET-READ",
                  "DIET-READ: read meta/object of %s, then run rules-diet.py stamp"
                  " --object yes|no" % state.get("page_url"), now, True)
    if json.dumps(state, sort_keys=True) != before:
        write_json(state_path, state)
    write_row(args.row, state, stamp)
    print(state["state"] + ((" " + note) if note else ""))
    return 0


def main(argv):
    p = argparse.ArgumentParser(prog="rules-diet.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")

    def common(sp, log=False, anchors=False, state=False):
        sp.add_argument("--ops", required=True)
        sp.add_argument("--file", required=True)
        if log:
            sp.add_argument("--log", required=True)
        if anchors:
            sp.add_argument("--anchors")
        if state:
            sp.add_argument("--state-dir")
        sp.add_argument("--date")

    sp = sub.add_parser("check"); common(sp, anchors=True)
    sp = sub.add_parser("build"); common(sp)
    sp.add_argument("--out", required=True); sp.add_argument("--log-out", required=True)
    sp = sub.add_parser("diff"); common(sp); sp.add_argument("--json", required=True)
    sp = sub.add_parser("apply"); common(sp, log=True, anchors=True, state=True)
    sp = sub.add_parser("undo"); common(sp, log=True)
    sp.add_argument("--state-dir", required=True)
    sp = sub.add_parser("post")
    sp.add_argument("--state-dir", required=True); sp.add_argument("--at", required=True)
    sp.add_argument("--page", required=True); sp.add_argument("--ops", required=True)
    sp.add_argument("--file", required=True)
    sp = sub.add_parser("stamp")
    sp.add_argument("--state-dir", required=True)
    sp.add_argument("--object", required=True, choices=("yes", "no"))
    sp.add_argument("--at")
    sp = sub.add_parser("tick")
    sp.add_argument("--state-dir", required=True); sp.add_argument("--ops", required=True)
    sp.add_argument("--file", required=True); sp.add_argument("--log", required=True)
    sp.add_argument("--anchors", required=True); sp.add_argument("--now", type=float)
    sp.add_argument("--row"); sp.add_argument("--date")

    args = p.parse_args(argv)
    if not args.cmd:
        p.print_help()
        return 2
    fn = {"check": cmd_check, "build": cmd_build, "diff": cmd_diff, "apply": cmd_apply,
          "undo": cmd_undo, "post": cmd_post, "stamp": cmd_stamp, "tick": cmd_tick}[args.cmd]
    try:
        return fn(args)
    except Refused as exc:
        print("%s: refused: %s" % (args.cmd, exc))
        return 3 if args.cmd == "apply" else 1
    except OSError as exc:
        print("%s: refused: %s" % (args.cmd, exc))
        return 3 if args.cmd in ("apply", "undo") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

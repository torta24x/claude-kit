#!/usr/bin/env python3
"""hooks-wire: add or remove one hook group in a Claude Code settings.json.

Usage: hooks-wire.py <settings.json> <Event> '<command>' [--timeout N] [--key TEXT] [--remove]
(--timeout default 10 seconds)

- Adds {"hooks":[{"type":"command","command":<command>,"timeout":N}]} at the END of hooks.<Event>.
- Key = --key (default: the command). A group under the event whose command holds the key
  = no change, prints "present". --remove takes out only the groups whose command holds the key.
- Never edits, drops or reorders another group or key.
- Before a write: copy to <file>.bak-<epoch ns>-<pid>-<n> (n counts up while the name
  exists; an old backup is never overwritten). Write = temp file in the same folder + rename,
  indent 2, then parse the file again.
- Missing file or bad JSON = exit 2, no write. Prints "added", "removed" or "present".
Python 3.8 standard library only.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time


def group_has_key(group, key):
    if not isinstance(group, dict):
        return False
    for hook in group.get("hooks") or []:
        if isinstance(hook, dict) and key in str(hook.get("command", "")):
            return True
    return False


def backup_name(path):
    stem = "%s.bak-%d-%d" % (path, time.time_ns(), os.getpid())
    n = 0
    while os.path.exists("%s-%d" % (stem, n)):
        n += 1
    return "%s-%d" % (stem, n)


def write_json(path, data):
    backup = backup_name(path)
    shutil.copy2(path, backup)
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".hooks-wire-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        try:
            shutil.copymode(path, tmp)
        except OSError:
            pass
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    with open(path, encoding="utf-8") as fh:
        json.load(fh)


def main(argv):
    ap = argparse.ArgumentParser(prog="hooks-wire.py")
    ap.add_argument("settings")
    ap.add_argument("event")
    ap.add_argument("command")
    ap.add_argument("--timeout", type=int, default=10)
    ap.add_argument("--key", default=None)
    ap.add_argument("--remove", action="store_true")
    args = ap.parse_args(argv)
    key = args.key if args.key else args.command

    if not os.path.isfile(args.settings):
        print("hooks-wire: missing file %s" % args.settings, file=sys.stderr)
        return 2
    try:
        with open(args.settings, encoding="utf-8") as fh:
            data = json.load(fh)
    except (ValueError, OSError) as exc:
        print("hooks-wire: bad JSON in %s: %s" % (args.settings, exc), file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("hooks-wire: top level of %s is not an object" % args.settings, file=sys.stderr)
        return 2
    hooks = data.get("hooks")
    if hooks is not None and not isinstance(hooks, dict):
        print("hooks-wire: hooks in %s is not an object" % args.settings, file=sys.stderr)
        return 2
    groups = (hooks or {}).get(args.event)
    if groups is not None and not isinstance(groups, list):
        print("hooks-wire: hooks.%s is not a list" % args.event, file=sys.stderr)
        return 2

    if args.remove:
        if not groups or not any(group_has_key(g, key) for g in groups):
            print("absent")
            return 0
        hooks[args.event] = [g for g in groups if not group_has_key(g, key)]
        write_json(args.settings, data)
        print("removed")
        return 0

    if groups and any(group_has_key(g, key) for g in groups):
        print("present")
        return 0
    hook = {"type": "command", "command": args.command, "timeout": args.timeout}
    if hooks is None:
        hooks = data["hooks"] = {}
    if groups is None:
        groups = hooks[args.event] = []
    groups.append({"hooks": [hook]})
    write_json(args.settings, data)
    print("added")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
